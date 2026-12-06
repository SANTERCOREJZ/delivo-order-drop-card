"""python3 -m unittest discover tests"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from delivo import store  # noqa: E402
from delivo.card import TEMPLATES, build_card  # noqa: E402
from delivo.data import CAUSES, Pack, _day, _num, norm_id  # noqa: E402
from delivo.features import evidence, find_onset  # noqa: E402
from delivo.reconcile import reconcile  # noqa: E402
from delivo.rules import FEATURES, decide, feature_vector, load_points, run_checks, score  # noqa: E402
from delivo.trigger import fires, week_against_usual  # noqa: E402

PACK = None


def setUpModule():
    global PACK
    PACK = Pack()


def sha(path):
    with open(os.path.join(ROOT, path), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


class Parsing(unittest.TestCase):
    def test_ids_as_owners_type_them(self):
        for raw in (" r-10166 ", "R10166", "r10166", "R-10166", "r - 10166"):
            self.assertEqual(norm_id(raw), "R10166")

    def test_decimal_comma(self):
        self.assertEqual(_num("1,005"), 1.005)
        self.assertIsNone(_num(""))
        self.assertIsNone(_num("n/a"))

    def test_three_date_formats(self):
        self.assertEqual(_day("2026-06-20"), date(2026, 6, 20))
        self.assertEqual(_day("2026-06-20 16:57:56"), date(2026, 6, 20))
        self.assertEqual(_day("20/06/2026 09:15"), date(2026, 6, 20))
        self.assertIsNone(_day("yesterday"))

    def test_cleaning_is_counted(self):
        self.assertEqual(PACK.log["daily: duplicate restaurant-day dropped"], 1430)
        self.assertEqual(PACK.log["daily: delivery time 0 or 999 set to missing"], 178)
        self.assertEqual(PACK.log["escalations: duplicate row dropped"], 4)
        self.assertEqual(len(PACK.escalations), 740)


class Frozen(unittest.TestCase):
    def test_test_set_is_the_frozen_file(self):
        self.assertEqual(sha("testset/test_set.csv"), "86d7e1ca9254eca6a11144edb551547fc015c4e45b0fe62bfdb2c8e3386ddced")
        self.assertEqual(sha("testset/dev_set.csv"), "0029d4b8636049a6eafdc5a9ec3a7b573a2a24d2459ac9169d18d4158ebc1629")

    def test_no_test_ticket_before_the_cut(self):
        with open(os.path.join(ROOT, "testset", "test_set.csv"), encoding="utf-8") as fh:
            dates = [line.split(",")[2] for line in fh.read().splitlines()[1:]]
        self.assertEqual(len(dates), 265)
        self.assertGreaterEqual(min(dates), "2026-05-01")

    def test_points_table(self):
        p = load_points()
        self.assertEqual(p["threshold"], 0.82)
        self.assertEqual(p["features"], FEATURES)
        self.assertEqual(p["fitted_on"]["set"], "dev")

    def test_results_file_matches_the_readme(self):
        with open(os.path.join(ROOT, "results", "results.json"), encoding="utf-8") as fh:
            t = json.load(fh)["test"]
        self.assertEqual((t["agreed"], t["one_reason"], t["cases"]), (60, 67, 265))
        self.assertEqual(t["order_months_matching"], t["order_months_checked"])


class Deciding(unittest.TestCase):
    def test_onset_finds_a_step(self):
        series = [50] * 60 + [30] * 20
        self.assertEqual(find_onset(series)["k"], 60)

    def test_confidences_sum_to_one(self):
        ev = evidence(PACK, "R27129", date(2026, 6, 20))
        conf = score(feature_vector(ev), load_points())
        self.assertAlmostEqual(sum(conf.values()), 1.0, places=6)
        self.assertEqual(set(conf), set(CAUSES) | {"none"})

    def test_a_reason_is_named_only_if_its_check_fired(self):
        for rid, day in (("R27129", "2026-06-20"), ("R31964", "2026-05-12"), ("R39228", "2026-06-20"), ("R85215", "2026-05-03")):
            ev = evidence(PACK, rid, date.fromisoformat(day))
            d = decide(ev)
            if d["cause"]:
                self.assertTrue(run_checks(ev)[d["cause"]])
                self.assertGreaterEqual(d["confidence"][d["cause"]], load_points()["threshold"])

    def test_not_enough_history(self):
        rid = next(iter(PACK.daily))
        first = min(PACK.daily[rid])
        self.assertEqual(decide(evidence(PACK, rid, first))["status"], "not_enough_history")


class DemoCases(unittest.TestCase):
    """The three inputs of the live demo, end to end."""

    def card(self, typed, day):
        rest = PACK.find_restaurant(typed)
        return build_card(PACK, rest["id"], date.fromisoformat(day))

    def test_typical(self):
        c = self.card("R27129", "2026-06-20")
        self.assertEqual((c["status"], c["cause"]), ("one_reason", "rating"))
        self.assertEqual(c["drop"]["change_text"], "−40%")
        self.assertIn("smaller portions", c["action"]["text"])
        self.assertEqual(PACK.escalations["T110287"]["cause"], "rating")

    def test_hard(self):
        c = self.card("r-31964 ", "2026-05-12")
        self.assertEqual(c["status"], "several_changes")
        self.assertIsNone(c["cause"])
        self.assertEqual([x["cause"] for x in c["changes"]], ["delivery", "season", "price"])
        self.assertEqual(PACK.escalations["T168064"]["cause"], "delivery")

    def test_failure(self):
        c = self.card("R39228", "2026-06-20")
        self.assertEqual((c["status"], c["cause"]), ("one_reason", "rating"))
        self.assertEqual(PACK.escalations["T135142"]["cause"], "competitor")

    def test_demo_file_points_at_test_set_rows(self):
        with open(os.path.join(ROOT, "demo_cases.json"), encoding="utf-8") as fh:
            cases = json.load(fh)["cases"]
        with open(os.path.join(ROOT, "testset", "test_set.csv"), encoding="utf-8") as fh:
            test = {line.split(",")[0]: line.split(",") for line in fh.read().splitlines()[1:]}
        for c in cases:
            self.assertEqual(test[c["ticket_id"]][1:3], [c["restaurant_id"], c["date"]])


class Numbers(unittest.TestCase):
    def test_orders_match_the_statements(self):
        r = reconcile(PACK, "R27129", date(2026, 6, 20))
        self.assertEqual(r["months_checked"], 4)
        self.assertTrue(r["show_card"])
        for m in r["months"]:
            self.assertEqual(m["orders_daily"], m["orders_statement"])

    def test_sales_are_hidden_when_a_month_differs(self):
        c = build_card(PACK, "R38432", date(2026, 7, 10))   # one row of negative sales in the window
        self.assertFalse(c["sales_shown"])
        self.assertEqual(c["status"], "one_reason")           # the card is still shown: its order counts match

    def test_weekly_trigger(self):
        self.assertTrue(fires(PACK, "R27129", date(2026, 6, 9)))
        last, usual = week_against_usual(PACK, "R27129", date(2026, 6, 9))
        self.assertLessEqual(last, 0.7 * usual)
        self.assertFalse(fires(PACK, "R27129", date(2026, 4, 20)))


class Wording(unittest.TestCase):
    def test_no_ranking_internals_in_any_sentence(self):
        for key, text in TEMPLATES.items():
            for word in ("weight", "position", "algorithm", "score", "rank"):
                self.assertNotIn(word, text.lower(), key)

    def test_every_card_sentence_comes_from_a_template(self):
        for rid, day in (("R27129", "2026-06-20"), ("R31964", "2026-05-12"), ("R66333", "2026-06-16"), ("R85215", "2026-05-03")):
            c = build_card(PACK, rid, date.fromisoformat(day))
            used = [s["template"] for s in c["sentences"]] + [x["template"] for x in c.get("also", []) + c.get("changes", [])]
            if c.get("action"):
                used.append(c["action"]["template"])
            for t in used:
                self.assertIn(t, TEMPLATES)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from delivo import server
        store.DB_PATH = os.path.join(ROOT, "var", "test.sqlite")
        store.reset()
        server._pack = PACK
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        store.reset()

    def call(self, path, body=None):
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as res:
            return json.load(res)

    def test_wrong_card_goes_to_the_city_manager_and_is_logged(self):
        card = self.call("/api/card?rid=R39228&date=2026-06-20")
        self.assertEqual(card["cause"], "rating")
        fb = self.call("/api/feedback", {"rid": "R39228", "date": "2026-06-20", "verdict": "not_it"})
        self.assertIn("city manager", fb["message"])
        case = next(c for c in self.call("/api/cases") if c["id"] == fb["case_id"])
        self.assertEqual((case["status"], case["card"]["card_id"]), ("open", card["card_id"]))
        done = self.call("/api/resolve", {"case_id": fb["case_id"], "cause": "competitor", "note": "new place nearby"})
        self.assertEqual(done["agrees"], 0)
        events = [e["event"] for e in self.call("/api/log")]
        for name in ("card_built", "owner_feedback", "handed_to_city_manager", "city_manager_answer"):
            self.assertIn(name, events)
        self.assertEqual(self.call("/api/audit")["manager_agreed"], 0)

    def test_bad_input_is_refused_politely(self):
        for path in ("/api/card?rid=R00000&date=2026-06-20", "/api/card?rid=R27129&date=soon", "/api/card?rid=R27129&date=2031-01-01"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.call(path)
            self.assertEqual(ctx.exception.code, 400)

    def test_static_files_stay_inside_web(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("/static/../run.py")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()

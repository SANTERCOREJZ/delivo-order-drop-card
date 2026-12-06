"""Score the card on the frozen test set and write the results table.

    python3 evaluate.py

For every escalation in testset/test_set.csv the card is built as of the day
the ticket was opened, from data strictly before that day, and its main reason
is compared with what the city manager wrote down (escalations.csv,
attributed_cause). Writes results/results.md, results/results.json and
results/predictions_test.csv. Same inputs, same output, every run.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from delivo.data import CAUSE_NAMES, CAUSES, Pack  # noqa: E402
from delivo.features import evidence  # noqa: E402
from delivo.reconcile import reconcile  # noqa: E402
from delivo.rules import decide, load_points  # noqa: E402

THRESHOLD = 0.80  # pitch, slide 7: "same cause as city managers in >= 80% of cases"
SHORT = {"rating": "Rating", "price": "Price", "delivery": "Delivery", "promo": "Promo ended",
         "competitor": "Competitor", "season": "Season", "none": "No explanation"}


def score_set(pack, name: str) -> dict:
    path = os.path.join(ROOT, "testset", f"{name}_set.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    preds = []
    for r in rows:
        as_of = date.fromisoformat(r["ticket_date"])
        ev = evidence(pack, r["restaurant_id"], as_of)
        d = decide(ev)
        rec = reconcile(pack, r["restaurant_id"], as_of)
        truth = r["cause_key"]
        preds.append({
            "ticket_id": r["ticket_id"],
            "restaurant_id": r["restaurant_id"],
            "ticket_date": r["ticket_date"],
            "city_manager_cause": truth,
            "card_status": d["status"],
            "card_main_reason": d["cause"] or "",
            "confidence": round(d["confidence"].get(d["cause"], 0.0), 3) if d["cause"] else "",
            "changes_listed": "+".join(d["fired"]),
            "agrees": int(d["cause"] == truth) if d["cause"] else "",
            "manager_cause_listed": int(truth in d["fired"]) if truth != "none" else "",
            "order_months_checked": rec["months_checked"],
            "order_months_matching": rec["orders_matching"],
            "sales_months_matching": rec["sales_matching"],
        })
    n = len(preds)
    named = [p for p in preds if p["card_status"] == "one_reason"]
    agreed = [p for p in named if p["agrees"] == 1]
    several = [p for p in preds if p["card_status"] == "several_changes"]
    nothing = [p for p in preds if p["card_status"] == "nothing_stands_out"]
    short = [p for p in preds if p["card_status"] == "not_enough_history"]
    shown = named + several
    # Descriptive only (nothing is tuned on these): how useful the list is when no reason is named.
    with_cause = [p for p in several if p["city_manager_cause"] != "none"]
    first_ok = sum(p["changes_listed"].split("+")[0] == p["city_manager_cause"] for p in with_cause)
    top3_ok = sum(p["city_manager_cause"] in p["changes_listed"].split("+")[:3] for p in with_cause)
    listed_ok = [p for p in shown if p["manager_cause_listed"] == 1]
    listed_base = [p for p in shown if p["manager_cause_listed"] != ""]
    per_cause = {}
    for c in CAUSES:
        nm = [p for p in named if p["card_main_reason"] == c]
        per_cause[c] = {
            "in_set": sum(p["city_manager_cause"] == c for p in preds),
            "named": len(nm),
            "agreed": sum(p["agrees"] == 1 for p in nm),
        }
    confusion = Counter((p["city_manager_cause"], p["card_main_reason"] or p["card_status"]) for p in preds)
    months = sum(p["order_months_checked"] for p in preds)
    return {
        "set": name,
        "file_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
        "cases": n,
        "period": [rows[0]["ticket_date"], rows[-1]["ticket_date"]],
        "one_reason": len(named),
        "one_reason_share": len(named) / n,
        "agreed": len(agreed),
        "agreement": len(agreed) / len(named) if named else None,
        "several_changes": len(several),
        "nothing_stands_out": len(nothing),
        "not_enough_history": len(short),
        "manager_cause_listed": len(listed_ok),
        "manager_cause_listed_base": len(listed_base),
        "no_pick_with_manager_cause": len(with_cause),
        "no_pick_first_change_is_manager_cause": first_ok,
        "no_pick_manager_cause_in_three_shown": top3_ok,
        "no_pick_listing_one_change": sum(len(p["changes_listed"].split("+")) == 1 for p in several),
        "nothing_and_manager_found_nothing": sum(p["city_manager_cause"] == "none" for p in nothing),
        "per_cause": per_cause,
        "confusion": {f"{a}|{b}": v for (a, b), v in sorted(confusion.items())},
        "order_months_checked": months,
        "order_months_matching": sum(p["order_months_matching"] for p in preds),
        "sales_months_matching": sum(p["sales_months_matching"] for p in preds),
        "cards_with_unmatched_orders": sum(p["order_months_matching"] < p["order_months_checked"] for p in preds),
        "predictions": preds,
    }


def pct(a, b):
    return f"{a / b:.1%}" if b else "n/a"


def write_markdown(test: dict, dev: dict, points: dict) -> str:
    t = test
    verdict = "met" if t["agreement"] is not None and t["agreement"] >= THRESHOLD else "not met"
    L = []
    L.append("# Results on the frozen test set\n")
    L.append(f"Test set: `testset/test_set.csv`, {t['cases']} escalations with a ticket opened between "
             f"{t['period'][0]} and {t['period'][1]}. sha256 `{t['file_sha256'][:16]}…`. "
             "It was not used to choose any threshold or point.\n")
    L.append("**Metric.** Agreement: of the cards that name one main reason, the share where that reason "
             "is the cause the city manager wrote down for the same ticket.\n")
    L.append("| | Result |\n|---|---|")
    L.append(f"| Threshold (pitch, slide 7) | at least {THRESHOLD:.0%} |")
    L.append(f"| **Agreement** | **{pct(t['agreed'], t['one_reason'])}** ({t['agreed']} of {t['one_reason']}), threshold {verdict} |")
    L.append(f"| Cards that name one reason | {t['one_reason']} of {t['cases']} ({pct(t['one_reason'], t['cases'])}) |")
    L.append(f"| Cards that list what changed without naming a main reason | {t['several_changes']} ({pct(t['several_changes'], t['cases'])}) |")
    L.append(f"| – of them, city manager's cause is among the up to three changes shown | {pct(t['no_pick_manager_cause_in_three_shown'], t['no_pick_with_manager_cause'])} "
             f"({t['no_pick_manager_cause_in_three_shown']} of {t['no_pick_with_manager_cause']} where the manager found a cause) |")
    L.append(f"| – of them, city manager's cause is the first change shown | {pct(t['no_pick_first_change_is_manager_cause'], t['no_pick_with_manager_cause'])} "
             f"({t['no_pick_first_change_is_manager_cause']} of {t['no_pick_with_manager_cause']}) |")
    L.append(f"| Cards that say nothing stands out | {t['nothing_stands_out']} ({pct(t['nothing_stands_out'], t['cases'])}); the city manager also found nothing in {t['nothing_and_manager_found_nothing']} |")
    L.append(f"| No card: under 28 days of history | {t['not_enough_history']} |")
    L.append(f"| City manager's cause fired as one of the six checks | {pct(t['manager_cause_listed'], t['manager_cause_listed_base'])} "
             f"({t['manager_cause_listed']} of {t['manager_cause_listed_base']} cards with at least one fired check and a manager's cause) |")
    L.append(f"| Order counts on the card against payout statements | {t['order_months_matching']} of {t['order_months_checked']} "
             f"restaurant-months match; cards blocked: {t['cards_with_unmatched_orders']} |")
    L.append("")
    L.append("## By cause\n")
    L.append("| Cause (city manager) | In the test set | Card named it | Agreed | Agreement |\n|---|---:|---:|---:|---:|")
    for c in CAUSES:
        pc = t["per_cause"][c]
        L.append(f"| {CAUSE_NAMES[c]} | {pc['in_set']} | {pc['named']} | {pc['agreed']} | {pct(pc['agreed'], pc['named'])} |")
    L.append(f"| No explanation found | {sum(1 for p in t['predictions'] if p['city_manager_cause'] == 'none')} | – | – | – |")
    L.append("")
    L.append("## Every case: city manager (rows) against the card (columns)\n")
    cols = CAUSES + ["several_changes", "nothing_stands_out", "not_enough_history"]
    head = [SHORT.get(c, c.replace("_", " ")) for c in cols]
    L.append("| City manager \\ card | " + " | ".join(head) + " | Total |\n|---|" + "---:|" * (len(cols) + 1))
    for a in CAUSES + ["none"]:
        vals = [t["confusion"].get(f"{a}|{b}", 0) for b in cols]
        L.append(f"| {SHORT[a]} | " + " | ".join(str(v) if v else "·" for v in vals) + f" | {sum(vals)} |")
    L.append("")
    L.append("## For comparison\n")
    L.append(f"- Development set (`testset/dev_set.csv`, {dev['cases']} escalations before 1 May 2026, used to fit the points): "
             f"agreement {pct(dev['agreed'], dev['one_reason'])} on {dev['one_reason']} cards that name one reason "
             f"({pct(dev['one_reason'], dev['cases'])} of cases). In-sample, so optimistic.")
    cv = next((r for r in points["cross_validation"] if r["threshold"] == points["threshold"]), None)
    if cv:
        L.append(f"- Cross-validated on the development set at the chosen threshold {points['threshold']}: "
                 f"agreement {cv['agreement']:.1%}, one reason named in {cv['named_share']:.1%} of cases.")
    top = Counter(p["city_manager_cause"] for p in t["predictions"]).most_common(1)[0]
    L.append(f"- Always answering \"{CAUSE_NAMES[top[0]]}\", the most common cause, would agree in {pct(top[1], t['cases'])} of test cases.")
    L.append("")
    L.append("Regenerate with `python3 evaluate.py`. Row-level output: `results/predictions_test.csv`.\n")
    return "\n".join(L)


def main():
    pack = Pack()
    points = load_points()
    test, dev = score_set(pack, "test"), score_set(pack, "dev")
    out = os.path.join(ROOT, "results")
    os.makedirs(out, exist_ok=True)
    preds = test.pop("predictions")
    dev.pop("predictions")
    with open(os.path.join(out, "predictions_test.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(preds[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(preds)
    test["predictions"] = preds
    md = write_markdown(test, dev, points)
    test.pop("predictions")
    with open(os.path.join(out, "results.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as fh:
        json.dump({"threshold": THRESHOLD, "confidence_threshold": points["threshold"], "test": test, "dev": dev}, fh, indent=1)
        fh.write("\n")
    print(md)


if __name__ == "__main__":
    main()

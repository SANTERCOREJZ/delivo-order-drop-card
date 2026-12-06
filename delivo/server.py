"""The prototype's web server. Standard library only.

Pages
  /            the three demo cases and a box to open any restaurant on any date
  /owner       the card as the owner sees it on a phone
  /desk        the support and city-manager desk: evidence, hand-offs, log

API (JSON)
  GET  /api/card?rid=R27129&date=2026-06-20
  GET  /api/search?q=pepper
  GET  /api/demo
  GET  /api/cases   GET /api/log   GET /api/audit
  POST /api/feedback {rid, date, verdict}      verdict: makes_sense | not_it | ask_manager
  POST /api/resolve  {case_id, cause, note}
  POST /api/reset
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import store
from .card import TEMPLATES, build_card
from .data import CAUSE_NAMES, Pack, norm_id

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
PAGES = {"/": "index.html", "/owner": "owner.html", "/desk": "desk.html"}

_pack: Pack | None = None


def pack() -> Pack:
    global _pack
    if _pack is None:
        _pack = Pack()
    return _pack


def history_for(rid: str, as_of: date) -> dict | None:
    """What happened to this restaurant's question without the card: the ticket
    it wrote on that day, and what the city manager answered. From the pack."""
    p = pack()
    for t in p.tickets.values():
        if t["restaurant_id"] == rid and t.get("created") == as_of and t["id"] in p.escalations:
            e = p.escalations[t["id"]]
            return {
                "ticket_id": t["id"],
                "opened": t["created_at"],
                "text": t["messages"].get(1, ""),
                "first_reply": "macro M-01" if t["reply_type"] == "macro" else (t["reply_type"] or ""),
                "macro_text": "Many factors affect the number of orders: rating, delivery time, participation in promotions, conversion, season and competition in your area.",
                "city_manager": e["city_manager"],
                "resolved_on": e["resolved_on"].isoformat() if e["resolved_on"] else None,
                "days_to_answer": (e["resolved_on"] - as_of).days if e["resolved_on"] else None,
                "minutes": e["minutes"],
                "cause": e["cause"],
                "cause_name": CAUSE_NAMES[e["cause"]],
            }
    return None


def demo_cases() -> list[dict]:
    with open(os.path.join(ROOT, "demo_cases.json"), encoding="utf-8") as fh:
        return json.load(fh)["cases"]


class Handler(BaseHTTPRequestHandler):
    server_version = "DelivoCard/1.0"

    def log_message(self, fmt, *args):  # keep the terminal quiet during a demo
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, default=str).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, code: int, message: str):
        self._json({"error": message}, code)

    def _card(self, q: dict):
        rest = pack().find_restaurant((q.get("rid") or [""])[0])
        if rest is None:
            return None, "No restaurant with this id."
        try:
            as_of = date.fromisoformat((q.get("date") or [""])[0])
        except ValueError:
            return None, "Date must look like 2026-06-20."
        if not pack().first_day < as_of <= date.fromordinal(pack().last_day.toordinal() + 1):
            return None, f"The pack covers {pack().first_day} to {pack().last_day}."
        return build_card(pack(), rest["id"], as_of), None

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = url.path.rstrip("/") or "/"
        if path in PAGES:
            return self._file(os.path.join(WEB, PAGES[path]))
        if path == "/api/card":
            card, err = self._card(q)
            if err:
                return self._error(400, err)
            card["history"] = history_for(card["restaurant"]["id"], date.fromisoformat(card["as_of"]))
            card["typed"] = (q.get("rid") or [""])[0]
            if (q.get("quiet") or ["0"])[0] != "1":  # the desk's phone preview asks quietly
                store.log("card_built", card["card_id"], card["restaurant"]["id"], status=card["status"], cause=card.get("cause"))
            return self._json(card)
        if path == "/api/search":
            term = (q.get("q") or [""])[0].strip()
            key, low = norm_id(term), term.lower()
            hits = [r for r in pack().restaurants.values()
                    if not r["dark_kitchen"] and (r["id"] == key or (low and low in r["name"].lower()))]
            hits.sort(key=lambda r: (r["id"] != key, r["name"]))
            return self._json([{"id": r["id"], "name": r["name"], "city": r["city"], "size_band": r["size_band"]} for r in hits[:8]])
        if path == "/api/demo":
            with open(os.path.join(ROOT, "results", "results.json"), encoding="utf-8") as fh:
                test = json.load(fh)["test"]
            return self._json({
                "cases": demo_cases(), "last_day": pack().last_day.isoformat(), "handoff_text": TEMPLATES["handoff.sent"],
                "test": {k: test[k] for k in ("cases", "period", "one_reason", "agreed", "agreement", "order_months_checked", "order_months_matching")},
            })
        if path == "/api/cases":
            return self._json(store.cases())
        if path == "/api/log":
            return self._json(store.read_log())
        if path == "/api/audit":
            return self._json(store.audit())
        if path.startswith("/static/"):
            full = os.path.normpath(os.path.join(WEB, path[len("/static/"):]))
            if full.startswith(WEB + os.sep):
                return self._file(full)
        self._error(404, "Not found.")

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._error(400, "Body must be JSON.")
        if path == "/api/feedback":
            card, err = self._card({"rid": [str(body.get("rid", ""))], "date": [str(body.get("date", ""))]})
            if err:
                return self._error(400, err)
            verdict = body.get("verdict")
            if verdict not in ("makes_sense", "not_it", "ask_manager"):
                return self._error(400, "Unknown verdict.")
            store.log("owner_feedback", card["card_id"], card["restaurant"]["id"], verdict=verdict, card_cause=card.get("cause"))
            if verdict == "makes_sense":
                return self._json({"ok": True})
            case_id = store.open_case(card, "owner says this is not the reason" if verdict == "not_it" else "owner asked for the city manager")
            store.log("handed_to_city_manager", card["card_id"], card["restaurant"]["id"], case=case_id, card_cause=card.get("cause"))
            return self._json({"ok": True, "case_id": case_id, "message": TEMPLATES["handoff.sent"]})
        if path == "/api/resolve":
            cause = body.get("cause")
            if cause not in CAUSE_NAMES:
                return self._error(400, "Unknown cause.")
            note = re.sub(r"\s+", " ", str(body.get("note") or "")).strip()[:400]
            case = store.resolve_case(int(body.get("case_id") or 0), cause, note)
            if case is None:
                return self._error(404, "No such case.")
            store.log("city_manager_answer", case["card_id"], case["restaurant_id"], case=case["id"],
                      card_cause=case["card_cause"], manager_cause=cause, agrees=case["agrees"], note=note)
            case.pop("card_json", None)
            return self._json(case)
        if path == "/api/reset":
            store.reset()
            return self._json({"ok": True})
        self._error(404, "Not found.")

    def _file(self, full: str):
        if not os.path.isfile(full):
            return self._error(404, "Not found.")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as fh:
            self._send(200, fh.read(), ctype)


def serve(port: int = 8011, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    pack()  # load the data before the first click
    return ThreadingHTTPServer((host, port), Handler)

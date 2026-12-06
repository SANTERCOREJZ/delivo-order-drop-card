"""What happens after a card is shown: feedback, hand-offs to a city manager, the log.

One SQLite file, var/desk.sqlite. Nothing here changes a card; it records
what people did with it. The weekly audit reads the log.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "var", "desk.sqlite")
_lock = threading.Lock()


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.executescript(
        """
        create table if not exists log (
            id integer primary key autoincrement,
            at text not null, event text not null, card_id text, restaurant_id text, detail text not null
        );
        create table if not exists cases (
            id integer primary key autoincrement,
            opened_at text not null, card_id text not null, restaurant_id text not null,
            restaurant_name text, city text, reason text not null,
            card_status text, card_cause text, card_json text not null,
            status text not null default 'open',
            manager_cause text, manager_note text, resolved_at text, agrees integer
        );
        """
    )
    return c


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def log(event: str, card_id: str | None, restaurant_id: str | None, **detail) -> None:
    with _lock, _conn() as c:
        c.execute("insert into log(at, event, card_id, restaurant_id, detail) values (?,?,?,?,?)",
                  (_now(), event, card_id, restaurant_id, json.dumps(detail)))


def open_case(card: dict, reason: str) -> int:
    """Hand a card to the city manager. Returns the case number."""
    r = card["restaurant"]
    with _lock, _conn() as c:
        row = c.execute("select id from cases where card_id = ? and status = 'open'", (card["card_id"],)).fetchone()
        if row:
            return row["id"]
        cur = c.execute(
            "insert into cases(opened_at, card_id, restaurant_id, restaurant_name, city, reason, card_status, card_cause, card_json) values (?,?,?,?,?,?,?,?,?)",
            (_now(), card["card_id"], r["id"], r["name"], r["city"], reason, card["status"], card.get("cause"), json.dumps(card)),
        )
        return cur.lastrowid


def resolve_case(case_id: int, cause: str, note: str) -> dict | None:
    with _lock, _conn() as c:
        row = c.execute("select * from cases where id = ?", (case_id,)).fetchone()
        if row is None:
            return None
        agrees = None if row["card_cause"] is None else int(row["card_cause"] == cause)
        c.execute("update cases set status='resolved', manager_cause=?, manager_note=?, resolved_at=?, agrees=? where id=?",
                  (cause, note, _now(), agrees, case_id))
        return dict(c.execute("select * from cases where id = ?", (case_id,)).fetchone())


def cases() -> list[dict]:
    with _lock, _conn() as c:
        rows = c.execute("select * from cases order by status = 'resolved', id desc").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["card"] = json.loads(d.pop("card_json"))
        out.append(d)
    return out


def read_log(limit: int = 200) -> list[dict]:
    with _lock, _conn() as c:
        rows = c.execute("select * from log order by id desc limit ?", (limit,)).fetchall()
    return [dict(r, detail=json.loads(r["detail"])) for r in rows]


def audit() -> dict:
    """Agreement so far, from resolved cases where the card had named a reason."""
    with _lock, _conn() as c:
        rows = c.execute("select agrees from cases where status='resolved' and agrees is not null").fetchall()
        fb = c.execute("select detail from log where event='owner_feedback'").fetchall()
    verdicts = [json.loads(r["detail"]).get("verdict") for r in fb]
    return {
        "manager_checked": len(rows),
        "manager_agreed": sum(r["agrees"] for r in rows),
        "owner_makes_sense": verdicts.count("makes_sense"),
        "owner_not_it": verdicts.count("not_it"),
    }


def reset() -> None:
    with _lock:
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)

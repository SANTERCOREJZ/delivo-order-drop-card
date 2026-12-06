"""Freeze the dev / test split. Run once; the files it writes are committed.

Rule: an escalation belongs to the test set if its ticket was opened on or
after 1 May 2026, otherwise to the development set. The rules are tuned on
the development set only; the test set is the last four months of the pack.
"""
from __future__ import annotations

import csv
import hashlib
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from delivo.data import CAUSE_NAMES, Pack  # noqa: E402

CUT = date(2026, 5, 1)


def main():
    pack = Pack()
    rows = []
    for tid, e in pack.escalations.items():
        t = pack.tickets[tid]
        rows.append({
            "ticket_id": tid,
            "restaurant_id": e["restaurant_id"],
            "ticket_date": t["created"].isoformat(),
            "city_manager_cause": CAUSE_NAMES[e["cause"]],
            "cause_key": e["cause"],
        })
    rows.sort(key=lambda r: (r["ticket_date"], r["ticket_id"]))
    for name, keep in (("dev", lambda d: d < CUT), ("test", lambda d: d >= CUT)):
        part = [r for r in rows if keep(date.fromisoformat(r["ticket_date"]))]
        path = os.path.join(ROOT, "testset", f"{name}_set.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(part)
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        print(f"{name}: {len(part)} escalations  sha256 {digest}")


if __name__ == "__main__":
    main()

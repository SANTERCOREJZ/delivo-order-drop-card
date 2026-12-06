"""Replay the weekly trigger on the data pack: how many cards, of which kind,
and how many past tickets a card would have reached first.

    python3 tools/replay_trigger.py

Writes results/trigger_replay.md and results/trigger_replay.json. These are
volume figures for the cost model and the pilot plan. They say nothing about
whether a card is right; that is evaluate.py.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from delivo.data import Pack  # noqa: E402
from delivo.features import evidence  # noqa: E402
from delivo.rules import decide  # noqa: E402
from delivo.trigger import COOLDOWN, DROP, MIN_USUAL, fires, replay  # noqa: E402

FIRST, LAST = date(2026, 3, 2), date(2026, 8, 30)   # 26 full weeks, Monday to Sunday
TICKETS_FROM = date(2026, 1, 1)


def old_rule_rate(pack, small):
    """The architecture board's rule over the whole pack: one day at most 70% of the
    mean of the same weekday in the four weeks before, all four present, baseline >= 5."""
    with_history = eligible = fired = 0
    for rid in small:
        s = pack.daily.get(rid, {})
        for d, today in s.items():
            prev = [s.get(d - timedelta(days=7 * k)) for k in (1, 2, 3, 4)]
            if all(p is not None for p in prev):
                with_history += 1
                base = sum(p["orders"] for p in prev) / 4
                if base >= 5:
                    eligible += 1
                    fired += today["orders"] <= 0.7 * base
    return fired, eligible, with_history


def main():
    pack = Pack()
    R = pack.restaurants
    small = [rid for rid, r in R.items() if r["size_band"] == "small" and not r["dark_kitchen"]]

    def active_on(d):
        return [rid for rid in small if (R[rid]["joined"] is None or R[rid]["joined"] <= d) and (R[rid]["left"] is None or R[rid]["left"] > d)]

    cards = replay(pack, small, FIRST, LAST)
    weeks = (LAST - FIRST).days // 7 + 1
    partner_weeks = sum(len(active_on(FIRST + timedelta(days=7 * w))) for w in range(weeks))
    mix, named = Counter(), Counter()
    for rid, d in cards:
        dec = decide(evidence(pack, rid, d))
        mix[dec["status"]] += 1
        if dec["cause"]:
            named[dec["cause"]] += 1

    # past "Orders dropped" tickets from small partners: had the rule fired shortly before?
    tickets = [t for t in pack.tickets.values()
               if t["tag"] == "Orders dropped" and t["restaurant_id"] in R and R[t["restaurant_id"]]["size_band"] == "small"
               and t["created"] and t["created"] >= TICKETS_FROM]
    reach = {7: 0, 14: 0, 28: 0}
    for t in tickets:
        hits = [fires(pack, t["restaurant_id"], t["created"] - timedelta(days=k)) for k in range(28)]
        for win in reach:
            reach[win] += any(hits[:win])

    drop_all = [t for t in pack.tickets.values() if t["tag"] == "Orders dropped" and t["restaurant_id"] in R]
    drop_small = [t for t in drop_all if R[t["restaurant_id"]]["size_band"] == "small"]
    esc_small = [e for e in pack.escalations.values() if e["restaurant_id"] in R and R[e["restaurant_id"]]["size_band"] == "small"]
    minutes = [e["minutes"] for e in pack.escalations.values() if e["minutes"]]
    last4 = [t for t in drop_small if t["created"] and date(2026, 8, 3) <= t["created"] <= date(2026, 8, 30)]
    old_fired, old_eligible, old_history = old_rule_rate(pack, small)

    out = {
        "rule": {"drop": DROP, "min_usual_week": MIN_USUAL, "cooldown_days": COOLDOWN},
        "period": [FIRST.isoformat(), LAST.isoformat()],
        "weeks": weeks,
        "small_partners_in_pack": len(small),
        "partner_weeks": partner_weeks,
        "cards": len(cards),
        "cards_per_100_partners_per_4_weeks": round(len(cards) / partner_weeks * 4 * 100, 1),
        "restaurants_with_a_card": len({rid for rid, _ in cards}),
        "mix": dict(mix),
        "named_causes": dict(named),
        "old_rule": {"fired_days": old_fired, "baseline_ok_days": old_eligible, "days_with_history": old_history, "share_of_days_with_history": round(old_fired / old_history, 4)},
        "tickets_checked": len(tickets),
        "tickets_reached_first": {str(k): v for k, v in reach.items()},
        "orders_dropped_tickets": {"all": len(drop_all), "small": len(drop_small), "small_share": round(len(drop_small) / len(drop_all), 4),
                                   "escalated_share": round(sum(t["escalated"] for t in drop_all) / len(drop_all), 4)},
        "escalations": {"all": len(pack.escalations), "small": len(esc_small), "small_share": round(len(esc_small) / len(pack.escalations), 4),
                        "mean_minutes": round(sum(minutes) / len(minutes), 1), "with_minutes": len(minutes)},
        "small_tickets_last_4_weeks": {"tickets": len(last4), "active_small_partners": len(active_on(date(2026, 8, 3))),
                                       "per_100": round(len(last4) / len(active_on(date(2026, 8, 3))) * 100, 1)},
    }
    n = len(cards)
    L = ["# Weekly trigger replayed on the data pack\n",
         f"Rule: a card is sent when the last 7 days brought at most {DROP:.0%} of a usual week (average of the four weeks before), "
         f"the usual week has at least {MIN_USUAL} orders, and the restaurant had no card in the last {COOLDOWN} days.\n",
         f"Replay: {FIRST} to {LAST} ({weeks} weeks), {len(small)} small partners in the pack (dark-kitchen brands excluded).\n",
         "| | |\n|---|---|",
         f"| Cards sent | {n} to {out['restaurants_with_a_card']} restaurants |",
         f"| Cards per 100 small partners per 4 weeks | {out['cards_per_100_partners_per_4_weeks']} |",
         f"| – name one reason | {mix['one_reason']} ({mix['one_reason'] / n:.1%}) |",
         f"| – list what changed, no main reason | {mix['several_changes']} ({mix['several_changes'] / n:.1%}) |",
         f"| – nothing stands out | {mix['nothing_stands_out']} ({mix['nothing_stands_out'] / n:.1%}) |",
         f"| Past \"Orders dropped\" tickets from small partners since {TICKETS_FROM} | {len(tickets)} |",
         f"| – a card would have been sent in the 14 days before the ticket | {reach[14]} ({reach[14] / len(tickets):.1%}) |",
         f"| – in the 7 days before | {reach[7]} ({reach[7] / len(tickets):.1%}) |",
         f"| – in the 28 days before | {reach[28]} ({reach[28] / len(tickets):.1%}) |",
         f"| Single-day rule from the architecture board, whole pack | fired on {old_fired:,} of {old_history:,} restaurant-days with four prior weekdays ({old_fired / old_history:.1%}) |",
         "",
         "## Ticket volumes in the pack, used to size the pilot\n",
         "| | |\n|---|---|",
         f"| \"Orders dropped\" tickets, 12 months | {len(drop_all):,}; from small partners {len(drop_small):,} ({len(drop_small) / len(drop_all):.1%}) |",
         f"| – escalated to a city manager | {sum(t['escalated'] for t in drop_all) / len(drop_all):.1%} |",
         f"| Escalations with a recorded cause | {len(pack.escalations)}; from small partners {len(esc_small)} ({len(esc_small) / len(pack.escalations):.1%}) |",
         f"| City-manager minutes per escalation | mean {out['escalations']['mean_minutes']} ({len(minutes)} with minutes recorded) |",
         f"| Small partners' \"Orders dropped\" tickets, 3–30 Aug 2026 | {len(last4)} from {out['small_tickets_last_4_weeks']['active_small_partners']} active small partners "
         f"= {out['small_tickets_last_4_weeks']['per_100']} per 100 in 4 weeks |",
         "",
         "Regenerate with `python3 tools/replay_trigger.py`.\n"]
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "trigger_replay.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    with open(os.path.join(ROOT, "results", "trigger_replay.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

"""When does a restaurant get a card without asking?

Weekly rule: the last seven days brought at most 70% of a usual week, where a
usual week is the average of the four weeks before. Restaurants with fewer
than 20 orders in a usual week are skipped (too noisy), and a restaurant gets
at most one card in 14 days.

The architecture board (15 Nov) used a single day against the same weekday in
the four weeks before. On the data pack that rule fired on 13.2% of eligible
restaurant-days, mostly noise, so it was replaced by this one. The numbers are
in results/trigger_replay.md.
"""
from __future__ import annotations

from datetime import date, timedelta

DROP = 0.70        # last 7 days <= 70% of a usual week
MIN_USUAL = 20     # orders in a usual week
COOLDOWN = 14      # days between two cards for one restaurant


def week_against_usual(pack, rid: str, as_of: date):
    """(orders in the last 7 days, usual week) from data before `as_of`, or None."""
    series = pack.daily.get(rid, {})
    days = [series.get(as_of - timedelta(days=k)) for k in range(1, 36)]
    if any(d is None for d in days):
        return None  # a gap in the last five weeks: closed days or a new partner
    last = sum(d["orders"] for d in days[:7])
    usual = sum(d["orders"] for d in days[7:]) / 4
    return last, usual


def fires(pack, rid: str, as_of: date) -> bool:
    w = week_against_usual(pack, rid, as_of)
    if w is None:
        return False
    last, usual = w
    return usual >= MIN_USUAL and last <= DROP * usual


def replay(pack, restaurant_ids, first: date, last: date) -> list[tuple[str, date]]:
    """Every (restaurant, morning) on which a card would have been sent."""
    out = []
    for rid in restaurant_ids:
        next_ok = first
        d = first
        while d <= last:
            if d >= next_ok and fires(pack, rid, d):
                out.append((rid, d))
                next_ok = d + timedelta(days=COOLDOWN)
            d += timedelta(days=1)
    return out

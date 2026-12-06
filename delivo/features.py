"""Evidence for one restaurant on one date.

Step 1 finds the day the orders stepped down. Step 2 measures what else
changed around that day: the six things a city manager checks by hand
(case, Exhibit 4). No thresholds here; they live in rules.py.
"""
from __future__ import annotations

from datetime import date, timedelta
from math import sqrt
from statistics import mean, pvariance, variance

LOOKBACK = 112      # days of history read
ONSET_WINDOW = 70   # the step-down is searched in the last 70 days
BEFORE = 28         # "before" = the 28 days up to the step-down
MIN_HISTORY = 28    # fewer active days than this: no card


def _avg(values):
    vals = [v for v in values if v is not None]
    return mean(vals) if vals else None


def find_onset(orders: list[int]) -> dict | None:
    """Day index that best splits the series into 'before' and 'after'.

    For each candidate day k: after = orders from k to yesterday, before = the
    28 days up to k. The score is the difference of the two means in standard
    errors; the highest score wins.
    """
    n = len(orders)
    best = None
    for k in range(max(14, n - ONSET_WINDOW), n - 6):
        after, before = orders[k:], orders[max(0, k - BEFORE):k]
        if len(before) < 14:
            continue
        mb, ma = mean(before), mean(after)
        se = sqrt(variance(before) / len(before) + variance(after) / len(after)) or 1e-9
        z = (mb - ma) / se
        if best is None or z > best["z"]:
            best = {"k": k, "z": z, "before": mb, "after": ma}
    return best


def _rolling7(values: list) -> list:
    out = []
    for i in range(len(values)):
        w = [v for v in values[max(0, i - 6): i + 1] if v is not None]
        out.append(mean(w) if len(w) >= 4 else None)
    return out


def _max_weekly_step(values: list, relative: bool):
    """Largest rise of the 7-day average against the 7-day average a week earlier."""
    r7 = _rolling7(values)
    best, at = None, None
    for i in range(7, len(r7)):
        a, b = r7[i], r7[i - 7]
        if a is None or b is None or (relative and not b):
            continue
        step = a / b - 1 if relative else a - b
        if best is None or step > best:
            best, at = step, i
    return best, at


def evidence(pack, rid: str, as_of: date) -> dict:
    """Everything the six checks need, computed from data strictly before `as_of`."""
    rest = pack.restaurants[rid]
    h = pack.history(rid, as_of, LOOKBACK)
    ev: dict = {"restaurant_id": rid, "as_of": as_of, "history_days": len(h)}
    if len(h) < MIN_HISTORY:
        return ev

    dates = [r["date"] for r in h]
    orders = [r["orders"] for r in h]
    onset = find_onset(orders)
    if onset is None:
        return ev
    k = onset["k"]
    B, A = h[max(0, k - BEFORE):k], h[k:]
    ev["onset"] = {
        "date": dates[k],
        "days_ago": (as_of - dates[k]).days,
        "z": onset["z"],
        "orders_before": onset["before"],
        "orders_after": onset["after"],
        "change": onset["after"] / onset["before"] - 1 if onset["before"] else None,
    }

    def days_ago(i):
        return (as_of - dates[i]).days if i is not None else None

    def gap(event_days_ago):
        return None if event_days_ago is None else abs(event_days_ago - ev["onset"]["days_ago"])

    # 1 · rating -----------------------------------------------------------
    ratings = [r["rating"] for r in h]
    now = _avg(ratings[-3:])
    crossed = None  # most recent day the rating went from >= 4.5 to below
    for i in range(len(ratings) - 1, 0, -1):
        if ratings[i] is not None and ratings[i - 1] is not None and ratings[i] < 4.5 <= ratings[i - 1]:
            crossed = i
            break
    rb, ra = _avg(r["rating"] for r in B), _avg(r["rating"] for r in A)
    ev["rating"] = {
        "now": now,
        "before": rb,
        "after": ra,
        "change": None if rb is None or ra is None else ra - rb,
        "crossed_days_ago": days_ago(crossed),
        "crossed_on": dates[crossed] if crossed is not None else None,
        "gap": gap(days_ago(crossed)),
    }

    # 2 · price against the category ----------------------------------------
    prices = [r["price_index"] for r in h]
    step, at = _max_weekly_step(prices, relative=True)
    pb, pn = _avg(r["price_index"] for r in B), _avg(prices[-7:])
    start = at - 6 if at is not None else None  # the rise began about a week before the step shows
    ev["price"] = {
        "before": pb,
        "now": pn,
        "change": None if not pb or pn is None else pn / pb - 1,
        "max_weekly_step": step,
        "step_days_ago": days_ago(start),
        "step_on": dates[max(0, start)] if start is not None else None,
        "gap": gap(days_ago(start)),
    }

    # 3 · delivery time ------------------------------------------------------
    deliv = [r["delivery"] for r in h]
    step, at = _max_weekly_step(deliv, relative=False)
    db, da = _avg(r["delivery"] for r in B), _avg(r["delivery"] for r in A)
    start = at - 6 if at is not None else None
    ev["delivery"] = {
        "before": db,
        "after": da,
        "change": None if db is None or da is None else da - db,
        "max_weekly_step": step,
        "step_days_ago": days_ago(start),
        "step_on": dates[max(0, start)] if start is not None else None,
        "gap": gap(days_ago(start)),
    }

    # 4 · promotion ------------------------------------------------------------
    promo = [r["promo"] for r in h]
    last_on = max((i for i, p in enumerate(promo) if p == 1), default=None)
    ended_days_ago = days_ago(last_on) - 1 if last_on is not None else None  # first day without it
    run = 0
    if last_on is not None:
        i = last_on
        while i >= 0 and promo[i] == 1:
            run, i = run + 1, i - 1
    ev["promo"] = {
        "running_now": any(promo[-3:]),
        "ended_days_ago": ended_days_ago,
        "ended_on": dates[last_on] if last_on is not None else None,
        "length_days": run,
        "share_before": _avg(r["promo"] for r in B),
        "share_after": _avg(r["promo"] for r in A),
        "gap": gap(ended_days_ago),
    }

    # 5 · same-category restaurants nearby -----------------------------------------
    near = [r["nearby"] for r in h if r["nearby"] is not None]
    near_dates = [r["date"] for r in h if r["nearby"] is not None]
    recent = near[-57:]
    low = min(recent) if recent else None
    first_up = None
    if recent:
        base_i = len(near) - len(recent)
        for i in range(base_i + 1, len(near)):
            if near[i] > near[i - 1]:
                first_up = i
                break
    last_up = None
    for i in range(len(near) - 1, max(0, len(near) - 57), -1):
        if near[i] > near[i - 1]:
            last_up = i
            break
    nb = _avg(r["nearby"] for r in B)
    ev["competitor"] = {
        "now": near[-1] if near else None,
        "low_8_weeks": low,
        "added": None if low is None else near[-1] - low,
        "before": nb,
        "after": _avg(r["nearby"] for r in A),
        "last_up_days_ago": (as_of - near_dates[last_up]).days if last_up is not None else None,
        "first_up_on": near_dates[first_up] if first_up is not None else None,
        "gap": gap((as_of - near_dates[last_up]).days) if last_up is not None else None,
    }

    # 6 · the whole city (season, weather) -----------------------------------------
    city = pack.city.get(rest["city"], {})
    cb = _avg((city.get(r["date"]) or {}).get("orders") for r in B)
    ca = _avg((city.get(r["date"]) or {}).get("orders") for r in A)
    ev["season"] = {
        "city": rest["city"],
        "before": cb,
        "after": ca,
        "change": None if not cb or ca is None else ca / cb - 1,
        "rain_before": _avg((city.get(r["date"]) or {}).get("precip") for r in B),
        "rain_after": _avg((city.get(r["date"]) or {}).get("precip") for r in A),
        "temp_before": _avg((city.get(r["date"]) or {}).get("temp") for r in B),
        "temp_after": _avg((city.get(r["date"]) or {}).get("temp") for r in A),
    }

    # how the drop splits into "shown less" and "chosen less" ----------------------
    ib, ia = _avg(r["impressions"] for r in B), _avg(r["impressions"] for r in A)
    ob, oa = sum(r["orders"] for r in B), sum(r["orders"] for r in A)
    sb, sa = sum(r["impressions"] for r in B), sum(r["impressions"] for r in A)
    ev["visibility"] = {
        "impressions_change": None if not ib else ia / ib - 1,
        "conversion_change": None if not (ob and sb and sa) else (oa / sa) / (ob / sb) - 1,
        "position_before": _avg(r["position"] for r in B),
        "position_after": _avg(r["position"] for r in A),
    }

    # the last seven days against a usual week (what the owner sees first) ------------
    week = sum(orders[-7:])
    prior = orders[-35:-7]
    ev["last_week"] = {
        "orders": week,
        "usual": sum(prior) / len(prior) * 7 if len(prior) >= 21 else None,
        "from": dates[-7],
        "to": dates[-1],
    }
    if ev["last_week"]["usual"]:
        ev["last_week"]["change"] = week / ev["last_week"]["usual"] - 1
    return ev

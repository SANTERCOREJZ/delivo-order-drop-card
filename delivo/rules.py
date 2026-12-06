"""The six checks and the decision.

A check is a fixed rule: it fires or it does not. When exactly what changed is
clear, the card names one reason. When several checks fire, a points table
(points.json, fitted once on the 475 development escalations and frozen)
ranks them; the card names the top one only if it is sure enough, otherwise it
lists what changed and offers the city manager.
"""
from __future__ import annotations

import json
import os
from math import exp

from .data import CAUSES

HERE = os.path.dirname(os.path.abspath(__file__))
POINTS_PATH = os.path.join(HERE, "points.json")

# Thresholds of the six checks. Proposed by the team, to be signed off with the
# city managers; changing one means re-running tools/fit_points.py and evaluate.py.
T = {
    "rating_line": 4.5,          # the case: under 4.5 a restaurant is shown less
    "rating_recent_days": 84,    # crossed the line within 12 weeks
    "rating_slide": 0.05,        # or the average fell by at least this
    "price_week_step": 0.04,     # price index up 4% within a week
    "price_still_up": 0.02,      # and still 2% above the level before the drop
    "delivery_week_step": 5.0,   # delivery slower by 5 minutes within a week
    "delivery_still_up": 2.0,    # and still 2 minutes above
    "promo_window_days": 84,     # a promotion ended 2-84 days ago
    "competitor_added": 1,       # one more same-category restaurant than the 8-week low
    "city_change": -0.05,        # city orders down 5% over the same days
    "near_days": 10,             # "close to the drop" = within 10 days of the step-down
}

FEATURES = [
    "rating_below", "rating_fresh", "rating_slide", "rating_near",
    "price_change", "price_step", "price_near",
    "delivery_change", "delivery_step", "delivery_near",
    "promo_ended", "promo_share_lost", "promo_near",
    "competitor_added", "competitor_relative", "competitor_near",
    "city_change",
    "shown_less", "chosen_less",
]


def _clip(x, lo, hi):
    if x is None:
        return 0.0
    return max(lo, min(hi, x))


def run_checks(ev: dict) -> dict:
    """Which of the six checks fire. Pure rules, no points."""
    r, p, d, m, c, s = (ev[k] for k in CAUSES)
    below = r["now"] is not None and r["now"] < T["rating_line"]
    fresh = below and r["crossed_days_ago"] is not None and r["crossed_days_ago"] <= T["rating_recent_days"]
    slid = below and r["change"] is not None and r["change"] <= -T["rating_slide"]
    ended = (
        m["ended_days_ago"] is not None
        and 2 <= m["ended_days_ago"] <= T["promo_window_days"]
        and not m["running_now"]
    )
    return {
        "rating": bool(fresh or slid),
        "price": bool(
            p["max_weekly_step"] is not None and p["max_weekly_step"] >= T["price_week_step"]
            and p["change"] is not None and p["change"] >= T["price_still_up"]
        ),
        "delivery": bool(
            d["max_weekly_step"] is not None and d["max_weekly_step"] >= T["delivery_week_step"]
            and d["change"] is not None and d["change"] >= T["delivery_still_up"]
        ),
        "promo": bool(ended),
        "competitor": bool(c["added"] is not None and c["added"] >= T["competitor_added"]),
        "season": bool(s["change"] is not None and s["change"] <= T["city_change"]),
    }


def feature_vector(ev: dict) -> list[float]:
    """The evidence as numbers, in the order of FEATURES. Each is capped so one
    wild value cannot decide a card."""
    r, p, d, m, c, s, v = (ev[k] for k in CAUSES + ["visibility"])
    near = lambda g: 1.0 if g is not None and g <= T["near_days"] else 0.0  # noqa: E731
    below = r["now"] is not None and r["now"] < T["rating_line"]
    ended = (
        m["ended_days_ago"] is not None
        and 2 <= m["ended_days_ago"] <= T["promo_window_days"]
        and not m["running_now"]
    )
    rel = None
    if c["added"] is not None and c["low_8_weeks"]:
        rel = c["added"] / c["low_8_weeks"] / 0.05
    return [
        _clip(None if r["now"] is None else (T["rating_line"] - r["now"]) / 0.2, 0, 2),
        1.0 if below and r["crossed_days_ago"] is not None and r["crossed_days_ago"] <= T["rating_recent_days"] else 0.0,
        _clip(None if r["change"] is None else -r["change"] / 0.1, 0, 3) if below else 0.0,
        near(r["gap"]),
        _clip(None if p["change"] is None else p["change"] / 0.05, -1, 4),
        _clip(None if p["max_weekly_step"] is None else p["max_weekly_step"] / 0.05, 0, 4),
        near(p["gap"]),
        _clip(None if d["change"] is None else d["change"] / 5, -1, 4),
        _clip(None if d["max_weekly_step"] is None else d["max_weekly_step"] / 5, 0, 4),
        near(d["gap"]),
        1.0 if ended else 0.0,
        (m["share_before"] or 0.0) - (m["share_after"] or 0.0),
        1.0 if ended and m["gap"] is not None and m["gap"] <= T["near_days"] else 0.0,
        _clip(c["added"], 0, 3),
        _clip(rel, 0, 4),
        near(c["gap"]),
        _clip(None if s["change"] is None else -s["change"] / 0.05, -2, 4),
        _clip(None if v["impressions_change"] is None else -v["impressions_change"] / 0.1, -2, 5),
        _clip(None if v["conversion_change"] is None else -v["conversion_change"] / 0.1, -2, 5),
    ]


_points_cache = None


def load_points(path: str = POINTS_PATH) -> dict:
    global _points_cache
    if _points_cache is None or _points_cache.get("_path") != path:
        with open(path, encoding="utf-8") as fh:
            _points_cache = json.load(fh)
        _points_cache["_path"] = path
    return _points_cache


def score(x: list[float], points: dict) -> dict[str, float]:
    """Share of confidence per outcome (softmax over points). Outcomes are the
    six causes plus 'none' (the city manager found no explanation)."""
    z = [(xi - mu) / sd for xi, mu, sd in zip(x, points["mean"], points["scale"])]
    raw = {}
    for outcome, w in points["weights"].items():
        raw[outcome] = points["intercept"][outcome] + sum(wi * zi for wi, zi in zip(w, z))
    top = max(raw.values())
    ex = {k: exp(v - top) for k, v in raw.items()}
    total = sum(ex.values())
    return {k: v / total for k, v in ex.items()}


def decide(ev: dict, points: dict | None = None) -> dict:
    """One of four outcomes:

    one_reason         the card names a main reason
    several_changes    checks fired, but none clearly ahead: the card lists them
    nothing_stands_out no check fired
    not_enough_history fewer than 28 active days before the date
    """
    if "onset" not in ev:
        return {"status": "not_enough_history", "cause": None, "fired": [], "confidence": {}}
    points = points or load_points()
    checks = run_checks(ev)
    conf = score(feature_vector(ev), points)
    fired = sorted((c for c in CAUSES if checks[c]), key=lambda c: -conf[c])
    top = max(conf, key=conf.get)
    out = {"checks": checks, "fired": fired, "confidence": conf, "cause": None}
    if not fired:
        out["status"] = "nothing_stands_out"
    elif top in fired and conf[top] >= points["threshold"]:
        out["status"], out["cause"] = "one_reason", top
    else:
        out["status"] = "several_changes"
    return out

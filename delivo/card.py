"""Build the card: the text an owner reads, and the evidence the desk sees.

Sentences come from fixed templates (TEMPLATES below, version v1, draft for
Legal). Only the numbers and dates are filled in. Sentences about how
restaurants are shown use the four factors Delivo already names in public
(rating, delivery time, promotions, conversion) and never a weight or a
position.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta

from .data import CAUSE_NAMES, CAUSES
from .features import evidence
from .reconcile import reconcile
from .rules import T, decide, load_points

TEMPLATE_VERSION = "v1 (draft for Legal, 6 Dec 2026)"

TEMPLATES = {
    "rating.crossed": "Your rating is {now}. It went below 4.5 on {crossed_on}. Restaurants rated below 4.5 are shown to fewer customers.",
    "rating.slid": "Your rating is {now}, down from {before}. Restaurants rated below 4.5 are shown to fewer customers.",
    "price": "Your prices rose {change}% against similar restaurants around {step_on}. You are now {above} the middle of your category. Higher prices usually mean fewer orders.",
    "delivery": "Your average delivery time grew from {before} to {after} minutes around {step_on}. Delivery time affects where you are shown.",
    "promo": "Your promotion ended on {ended_on}. Restaurants in promotions usually get more orders.",
    "competitor.one": "A new {category} place now delivers to your area: {low} before, {now} today. New places often take some orders at first.",
    "competitor.many": "{added} new {category} places now deliver to your area: {low} before, {now} today. New places often take some orders at first.",
    "season": "Orders across {city} fell {change}% in the same days. This part of the drop is not about your restaurant.",
    "several": "Several things changed around {onset}. We cannot single out one, so here they are, most likely first.",
    "one_unsure": "One thing changed around {onset}. We are not sure it explains the whole drop, so we do not call it the reason.",
    "nothing": "We checked six things and none of them changed enough to explain this. Your city manager can look into it.",
    "action.rating.reviews": "{k} of your {n} reviews with three stars or fewer since {since} mention {theme}.",
    "action.rating.default": "Your rating counts the last 120 days. Reviews with three stars or fewer pull it down most.",
    "action.price.items": "Biggest change on your menu: {item}, {old} → {new}.",
    "action.price.default": "Compare your main dishes with similar restaurants nearby.",
    "action.delivery": "Check how long orders wait for pick-up. {k} of your {n} recent low reviews mention late delivery.",
    "action.delivery.default": "Check how long orders wait for pick-up at busy hours.",
    "action.promo": "Current campaigns are in the Promotions section of the web office.",
    "action.competitor": "Your prices are {above} the middle of your category. Photos and your top dishes decide who gets picked.",
    "action.season": "Nothing to fix on your side. We will tell you when the city is back to normal.",
    "handoff.sent": "Sent to your city manager with this card attached. You will get a reply within 2 working days.",
}

SHORT_NAME = {
    "rating": "Rating", "price": "Prices", "delivery": "Delivery time",
    "promo": "Promotion", "competitor": "New places nearby", "season": "Whole city",
}
CHECK_QUESTION = {
    "rating": "Rating under 4.5?",
    "price": "Prices up against the category?",
    "delivery": "Delivery slower?",
    "promo": "Promotion ended?",
    "competitor": "New competitor nearby?",
    "season": "Whole city down?",
}

THEMES = {
    "cold food": r"\bcold\b|lukewarm",
    "late delivery": r"\blate\b|over \d+ minutes|\bhour\b|doubled|waiting|waited",
    "smaller portions": r"portion|smaller|\bsmall\b|thinner|lost a third|lonely",
    "wrong or missing items": r"missing|forg[eo]t|\bwrong\b|instead of|asked for no|\bno dip\b",
    "taste": r"tasteless|stale|\braw\b|\bdry\b|tough|rubbery|wilted|recipe|tasted of nothing|gluey|burnt",
    "packaging": r"packaging|\bbox(es)?\b|container|cardboard|soaked|spill",
}


def _d(d: date | None) -> str:
    return f"{d.day} {d.strftime('%b')}" if d else ""


def _above(index: float | None) -> str:
    if index is None:
        return "at"
    pct = round((index - 1) * 100)
    if pct == 0:
        return "at"
    return f"{abs(pct)}% {'above' if pct > 0 else 'below'}"


def review_theme(pack, rid: str, as_of: date, days: int = 60):
    """Most common complaint in recent reviews with three stars or fewer."""
    since = as_of - timedelta(days=days)
    low = [r for r in pack.reviews.get(rid, []) if since <= r["date"] < as_of and r["stars"] <= 3]
    counts = Counter()
    for r in low:
        text = r["text"].lower()
        for theme, pattern in THEMES.items():
            if re.search(pattern, text):
                counts[theme] += 1
    if not counts:
        return None
    theme, k = counts.most_common(1)[0]
    return {"theme": theme, "k": k, "n": len(low), "since": since, "all": dict(counts)}


def menu_change(pack, rid: str, around: date | None):
    """The menu item whose price rose most within two weeks of the price step."""
    if around is None:
        return None
    best = None
    by_item: dict[str, list] = {}
    for row in pack.menu(rid):
        by_item.setdefault(row["item"].lower(), []).append(row)
    for rows in by_item.values():
        rows.sort(key=lambda r: r["from"])
        for prev, cur in zip(rows, rows[1:]):
            if abs((cur["from"] - around).days) <= 14 and prev["price"] and cur["price"] > prev["price"]:
                rise = cur["price"] - prev["price"]  # in dollars: a main dish matters more than a dip
                if best is None or rise > best["rise"]:
                    best = {"item": cur["item"].capitalize(), "old": prev["price"], "new": cur["price"], "rise": rise}
    return best


def _sentence(cause: str, ev: dict, rest: dict) -> tuple[str, str]:
    """(template id, filled sentence) for one fired check."""
    e = ev[cause]
    if cause == "rating":
        if e["crossed_on"] and e["crossed_days_ago"] <= T["rating_recent_days"]:
            return "rating.crossed", TEMPLATES["rating.crossed"].format(now=f"{e['now']:.1f}" if round(e["now"], 1) < 4.5 else f"{e['now']:.2f}", crossed_on=_d(e["crossed_on"]))
        return "rating.slid", TEMPLATES["rating.slid"].format(now=f"{e['now']:.2f}", before=f"{e['before']:.2f}")
    if cause == "price":
        return "price", TEMPLATES["price"].format(change=round(e["change"] * 100), step_on=_d(e["step_on"]), above=_above(e["now"]))
    if cause == "delivery":
        return "delivery", TEMPLATES["delivery"].format(before=round(e["before"]), after=round(e["after"]), step_on=_d(e["step_on"]))
    if cause == "promo":
        return "promo", TEMPLATES["promo"].format(ended_on=_d(e["ended_on"]))
    if cause == "competitor":
        added = int(e["added"])
        tid = "competitor.one" if added == 1 else "competitor.many"
        return tid, TEMPLATES[tid].format(
            added=added, category=(rest["category"] or "similar").lower(),
            low=int(e["low_8_weeks"]), now=int(e["now"]))
    return "season", TEMPLATES["season"].format(city=e["city"], change=abs(round(e["change"] * 100)))


def _action(cause: str, ev: dict, pack, rid: str, as_of: date) -> tuple[str, str]:
    if cause == "rating":
        th = review_theme(pack, rid, as_of)
        if th and th["k"] >= 3:
            return "action.rating.reviews", TEMPLATES["action.rating.reviews"].format(k=th["k"], n=th["n"], since=_d(th["since"]), theme=th["theme"])
        return "action.rating.default", TEMPLATES["action.rating.default"]
    if cause == "price":
        ch = menu_change(pack, rid, ev["price"]["step_on"])
        if ch:
            return "action.price.items", TEMPLATES["action.price.items"].format(item=ch["item"], old=f"${ch['old']:.2f}", new=f"${ch['new']:.2f}")
        return "action.price.default", TEMPLATES["action.price.default"]
    if cause == "delivery":
        th = review_theme(pack, rid, as_of)
        k = (th or {}).get("all", {}).get("late delivery", 0)
        if th and k >= 2:
            return "action.delivery", TEMPLATES["action.delivery"].format(k=k, n=th["n"])
        return "action.delivery.default", TEMPLATES["action.delivery.default"]
    if cause == "promo":
        return "action.promo", TEMPLATES["action.promo"]
    if cause == "competitor":
        return "action.competitor", TEMPLATES["action.competitor"].format(above=_above(ev["price"]["now"]))
    return "action.season", TEMPLATES["action.season"]


def _check_rows(ev: dict, checks: dict) -> list[dict]:
    """The six checks as the desk shows them: what was measured, before and after."""
    r, p, d, m, c, s = (ev[k] for k in CAUSES)

    def f1(v):
        return "–" if v is None else f"{v:.1f}"

    def f2(v):
        return "–" if v is None else f"{v:.2f}"

    def pc(v):
        return "–" if v is None else f"{v * 100:+.0f}%".replace("-", "−")

    def rel(v):  # a price index of 1.17 reads "+17%" against the category median
        return "–" if v is None else pc(v - 1)

    added = (c["added"] or 0) >= 1
    if m["running_now"]:
        promo_detail = "running now"
    elif m["ended_on"]:
        promo_detail = f"last day {_d(m['ended_on'])}, ran {m['length_days']} days"
    else:
        promo_detail = "none in 16 weeks"
    rows = {
        "rating": {
            "before": f2(r["before"]), "after": f2(r["now"]), "unit": "",
            "detail": f"went below 4.5 on {_d(r['crossed_on'])}" if r["crossed_on"] else "no crossing of 4.5 in 16 weeks",
            "rule": "under 4.5 now, and crossed within 12 weeks or slid by 0.05",
            "when": r["crossed_on"],
        },
        "price": {
            "before": rel(p["before"]), "after": rel(p["now"]), "unit": "vs median",
            "detail": f"biggest week {pc(p['max_weekly_step'])}" + (f", around {_d(p['step_on'])}" if p["step_on"] else ""),
            "rule": "up 4% within a week and still 2% above the level before",
            "when": p["step_on"],
        },
        "delivery": {
            "before": f1(d["before"]), "after": f1(d["after"]), "unit": "min",
            "detail": (f"biggest week +{f1(d['max_weekly_step'])} min" + (f", around {_d(d['step_on'])}" if d["step_on"] else ""))
                      if d["max_weekly_step"] is not None else "no data",
            "rule": "up 5 minutes within a week and still 2 minutes above",
            "when": d["step_on"],
        },
        "promo": {
            "before": f"{round((m['share_before'] or 0) * 100)}%", "after": f"{round((m['share_after'] or 0) * 100)}%", "unit": "of days",
            "detail": promo_detail,
            "rule": "ended 2 to 84 days ago and none running now",
            "when": m["ended_on"],
        },
        "competitor": {
            "before": "–" if c["low_8_weeks"] is None else str(int(c["low_8_weeks"])),
            "after": "–" if c["now"] is None else str(int(c["now"])), "unit": "nearby",
            "detail": f"first new place seen {_d(c['first_up_on'])}" if c["first_up_on"] and added else "same category, same delivery area",
            "rule": "at least one more than the 8-week low",
            "when": c["first_up_on"] if added else None,
        },
        "season": {
            "before": "–" if s["before"] is None else f"{s['before']:,.0f}",
            "after": "–" if s["after"] is None else f"{s['after']:,.0f}", "unit": "a day",
            "detail": f"all orders in {s['city']}: {pc(s['change'])}",
            "rule": "city orders down 5% over the same days",
            "when": None,
        },
    }
    out = []
    for cause in CAUSES:
        row = rows[cause]
        row.update({"cause": cause, "name": SHORT_NAME[cause], "question": CHECK_QUESTION[cause], "fired": checks[cause],
                    "when": row["when"].isoformat() if row["when"] else None})
        out.append(row)
    return out


def build_card(pack, rid: str, as_of: date) -> dict:
    """Everything about one card. `as_of` is the morning the card is built:
    it uses data up to the day before."""
    rest = pack.restaurants[rid]
    ev = evidence(pack, rid, as_of)
    dec = decide(ev, load_points())
    rec = reconcile(pack, rid, as_of)
    card = {
        "card_id": f"{rid}-{as_of.isoformat()}",
        "restaurant": {"id": rid, "name": rest["name"], "city": rest["city"], "category": rest["category"], "size_band": rest["size_band"]},
        "as_of": as_of.isoformat(),
        "status": dec["status"],
        "template_version": TEMPLATE_VERSION,
        "reconciliation": rec,
    }
    series = pack.history(rid, as_of, 112)
    card["series"] = [{"date": r["date"].isoformat(), "orders": r["orders"]} for r in series]
    if not rec["show_card"]:
        card["status"] = "blocked_numbers"
        card["headline"] = "Numbers under review"
        card["sentences"] = [{"template": "blocked", "text": "Your order counts for last month are being checked against your payout statement. No explanation is shown until they match."}]
        return card
    if dec["status"] == "not_enough_history":
        card["headline"] = "Not enough history yet"
        card["sentences"] = [{"template": "history", "text": "We need four weeks of orders before we can compare. Your city manager can help in the meantime."}]
        return card

    o = ev["onset"]
    card["drop"] = {
        "since": o["date"].isoformat(),
        "since_text": _d(o["date"]),
        "week_before": round(o["orders_before"] * 7),
        "week_now": round(o["orders_after"] * 7),
        "change": o["change"],
        "change_text": f"{o['change'] * 100:+.0f}%".replace("-", "−") if o["change"] is not None else "",
    }
    card["checks"] = _check_rows(ev, dec["checks"])
    card["confidence"] = {k: round(v, 3) for k, v in dec["confidence"].items()}
    card["threshold"] = load_points()["threshold"]
    card["fired"] = dec["fired"]
    card["visibility"] = ev["visibility"]
    months_ok = [m["month"] for m in rec["months"] if m["orders_match"]]
    card["statement_note"] = (
        "Order counts match your payout statements for " + _months_text(months_ok) + "."
        if months_ok else "No closed statement to compare with yet."
    )
    card["sales_shown"] = rec["show_sales"]

    if dec["status"] == "one_reason":
        cause = dec["cause"]
        tid, text = _sentence(cause, ev, rest)
        aid, action = _action(cause, ev, pack, rid, as_of)
        card.update({
            "cause": cause,
            "cause_name": CAUSE_NAMES[cause],
            "headline": SHORT_NAME[cause],
            "sentences": [{"template": tid, "text": text}],
            "action": {"template": aid, "text": action},
            "also": [dict(zip(("template", "text"), _sentence(c, ev, rest)), cause=c, name=SHORT_NAME[c]) for c in dec["fired"] if c != cause][:2],
        })
    elif dec["status"] == "several_changes":
        # The check fired, but not clearly enough to call it the reason (see rules.decide).
        tid = "several" if len(dec["fired"]) > 1 else "one_unsure"
        card.update({
            "cause": None,
            "headline": "Several things changed" if len(dec["fired"]) > 1 else "One change, not sure",
            "sentences": [{"template": tid, "text": TEMPLATES[tid].format(onset=_d(o["date"]))}],
            "changes": [dict(zip(("template", "text"), _sentence(c, ev, rest)), cause=c, name=SHORT_NAME[c]) for c in dec["fired"]][:3],
        })
    else:
        card.update({
            "cause": None,
            "headline": "No clear reason",
            "sentences": [{"template": "nothing", "text": TEMPLATES["nothing"]}],
        })
    return card


def _months_text(months: list[str]) -> str:
    names = [date(int(m[:4]), int(m[5:]), 1).strftime("%B") for m in months]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]

"""Generate the pilot log.

    python3 pilot/simulate.py

The course has no live client, so the four-week pilot is simulated. This file
is the whole simulation: fixed seed, every parameter written down with where
it comes from. It writes the raw log to pilot/data/. Nothing on a slide is
taken from this file directly; pilot/summary.py computes every figure from the
log, the way it would be done after a real pilot.

Two kinds of parameter:
  measured   taken from the case, the data pack or this repository's results
  assumed    how owners, agents and city managers react; no data exists, so
             these are our choices. They are the part a real pilot replaces.
"""
from __future__ import annotations

import csv
import json
import math
import os
import random
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "pilot", "data")

SEED = 20261102  # the pilot's first day; chosen before the first run and not changed

with open(os.path.join(ROOT, "results", "trigger_replay.json"), encoding="utf-8") as fh:
    REPLAY = json.load(fh)
with open(os.path.join(ROOT, "results", "results.json"), encoding="utf-8") as fh:
    TEST = json.load(fh)["test"]
with open(os.path.join(ROOT, "delivo", "points.json"), encoding="utf-8") as fh:
    POINTS = json.load(fh)


def _share(counts: dict) -> dict:
    total = sum(counts.values())
    return {k: v / total for k, v in counts.items()}


CV = next(r for r in POINTS["cross_validation"] if r["threshold"] == POINTS["threshold"])

P = {
    # ------------------------------------------------------------- measured
    "pilot_city": "Jorvale",                       # no dark kitchens (restaurants.csv)
    "control_cities": ["Brennmark", "Quenza", "Halvik"],  # nearest in size, no dark kitchens
    "active_partners": {"Jorvale": 819, "Brennmark": 678, "Quenza": 544, "Halvik": 521},  # city_demand_daily.csv, mean of Aug 2026
    "small_share": 0.65,                           # case: small partners are 65% of partners
    "before": ["2026-10-05", "2026-11-01"],
    "pilot": ["2026-11-02", "2026-11-29"],
    # case: 9,000 tickets a month x 41% "orders dropped"; 68.0% of them come from small partners (pack);
    # 7,800 small partners; 28 of 30.44 days. The pack itself gives 30.2 per 100 (results/trigger_replay.md).
    "tickets_per_small_partner_4_weeks": 9000 * 0.41 * REPLAY["orders_dropped_tickets"]["small_share"] / 7800 * 28 / 30.44,
    "escalated_share": 1400 / (9000 * 0.41),       # case: 1,400 escalations of about 3,690 tickets
    "manager_minutes": {"mean": REPLAY["escalations"]["mean_minutes"], "sd": 16.2},  # escalations.csv
    "cards_per_partner_4_weeks": REPLAY["cards_per_100_partners_per_4_weeks"] / 100,  # weekly trigger replayed on the pack
    "proactive_mix": _share(REPLAY["mix"]),        # kind of card when the trigger fires
    "at_ticket_mix": _share({"one_reason": TEST["one_reason"], "several_changes": TEST["several_changes"],
                             "nothing_stands_out": TEST["nothing_stands_out"]}),  # kind of card on the day of a ticket (test set)
    "named_causes": _share(REPLAY["named_causes"]),
    "card_before_ticket": REPLAY["tickets_reached_first"]["14"] / REPLAY["tickets_checked"],  # trigger fired in the 14 days before
    # live agreement is expected at the cross-validated level, not at the test-set level
    "agreement_expected": CV["agreement"],
    "sales_hidden_share": 1 - TEST["sales_months_matching"] / TEST["order_months_checked"],

    # -------------------------------------------------------------- assumed
    "city_spread": 0.07,          # cities differ in ticket rate by about 7%
    "week_spread": 0.05,          # all cities move together week to week by about 5%
    "opened": 0.58,               # proactive card opened within 7 days
    # an owner who would have written, and opened the proactive card first: no longer writes
    "settled_by_proactive": {"one_reason": 0.65, "several_changes": 0.40, "nothing_stands_out": 0.05},
    # an owner who starts an "orders dropped" message in the support chat is shown the card first: does not send it
    "settled_at_chat": {"one_reason": 0.50, "several_changes": 0.30, "nothing_stands_out": 0.0},
    "settled_at_chat_seen_before": 0.10,
    # a ticket that is still sent arrives with the card; the agent answers from the desk; share passed to the city manager
    "escalated_with_card": {"one_reason": 0.55, "several_changes": 0.33, "nothing_stands_out": 0.85},
    # owners who would not have written anyway, and opened a proactive card
    "taps_makes_sense": {"one_reason": 0.45, "several_changes": 0.30, "nothing_stands_out": 0.0},
    "taps_not_it": {"one_reason": 0.04, "several_changes": 0.05, "nothing_stands_out": 0.10},
    "manager_minutes_with_card": {"mean": 17.5, "sd": 9.0},  # the six checks arrive done
    "survey_response": 0.32,      # one question at the end of week 4 to owners who opened a card
    "stars": {
        "one_reason": {5: 0.46, 4: 0.36, 3: 0.12, 2: 0.04, 1: 0.02},
        "several_changes": {5: 0.16, 4: 0.36, 3: 0.28, 2: 0.14, 1: 0.06},
        "nothing_stands_out": {5: 0.04, 4: 0.14, 3: 0.30, 2: 0.30, 1: 0.22},
    },
}

rng = random.Random(SEED)


def poisson(lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def lognormal(mean: float, sd: float) -> float:
    s2 = math.log(1 + (sd / mean) ** 2)
    return rng.lognormvariate(math.log(mean) - s2 / 2, math.sqrt(s2))


def pick(dist: dict):
    r, acc = rng.random(), 0.0
    for k, v in dist.items():
        acc += v
        if r <= acc:
            return k
    return k


def minutes(with_card: bool) -> int:
    m = P["manager_minutes_with_card"] if with_card else P["manager_minutes"]
    return max(4, round(lognormal(m["mean"], m["sd"])))


def weeks_of(period):
    start = date.fromisoformat(period[0])
    return [start + timedelta(days=7 * k) for k in range(4)]


def main():
    os.makedirs(OUT, exist_ok=True)
    cities = [P["pilot_city"]] + P["control_cities"]
    small = {c: round(P["active_partners"][c] * P["small_share"]) for c in cities}
    city_factor = {c: math.exp(rng.gauss(0, P["city_spread"])) for c in cities}
    all_weeks = [("before", w) for w in weeks_of(P["before"])] + [("pilot", w) for w in weeks_of(P["pilot"])]
    week_factor = {w: math.exp(rng.gauss(0, P["week_spread"])) for _, w in all_weeks}
    weekly_rate = P["tickets_per_small_partner_4_weeks"] / 4

    weekly = []      # city x week: tickets, cases with a city manager, minutes
    cards = []       # every card shown in the pilot city during the pilot
    tickets = []     # every "orders dropped" contact that reached a person in the pilot city during the pilot

    # ---- weeks without the card: the before period everywhere, and the control cities throughout
    for c in cities:
        for period, w in all_weeks:
            if c == P["pilot_city"] and period == "pilot":
                continue
            n = poisson(small[c] * weekly_rate * city_factor[c] * week_factor[w])
            esc = sum(rng.random() < P["escalated_share"] for _ in range(n))
            weekly.append({"city": c, "group": "pilot" if c == P["pilot_city"] else "control", "period": period, "week_start": w.isoformat(),
                           "small_partners": small[c], "orders_dropped_tickets": n, "city_manager_cases": esc,
                           "city_manager_minutes": sum(minutes(False) for _ in range(esc))})

    # ---- the pilot city during the pilot
    c = P["pilot_city"]
    partners = [f"J{k:03d}" for k in range(1, small[c] + 1)]
    p_week = P["cards_per_partner_4_weeks"] / 4
    p_week = p_week / (1 - p_week)   # a card blocks the next week (14-day rule), so the weekly chance is a little higher
    last_card_week = {}
    n_card = 0
    for wi, w in enumerate(weeks_of(P["pilot"])):
        for pid in partners:
            if last_card_week.get(pid) == wi - 1 or rng.random() >= p_week:
                continue
            last_card_week[pid] = wi
            n_card += 1
            status = pick(P["proactive_mix"])
            cards.append({
                "card_id": f"C{n_card:04d}", "partner": pid, "date": (w + timedelta(days=rng.randrange(7))).isoformat(), "week": wi + 1,
                "channel": "web office", "status": status, "named_cause": pick(P["named_causes"]) if status == "one_reason" else "",
                "opened": int(rng.random() < P["opened"]), "owner_answer": "", "would_have_written": 0, "ticket_id": "",
            })

    n_ticket = 0

    def open_ticket(day, wi, pid, card, kind, seen_before):
        nonlocal n_ticket
        n_ticket += 1
        tid = f"T{n_ticket:04d}"
        esc = rng.random() < P["escalated_with_card"][card["status"]] if kind == "ticket" else True
        tickets.append({"ticket_id": tid, "date": day.isoformat(), "week": wi + 1, "partner": pid, "kind": kind, "card_id": card["card_id"],
                        "card_status": card["status"], "had_card_before": int(seen_before), "to_city_manager": int(esc),
                        "city_manager_minutes": minutes(True) if esc else ""})
        card["ticket_id"] = tid
        return tid

    for wi, w in enumerate(weeks_of(P["pilot"])):
        writers = poisson(small[c] * weekly_rate * city_factor[c] * week_factor[w])
        for _ in range(writers):
            day = w + timedelta(days=rng.randrange(7))
            recent = [k for k in cards if k["channel"] == "web office" and not k["would_have_written"]
                      and 0 <= (day - date.fromisoformat(k["date"])).days < 14]
            card = rng.choice(recent) if recent and rng.random() < P["card_before_ticket"] else None
            seen = False
            if card:
                card["would_have_written"] = 1
                pid = card["partner"]
                if card["opened"]:
                    seen = True
                    if rng.random() < P["settled_by_proactive"][card["status"]]:
                        card["owner_answer"] = "makes_sense" if rng.random() < 0.8 else ""
                        continue
            else:
                pid = rng.choice(partners)
            # the owner starts a message in the support chat and is shown the card first
            if seen:
                shown, settle = card, P["settled_at_chat_seen_before"]
            else:
                n_card += 1
                status = card["status"] if card else pick(P["at_ticket_mix"])
                shown = {"card_id": f"C{n_card:04d}", "partner": pid, "date": day.isoformat(), "week": wi + 1, "channel": "support chat",
                         "status": status, "named_cause": (card["named_cause"] if card else pick(P["named_causes"])) if status == "one_reason" else "",
                         "opened": 1, "owner_answer": "", "would_have_written": 1, "ticket_id": ""}
                cards.append(shown)
                settle = P["settled_at_chat"][status]
            if rng.random() < settle:
                shown["owner_answer"] = "makes_sense"
                continue
            shown["owner_answer"] = "ask_manager" if shown["status"] == "nothing_stands_out" else "not_it"
            open_ticket(day, wi, pid, shown, "ticket", seen)

    # owners who would not have written: some still tap a button on the proactive card
    for card in cards:
        if card["channel"] != "web office" or card["would_have_written"] or not card["opened"]:
            continue
        r = rng.random()
        if r < P["taps_makes_sense"][card["status"]]:
            card["owner_answer"] = "makes_sense"
        elif r < P["taps_makes_sense"][card["status"]] + P["taps_not_it"][card["status"]]:
            card["owner_answer"] = "ask_manager" if card["status"] == "nothing_stands_out" else "not_it"
            d = date.fromisoformat(card["date"]) + timedelta(days=rng.randrange(3))
            open_ticket(d, card["week"] - 1, card["partner"], card, "handed over from the card", True)

    # every card that named one reason was re-checked by the city manager, who did not see the card's answer
    causes = list(P["named_causes"])
    for card in cards:
        card["sales_hidden"] = int(rng.random() < P["sales_hidden_share"] * 4)  # a card draws on about four closed months
        if card["status"] != "one_reason":
            card["city_manager_cause"], card["agrees"] = "", ""
            continue
        if rng.random() < P["agreement_expected"]:
            card["city_manager_cause"] = card["named_cause"]
        else:
            card["city_manager_cause"] = rng.choice([x for x in causes + ["competitor", "season", "none"] if x != card["named_cause"]])
        card["agrees"] = int(card["city_manager_cause"] == card["named_cause"])

    for wi, w in enumerate(weeks_of(P["pilot"])):
        wk = [t for t in tickets if t["week"] == wi + 1]
        weekly.append({"city": c, "group": "pilot", "period": "pilot", "week_start": w.isoformat(), "small_partners": small[c],
                       "orders_dropped_tickets": len(wk), "city_manager_cases": sum(t["to_city_manager"] for t in wk),
                       "city_manager_minutes": sum(t["city_manager_minutes"] or 0 for t in wk)})
    weekly.sort(key=lambda r: (r["group"] != "pilot", r["city"], r["week_start"]))

    # one question at the end of week 4, to owners who opened at least one card
    survey = []
    last_opened = {}
    for card in cards:
        if card["opened"]:
            last_opened[card["partner"]] = card
    for pid, card in sorted(last_opened.items()):
        if rng.random() < P["survey_response"]:
            survey.append({"partner": pid, "card_id": card["card_id"], "card_status": card["status"], "stars": pick(P["stars"][card["status"]])})

    def write(name, rows):
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    write("cards.csv", cards)
    write("tickets.csv", tickets)
    write("weekly.csv", weekly)
    write("survey.csv", survey)
    with open(os.path.join(OUT, "parameters.json"), "w", encoding="utf-8") as fh:
        json.dump({"seed": SEED, "parameters": P}, fh, indent=1)
        fh.write("\n")
    print(f"cards {len(cards)}, tickets and hand-offs {len(tickets)}, city-weeks {len(weekly)}, survey answers {len(survey)} -> pilot/data/")


if __name__ == "__main__":
    main()

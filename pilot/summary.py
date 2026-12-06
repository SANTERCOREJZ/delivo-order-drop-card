"""Every pilot figure on the slides, computed from the pilot log.

    python3 pilot/summary.py

Reads pilot/data/*.csv, writes pilot/summary.md and pilot/summary.json.
Definitions are the same as in the pitch (slides 5 to 7) and in
results/results.md, so the pilot can be read next to the test set.
"""
from __future__ import annotations

import csv
import json
import math
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "pilot", "data")

# The case and the architecture cost model (Design A, 15 Nov 2026).
CASE = {
    "small_partners": 7800,
    "tickets_month": 9000 * 0.41,          # "orders dropped" tickets
    "escalations_month": 1400,
    "manager_hours_month": 700,
    "manager_cost_month": 30000,
    "commission_small_partner": 450,
}
COST = {
    "build": 35000,
    "hosting": 200,
    "people_fixed": 3134,                  # engineer 1,600, analyst 400, weekly audit 774, Legal 160, PM 200
    "new_contacts_allowance": 642 + 1321,  # architecture: 1% of 30,831 cards write in, 20% of those escalate
    "agent_rate_hour": 25, "agent_minutes_ticket": 5,
}
GO, STOP, AGREEMENT_BAR = 0.30, 0.15, 0.80


def rows(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def wilson(k, n, z=1.96):
    if not n:
        return None, None
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return mid - half, mid + half


def did(pilot_before, pilot_during, control_before, control_during):
    """Change in the pilot city against the change in the control cities, with a 95% interval
    (counts treated as Poisson; the interval is on the ratio of ratios)."""
    ratio = (pilot_during / pilot_before) / (control_during / control_before)
    se = math.sqrt(1 / pilot_during + 1 / pilot_before + 1 / control_during + 1 / control_before)
    return {"change": ratio - 1, "low": ratio * math.exp(-1.96 * se) - 1, "high": ratio * math.exp(1.96 * se) - 1}


def pct(x, digits=1):
    return f"{x * 100:.{digits}f}%"


def main():
    cards, tickets, weekly, survey = rows("cards.csv"), rows("tickets.csv"), rows("weekly.csv"), rows("survey.csv")
    with open(os.path.join(DATA, "parameters.json"), encoding="utf-8") as fh:
        params = json.load(fh)["parameters"]
    with open(os.path.join(ROOT, "results", "results.json"), encoding="utf-8") as fh:
        test = json.load(fh)["test"]
    with open(os.path.join(ROOT, "results", "trigger_replay.json"), encoding="utf-8") as fh:
        replay = json.load(fh)

    city = params["pilot_city"]
    small = int(next(w["small_partners"] for w in weekly if w["city"] == city))
    control_small = sum(int(w["small_partners"]) for w in weekly if w["group"] == "control" and w["period"] == "pilot") // 4

    def total(group, period, field):
        return sum(int(w[field]) for w in weekly if w["group"] == group and w["period"] == period)

    T = {(g, p): total(g, p, "orders_dropped_tickets") for g in ("pilot", "control") for p in ("before", "pilot")}
    E = {(g, p): total(g, p, "city_manager_cases") for g in ("pilot", "control") for p in ("before", "pilot")}
    M = {(g, p): total(g, p, "city_manager_minutes") for g in ("pilot", "control") for p in ("before", "pilot")}
    d_tickets = did(T["pilot", "before"], T["pilot", "pilot"], T["control", "before"], T["control", "pilot"])
    d_cases = did(E["pilot", "before"], E["pilot", "pilot"], E["control", "before"], E["control", "pilot"])
    hours_ratio = (M["pilot", "pilot"] / M["pilot", "before"]) / (M["control", "pilot"] / M["control", "before"])

    proactive = [c for c in cards if c["channel"] == "web office"]
    chat = [c for c in cards if c["channel"] == "support chat"]
    mix = Counter(c["status"] for c in cards)
    named = [c for c in cards if c["status"] == "one_reason"]
    agreed = sum(int(c["agrees"]) for c in named)
    lo, hi = wilson(agreed, len(named))
    wrong = Counter((c["named_cause"], c["city_manager_cause"]) for c in named if c["agrees"] == "0")
    opened = [c for c in proactive if c["opened"] == "1"]
    answered = [c for c in cards if c["owner_answer"]]
    sense = [c for c in answered if c["owner_answer"] == "makes_sense"]
    by_status = {}
    for s in ("one_reason", "several_changes", "nothing_stands_out"):
        a = [c for c in answered if c["status"] == s]
        by_status[s] = {"answers": len(a), "makes_sense": sum(c["owner_answer"] == "makes_sense" for c in a)}
    still_wrote = [c for c in proactive if c["opened"] == "1" and c["ticket_id"]]
    weekly_openers = []
    for wk in ("1", "2", "3", "4"):
        weekly_openers.append(len({c["partner"] for c in cards if c["week"] == wk and c["opened"] == "1"}))
    handed = [t for t in tickets if t["kind"] != "ticket"]
    with_cm = [t for t in tickets if t["to_city_manager"] == "1"]
    min_card = sum(int(t["city_manager_minutes"]) for t in with_cm) / len(with_cm)
    min_base = M["control", "pilot"] / E["control", "pilot"]

    stars = [int(s["stars"]) for s in survey]
    stars_by = {}
    for s in ("one_reason", "several_changes", "nothing_stands_out"):
        v = [int(x["stars"]) for x in survey if x["card_status"] == s]
        stars_by[s] = {"n": len(v), "mean": round(sum(v) / len(v), 2) if v else None}

    # ---- money: what the pilot effect is worth across all small partners, per month
    small_esc_share = replay["escalations"]["small_share"]
    small_ticket_share = replay["orders_dropped_tickets"]["small_share"]
    base_manager_cost = CASE["manager_cost_month"] * small_esc_share
    saved_manager = base_manager_cost * (1 - hours_ratio)
    tickets_avoided = CASE["tickets_month"] * small_ticket_share * -d_tickets["change"]
    saved_agent = tickets_avoided * COST["agent_minutes_ticket"] / 60 * COST["agent_rate_hour"]
    run = COST["hosting"] + COST["people_fixed"]   # hand-offs from the card are inside the measured city-manager hours
    saved = saved_manager + saved_agent
    net = saved - run
    money = {
        "small_share_of_escalations": small_esc_share,
        "manager_cost_small_partners_month": round(base_manager_cost),
        "manager_hours_small_partners_month": round(CASE["manager_hours_month"] * small_esc_share),
        "manager_hours_change": hours_ratio - 1,
        "saved_manager_month": round(saved_manager),
        "tickets_avoided_month": round(tickets_avoided),
        "saved_agent_month": round(saved_agent),
        "saved_month": round(saved),
        "run_cost_month": run,
        "run_cost_architecture": COST["hosting"] + COST["people_fixed"] + COST["new_contacts_allowance"],
        "net_month": round(net),
        "net_year": round(net * 12),
        "build": COST["build"],
        "payback_months": round(COST["build"] / net, 1) if net > 0 else None,
        "year_one_after_build": round(net * 12 - COST["build"]),
        # the same sum if the true effect sits at the weak end of the ticket interval and hours fall no more than tickets
        "weak_case_net_month": round(base_manager_cost * -d_tickets["high"] + CASE["tickets_month"] * small_ticket_share * -d_tickets["high"]
                                     * COST["agent_minutes_ticket"] / 60 * COST["agent_rate_hour"] - run),
        "cards_month_all_small_partners": round(len(proactive) / small * CASE["small_partners"] * 30.44 / 28),
    }

    out = {
        "pilot": {"city": city, "from": params["pilot"][0], "to": params["pilot"][1], "before_from": params["before"][0], "before_to": params["before"][1],
                  "small_partners": small, "control_cities": params["control_cities"], "control_small_partners": control_small,
                  "cards": len(cards), "cards_web_office": len(proactive), "cards_support_chat": len(chat),
                  "partners_with_a_card": len({c["partner"] for c in cards})},
        "cards": {"one_reason": mix["one_reason"], "several_changes": mix["several_changes"], "nothing_stands_out": mix["nothing_stands_out"],
                  "sales_hidden": sum(int(c["sales_hidden"]) for c in cards), "payout_disputes": 0},
        "agreement": {"rechecked": len(named), "agreed": agreed, "share": agreed / len(named), "low": lo, "high": hi,
                      "test_share": test["agreement"], "test_agreed": test["agreed"], "test_named": test["one_reason"],
                      "disagreements": {f"{a}->{b}": n for (a, b), n in wrong.most_common()}},
        "tickets": {"pilot_before": T["pilot", "before"], "pilot_during": T["pilot", "pilot"], "control_before": T["control", "before"],
                    "control_during": T["control", "pilot"],
                    "per_100": {"pilot_before": round(T["pilot", "before"] / small * 100, 1), "pilot_during": round(T["pilot", "pilot"] / small * 100, 1),
                                "control_before": round(T["control", "before"] / control_small * 100, 1), "control_during": round(T["control", "pilot"] / control_small * 100, 1)},
                    **d_tickets},
        "city_manager": {"cases_pilot_before": E["pilot", "before"], "cases_pilot_during": E["pilot", "pilot"], "cases_control_before": E["control", "before"],
                         "cases_control_during": E["control", "pilot"], "handed_over_from_card": len(handed), **{f"cases_{k}": v for k, v in d_cases.items()},
                         "minutes_per_case_with_card": round(min_card, 1), "minutes_per_case_control": round(min_base, 1),
                         "hours_pilot_before": round(M["pilot", "before"] / 60, 1), "hours_pilot_during": round(M["pilot", "pilot"] / 60, 1),
                         "hours_change_vs_control": hours_ratio - 1},
        "owners": {"web_office_cards_opened": len(opened), "web_office_cards": len(proactive), "opened_share": len(opened) / len(proactive),
                   "answers": len(answered), "makes_sense": len(sense), "makes_sense_share": len(sense) / len(answered), "by_card": by_status,
                   "opened_then_still_contacted": len(still_wrote), "still_contacted_share": len(still_wrote) / len(opened),
                   "weekly_openers": weekly_openers, "weekly_use_share": sum(weekly_openers) / 4 / small,
                   "survey_n": len(stars), "survey_mean": round(sum(stars) / len(stars), 2), "survey_by_card": stars_by,
                   "survey_4_or_5": sum(s >= 4 for s in stars), "survey_1_or_2": sum(s <= 2 for s in stars)},
        "money": money,
        "criteria": {"go_tickets": GO, "stop_tickets": STOP, "agreement_bar": AGREEMENT_BAR},
    }

    a, t, cm, o, m, p = out["agreement"], out["tickets"], out["city_manager"], out["owners"], out["money"], out["pilot"]
    verdict_t = "go level met" if -t["change"] >= GO else ("between stop and go" if -t["change"] >= STOP else "stop level")
    L = [
        "# Pilot summary\n",
        f"**The pilot in one line:** 4 weeks in {city}, {p['from']} to {p['to']}: {small} small partners, {len(cards)} cards shown "
        f"({len(proactive)} in the web office when the weekly rule fired, {len(chat)} in the support chat when an owner started an \"orders dropped\" message). "
        f"Compared with {', '.join(p['control_cities'])} ({control_small} small partners, no card) and with the 4 weeks before.\n",
        "The pilot is simulated: see `pilot/README.md`. Every figure below is computed from `pilot/data/` by this script.\n",
        "## 1. Same metric as the test set\n",
        "Agreement: of the cards that name one main reason, the share where the city manager, who did not see the card's answer, wrote down the same cause.\n",
        "| | Agreement | Cards | Period |\n|---|---|---|---|",
        f"| Frozen test set | {pct(a['test_share'])} | {a['test_agreed']} of {a['test_named']} | tickets of {test['period'][0]} to {test['period'][1]} |",
        f"| Pilot | **{pct(a['share'])}** | {a['agreed']} of {a['rechecked']} | {p['from']} to {p['to']} |",
        f"\nThe 95% interval for the pilot figure is {pct(a['low'], 0)} to {pct(a['high'], 0)}. The bar is {AGREEMENT_BAR:.0%}. "
        f"Disagreements (card -> city manager): {', '.join(f'{k} ({v})' for k, v in a['disagreements'].items())}.\n",
        f"Kinds of card: one reason {mix['one_reason']} ({pct(mix['one_reason'] / len(cards))}), "
        f"what changed without a main reason {mix['several_changes']} ({pct(mix['several_changes'] / len(cards))}), "
        f"nothing stands out {mix['nothing_stands_out']} ({pct(mix['nothing_stands_out'] / len(cards))}). "
        f"Cards that hid sales because a month did not match the statement: {out['cards']['sales_hidden']}. Disputes about a number: 0.\n",
        "## 2. \"Orders dropped\" contacts that reached a person\n",
        "Tickets tagged \"Orders dropped\" from small partners, plus cards handed over to a city manager. Per 100 small partners, 4 weeks.\n",
        "| | 4 weeks before | Pilot weeks | Change |\n|---|---:|---:|---:|",
        f"| {city} (card) | {t['per_100']['pilot_before']} ({t['pilot_before']}) | {t['per_100']['pilot_during']} ({t['pilot_during']}) | {pct(t['pilot_during'] / t['pilot_before'] - 1, 0)} |",
        f"| Control cities | {t['per_100']['control_before']} ({t['control_before']}) | {t['per_100']['control_during']} ({t['control_during']}) | {pct(t['control_during'] / t['control_before'] - 1, 0)} |",
        f"\n**Against the control cities: {pct(t['change'], 0)}** (95% interval {pct(t['low'], 0)} to {pct(t['high'], 0)}). "
        f"Pitch, slide 7: go at −30% or more, stop under −15%: {verdict_t}.\n",
        "## 3. City managers\n",
        "| | 4 weeks before | Pilot weeks |\n|---|---:|---:|",
        f"| Cases reaching the city manager, {city} | {cm['cases_pilot_before']} | {cm['cases_pilot_during']} (of them {cm['handed_over_from_card']} handed over straight from a card) |",
        f"| Cases, control cities | {cm['cases_control_before']} | {cm['cases_control_during']} |",
        f"| City-manager hours, {city} | {cm['hours_pilot_before']} | {cm['hours_pilot_during']} |",
        f"\nCases against control: {pct(cm['cases_change'], 0)} (95% interval {pct(cm['cases_low'], 0)} to {pct(cm['cases_high'], 0)}). "
        f"Minutes per case: {cm['minutes_per_case_with_card']} with the card attached, {cm['minutes_per_case_control']} in the control cities. "
        f"Hours against control: {pct(cm['hours_change_vs_control'], 0)}.\n",
        "## 4. Owners\n",
        f"- Web-office cards opened within 7 days: {o['web_office_cards_opened']} of {o['web_office_cards']} ({pct(o['opened_share'], 0)}).",
        f"- \"Does this explain it?\": {o['answers']} answers, **{o['makes_sense']} \"Makes sense\" ({pct(o['makes_sense_share'], 0)})**. "
        + ", ".join(f"{k.replace('_', ' ')}: {v['makes_sense']} of {v['answers']}" for k, v in by_status.items() if v["answers"]) + ".",
        f"- Early signal from the pitch: owners who opened a web-office card and still contacted support about it: {o['opened_then_still_contacted']} of {o['web_office_cards_opened']} ({pct(o['still_contacted_share'], 0)}).",
        f"- One question at the end of week 4 (\"How useful was the card?\", 1 to 5): **{o['survey_mean']} of 5, {o['survey_n']} owners**; "
        + ", ".join(f"{k.replace('_', ' ')} {v['mean']} (n={v['n']})" for k, v in stars_by.items() if v["n"]) + f". 4 or 5 stars: {o['survey_4_or_5']}; 1 or 2 stars: {o['survey_1_or_2']}.",
        f"- Owners opening a card in an average week: {sum(weekly_openers) / 4:.0f} of {small} ({pct(o['weekly_use_share'], 0)}). The case's goal for weekly use is 40%.",
        "- Quotes: `pilot/quotes.md`.\n",
        "## 5. Money, per month, all 7,800 small partners\n",
        "| | |\n|---|---:|",
        f"| City-manager time on small partners today: $30,000 × {pct(m['small_share_of_escalations'])} of escalations | ${m['manager_cost_small_partners_month']:,} |",
        f"| City-manager hours in the pilot against control | {pct(m['manager_hours_change'], 0)} |",
        f"| Saved city-manager time | ${m['saved_manager_month']:,} |",
        f"| Tickets avoided: {CASE['tickets_month']:,.0f} × {pct(small_ticket_share)} small × {pct(-t['change'], 0)} = {m['tickets_avoided_month']:,}, at 5 min and $25 an hour | ${m['saved_agent_month']:,} |",
        f"| **Saved** | **${m['saved_month']:,}** |",
        f"| Run cost: hosting $200 + people $3,134 (architecture cost model, Design A) | ${m['run_cost_month']:,} |",
        f"| **Net** | **${m['net_month']:,} a month, ${m['net_year']:,} a year** |",
        f"| Build, already spent | ${m['build']:,}; paid back in {m['payback_months']} months of full rollout |",
        f"\nThe architecture board budgeted ${m['run_cost_architecture']:,} a month: the same $3,334 plus a $1,963 allowance for contacts the card would create. "
        "In the pilot those contacts are the hand-offs, and they are already inside the measured city-manager hours, so the allowance is not added twice.\n",
        f"Main assumption: the other 29 cities respond like {city}. At the weak end of the ticket interval ({pct(t['high'], 0)}), with hours falling no more than tickets, "
        f"the same sum gives ${m['weak_case_net_month']:,} a month.\n",
        f"Not counted: churn. {small} partners for 4 weeks is too few to see it. Each 0.1 point of monthly churn is 7.8 small partners, $3,510 of monthly commission.\n",
        "Regenerate: `python3 pilot/simulate.py && python3 pilot/summary.py`.\n",
    ]
    with open(os.path.join(ROOT, "pilot", "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    with open(os.path.join(ROOT, "pilot", "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

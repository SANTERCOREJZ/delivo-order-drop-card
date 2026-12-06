# The pilot

**The pilot is simulated.** Delivo is the fictional client of a course case, so there was no live city to run in. On Demo Day the pilot is presented as the client's pilot, as the assignment asks; this folder is where it says plainly what it is.

What is simulated: 4 weeks in Jorvale (2 to 29 November 2026), 532 small partners, with the card shown in two places:

1. **Web office.** A card appears, with a push pointing to it, on the morning the weekly rule fires (`delivo/trigger.py`).
2. **Support chat.** An owner who starts an "orders dropped" message is shown the card first. "This isn't it" sends the ticket on with the card attached.

Three cities of similar size without dark kitchens (Brennmark, Quenza, Halvik) get no card and serve as the comparison, together with the four weeks before (5 October to 1 November).

## Files

| File | What it is |
|---|---|
| `simulate.py` | The generator. Fixed seed (20261102, the first pilot day, set before the first run). |
| `data/parameters.json` | Every parameter the generator used. |
| `data/cards.csv` | One row per card shown in Jorvale during the pilot: kind, named cause, opened, owner's answer, the city manager's blind re-check. |
| `data/tickets.csv` | One row per "orders dropped" contact that reached a person in Jorvale during the pilot. |
| `data/weekly.csv` | Tickets, city-manager cases and minutes per city and week, both periods. |
| `data/survey.csv` | The one-question survey at the end of week 4. |
| `quotes.md` | Owner and staff quotes, written for the simulation. |
| `summary.py` | Computes every pilot figure from the files above. |
| `summary.md`, `summary.json` | Its output. The slides take pilot numbers from here and nowhere else. |

## What the generator takes from data, and what it assumes

Measured on the case, the pack or this repository's results:

| Parameter | Value | Source |
|---|---|---|
| Small partners in each city | 65% of active partners in August 2026 | case; `data/city_demand_daily.csv` |
| "Orders dropped" tickets without the card | 29.6 per 100 small partners in 4 weeks | case: 9,000 × 41%; 68.0% from small partners (pack). The pack alone gives 30.2 |
| Share of tickets escalated | 37.9% | case: 1,400 of about 3,690 |
| City-manager minutes per escalation | mean 28.6, sd 16.2 | `data/escalations.csv` |
| Web-office cards | 48.7 per 100 small partners in 4 weeks | weekly rule replayed on the pack, `results/trigger_replay.md` |
| Kind of card when the rule fires | 19.6% one reason, 70.6% what changed, 9.8% nothing | same |
| Kind of card on the day of a ticket | 25.3% / 71.7% / 3.0% | the frozen test set |
| A card was sent in the 14 days before a ticket | 47.6% of past tickets | `results/trigger_replay.md` |
| Expected live agreement | 84.5% | cross-validation on the dev set at the 0.82 bar, not the test-set figure |

Assumed, because no data exists on how people react to a card that has never been shown:

| Parameter | Value |
|---|---|
| Web-office card opened within 7 days | 58% |
| Owner who opened the card first no longer writes | one reason 65%, what changed 40%, nothing 5% |
| Owner shown the card in the support chat does not send the message | one reason 50%, what changed 30%, nothing 0%; 10% if already seen |
| Ticket that arrives with a card is passed to the city manager | one reason 55%, what changed 33%, nothing 85% |
| City-manager minutes when the card is attached | mean 17.5, sd 9.0 |
| Survey response | 32% of owners who opened a card |
| Cities differ in ticket rate; weeks move together | sd 7%; sd 5% |

These assumptions drive the ticket and money figures. They are what a real pilot would replace first. The agreement figure depends on them least: it is a draw around the cross-validated rate.

## Rerun

```
python3 pilot/simulate.py && python3 pilot/summary.py
```

The same seed gives the same log.

# Delivo order-drop card

Case 11, Delivo partner analytics. Team 8: Alexander Kireev, Georgy Zhorzholiani, Artem Varlamov.

When a small restaurant's orders fall, the owner gets one card on the phone: how far the orders fell, the main reason, and one place to look. The card runs the six checks a city manager runs by hand today. If it cannot pick one reason it lists what changed and says so. If the owner says the card is wrong, the case goes to a city manager with the card attached, and the disagreement is logged.

## Run it

```
python3 run.py
```

That is the whole setup: Python 3.9 or newer, no packages to install, no keys, no network. The command loads the data pack (about 3 seconds) and opens `http://127.0.0.1:8011`. If the port is taken: `python3 run.py --port 8012`.

The start page has the three cases of the live demo. Each opens on the desk (what support and the city manager see) or as the owner's phone card.

| | Type this on the desk | What happens |
|---|---|---|
| 1 · Typical | `R27129`, `2026-06-20` | Orders down 40%. One check fires. The card names the rating and the complaint behind it ("smaller portions"). The city manager wrote the same cause four days later. |
| 2 · Hard | `r-31964 `, `2026-05-12` | The id as an owner types it. Delivery time, prices and the whole city changed in the same week. The card does not pick: it lists the three, most likely first. The city manager picked the first. |
| 3 · Failure | `R39228`, `2026-06-20` | The card names the rating with 98% of the points. The city manager found a new competitor that the pack's data does not show. In the phone preview tap **This isn't it**: the owner is told who answers and by when, the case appears under **City manager** with the card attached, and the **Log** records the disagreement. |

Any other restaurant id and date from the pack work too. "Compare with what the city manager found" on the desk shows the cause from `data/escalations.csv` when the date is the day of an escalated ticket.

## Results on the frozen test set

```
python3 evaluate.py
```

prints the table below and rewrites `results/results.md`, `results/results.json` and `results/predictions_test.csv` (one row per test case). It takes about 15 seconds.

**Metric.** Agreement: of the cards that name one main reason, the share where that reason is the cause the city manager wrote down for the same ticket. **Threshold** from the pitch (slide 7) and the specification: at least 80%.

| | Result |
|---|---|
| **Agreement** | **89.6%** (60 of 67), threshold met |
| Cards that name one reason | 67 of 265 (25.3%) |
| Cards that list what changed without naming a main reason | 190 (71.7%) |
| – of them, city manager's cause is among the up to three changes shown | 87.6% (163 of 186 where the manager found a cause) |
| – of them, city manager's cause is the first change shown | 61.8% (115 of 186) |
| Cards that say nothing stands out | 8 (3.0%); the city manager also found nothing in 2 |
| Order counts on the card against payout statements | 979 of 979 restaurant-months match; cards blocked: 0 |

Always answering "rating", the most common cause, agrees in 28.3% of test cases. The seven wrong cards, by cause, are in `results/results.md`.

The card answers in one of three ways, and only the first is scored for agreement. Naming a reason in 25% of cases is the price of being right in 90% of them: with a lower bar the card names more and agrees less (33% named, 83% agreement in cross-validation at a bar of 0.80).

## The test set and what is frozen

- `testset/test_set.csv`: 265 escalations whose ticket was opened between 1 May and 31 August 2026. sha256 `86d7e1ca9254eca6a11144edb551547fc015c4e45b0fe62bfdb2c8e3386ddced`.
- `testset/dev_set.csv`: 475 escalations before 1 May 2026. sha256 `0029d4b8636049a6eafdc5a9ec3a7b573a2a24d2459ac9169d18d4158ebc1629`.
- The split is by date, made by `tools/freeze_split.py` from `data/escalations.csv` after removing 4 duplicate rows. The label is the city manager's `attributed_cause`.
- Frozen before the test set was scored: the six checks and their thresholds (`delivo/rules.py`), the points table and the 0.82 bar (`delivo/points.json`, fitted by `tools/fit_points.py` on the dev set only). The bar was chosen by a rule written down beforehand: the lowest bar whose one-sided 90% lower bound of cross-validated agreement is at least 80%.
- The first commit in the history holds the split, the checks and the points; the test set was scored once, after it.

## How the card decides

1. `delivo/data.py` loads the pack and cleans it (log below).
2. `delivo/features.py` finds the day the orders stepped down, then measures what else changed around that day.
3. `delivo/rules.py` runs six checks with fixed thresholds: rating under 4.5, prices up against the category, delivery slower, promotion ended, new competitor nearby, whole city down.
4. A fixed points table turns the evidence into a share for each cause. The card names a cause only if its share is at least 0.82 and its own check fired. Otherwise it lists the fired checks, or says that nothing stands out.
5. `delivo/reconcile.py` compares the order counts with the payout statement for every closed month the card draws on. A mismatch in orders blocks the card. A mismatch in sales hides sales and keeps orders.
6. `delivo/card.py` fills fixed sentences (`TEMPLATES`, the draft for Legal). Sentences about how restaurants are shown use only the four factors Delivo states in public. No weights, no positions.
7. `delivo/trigger.py` is the rule for sending a card without being asked: the last 7 days at or under 70% of a usual week. `results/trigger_replay.md` has its volumes on the pack.

There is no language model and no external service in the prototype.

## Data cleaning log

`data/` is the course data pack for Case 11, unchanged. `delivo/data.py` counts every repair when it loads:

| Step | Rows |
|---|---:|
| daily: duplicate restaurant-day dropped | 1,430 |
| daily: price index with decimal comma parsed | 536 |
| daily: delivery time 0 or 999 set to missing | 178 |
| daily: negative sales flagged, never shown | 30 |
| reviews: day/month/year date parsed | 190 |
| reviews: duplicate dropped | 77 |
| reviews: rating outside 1–5 dropped | 19 |
| tickets: duplicate message dropped | 52 |
| escalations: cause label spelling normalised | 22 |
| escalations: duplicate row dropped | 4 |
| restaurants: city name normalised | 15 |
| restaurants: duplicate row dropped | 2 |
| city demand: duplicate city-day dropped | 5 |
| payouts: duplicate statement dropped | 3 |

Restaurant ids are normalised everywhere (`' r-10166 '` becomes `R10166`).

## The pilot

`pilot/` holds the log of the four-week pilot and the script that computes every pilot figure on the slides:

```
python3 pilot/simulate.py && python3 pilot/summary.py
```

The course has no live client, so the pilot is **simulated**. `pilot/README.md` says which inputs are measured on the pack and which are assumptions about how people react. `pilot/summary.md` is the result.

## Tests

```
python3 -m unittest discover tests
```

24 tests, about 10 seconds: id and number parsing, the frozen files' hashes, the three demo cases end to end, reconciliation, the trigger rule, the wording rules, the web API.

## What is where

```
run.py                 the one command
evaluate.py            scores the frozen test set
demo_cases.json        the three demo inputs
delivo/                data, features, rules, points.json, reconcile, card, trigger, server, store
web/                   the pages (plain HTML, CSS, JS) and the fonts
data/                  the Case 11 data pack
testset/               frozen dev and test sets
results/               results table, row-level predictions, trigger replay
pilot/                 simulated pilot: generator, log, summary, quotes
tools/                 freeze_split, fit_points, replay_trigger
tests/                 unit tests
docs/                  demo script
```

`var/` appears on first run and holds the desk's log (SQLite). It is not part of the repository.

## Limits

- City managers' labels are the ground truth, and city managers disagree with each other; the pack has one label per escalation, so that disagreement is not measured.
- A new competitor is the cause the card sees worst: the pack's count of nearby places lags, and 18 of 22 competitor cases in the test set end as "what changed" cards.
- The pack has monthly payout statements, so reconciliation is monthly. Daily reconciliation needs the payout ledger and is a launch dependency.
- Dark-kitchen cities (Avelon, Kalvera) are in the test set, but the card has no sentence about the "new brands" slot. That wording is a decision for the VP, Ranking and Legal.

Fonts: Archivo and IBM Plex Mono, SIL Open Font License (`web/fonts/*-OFL.txt`).

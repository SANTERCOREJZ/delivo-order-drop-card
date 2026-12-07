# Results on the frozen test set

Test set: `testset/test_set.csv`, 265 escalations with a ticket opened between 2026-05-02 and 2026-08-31. sha256 `86d7e1ca9254eca6…`. It was not used to choose any threshold or point.

**Versions.** Points table `delivo/points.json` sha256 `839dfec33f21fd80…` (bar `0.82`, fitted on dev set only); rules `delivo/rules.py` sha256 `7fcf8e85412d8e01…`; card templates `v1 (draft for Legal, 6 Dec 2026)`.

**Metric.** Agreement: of the cards that name one main reason, the share where that reason is the cause the city manager wrote down for the same ticket.

| | Result |
|---|---|
| Threshold (pitch, slide 7) | at least 80% |
| **Agreement** | **89.6%** (60 of 67), threshold met |
| Cards that name one reason | 67 of 265 (25.3%) |
| Cards that list what changed without naming a main reason | 190 (71.7%) |
| – of them, city manager's cause is among the up to three changes shown | 87.6% (163 of 186 where the manager found a cause) |
| – of them, city manager's cause is the first change shown | 61.8% (115 of 186) |
| Cards that say nothing stands out | 8 (3.0%); the city manager also found nothing in 2 |
| No card: under 28 days of history | 0 |
| City manager's cause fired as one of the six checks | 90.5% (228 of 252 cards with at least one fired check and a manager's cause) |
| Order counts on the card against payout statements | 979 of 979 restaurant-months match; cards blocked: 0 |

## By cause

| Cause (city manager) | In the test set | Card named it | Agreed | Agreement |
|---|---:|---:|---:|---:|
| Rating fell below 4.5 | 75 | 33 | 30 | 90.9% |
| Prices raised relative to the category | 48 | 13 | 11 | 84.6% |
| Delivery time grew | 37 | 9 | 7 | 77.8% |
| Promotion ended | 37 | 9 | 9 | 100.0% |
| New competitor nearby | 22 | 1 | 1 | 100.0% |
| Season or weather | 39 | 2 | 2 | 100.0% |
| No explanation found | 7 | – | – | – |

## Every case: city manager (rows) against the card (columns)

| City manager \ card | Rating | Price | Delivery | Promo ended | Competitor | Season | several changes | nothing stands out | not enough history | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rating | 30 | 1 | · | · | · | · | 44 | · | · | 75 |
| Price | · | 11 | · | · | · | · | 35 | 2 | · | 48 |
| Delivery | · | · | 7 | · | · | · | 30 | · | · | 37 |
| Promo ended | · | · | · | 9 | · | · | 27 | 1 | · | 37 |
| Competitor | 1 | 1 | · | · | 1 | · | 18 | 1 | · | 22 |
| Season | 2 | · | 1 | · | · | 2 | 32 | 2 | · | 39 |
| No explanation | · | · | 1 | · | · | · | 4 | 2 | · | 7 |

## Known failures

Of the 67 cards that named one main reason, **7 disagreed with the city manager**, sorted below by root cause:

### City-wide season or weather drop masked by a restaurant-level check (3 of 7)

- `T883800` · `R24782` (Blue Door Steam Basket, Avelon, 2026-06-01): card named **Rating** (83%), city manager wrote **Season or weather** (fired checks: `rating`).
- `T660148` · `R75268` (Happy Oven, Quenza, 2026-07-12): card named **Delivery** (88%), city manager wrote **Season or weather** (fired checks: `delivery+season+price`).
- `T787264` · `R44544` (Smoky Burger Bar, Falloby, 2026-08-04): card named **Rating** (92%), city manager wrote **Season or weather** (fired checks: `rating+season`).
- *What was done:* The 0.82 bar already pushes 32 of 39 seasonal test cases into a ranked list instead of guessing. When a single reason is named, the city-wide drop still appears under "Also changed", and "This isn't it" routes to the city manager.

### New competitor nearby not yet visible in the lagged nearby-count feed (2 of 7)

- `T135142` · `R39228` (Brass Chopsticks, Thessmar, 2026-06-20): card named **Rating** (98%), city manager wrote **New competitor nearby** (fired checks: `rating+season`).
- `T585725` · `R68881` (Juniper Oven, Avelon, 2026-08-31): card named **Price** (93%), city manager wrote **New competitor nearby** (fired checks: `price+season`).
- *What was done:* Owner taps "This isn't it" -> case goes to the city manager with all six checks attached (2 working days SLA) and logs a disagreement against the 80% weekly audit bar. Step 2 of the roadmap adds competitor opening dates (18 of 22 competitor test cases currently end as a list for the same reason).

### Overlapping restaurant-level checks (prices and rating moved together) (1 of 7)

- `T521687` · `R39845` (Lucky Sushi, Jorvale, 2026-06-27): card named **Price** (85%), city manager wrote **Rating fell below 4.5** (fired checks: `price+season+rating`).
- *What was done:* Both checks are surfaced on the card (the second under "Also changed"), and the 0.82 bar keeps 71.7% of overlapping cases in list mode (where the manager's cause is in the top 3 in 87.6% of cases).

### No explanation found by the city manager (1 of 7)

- `T424815` · `R44948` (Hilltop Taqueria, Thessmar, 2026-06-09): card named **Delivery** (84%), city manager wrote **No explanation found** (fired checks: `delivery`).
- *What was done:* Owner can contest via "This isn't it"; weekly 50-card blind audit tracks false certainty. In 6 of the 7 "no explanation" test cases the card already abstained (4 lists, 2 "nothing stands out").

## For comparison

- Development set (`testset/dev_set.csv`, 475 escalations before 1 May 2026, used to fit the points): agreement 93.7% on 142 cards that name one reason (29.9% of cases). In-sample, so optimistic.
- Cross-validated on the development set at the chosen threshold 0.82: agreement 84.5%, one reason named in 30.0% of cases.
- Always answering "Rating fell below 4.5", the most common cause, would agree in 28.3% of test cases.

Regenerate with `python3 evaluate.py`. Row-level output: `results/predictions_test.csv`.

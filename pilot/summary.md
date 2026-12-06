# Pilot summary

**The pilot in one line:** 4 weeks in Jorvale, 2026-11-02 to 2026-11-29: 532 small partners, 373 cards shown (272 in the web office when the weekly rule fired, 101 in the support chat when an owner started an "orders dropped" message). Compared with Brennmark, Quenza, Halvik (1134 small partners, no card) and with the 4 weeks before.

The pilot is simulated: see `pilot/README.md`. Every figure below is computed from `pilot/data/` by this script.

## 1. Same metric as the test set

Agreement: of the cards that name one main reason, the share where the city manager, who did not see the card's answer, wrote down the same cause.

| | Agreement | Cards | Period |
|---|---|---|---|
| Frozen test set | 89.6% | 60 of 67 | tickets of 2026-05-02 to 2026-08-31 |
| Pilot | **86.2%** | 75 of 87 | 2026-11-02 to 2026-11-29 |

The 95% interval for the pilot figure is 77% to 92%. The bar is 80%. Disagreements (card -> city manager): season->competitor (3), delivery->none (2), rating->delivery (2), promo->price (1), price->none (1), delivery->season (1), rating->season (1), competitor->rating (1).

Kinds of card: one reason 87 (23.3%), what changed without a main reason 256 (68.6%), nothing stands out 30 (8.0%). Cards that hid sales because a month did not match the statement: 14. Disputes about a number: 0.

## 2. "Orders dropped" contacts that reached a person

Tickets tagged "Orders dropped" from small partners, plus cards handed over to a city manager. Per 100 small partners, 4 weeks.

| | 4 weeks before | Pilot weeks | Change |
|---|---:|---:|---:|
| Jorvale (card) | 26.7 (142) | 16.4 (87) | -39% |
| Control cities | 29.2 (331) | 30.2 (342) | 3% |

**Against the control cities: -41%** (95% interval -56% to -19%). Pitch, slide 7: go at −30% or more, stop under −15%: go level met.

## 3. City managers

| | 4 weeks before | Pilot weeks |
|---|---:|---:|
| Cases reaching the city manager, Jorvale | 47 | 40 (of them 4 handed over straight from a card) |
| Cases, control cities | 128 | 118 |
| City-manager hours, Jorvale | 25.4 | 11.2 |

Cases against control: -8% (95% interval -43% to 51%). Minutes per case: 16.8 with the card attached, 26.6 in the control cities. Hours against control: -45%.

## 4. Owners

- Web-office cards opened within 7 days: 144 of 272 (53%).
- "Does this explain it?": 175 answers, **88 "Makes sense" (50%)**. one reason: 28 of 42, several changes: 59 of 123, nothing stands out: 1 of 10.
- Early signal from the pitch: owners who opened a web-office card and still contacted support about it: 23 of 144 (16%).
- One question at the end of week 4 ("How useful was the card?", 1 to 5): **3.45 of 5, 58 owners**; one reason 3.88 (n=8), several changes 3.5 (n=46), nothing stands out 2.0 (n=4). 4 or 5 stars: 33; 1 or 2 stars: 13.
- Owners opening a card in an average week: 58 of 532 (11%). The case's goal for weekly use is 40%.
- Quotes: `pilot/quotes.md`.

## 5. Money, per month, all 7,800 small partners

| | |
|---|---:|
| City-manager time on small partners today: $30,000 × 65.3% of escalations | $19,581 |
| City-manager hours in the pilot against control | -45% |
| Saved city-manager time | $8,798 |
| Tickets avoided: 3,690 × 68.0% small × 41% = 1,022, at 5 min and $25 an hour | $2,129 |
| **Saved** | **$10,927** |
| Run cost: hosting $200 + people $3,134 (architecture cost model, Design A) | $3,334 |
| **Net** | **$7,593 a month, $91,111 a year** |
| Build, already spent | $35,000; paid back in 4.6 months of full rollout |

The architecture board budgeted $5,297 a month: the same $3,334 plus a $1,963 allowance for contacts the card would create. In the pilot those contacts are the hand-offs, and they are already inside the measured city-manager hours, so the allowance is not added twice.

Main assumption: the other 29 cities respond like Jorvale. At the weak end of the ticket interval (-19%), with hours falling no more than tickets, the same sum gives $1,485 a month.

Not counted: churn. 532 partners for 4 weeks is too few to see it. Each 0.1 point of monthly churn is 7.8 small partners, $3,510 of monthly commission.

Regenerate: `python3 pilot/simulate.py && python3 pilot/summary.py`.

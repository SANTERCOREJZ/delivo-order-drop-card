# Weekly trigger replayed on the data pack

Rule: a card is sent when the last 7 days brought at most 70% of a usual week (average of the four weeks before), the usual week has at least 20 orders, and the restaurant had no card in the last 14 days.

Replay: 2026-03-02 to 2026-08-30 (26 weeks), 399 small partners in the pack (dark-kitchen brands excluded).

| | |
|---|---|
| Cards sent | 990 to 277 restaurants |
| Cards per 100 small partners per 4 weeks | 48.7 |
| – name one reason | 194 (19.6%) |
| – list what changed, no main reason | 699 (70.6%) |
| – nothing stands out | 97 (9.8%) |
| Past "Orders dropped" tickets from small partners since 2026-01-01 | 806 |
| – a card would have been sent in the 14 days before the ticket | 384 (47.6%) |
| – in the 7 days before | 277 (34.4%) |
| – in the 28 days before | 512 (63.5%) |
| Single-day rule from the architecture board, whole pack | fired on 13,449 of 102,076 restaurant-days with four prior weekdays (13.2%) |

## Ticket volumes in the pack, used to size the pilot

| | |
|---|---|
| "Orders dropped" tickets, 12 months | 1,661; from small partners 1,130 (68.0%) |
| – escalated to a city manager | 36.2% |
| Escalations with a recorded cause | 740; from small partners 483 (65.3%) |
| City-manager minutes per escalation | mean 28.6 (732 with minutes recorded) |
| Small partners' "Orders dropped" tickets, 3–30 Aug 2026 | 94 from 311 active small partners = 30.2 per 100 in 4 weeks |

Regenerate with `python3 tools/replay_trigger.py`.

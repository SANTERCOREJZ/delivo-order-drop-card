# Delivo partner data pack (synthetic)

All data is synthetic: a reconstruction of the platform's partner data made for the course. Money is in `$`. Period: 2025-09-01 to 2026-08-31 (twelve months); "now" in the case is 2026-09-01. Times are local to the restaurant's city. Text fields are in English, as written by customers and partners.

## What was sampled
- **600 restaurants** out of about 12,000 partners, drawn across all 30 cities and all sizes: every restaurant that was active on the platform on at least one day of the period could be drawn, including those that joined or left during it. The twelve dark-kitchen brands operated by Delivo are all included and flagged. Everything keyed by `restaurant_id` (daily series, reviews, menu, tickets, escalations, payouts) covers these 600 restaurants only.
- **City demand** covers all partners of a city, not only the sampled ones.
- **Exit surveys** are platform-wide: every partner that left during the period and answered the survey. Most of these restaurants are not among the 600 sampled ones, so their `restaurant_id` cannot be joined to the other files; the sampled leavers who answered can.

## Files
| File | Rows | One row is |
|---|---|---|
| `restaurants.csv` | 602 | a sampled restaurant |
| `daily_series.csv.gz` | 180,301 | a restaurant on a day it was active on the platform |
| `reviews.csv.gz` | 19,490 | a customer review that has a text |
| `menu_price_history.csv` | 23,565 | a menu item at one price, with the dates that price was valid |
| `city_demand_daily.csv` | 10,953 | a city on a day |
| `tickets.csv.gz` | 7,589 | a message written by a partner to partner support |
| `escalations.csv` | 744 | a ticket that a support agent escalated to a city manager |
| `exit_surveys.csv` | 1,915 | an answer to "Why are you leaving Delivo?" |
| `payouts_monthly.csv` | 5,895 | a monthly payout statement of a restaurant |
| `support_macros.csv` | 11 | a canned reply used by support agents |

### restaurants.csv
`restaurant_id`; `name`; `city`; `category` (cuisine, as chosen at sign-up); `size_band`; `joined_date` (first day on the platform; may be long before the period); `months_on_platform` (at the end of the period, or at `left_date`); `dark_kitchen` (1 = a delivery-only brand operated by Delivo); `left_date` (empty if the restaurant was still a partner at the end of the period); `stats_tab_opened_ever` (1 = somebody from the restaurant opened the "statistics" tab of the web office at least once); `pdf_reports_sent`, `pdf_reports_opened` (the monthly PDF report, during the period). Dark-kitchen brands have no support tickets, payout statements or report statistics.

### daily_series.csv.gz
`restaurant_id`, `date`; `orders` (delivered orders); `sales` (value of those orders in `$`, before commission); `rating` (the rating shown in the app that morning); `delivery_time_min` (average minutes from order to door for that day's orders; empty when there were no orders); `price_index` (the restaurant's average item price divided by the median of restaurants of the same category in the same city; 1.00 = at the median); `promo_flag` (1 = the restaurant took part in a platform discount promotion that day); `impressions` (times the restaurant's card was shown to a customer in a list or a carousel); `avg_position` (average position of the card in the lists where it was shown; 1 = top); `same_category_nearby` (active restaurants of the same category that deliver to the same delivery polygon).

### reviews.csv.gz
`review_id`, `restaurant_id`, `created_at`, `rating` (1–5 stars), `text`. Customers can rate an order without writing anything; ratings without a text are not in this file, although they count towards the rating shown in the app.

### menu_price_history.csv
`restaurant_id`, `item`, `price`, `valid_from`, `valid_to` (empty = still valid at the end of the period, or until the restaurant left).

### city_demand_daily.csv
`city`, `date`, `total_orders` (all orders delivered in the city by all partners), `active_restaurants` (partners active in the city), `temp_c` (mean air temperature), `precip_mm` (precipitation).

### tickets.csv.gz
`ticket_id`; `message_no` (1 = the partner's first message, 2+ = the partner's later messages in the same ticket; agents' replies are not included as text); `created_at`; `restaurant_id`; `text`; and, repeated on every message of the ticket: `agent_tag` (the topic chosen by the support agent; may be empty), `first_reply_type` (`macro` = a canned reply, `individual` = written by the agent), `macro_id` (see `support_macros.csv`), `first_response_hours`, `escalated` (1 = passed on to a city manager).

### escalations.csv
`ticket_id`, `restaurant_id`, `escalated_on`, `resolved_on`, `city_manager_id`, `attributed_cause` (what the city manager concluded after pulling the restaurant's numbers by hand: one of the seven causes of Exhibit 4), `minutes_spent`. The city manager's answer is sent to the partner on `resolved_on`.

### exit_surveys.csv
`survey_id`, `restaurant_id`, `date`, `city`, `size_band`, `category`, `months_on_platform`, `text`.

### payouts_monthly.csv
`restaurant_id`, `month`, `orders`, `gross_sales`, `commission_rate`, `commission`, `refunds`, `payout`, where `payout = gross_sales − commission − refunds`. `gross_sales` is the value of the orders of that calendar month as booked in the payout statement; this is the number a partner sees next to the payout in the web office and will quote in a dispute.

### support_macros.csv
`macro_id`, `title`, `text`.

## Definitions used in the case
- **Small partner**: average monthly `sales` through the platform below $8,000 over the months the restaurant was active in the period; **medium**: $8,000–25,000; **large**: above. The case's "medium and large" is the two upper bands together.
- **Monthly churn** of a segment: partners of the segment whose `left_date` falls in the month, divided by partners of the segment active on the first day of the month.
- **Rating shown in the app**: the average of all customer star ratings of the last 120 days, shown once a restaurant has at least five ratings (empty before that).
- **"My orders dropped — why?"**: tickets tagged `Orders dropped` by the agent. Tags are chosen by hand from a list of eleven topics.
- **Escalation**: an agent hands a ticket to the city manager of the restaurant's city; `escalations.csv` holds what came back.
- **Ranking**: publicly, Delivo says that ranking depends on rating, delivery time, participation in promotions and conversion (orders per impression). In the two cities where Delivo operates dark kitchens there is also the "new brands" promotional slot described in the case. `promo_flag` covers discount promotions only.
- **Commission**: the rate in `payouts_monthly.csv` is the one applied that month.

## Not included, and why
- The ranking formula and its weights (a commercial secret of the Ranking team), the economics of the dark kitchens, end customers' identities, order-level data.
- Agents' and city managers' reply texts, forum posts, webinar and push-notification logs.
- Web-office usage beyond the two fields in `restaurants.csv` (nothing else is logged today).
- The competitor's product, vendors and their prices, and practice at other platforms: these are questions for desk research, not for this pack.
- Tickets, reviews and series of restaurants outside the sample.

"""Check the numbers a card shows against the payout statements.

Legal's rule (case, constraints): a number shown to a partner must reconcile
with the payout statement. The pack has monthly statements only, so the check
is monthly: for every closed calendar month the card draws on, the sum of the
daily rows must equal the statement.

- Orders must match exactly, or the card is not shown.
- Sales are shown only for months where the daily sum equals the statement's
  gross sales to the cent. Otherwise the card shows orders only and the month
  is flagged for Data Engineering.
"""
from __future__ import annotations

from datetime import date, timedelta

from .features import LOOKBACK


def _months_between(start: date, end: date) -> list[str]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        out.append(f"{d.year}-{d.month:02d}")
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def reconcile(pack, rid: str, as_of: date) -> dict:
    series = pack.daily.get(rid, {})
    first = as_of - timedelta(days=LOOKBACK)
    months = []
    for m in _months_between(first, as_of - timedelta(days=1)):
        y, mo = int(m[:4]), int(m[5:])
        month_end = date(y + (mo == 12), mo % 12 + 1, 1) - timedelta(days=1)
        if month_end >= as_of:
            continue  # month not closed yet: no statement to compare with
        st = pack.payouts.get((rid, m))
        if st is None:
            continue  # no statement (dark-kitchen brands, months before joining)
        days = [r for d, r in series.items() if d.year == y and d.month == mo]
        orders = sum(r["orders"] for r in days)
        sales_ok = all(r["sales_ok"] for r in days)
        sales = round(sum(r["sales"] or 0.0 for r in days), 2)
        months.append({
            "month": m,
            "orders_daily": orders,
            "orders_statement": st["orders"],
            "orders_match": orders == st["orders"],
            "sales_daily": sales,
            "sales_statement": st["gross_sales"],
            "sales_match": sales_ok and st["gross_sales"] is not None and abs(sales - st["gross_sales"]) < 0.005,
        })
    return {
        "months": months,
        "months_checked": len(months),
        "orders_matching": sum(m["orders_match"] for m in months),
        "sales_matching": sum(m["sales_match"] for m in months),
        "show_card": all(m["orders_match"] for m in months),
        "show_sales": bool(months) and all(m["sales_match"] for m in months),
    }

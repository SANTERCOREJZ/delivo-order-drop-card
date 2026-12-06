"""Load and clean the Delivo data pack.

Every cleaning step is counted, so the README can say how many rows each one
touched. Nothing is fixed silently: a value that cannot be true becomes a
missing value, and the row is kept.
"""
from __future__ import annotations

import csv
import gzip
import io
import os
import re
from collections import defaultdict
from datetime import date, datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# The seven outcomes a city manager can write down (case, Exhibit 4).
CAUSE_LABELS = {
    "rating fell below 4.5": "rating",
    "prices raised relative to the category": "price",
    "delivery time grew": "delivery",
    "promotion ended": "promo",
    "new competitor nearby": "competitor",
    "season or weather": "season",
    "no explanation found": "none",
}
CAUSE_NAMES = {
    "rating": "Rating fell below 4.5",
    "price": "Prices raised relative to the category",
    "delivery": "Delivery time grew",
    "promo": "Promotion ended",
    "competitor": "New competitor nearby",
    "season": "Season or weather",
    "none": "No explanation found",
}
CAUSES = ["rating", "price", "delivery", "promo", "competitor", "season"]


def norm_id(raw: str) -> str:
    """' r-10166 ' -> 'R10166'. Ids arrive with spaces, lower case and an R- prefix."""
    s = re.sub(r"\s+", "", str(raw or "")).upper()
    return re.sub(r"^R-?", "R", s)


def norm_city(raw: str) -> str:
    return str(raw or "").strip().title()


def _open(path: str):
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", newline="")
    return open(path, encoding="utf-8", newline="")


def _rows(name: str, data_dir: str):
    with _open(os.path.join(data_dir, name)) as fh:
        yield from csv.DictReader(fh)


def _num(raw):
    """Number or None. Accepts a decimal comma ('1,005'), which the pack uses in places."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _day(raw) -> date | None:
    s = str(raw or "").strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


class Pack:
    """The data pack in memory, keyed for the lookups the card needs."""

    def __init__(self, data_dir: str = DATA_DIR):
        self.data_dir = data_dir
        self.log: dict[str, int] = defaultdict(int)  # cleaning step -> rows touched
        self._load_restaurants()
        self._load_daily()
        self._load_city()
        self._load_payouts()
        self._load_reviews()
        self._load_tickets()
        self._load_escalations()
        self._menu = None  # read on first use: only the price action needs it

    # -- restaurants ------------------------------------------------------
    def _load_restaurants(self):
        self.restaurants: dict[str, dict] = {}
        for r in _rows("restaurants.csv", self.data_dir):
            rid = norm_id(r["restaurant_id"])
            city = norm_city(r["city"])
            if city != r["city"]:
                self.log["restaurants: city name normalised"] += 1
            if rid in self.restaurants:
                self.log["restaurants: duplicate row dropped"] += 1
                continue
            self.restaurants[rid] = {
                "id": rid,
                "name": r["name"].strip(),
                "city": city,
                "category": (r["category"] or "").strip() or None,
                "size_band": r["size_band"].strip(),
                "joined": _day(r["joined_date"]),
                "left": _day(r["left_date"]),
                "dark_kitchen": r["dark_kitchen"].strip() == "1",
            }

    # -- daily series -----------------------------------------------------
    def _load_daily(self):
        seen = set()
        by_rest: dict[str, dict[date, dict]] = defaultdict(dict)
        for r in _rows("daily_series.csv.gz", self.data_dir):
            rid, d = norm_id(r["restaurant_id"]), _day(r["date"])
            if (rid, d) in seen:
                self.log["daily: duplicate restaurant-day dropped"] += 1
                continue
            seen.add((rid, d))
            dt = _num(r["delivery_time_min"])
            if dt is not None and (dt <= 0 or dt >= 300):
                dt = None  # 0 and 999 are placeholders, not minutes
                self.log["daily: delivery time 0 or 999 set to missing"] += 1
            if "," in (r["price_index"] or ""):
                self.log["daily: price index with decimal comma parsed"] += 1
            sales = _num(r["sales"])
            sales_ok = sales is not None and sales >= 0
            if not sales_ok:
                self.log["daily: negative sales flagged, never shown"] += 1
            by_rest[rid][d] = {
                "date": d,
                "orders": int(_num(r["orders"]) or 0),
                "sales": sales,
                "sales_ok": sales_ok,
                "rating": _num(r["rating"]),
                "delivery": dt,
                "price_index": _num(r["price_index"]),
                "promo": int(_num(r["promo_flag"]) or 0),
                "impressions": int(_num(r["impressions"]) or 0),
                "position": _num(r["avg_position"]),
                "nearby": _num(r["same_category_nearby"]),
            }
        self.daily = {rid: dict(sorted(days.items())) for rid, days in by_rest.items()}
        self.first_day = min(min(d) for d in self.daily.values())
        self.last_day = max(max(d) for d in self.daily.values())

    # -- city demand ------------------------------------------------------
    def _load_city(self):
        self.city: dict[str, dict[date, dict]] = defaultdict(dict)
        for r in _rows("city_demand_daily.csv", self.data_dir):
            c, d = norm_city(r["city"]), _day(r["date"])
            if d in self.city[c]:
                self.log["city demand: duplicate city-day dropped"] += 1
                continue
            self.city[c][d] = {
                "orders": _num(r["total_orders"]),
                "active": _num(r["active_restaurants"]),
                "temp": _num(r["temp_c"]),
                "precip": _num(r["precip_mm"]),
            }

    # -- payout statements ------------------------------------------------
    def _load_payouts(self):
        self.payouts: dict[tuple[str, str], dict] = {}
        for r in _rows("payouts_monthly.csv", self.data_dir):
            key = (norm_id(r["restaurant_id"]), r["month"].strip())
            if key in self.payouts:
                self.log["payouts: duplicate statement dropped"] += 1
                continue
            self.payouts[key] = {
                "orders": int(_num(r["orders"]) or 0),
                "gross_sales": _num(r["gross_sales"]),
                "commission_rate": _num(r["commission_rate"]),
            }

    # -- reviews ----------------------------------------------------------
    def _load_reviews(self):
        self.reviews: dict[str, list[dict]] = defaultdict(list)
        seen = set()
        for r in _rows("reviews.csv.gz", self.data_dir):
            if r["review_id"] in seen:
                self.log["reviews: duplicate dropped"] += 1
                continue
            seen.add(r["review_id"])
            stars = _num(r["rating"])
            if stars is None or not 1 <= stars <= 5:
                self.log["reviews: rating outside 1-5 dropped"] += 1
                continue
            d = _day(r["created_at"])
            if d is None:
                self.log["reviews: unreadable date dropped"] += 1
                continue
            if "/" in r["created_at"]:
                self.log["reviews: day/month/year date parsed"] += 1
            self.reviews[norm_id(r["restaurant_id"])].append(
                {"date": d, "stars": int(stars), "text": r["text"] or ""}
            )
        for lst in self.reviews.values():
            lst.sort(key=lambda x: x["date"])

    # -- tickets and escalations -------------------------------------------
    def _load_tickets(self):
        self.tickets: dict[str, dict] = {}
        for r in _rows("tickets.csv.gz", self.data_dir):
            tid = r["ticket_id"].strip().upper()
            no = int(_num(r["message_no"]) or 1)
            t = self.tickets.setdefault(tid, {"id": tid, "messages": {}})
            if no in t["messages"]:
                self.log["tickets: duplicate message dropped"] += 1
                continue
            t["messages"][no] = r["text"] or ""
            if no == 1 or "created" not in t:
                t["created"] = _day(r["created_at"])
                t["created_at"] = r["created_at"].strip()
            t["restaurant_id"] = norm_id(r["restaurant_id"])
            t["tag"] = (r["agent_tag"] or "").strip() or None
            t["reply_type"] = (r["first_reply_type"] or "").strip() or None
            t["escalated"] = r["escalated"].strip() == "1"

    def _load_escalations(self):
        self.escalations: dict[str, dict] = {}
        for r in _rows("escalations.csv", self.data_dir):
            tid = r["ticket_id"].strip().upper()
            if tid in self.escalations:
                self.log["escalations: duplicate row dropped"] += 1
                continue
            raw = r["attributed_cause"]
            cause = CAUSE_LABELS.get(raw.strip().lower())
            if raw != CAUSE_NAMES.get(cause):
                self.log["escalations: cause label spelling normalised"] += 1
            self.escalations[tid] = {
                "ticket_id": tid,
                "restaurant_id": norm_id(r["restaurant_id"]),
                "escalated_on": _day(r["escalated_on"]),
                "resolved_on": _day(r["resolved_on"]),
                "city_manager": r["city_manager_id"].strip(),
                "cause": cause,
                "minutes": _num(r["minutes_spent"]),
            }

    # -- menu ---------------------------------------------------------------
    def menu(self, rid: str) -> list[dict]:
        """Price history of the restaurant's menu items."""
        if self._menu is None:
            self._menu = defaultdict(list)
            for r in _rows("menu_price_history.csv", self.data_dir):
                price, start = _num(r["price"]), _day(r["valid_from"])
                if price is None or start is None:
                    continue
                self._menu[norm_id(r["restaurant_id"])].append(
                    {"item": r["item"].strip(), "price": price, "from": start, "to": _day(r["valid_to"])}
                )
        return self._menu.get(rid, [])

    # -- helpers ----------------------------------------------------------
    def history(self, rid: str, end: date, days: int) -> list[dict]:
        """Rows of the restaurant for the `days` days before `end` (end not included)."""
        series = self.daily.get(rid, {})
        return [row for d, row in series.items() if 0 < (end - d).days <= days]

    def find_restaurant(self, raw: str) -> dict | None:
        return self.restaurants.get(norm_id(raw))

"""Sell-side plan: where and at what price to list items you hold.

List just under fair value as soon as the hold ends, then step the price down
each day an item sits unsold, never below break-even unless it has been stuck
long enough that freeing the money is worth a small loss.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .fees import break_even_sell_price, net_proceeds
from .ledger import Ledger, utcnow
from .models import Listing
from .pricing import PriceBook, _parse_ts

DAILY_STEP = 0.01
STUCK_DAYS = 14


@dataclass
class SellSuggestion:
    trade_id: int
    name: str
    venue: str
    price: float
    proceeds: float
    profit: float
    note: str


def plan_sales(ledger: Ledger, book: PriceBook, cfg: Config) -> list[SellSuggestion]:
    now = utcnow()
    out = []
    for t in ledger.trades():
        if t["status"] not in ("held", "listed"):
            continue
        if _parse_ts(t["tradable_at"]) > now:
            days_left = (_parse_ts(t["tradable_at"]) - now).total_seconds() / 86400
            out.append(SellSuggestion(t["id"], t["market_hash_name"], "-", 0, 0, 0,
                                      f"trade-protected for {days_left:.1f} more days"))
            continue
        val = book.value(Listing(venue="csfloat", listing_id="", market_hash_name=t["market_hash_name"], price=0))
        if val is None:
            out.append(SellSuggestion(t["id"], t["market_hash_name"], "-", 0, 0, 0, "no price data: price by hand"))
            continue
        days_listed = max(0.0, (now - _parse_ts(t["tradable_at"])).total_seconds() / 86400)
        best = None
        for venue in cfg.scan.sell_venues:
            fees = cfg.fees[venue]
            start = val.fair_value * book.ratio(venue) * (1 - cfg.pricing.sell_undercut)
            price = start * (1 - DAILY_STEP * days_listed)
            floor = break_even_sell_price(t["cost"], fees)
            note = ""
            if price < floor:
                if days_listed >= STUCK_DAYS:
                    note = f"stuck {days_listed:.0f} days: selling below break-even frees the money"
                else:
                    price = floor
                    note = "held at break-even floor"
            proceeds = net_proceeds(price, fees)
            s = SellSuggestion(t["id"], t["market_hash_name"], venue, round(price, 2), proceeds,
                               proceeds - t["cost"], note)
            if best is None or s.proceeds > best.proceeds:
                best = s
        out.append(best)
    return out

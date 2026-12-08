"""Paper trading: the bot's proof that it makes money before any real buying.

Snipes count only if the listing was still up after a realistic reaction delay.
Buy orders count only if a real sale happened at or below our bid.
Every paper position is valued at exit using prices *after* the hold period,
minus the sell venue's real fees.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from typing import Callable, Iterable

from .config import Config
from .evaluator import bid_price
from .fees import buy_cost, net_proceeds
from .ledger import Ledger, iso, utcnow
from .models import Listing, Opportunity, SaleRecord, Valuation
from .pricing import PriceBook, _parse_ts

BIDS_KEY = "paper_bids"


def paper_snipe(
    opp: Opportunity,
    ledger: Ledger,
    cfg: Config,
    still_active: Callable[[str], bool],
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Wait the reaction delay, then record a paper buy or a miss."""
    sleep(cfg.scan.reaction_delay_seconds)
    cost = buy_cost(opp.listing.price, cfg.fees[opp.listing.venue])
    try:
        active = still_active(opp.listing.listing_id)
    except Exception:
        active = False
    return ledger.open_paper(opp, cost, kind="snipe", status="open" if active else "missed")


def resolve_paper(ledger: Ledger, book: PriceBook, cfg: Config, now: datetime | None = None) -> list[tuple[int, float]]:
    """Close paper trades whose hold period has passed. Returns (id, profit) pairs."""
    now = now or utcnow()
    hold = timedelta(days=cfg.pricing.hold_days)
    closed = []
    for t in ledger.paper_trades("open"):
        if _parse_ts(t["opened_at"]) + hold > now:
            continue
        probe = Listing(venue="csfloat", listing_id="", market_hash_name=t["market_hash_name"], price=0.0,
                        paint_index=t["paint_index"])
        val = book.value(probe)
        uplift = (t["fair_value"] / t["base_value"]) if t["base_value"] else 1.0
        if val is not None:
            exit_fair = val.base_value * uplift
        else:
            # No current price: assume the market drift, which is conservative in a falling market.
            weeks = cfg.pricing.hold_days / 7
            exit_fair = t["fair_value"] * (1 + cfg.pricing.weekly_drift * weeks)
        venue = t["sell_venue"]
        exit_price = exit_fair * book.ratio(venue) * (1 - cfg.pricing.sell_undercut)
        profit = net_proceeds(exit_price, cfg.fees[venue]) - t["cost"]
        ledger.close_paper(t["id"], exit_price, profit, at=now)
        closed.append((t["id"], profit))
    return closed


# ---- paper buy orders ---------------------------------------------------


def place_paper_bids(ledger: Ledger, book: PriceBook, cfg: Config, names: Iterable[str],
                     buy_venue: str = "csfloat") -> dict[str, dict]:
    """Set a paper bid on each liquid item; replaces older bids for the same item."""
    bids = json.loads(ledger.get(BIDS_KEY, "{}"))
    now = iso(utcnow())
    for name in names:
        val = book.value(Listing(venue=buy_venue, listing_id="", market_hash_name=name, price=0.0))
        if val is None or val.confidence != "high":
            continue
        best_bid, best_venue = 0.0, None
        for venue in cfg.scan.sell_venues:
            b = bid_price(val.fair_value, book, cfg, buy_venue, venue, val.weekly_vol)
            if b > best_bid:
                best_bid, best_venue = b, venue
        if best_venue is None or not (cfg.scan.min_price <= best_bid <= cfg.scan.max_price):
            continue
        bids[name] = {"bid": round(best_bid, 2), "placed_at": now, "fair": val.fair_value,
                      "base": val.base_value, "sell_venue": best_venue}
    ledger.set(BIDS_KEY, json.dumps(bids))
    return bids


def check_bid_fills(ledger: Ledger, cfg: Config, sales: Iterable[SaleRecord], buy_venue: str = "csfloat") -> int:
    """A real sale at or below our bid, after the bid was placed, counts as a fill."""
    bids = json.loads(ledger.get(BIDS_KEY, "{}"))
    filled = 0
    for s in sales:
        b = bids.get(s.market_hash_name)
        if not b or s.variant is not None:
            continue
        if _parse_ts(s.sold_at) < _parse_ts(b["placed_at"]) or s.price > b["bid"]:
            continue
        listing = Listing(venue=buy_venue, listing_id=f"bid:{s.sold_at}", market_hash_name=s.market_hash_name,
                          price=b["bid"])
        val = Valuation(fair_value=b["fair"], base_value=b["base"], confidence="high")
        opp = Opportunity(listing=listing, valuation=val, sell_venue=b["sell_venue"], expected_sell_price=0,
                          net_proceeds=0, risk_charge=0, net_profit=0, margin=0, flagged=True)
        ledger.open_paper(opp, buy_cost(b["bid"], cfg.fees[buy_venue]), kind="bid", status="open",
                          at=_parse_ts(s.sold_at))
        del bids[s.market_hash_name]  # one fill per bid
        filled += 1
    ledger.set(BIDS_KEY, json.dumps(bids))
    return filled


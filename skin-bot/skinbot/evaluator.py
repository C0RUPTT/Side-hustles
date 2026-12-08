"""Turns a listing into an Opportunity: expected net profit after everything."""

from __future__ import annotations

from .config import Config
from .fees import buy_cost, max_buy_price, net_proceeds
from .models import Listing, Opportunity
from .pricing import PriceBook, hold_risk_charge

# A listing this far under fair value is more likely bad data, the wrong item
# or a trap than a gift. It is still flagged, but never auto-bought.
SUSPICIOUS_DISCOUNT = 0.5


def evaluate(listing: Listing, book: PriceBook, cfg: Config) -> Opportunity | None:
    val = book.value(listing)
    if val is None:
        return None
    buy_fees = cfg.fees.get(listing.venue)
    if buy_fees is None:
        return None
    cost = buy_cost(listing.price, buy_fees)

    best: Opportunity | None = None
    for venue in cfg.scan.sell_venues:
        sell_fees = cfg.fees.get(venue)
        if sell_fees is None:
            continue
        venue_value = val.fair_value * book.ratio(venue)
        expected = venue_value * (1.0 - cfg.pricing.sell_undercut)
        proceeds = net_proceeds(expected, sell_fees)
        risk = hold_risk_charge(venue_value, cfg.pricing, val.weekly_vol)
        profit = proceeds - cost - risk
        opp = Opportunity(
            listing=listing,
            valuation=val,
            sell_venue=venue,
            expected_sell_price=expected,
            net_proceeds=proceeds,
            risk_charge=risk,
            net_profit=profit,
            margin=profit / cost if cost else 0.0,
            flagged=False,
        )
        if best is None or opp.net_profit > best.net_profit:
            best = opp
    if best is None:
        return None

    reasons = list(val.reasons)
    s = cfg.scan
    ok = True
    if listing.is_auction:
        ok = False
        reasons.append("auction, not buy-now")
    if not (s.min_price <= listing.price <= s.max_price):
        ok = False
        reasons.append("outside price range")
    if best.margin < s.min_margin:
        ok = False
    if best.net_profit < s.min_profit:
        ok = False
    if val.volume_7d < cfg.pricing.min_sales_7d:
        ok = False  # can't trust the price or expect a quick resale
    seller_problem = seller_issue(listing, cfg)
    if seller_problem:
        ok = False
        reasons.append(seller_problem)
    if listing.price < SUSPICIOUS_DISCOUNT * val.fair_value:
        reasons.append("more than 50% under fair value: check it by hand")
        val.confidence = "low"
    best.flagged = ok
    best.reasons = reasons
    return best


def seller_issue(listing: Listing, cfg: Config) -> str | None:
    """Reason to skip a seller who may never send the trade, or None if fine."""
    s = cfg.scan
    if s.skip_away_sellers and listing.seller_away:
        return "seller is set to away"
    if s.skip_offline_sellers and listing.seller_online is False:
        return "seller is offline"
    if listing.seller_trades and listing.seller_failed_trades is not None:
        rate = listing.seller_failed_trades / listing.seller_trades
        if rate > s.max_seller_fail_rate:
            return f"seller fails {rate:.0%} of trades"
    if (listing.seller_median_trade_minutes is not None
            and listing.seller_median_trade_minutes > s.max_seller_median_trade_minutes):
        return f"seller is slow (median {listing.seller_median_trade_minutes:.0f} min to send)"
    return None


def bid_price(fair_value: float, book: PriceBook, cfg: Config, buy_venue: str, sell_venue: str, weekly_vol: float) -> float:
    """Highest buy-order price on buy_venue that still clears min_margin."""
    venue_value = fair_value * book.ratio(sell_venue)
    expected = venue_value * (1.0 - cfg.pricing.sell_undercut)
    risk = hold_risk_charge(venue_value, cfg.pricing, weekly_vol)
    return max_buy_price(expected, cfg.fees[sell_venue], cfg.fees[buy_venue], cfg.scan.min_margin, risk)

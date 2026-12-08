"""Configuration: loaded from a TOML file, with safe defaults for everything.

Every number here that comes from a marketplace (fees, payout costs) was
gathered from second-hand sources in Dec 2026. Check each one against the
venue's own fee page before trusting profit numbers.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class VenueFees:
    """Fees as fractions (0.02 = 2%)."""

    sell_fee: float
    buy_fee: float = 0.0
    withdraw_fee: float = 0.0
    # Optional lower sell fee above a price threshold (e.g. Skinport 6% at 1000+).
    high_value_threshold: float | None = None
    high_value_sell_fee: float | None = None

    def sell_fee_for(self, price: float) -> float:
        if (
            self.high_value_threshold is not None
            and self.high_value_sell_fee is not None
            and price >= self.high_value_threshold
        ):
            return self.high_value_sell_fee
        return self.sell_fee


DEFAULT_FEES: dict[str, VenueFees] = {
    # CSFloat: ~2% sale fee; payout fee 0.5-2.5% depending on volume. Use worst case.
    "csfloat": VenueFees(sell_fee=0.02, withdraw_fee=0.025),
    # Skinport: 8% since July 2025, 6% at 1000+ (EUR). Payout to bank reported free.
    "skinport": VenueFees(
        sell_fee=0.08, withdraw_fee=0.0, high_value_threshold=1000.0, high_value_sell_fee=0.06
    ),
    # DMarket: conflicting reports (2-10%). Use a cautious middle value.
    "dmarket": VenueFees(sell_fee=0.05, withdraw_fee=0.025),
}


@dataclass
class PricingConfig:
    # Need at least this many sales in the last 7 days to call an item liquid.
    min_sales_7d: int = 10
    # We list a bit below fair value so items sell quickly.
    sell_undercut: float = 0.02
    # Days money is tied up: 7-day trade protection plus time to sell.
    hold_days: float = 10.0
    # Expected market drift per week (negative = falling). Market fell ~43%
    # from Apr to Dec 2026, about -1.6%/week. Tune from your own data.
    weekly_drift: float = -0.016
    # Fallback weekly price volatility when an item has too little history.
    default_weekly_vol: float = 0.04
    # How many standard deviations of hold risk to charge against a deal.
    risk_z: float = 1.0
    # Sticker value credited, by sticker price. List of [min_sticker_price, fraction].
    # Real premiums are small: a $4,350 Katowice 2014 sticker on a cheap AK was
    # listed at a 3.2% premium and CSFloat still marked it overpriced.
    sticker_credit_tiers: list[list[float]] = field(
        default_factory=lambda: [[0.0, 0.0], [5.0, 0.01], [50.0, 0.02], [500.0, 0.025]]
    )
    # Minimum own-recorded sales in a float bucket before trusting its premium.
    min_bucket_sales: int = 8
    # Cap on any single learned float premium multiplier.
    max_float_multiplier: float = 2.0


@dataclass
class ScanConfig:
    # Minimum margin (net profit / cost) to flag a deal.
    min_margin: float = 0.05
    # Minimum dollar profit to flag a deal.
    min_profit: float = 1.0
    min_price: float = 5.0
    max_price: float = 150.0
    poll_seconds: float = 10.0
    # Paper mode: wait this long, then check whether the listing is still up.
    reaction_delay_seconds: float = 3.0
    # Where we expect to sell. "best" picks the venue with the highest net.
    sell_venues: list[str] = field(default_factory=lambda: ["csfloat", "skinport"])
    # Seller filters: on CSFloat the seller has to send you the item.
    skip_away_sellers: bool = True
    skip_offline_sellers: bool = True
    max_seller_fail_rate: float = 0.05
    max_seller_median_trade_minutes: float = 120.0


@dataclass
class RiskConfig:
    bankroll: float = 300.0
    max_price_per_item: float = 150.0
    max_daily_spend: float = 150.0
    max_open_exposure: float = 300.0
    max_units_per_item: int = 2
    # Stop buying for the day after this much realised loss.
    daily_loss_stop: float = 30.0
    # Pause buying this many hours after a CS2 update or a market shock.
    update_pause_hours: float = 48.0
    kill_switch_file: str = "KILL"


@dataclass
class GateConfig:
    min_closed_trades: int = 100
    min_days: int = 42
    min_avg_margin: float = 0.03
    min_win_rate: float = 0.55
    # Profit from the top 5% of trades may not exceed this share of total profit.
    max_top5_share: float = 0.5
    require_update_event: bool = True
    # Paper snipes that were gone before we could react: if too many, sniping
    # isn't winnable and the gate should not pass.
    max_miss_rate: float = 0.7


@dataclass
class AutoBuyConfig:
    # "paper" = log only; "alert" = notify you; "auto" = buy (needs gate pass).
    mode: str = "paper"
    # Even in auto mode, never spend more than this per purchase.
    max_auto_price: float = 50.0
    # Stage-in: auto mode starts with this fraction of the risk caps.
    stage_fraction: float = 0.25


@dataclass
class Config:
    db_path: str = "skinbot.db"
    currency: str = "USD"
    csfloat_api_key: str = ""
    discord_webhook: str = ""
    fees: dict[str, VenueFees] = field(default_factory=lambda: dict(DEFAULT_FEES))
    pricing: PricingConfig = field(default_factory=PricingConfig)
    scan: ScanConfig = field(default_factory=ScanConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    gate: GateConfig = field(default_factory=GateConfig)
    auto_buy: AutoBuyConfig = field(default_factory=AutoBuyConfig)
    # Path to a TOML file of known valuable patterns (see patterns.example.toml).
    patterns_file: str = ""
    # Hour (0-23, laptop's local time) to send the daily Discord summary; -1 = off.
    digest_hour: int = 21


def _apply(obj: Any, values: dict[str, Any]) -> None:
    for key, val in values.items():
        if not hasattr(obj, key):
            raise ValueError(f"Unknown config key: {key}")
        setattr(obj, key, val)


def load_config(path: str | os.PathLike | None) -> Config:
    cfg = Config()
    if path and Path(path).exists():
        with open(path, "rb") as f:
            raw = tomllib.load(f)
        for section in ("pricing", "scan", "risk", "gate", "auto_buy"):
            if section in raw:
                _apply(getattr(cfg, section), raw.pop(section))
        if "fees" in raw:
            for venue, vals in raw.pop("fees").items():
                cfg.fees[venue] = VenueFees(**vals)
        _apply(cfg, raw)
    # Secrets may come from the environment instead of the file.
    cfg.csfloat_api_key = os.environ.get("CSFLOAT_API_KEY", cfg.csfloat_api_key)
    cfg.discord_webhook = os.environ.get("DISCORD_WEBHOOK", cfg.discord_webhook)
    if cfg.auto_buy.mode not in ("paper", "alert", "auto"):
        raise ValueError("auto_buy.mode must be paper, alert or auto")
    return cfg

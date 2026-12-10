"""Plain data types shared across the bot. Prices are USD floats."""

from __future__ import annotations

from dataclasses import dataclass, field

# CS2 wear tiers by float range.
WEAR_TIERS: list[tuple[str, float, float]] = [
    ("Factory New", 0.00, 0.07),
    ("Minimal Wear", 0.07, 0.15),
    ("Field-Tested", 0.15, 0.38),
    ("Well-Worn", 0.38, 0.45),
    ("Battle-Scarred", 0.45, 1.00),
]

# Doppler and Gamma Doppler phases are told apart by paint index, not by name,
# so the market name alone hides a large price difference.
DOPPLER_PHASES: dict[int, str] = {
    415: "Ruby",
    416: "Sapphire",
    417: "Black Pearl",
    418: "Phase 1",
    419: "Phase 2",
    420: "Phase 3",
    421: "Phase 4",
    568: "Emerald",
    569: "Phase 1",
    570: "Phase 2",
    571: "Phase 3",
    572: "Phase 4",
    # Doppler on newer knives/gloves uses other indices (e.g. 617-619, 852-854).
    617: "Black Pearl",
    618: "Phase 2",
    619: "Sapphire",
    852: "Phase 1",
    853: "Phase 2",
    854: "Phase 3",
    855: "Phase 4",
    # Glock-18 Gamma Doppler.
    1119: "Emerald",
    1120: "Phase 1",
    1121: "Phase 2",
    1122: "Phase 3",
    1123: "Phase 4",
}


def doppler_variant(market_hash_name: str, paint_index: int | None) -> str | None:
    """The phase of a Doppler-type skin. An index we don't know still gets its own
    variant, so it is never priced from the phase-blind name median."""
    if paint_index is None or "Doppler" not in market_hash_name:
        return None
    return DOPPLER_PHASES.get(paint_index, f"paint {paint_index}")


def wear_tier(float_value: float) -> tuple[str, float, float] | None:
    for name, lo, hi in WEAR_TIERS:
        if lo <= float_value < hi or (hi == 1.0 and float_value == 1.0):
            return name, lo, hi
    return None


@dataclass
class Sticker:
    name: str
    slot: int | None = None
    wear: float = 0.0  # 0 = unscraped
    price: float | None = None  # market price of the sticker itself
    listings: int | None = None  # how many copies are listed (None = unknown)


@dataclass
class Listing:
    venue: str
    listing_id: str
    market_hash_name: str
    price: float
    float_value: float | None = None
    paint_seed: int | None = None
    paint_index: int | None = None
    def_index: int | None = None
    stickers: list[Sticker] = field(default_factory=list)
    inspect_link: str | None = None
    url: str | None = None
    created_at: str | None = None
    # The venue's own estimate of value, if it gives one (CSFloat does).
    venue_estimate: float | None = None
    is_auction: bool = False
    # Seller reliability (CSFloat: the seller must send the trade).
    seller_online: bool | None = None
    seller_away: bool | None = None
    seller_trades: int | None = None
    seller_failed_trades: int | None = None
    seller_median_trade_minutes: float | None = None

    @property
    def variant(self) -> str | None:
        """Extra price-relevant variant hidden from the name (e.g. Doppler phase)."""
        return doppler_variant(self.market_hash_name, self.paint_index)

    @property
    def price_key(self) -> str:
        return price_key(self.market_hash_name, self.variant)


def price_key(market_hash_name: str, variant: str | None = None) -> str:
    return f"{market_hash_name} [{variant}]" if variant else market_hash_name


@dataclass
class SaleStats:
    """Completed-sale statistics for one item over recent windows."""

    market_hash_name: str
    source: str
    median_7d: float | None = None
    median_30d: float | None = None
    min_7d: float | None = None
    max_7d: float | None = None
    volume_7d: int = 0
    volume_30d: int = 0
    updated_at: str | None = None


@dataclass
class SaleRecord:
    """One individual completed sale (with attributes), from our own logging."""

    venue: str
    market_hash_name: str
    price: float
    sold_at: str
    float_value: float | None = None
    paint_index: int | None = None
    paint_seed: int | None = None

    @property
    def variant(self) -> str | None:
        return doppler_variant(self.market_hash_name, self.paint_index)


@dataclass
class Valuation:
    fair_value: float
    base_value: float
    float_multiplier: float = 1.0
    sticker_credit: float = 0.0
    pattern_note: str | None = None
    pattern_multiplier: float = 1.0
    weekly_vol: float = 0.06
    volume_7d: int = 0
    confidence: str = "low"  # "high", "medium", "low"
    reasons: list[str] = field(default_factory=list)


@dataclass
class Opportunity:
    listing: Listing
    valuation: Valuation
    sell_venue: str
    expected_sell_price: float
    net_proceeds: float
    risk_charge: float
    net_profit: float
    margin: float
    flagged: bool
    reasons: list[str] = field(default_factory=list)

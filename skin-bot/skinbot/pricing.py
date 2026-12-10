"""Attribute-aware fair value.

Fair value is expressed as "what this exact item sells for on CSFloat".
Sources, best first:
  1. Our own logged CSFloat sales of this exact item variant (e.g. Doppler phase),
     adjusted for float position using our own sales data.
  2. Skinport completed-sale stats for the market name, converted to a
     CSFloat-equivalent price.
  3. The venue's own estimate (low confidence; never good enough for auto-buy).
"""

from __future__ import annotations

import math
import statistics
import tomllib
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import PricingConfig
from .models import Listing, SaleRecord, SaleStats, Valuation, price_key, wear_tier

# Prices on each venue relative to CSFloat for the same item. Skinport buyers
# were reported to pay ~9.4% more than on CSFloat (second-hand, Dec 2026).
DEFAULT_VENUE_RATIO = {"csfloat": 1.0, "skinport": 1.094, "dmarket": 1.0}

FLOAT_BUCKETS = 5

# Skins whose price depends mostly on the pattern, so a name-level median says
# little about a given copy (one blue gem sale can triple the median).
PATTERN_FAMILIES = ("Case Hardened", "Heat Treated", "| Fade", "Marble Fade", "Crimson Web", "Slaughter")


def is_pattern_family(market_hash_name: str) -> bool:
    return any(f in market_hash_name for f in PATTERN_FAMILIES)


def _parse_ts(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def float_bucket(float_value: float) -> int | None:
    tier = wear_tier(float_value)
    if tier is None:
        return None
    _, lo, hi = tier
    pos = (float_value - lo) / (hi - lo)
    return min(FLOAT_BUCKETS - 1, int(pos * FLOAT_BUCKETS))


@dataclass
class PatternRule:
    market_hash_name: str
    seeds: set[int]
    note: str
    multiplier: float = 1.0


def load_patterns(path: str) -> list[PatternRule]:
    if not path or not Path(path).exists():
        return []
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    rules = []
    for entry in raw.get("pattern", []):
        rules.append(
            PatternRule(
                market_hash_name=entry["name"],
                seeds=set(entry["seeds"]),
                note=entry.get("note", "known pattern"),
                multiplier=float(entry.get("multiplier", 1.0)),
            )
        )
    return rules


# A sticker price backed by fewer listings than this earns no credit.
MIN_STICKER_LISTINGS = 3


class PriceBook:
    def __init__(
        self,
        cfg: PricingConfig,
        stats: dict[str, SaleStats] | None = None,
        own_sales: list[SaleRecord] | None = None,
        patterns: list[PatternRule] | None = None,
        venue_ratio: dict[str, float] | None = None,
        now: datetime | None = None,
    ):
        self.cfg = cfg
        self.stats = stats or {}
        self.patterns = patterns or []
        self.venue_ratio = venue_ratio or dict(DEFAULT_VENUE_RATIO)
        self.now = now or datetime.now(timezone.utc)
        self.own: dict[str, list[SaleRecord]] = defaultdict(list)
        for s in own_sales or []:
            self.own[price_key(s.market_hash_name, s.variant)].append(s)

    # ---- helpers -------------------------------------------------------

    def _recent_own(self, key: str, days: int) -> list[SaleRecord]:
        cutoff = self.now - timedelta(days=days)
        return [s for s in self.own.get(key, []) if _parse_ts(s.sold_at) >= cutoff]

    def ratio(self, venue: str) -> float:
        return self.venue_ratio.get(venue, 1.0)

    def _float_multiplier(self, listing: Listing, reasons: list[str]) -> tuple[float, bool]:
        """Returns (multiplier, learned_from_data)."""
        if listing.float_value is None:
            return 1.0, False
        bucket = float_bucket(listing.float_value)
        tier = wear_tier(listing.float_value)
        if bucket is None or tier is None:
            return 1.0, False
        sales = [s for s in self._recent_own(listing.price_key, 60) if s.float_value is not None]
        same_tier = [s for s in sales if wear_tier(s.float_value) == tier]
        in_bucket = [s.price for s in same_tier if float_bucket(s.float_value) == bucket]
        need = self.cfg.min_bucket_sales
        if len(in_bucket) >= need and len(same_tier) >= 2 * need:
            mult = statistics.median(in_bucket) / statistics.median(s.price for s in same_tier)
            mult = min(mult, self.cfg.max_float_multiplier)
            reasons.append(f"float bucket {bucket} x{mult:.2f} from {len(in_bucket)} sales")
            return mult, True
        if bucket == 0:
            reasons.append("top-of-tier float with no premium data: review by hand")
        return 1.0, False

    def _sticker_credit(self, listing: Listing, reasons: list[str]) -> float:
        credit = 0.0
        if listing.market_hash_name.startswith("Souvenir "):
            # Souvenir stickers come with the gun, so its price already includes
            # them; gold autographs have no real market of their own.
            return 0.0
        for st in listing.stickers:
            if st.price is None or st.wear > 0:
                continue
            if st.listings is not None and st.listings < MIN_STICKER_LISTINGS:
                continue  # one or two asking prices are not a market price
            frac = 0.0
            for min_price, tier_frac in self.cfg.sticker_credit_tiers:
                if st.price >= min_price:
                    frac = tier_frac
            credit += st.price * frac
        if credit > 0:
            reasons.append(f"sticker credit ${credit:.2f}")
        return credit

    def _pattern(self, listing: Listing) -> tuple[float, str | None]:
        if listing.paint_seed is None:
            return 1.0, None
        for rule in self.patterns:
            if rule.market_hash_name == listing.market_hash_name and listing.paint_seed in rule.seeds:
                return rule.multiplier, rule.note
        return 1.0, None

    # ---- main entry ----------------------------------------------------

    def value(self, listing: Listing) -> Valuation | None:
        reasons: list[str] = []
        cfg = self.cfg
        key = listing.price_key
        confidence = "high"

        own_14 = [s.price for s in self._recent_own(key, 14)]
        own_30 = [s.price for s in self._recent_own(key, 30)]
        st = self.stats.get(listing.market_hash_name)

        weekly_vol = cfg.default_weekly_vol
        volume_7d = 0

        if len(own_14) >= cfg.min_sales_7d:
            base = statistics.median(own_14)
            if len(own_30) >= cfg.min_sales_7d:
                base = min(base, statistics.median(own_30))
            volume_7d = len(self._recent_own(key, 7))
            reasons.append(f"own CSFloat sales: {len(own_14)} in 14d")
            if len(own_14) >= 4:
                spread = statistics.pstdev(own_14) / base if base else 0
                # Sale dispersion includes attribute differences, so it overstates
                # time volatility; halve it and keep the default as a floor.
                weekly_vol = max(weekly_vol, spread / 2)
        elif st and (st.median_7d or st.median_30d) and listing.variant is None:
            meds = [m for m in (st.median_7d, st.median_30d) if m]
            base = min(meds) / self.ratio(st.source)
            volume_7d = st.volume_7d
            reasons.append(f"{st.source} median ${min(meds):.2f} ({st.volume_7d} sales/7d)")
            if st.median_7d and st.median_30d:
                weekly_vol = max(weekly_vol, abs(st.median_7d / st.median_30d - 1))
        elif listing.venue_estimate:
            base = listing.venue_estimate
            confidence = "low"
            reasons.append(f"only the venue's own estimate (${base:.2f})")
        else:
            # A Doppler-type skin with no phase-specific price: the name's median
            # mixes every phase (an Emerald sale can be 10x a Phase 1), so it
            # says nothing about this copy. Skip it rather than guess.
            return None

        if volume_7d < cfg.min_sales_7d:
            confidence = "low"
            reasons.append(f"illiquid ({volume_7d} sales/7d)")
        if is_pattern_family(listing.market_hash_name):
            confidence = "low"
            reasons.append("pattern-driven skin: the name's price says little about this copy")

        float_mult, learned = self._float_multiplier(listing, reasons)
        sticker = self._sticker_credit(listing, reasons)
        pattern_mult, pattern_note = self._pattern(listing)
        if pattern_note:
            reasons.append(f"pattern: {pattern_note}")
            confidence = "low"  # patterns are always reviewed by hand

        fair = base * float_mult * pattern_mult + sticker
        if sticker > 0.1 * fair and confidence == "high":
            confidence = "medium"
        if float_mult != 1.0 and not learned and confidence == "high":
            confidence = "medium"

        return Valuation(
            fair_value=fair,
            base_value=base,
            float_multiplier=float_mult,
            sticker_credit=sticker,
            pattern_note=pattern_note,
            pattern_multiplier=pattern_mult,
            weekly_vol=weekly_vol,
            volume_7d=volume_7d,
            confidence=confidence,
            reasons=reasons,
        )


def hold_risk_charge(value: float, cfg: PricingConfig, weekly_vol: float) -> float:
    """Dollar cost charged for holding the item through trade protection.

    One standard deviation of price movement over the hold, plus expected
    drift if the market is falling.
    """
    weeks = cfg.hold_days / 7.0
    vol_part = cfg.risk_z * weekly_vol * math.sqrt(weeks)
    drift_part = max(0.0, -cfg.weekly_drift) * weeks
    return value * (vol_part + drift_part)

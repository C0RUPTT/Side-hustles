"""Hard limits that every buy (paper or real) must pass."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from .config import RiskConfig
from .ledger import Ledger, utcnow
from .models import Opportunity
from .updates import paused_until


@dataclass
class RiskDecision:
    ok: bool
    reason: str = ""


def kill_switch_on(cfg: RiskConfig) -> bool:
    return Path(cfg.kill_switch_file).exists()


class RiskManager:
    def __init__(self, cfg: RiskConfig, ledger: Ledger, paper: bool, scale: float = 1.0):
        """scale < 1 shrinks the caps (used when auto-buy is first switched on)."""
        self.cfg = cfg
        self.ledger = ledger
        self.paper = paper
        self.scale = scale

    def _open_positions(self) -> list:
        if self.paper:
            return list(self.ledger.paper_trades("open"))
        return [t for t in self.ledger.trades() if t["status"] in ("held", "listed")]

    def check(self, opp: Opportunity, cost: float) -> RiskDecision:
        c, s = self.cfg, self.scale
        if kill_switch_on(c):
            return RiskDecision(False, "kill switch is on")
        until = paused_until(self.ledger)
        if until:
            return RiskDecision(False, f"paused after update/shock until {until:%Y-%m-%d %H:%M} UTC")
        if opp.listing.price > c.max_price_per_item * s:
            return RiskDecision(False, "over per-item price cap")
        day_ago = utcnow() - timedelta(days=1)
        if self.ledger.spend_since(day_ago, include_paper=self.paper) + cost > c.max_daily_spend * s:
            return RiskDecision(False, "daily spend cap reached")
        if not self.paper and self.ledger.realized_since(day_ago) <= -c.daily_loss_stop:
            return RiskDecision(False, "daily loss stop hit")
        positions = self._open_positions()
        exposure = sum(p["cost"] for p in positions)
        if exposure + cost > min(c.max_open_exposure, c.bankroll) * s:
            return RiskDecision(False, "open exposure cap reached (money tied up in holds)")
        same = sum(1 for p in positions if p["price_key"] == opp.listing.price_key)
        if same >= c.max_units_per_item:
            return RiskDecision(False, "already holding enough of this item")
        return RiskDecision(True)

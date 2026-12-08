"""The main loop: collect data, find deals, paper trade, alert, and (only once
proven) auto-buy."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from .config import Config
from .digest import build_digest, digest_due, mark_sent
from .evaluator import evaluate
from .fees import buy_cost
from .gate import evaluate_gate
from .ledger import Ledger
from .models import Opportunity
from .notify import Notifier, format_opportunity
from .paper import check_bid_fills, paper_snipe, place_paper_bids, resolve_paper
from .pricing import PriceBook, load_patterns
from .risk import RiskManager
from .updates import UpdateWatcher, detect_shock, set_pause
from .venues.csfloat import CSFloat
from .venues.skinport import Skinport

log = logging.getLogger(__name__)

# Live results must reach at least this share of the paper margin, or auto-buy
# steps back down to alerts.
LIVE_VS_PAPER_FLOOR = 0.5
LIVE_TRADES_TO_SCALE_UP = 20


@dataclass
class AutoStatus:
    allowed: bool
    scale: float
    reason: str


class Bot:
    def __init__(self, cfg: Config, ledger: Ledger | None = None, csfloat: CSFloat | None = None,
                 skinport: Skinport | None = None, notifier: Notifier | None = None,
                 watcher: UpdateWatcher | None = None):
        self.cfg = cfg
        self.ledger = ledger or Ledger(cfg.db_path)
        self._csfloat = csfloat
        self.skinport = skinport or Skinport(cfg.currency)
        self.notifier = notifier or Notifier(cfg.discord_webhook)
        self.watcher = watcher or UpdateWatcher(self.ledger, cfg.risk.update_pause_hours)
        self.patterns = load_patterns(cfg.patterns_file)
        self.book = self.build_book()

    @property
    def csfloat(self) -> CSFloat:
        if self._csfloat is None:
            self._csfloat = CSFloat(self.cfg.csfloat_api_key)
        return self._csfloat

    def build_book(self) -> PriceBook:
        return PriceBook(self.cfg.pricing, stats=self.ledger.load_stats(), own_sales=self.ledger.load_sales(),
                         patterns=self.patterns)

    # ---- data collection -----------------------------------------------

    def refresh_refs(self) -> int:
        n = self.ledger.save_stats(self.skinport.sales_history())
        self.book = self.build_book()
        return n

    def watchlist(self, limit: int = 300) -> list[str]:
        """Liquid items in our price range, most traded first."""
        s = self.cfg.scan
        items = [
            st for st in self.ledger.load_stats().values()
            if st.median_7d and s.min_price <= st.median_7d <= s.max_price
            and st.volume_7d >= self.cfg.pricing.min_sales_7d
        ]
        items.sort(key=lambda st: st.volume_7d, reverse=True)
        return [st.market_hash_name for st in items[:limit]]

    def collect_sales(self, batch: int = 10) -> int:
        """Log CSFloat sales for the next `batch` watchlist items (rotating)."""
        names = self.watchlist()
        if not names:
            return 0
        cursor = int(self.ledger.get("sales_cursor", "0")) % len(names)
        chunk = (names + names)[cursor:cursor + min(batch, len(names))]
        self.ledger.set("sales_cursor", str((cursor + len(chunk)) % len(names)))
        added = 0
        for name in chunk:
            try:
                sales = self.csfloat.sales(name)
            except Exception as e:
                log.warning("sales fetch failed for %s: %s", name, e)
                continue
            added += self.ledger.save_sales(sales)
            check_bid_fills(self.ledger, self.cfg, [s for _, s in sales])
        self.book = self.build_book()
        return added

    def refresh_paper_bids(self) -> int:
        return len(place_paper_bids(self.ledger, self.book, self.cfg, self.watchlist(100)))

    # ---- safety ----------------------------------------------------------

    def check_updates(self) -> None:
        for check in (self.watcher.check_build, self.watcher.check_news):
            try:
                msg = check()
            except Exception as e:
                log.warning("update check failed: %s", e)
                continue
            if msg:
                self.notifier.send(f"⚠️ {msg}")

    def check_shock(self) -> None:
        shock, frac = detect_shock(self.ledger)
        if shock:
            set_pause(self.ledger, self.cfg.risk.update_pause_hours, f"market shock: {frac:.0%} of items moved >15%")
            self.ledger.log_event("update", f"market shock {frac:.0%}")
            self.notifier.send(f"⚠️ Market shock: {frac:.0%} of tracked items moved >15% in a day. Buying paused.")

    def auto_status(self) -> AutoStatus:
        if self.cfg.auto_buy.mode != "auto":
            return AutoStatus(False, 0, f"mode is {self.cfg.auto_buy.mode}")
        gate = evaluate_gate(self.ledger, self.cfg.gate)
        if not gate.passed:
            return AutoStatus(False, 0, "proof gate not passed (run `skinbot gate`)")
        live = [t for t in self.ledger.trades("sold") if t["mode"] == "auto"]
        if len(live) < LIVE_TRADES_TO_SCALE_UP:
            return AutoStatus(True, self.cfg.auto_buy.stage_fraction, f"stage-in ({len(live)} live sales so far)")
        live_margin = sum(t["profit"] for t in live) / sum(t["cost"] for t in live)
        if live_margin < LIVE_VS_PAPER_FLOOR * gate.stats["avg_margin"]:
            return AutoStatus(False, 0, f"live margin {live_margin:.1%} is under half the paper margin: back to alerts")
        return AutoStatus(True, 1.0, "full caps")

    # ---- finding and acting on deals -------------------------------------

    def scan_once(self, auto: AutoStatus | None = None) -> list[Opportunity]:
        s = self.cfg.scan
        found = []
        for listing, raw in self.csfloat.newest_listings(s.min_price, s.max_price):
            if not self.ledger.save_listing(listing, raw):
                continue  # already seen
            opp = evaluate(listing, self.book, self.cfg)
            if opp is None or not opp.flagged:
                continue
            self.ledger.save_opportunity(opp)
            found.append(opp)
            if auto is None:
                auto = self.auto_status()  # computed once per scan, only when needed
            self.act(opp, auto)
        return found

    def act(self, opp: Opportunity, auto: AutoStatus) -> None:
        cfg = self.cfg
        cost = buy_cost(opp.listing.price, cfg.fees[opp.listing.venue])
        mode = cfg.auto_buy.mode

        if mode == "auto" and auto.allowed and self._auto_eligible(opp):
            decision = RiskManager(cfg.risk, self.ledger, paper=False, scale=auto.scale).check(opp, cost)
            if decision.ok:
                try:
                    self.csfloat.buy(opp.listing.listing_id, opp.listing.price)
                except Exception as e:
                    self.notifier.send(f"❌ Auto-buy failed for {opp.listing.market_hash_name}: {e}")
                else:
                    self.ledger.record_buy(opp.listing.venue, opp.listing.listing_id, opp.listing.market_hash_name,
                                           opp.listing.price_key, opp.listing.price, cost,
                                           hold_days=7, mode="auto")
                    self.notifier.send("✅ BOUGHT\n" + format_opportunity(opp, "auto"))
                return
            log.info("auto-buy blocked: %s", decision.reason)

        if mode in ("alert", "auto"):
            prefix = "🔎 CHECK BY HAND\n" if opp.valuation.confidence == "low" else ""
            self.notifier.send(prefix + format_opportunity(opp, mode))
        # Low-confidence prices are guesses: never let them into the paper proof.
        if opp.valuation.confidence == "low":
            return
        decision = RiskManager(cfg.risk, self.ledger, paper=True).check(opp, cost)
        if decision.ok:
            paper_snipe(opp, self.ledger, cfg, self.csfloat.listing_active)

    def _auto_eligible(self, opp: Opportunity) -> bool:
        return (
            opp.valuation.confidence == "high"
            and opp.valuation.pattern_note is None
            and opp.listing.price <= self.cfg.auto_buy.max_auto_price
        )

    def maybe_send_digest(self) -> None:
        hour = self.cfg.digest_hour
        if hour >= 0 and digest_due(self.ledger, hour):
            self.notifier.send(build_digest(self.ledger, self.cfg))
            mark_sent(self.ledger)

    # ---- main loop -------------------------------------------------------

    def run(self) -> None:
        cfg = self.cfg
        timers = {"refs": 0.0, "sales": 0.0, "updates": 0.0, "resolve": 0.0, "bids": 0.0, "digest": 0.0}
        every = {"refs": 1800, "sales": 120, "updates": 300, "resolve": 3600, "bids": 3600, "digest": 60}
        self.notifier.send(f"skinbot started in {cfg.auto_buy.mode} mode")
        while True:
            now = time.monotonic()
            jobs = {
                "refs": lambda: (self.refresh_refs(), self.check_shock()),
                "updates": self.check_updates,
                "sales": self.collect_sales,
                "bids": self.refresh_paper_bids,
                "resolve": lambda: resolve_paper(self.ledger, self.book, cfg),
                "digest": self.maybe_send_digest,
            }
            for name, job in jobs.items():
                if now - timers[name] >= every[name]:
                    timers[name] = now
                    try:
                        job()
                    except Exception as e:
                        log.exception("%s job failed: %s", name, e)
            try:
                self.scan_once()
            except Exception as e:
                log.exception("scan failed: %s", e)
            time.sleep(cfg.scan.poll_seconds)

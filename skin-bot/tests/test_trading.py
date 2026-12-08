from datetime import timedelta
from pathlib import Path

import pytest

from skinbot.engine import Bot
from skinbot.evaluator import evaluate
from skinbot.gate import evaluate_gate
from skinbot.ledger import iso, utcnow
from skinbot.models import Listing
from skinbot.paper import check_bid_fills, paper_snipe, place_paper_bids, resolve_paper
from skinbot.pricing import PriceBook
from skinbot.risk import RiskManager
from skinbot.updates import detect_shock, paused_until, set_pause
from skinbot.venues.csfloat import parse_listing
from skinbot.venues.skinport import parse_history

from conftest import load, sales, stats

NAME = "AK-47 | Redline (Field-Tested)"


def make_opp(cfg, price=20.0, lid="1", name=NAME):
    b = PriceBook(cfg.pricing, stats={name: stats(name=name)})
    return evaluate(Listing(venue="csfloat", listing_id=lid, market_hash_name=name, price=price), b, cfg), b


# ---- paper trading ----------------------------------------------------------


def test_paper_snipe_open_and_missed(cfg, ledger):
    opp, _ = make_opp(cfg)
    paper_snipe(opp, ledger, cfg, still_active=lambda _id: True, sleep=lambda s: None)
    paper_snipe(opp, ledger, cfg, still_active=lambda _id: False, sleep=lambda s: None)
    assert [t["status"] for t in ledger.paper_trades()] == ["open", "missed"]


def test_resolve_waits_for_hold_then_books_profit(cfg, ledger):
    opp, book = make_opp(cfg)
    paper_snipe(opp, ledger, cfg, still_active=lambda _id: True, sleep=lambda s: None)
    assert resolve_paper(ledger, book, cfg) == []  # hold not over
    closed = resolve_paper(ledger, book, cfg, now=utcnow() + timedelta(days=cfg.pricing.hold_days + 1))
    assert len(closed) == 1 and closed[0][1] > 0
    # Realised profit has no risk charge, so it beats the expected profit if prices held.
    t = ledger.paper_trades("closed")[0]
    assert t["realized_profit"] > t["expected_profit"]


def test_resolve_books_loss_when_price_falls(cfg, ledger):
    opp, _ = make_opp(cfg)
    paper_snipe(opp, ledger, cfg, still_active=lambda _id: True, sleep=lambda s: None)
    crashed = PriceBook(cfg.pricing, stats={NAME: stats(m7=15.0, m30=16.0)})
    closed = resolve_paper(ledger, crashed, cfg, now=utcnow() + timedelta(days=30))
    assert closed[0][1] < 0


def test_paper_bids_fill_only_on_real_sales_below_bid(cfg, ledger):
    b = PriceBook(cfg.pricing, stats={NAME: stats()})
    bids = place_paper_bids(ledger, b, cfg, [NAME, "Unknown Item"])
    assert list(bids) == [NAME]
    bid = bids[NAME]["bid"]
    later = utcnow() + timedelta(minutes=5)
    above = sales(NAME, [bid + 1], now=later + timedelta(days=1))
    assert check_bid_fills(ledger, cfg, above) == 0
    before = sales(NAME, [bid - 1], days_ago=2)
    assert check_bid_fills(ledger, cfg, before) == 0
    below = sales(NAME, [bid - 1], now=later + timedelta(days=1))
    assert check_bid_fills(ledger, cfg, below) == 1
    t = ledger.paper_trades()[0]
    assert t["kind"] == "bid" and t["buy_price"] == bid


# ---- proof gate -------------------------------------------------------------


def seed_closed(ledger, cfg, n, profit_fn, days=50, with_update=True):
    opp, _ = make_opp(cfg)
    start = utcnow() - timedelta(days=days)
    for i in range(n):
        at = start + timedelta(hours=i * days * 24 / n)
        tid = ledger.open_paper(opp, 20.0, at=at)
        ledger.close_paper(tid, 25.0, profit_fn(i), at=at + timedelta(days=8))
    if with_update:
        ledger.log_event("update", "test build", at=start + timedelta(days=10))


def test_gate_passes_on_steady_profits(cfg, ledger):
    seed_closed(ledger, cfg, 120, lambda i: 1.5 if i % 4 else -1.0)
    r = evaluate_gate(ledger, cfg.gate)
    assert r.passed, r.render()


def test_gate_fails_when_profit_comes_from_a_few_lucky_trades(cfg, ledger):
    seed_closed(ledger, cfg, 120, lambda i: 60.0 if i < 6 else -0.3)
    r = evaluate_gate(ledger, cfg.gate)
    assert not r.passed
    assert any(name.startswith("not carried") and not ok for name, ok, _ in r.checks)


def test_gate_requires_update_event_and_history(cfg, ledger):
    seed_closed(ledger, cfg, 120, lambda i: 1.5, with_update=False, days=10)
    r = evaluate_gate(ledger, cfg.gate)
    failed = {name for name, ok, _ in r.checks if not ok}
    assert {"survived a CS2 update", "days of history"} <= failed


def test_gate_fails_if_snipes_are_unwinnable(cfg, ledger):
    seed_closed(ledger, cfg, 120, lambda i: 1.5)
    opp, _ = make_opp(cfg)
    for _ in range(400):
        ledger.open_paper(opp, 20.0, status="missed")
    assert not evaluate_gate(ledger, cfg.gate).passed


# ---- risk -------------------------------------------------------------------


def test_risk_kill_switch_pause_and_caps(cfg, ledger):
    opp, _ = make_opp(cfg)
    rm = RiskManager(cfg.risk, ledger, paper=True)
    assert rm.check(opp, 20.0).ok
    Path(cfg.risk.kill_switch_file).write_text("x")
    assert "kill switch" in rm.check(opp, 20.0).reason
    Path(cfg.risk.kill_switch_file).unlink()
    set_pause(ledger, 1, "test")
    assert paused_until(ledger) is not None
    assert "paused" in rm.check(opp, 20.0).reason
    ledger.set("paused_until", "")
    for _ in range(cfg.risk.max_units_per_item):
        ledger.open_paper(opp, 20.0)
    assert "enough of this item" in rm.check(opp, 20.0).reason
    cfg.risk.max_daily_spend = 30
    assert "daily spend" in rm.check(opp, 20.0).reason


def test_shock_detection(cfg, ledger):
    from skinbot.models import SaleStats

    names = [f"item {i}" for i in range(60)]
    ledger.save_stats(SaleStats(n, "skinport", median_7d=10.0) for n in names)
    old = iso(utcnow() - timedelta(days=1))
    ledger.db.execute("UPDATE ref_history SET taken_at=?", (old,))
    ledger.save_stats(SaleStats(n, "skinport", median_7d=(7.0 if i < 20 else 10.0)) for i, n in enumerate(names))
    shock, frac = detect_shock(ledger)
    assert shock and frac == pytest.approx(20 / 60)


# ---- parsers ----------------------------------------------------------------


def test_parse_csfloat_listing():
    rows = load("csfloat_listings.json")["data"]
    l = parse_listing(rows[0])
    assert l.price == 21.50 and l.float_value == 0.1523 and l.paint_seed == 455
    assert l.venue_estimate == 25.50
    assert [s.price for s in l.stickers] == [12.0, 50.0]
    assert l.url.endswith("812345678901234567")
    assert parse_listing(rows[1]).is_auction
    assert parse_listing(rows[2]) is None


def test_parse_skinport_history():
    out = parse_history(load("skinport_history.json"))
    assert out[0].median_7d == 28.4 and out[0].volume_7d == 140 and out[0].median_30d == 29.0
    assert out[1].median_7d is None


# ---- engine -----------------------------------------------------------------


class FakeCSFloat:
    def __init__(self, listings):
        self.listings = listings
        self.bought = []

    def newest_listings(self, lo, hi, limit=50):
        return [(l, {}) for l in self.listings]

    def listing_active(self, lid):
        return True

    def sales(self, name):
        return []

    def buy(self, lid, price):
        self.bought.append(lid)


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send(self, text):
        self.sent.append(text)


def make_bot(cfg, ledger, mode):
    cfg.auto_buy.mode = mode
    ledger.save_stats([stats()])
    listings = [Listing("csfloat", "a", NAME, 20.0), Listing("csfloat", "b", NAME, 27.0)]
    fake = FakeCSFloat(listings)
    bot = Bot(cfg, ledger=ledger, csfloat=fake, skinport=object(), notifier=FakeNotifier(), watcher=object())
    return bot, fake


def test_engine_paper_mode_records_without_alerting(cfg, ledger):
    bot, fake = make_bot(cfg, ledger, "paper")
    found = bot.scan_once()
    assert [o.listing.listing_id for o in found] == ["a"]
    assert len(ledger.paper_trades("open")) == 1
    assert fake.bought == [] and bot.notifier.sent == []
    assert bot.scan_once() == []  # already seen listings are skipped


def test_engine_auto_mode_refuses_without_gate(cfg, ledger):
    bot, fake = make_bot(cfg, ledger, "auto")
    bot.scan_once()
    assert fake.bought == []
    assert bot.notifier.sent  # falls back to alerting
    assert len(ledger.paper_trades()) == 1


def test_engine_auto_mode_buys_after_gate(cfg, ledger, monkeypatch):
    from skinbot import engine

    class Passed:
        passed = True
        stats = {"avg_margin": 0.1}

    monkeypatch.setattr(engine, "evaluate_gate", lambda *a: Passed())
    bot, fake = make_bot(cfg, ledger, "auto")
    bot.scan_once()
    assert fake.bought == ["a"]
    t = ledger.trades()[0]
    assert t["mode"] == "auto" and t["status"] == "held"


def test_engine_auto_mode_demotes_when_live_underperforms(cfg, ledger, monkeypatch):
    from skinbot import engine

    class Passed:
        passed = True
        stats = {"avg_margin": 0.1}

    monkeypatch.setattr(engine, "evaluate_gate", lambda *a: Passed())
    bot, _ = make_bot(cfg, ledger, "auto")
    for i in range(engine.LIVE_TRADES_TO_SCALE_UP):
        tid = ledger.record_buy("csfloat", str(i), NAME, NAME, 20.0, 20.0, mode="auto")
        ledger.record_sale(tid, "csfloat", 20.0, 20.2)  # 1% live margin vs 10% paper
    status = bot.auto_status()
    assert not status.allowed and "back to alerts" in status.reason


# ---- real CSFloat format (captured 2026-12-08) and seller filters -----------


def test_parse_real_csfloat_listing():
    l = parse_listing(load("csfloat_real_listing.json")["data"][0])
    assert l.price == 38.0 and l.venue_estimate == 36.91
    assert [(s.wear, s.price) for s in l.stickers] == [(0.91, 0.04), (0.0, 0.01)]
    assert l.seller_online is True and l.seller_away is False
    assert l.seller_trades == 194 and l.seller_failed_trades == 0
    assert l.seller_median_trade_minutes == pytest.approx(379 / 60)


@pytest.mark.parametrize("kw,expect", [
    ({}, None),
    ({"seller_away": True}, "away"),
    ({"seller_online": False}, "offline"),
    ({"seller_trades": 100, "seller_failed_trades": 10}, "fails"),
    ({"seller_median_trade_minutes": 600}, "slow"),
])
def test_seller_filter(cfg, kw, expect):
    b = PriceBook(cfg.pricing, stats={NAME: stats()})
    l = Listing(venue="csfloat", listing_id="1", market_hash_name=NAME, price=20.0, **kw)
    opp = evaluate(l, b, cfg)
    if expect is None:
        assert opp.flagged
    else:
        assert not opp.flagged and any(expect in r for r in opp.reasons)


# ---- low-confidence deals stay out of the paper proof ------------------------


def test_illiquid_listing_is_not_flagged(cfg):
    b = PriceBook(cfg.pricing, stats={NAME: stats(vol=1)})
    opp = evaluate(Listing("csfloat", "1", NAME, 10.0), b, cfg)
    assert not opp.flagged


def test_pattern_family_alerts_but_is_not_paper_traded(cfg, ledger):
    name = "MAC-10 | Case Hardened (Minimal Wear)"
    cfg.auto_buy.mode = "alert"
    ledger.save_stats([stats(name=name, m7=40.0, m30=40.0)])
    fake = FakeCSFloat([Listing("csfloat", "mac", name, 25.0)])
    bot = Bot(cfg, ledger=ledger, csfloat=fake, skinport=object(), notifier=FakeNotifier(), watcher=object())
    found = bot.scan_once()
    assert found and found[0].valuation.confidence == "low"
    assert "CHECK BY HAND" in bot.notifier.sent[0]
    assert ledger.paper_trades() == []


def test_void_paper_excludes_from_gate(cfg, ledger, tmp_path, monkeypatch):
    from skinbot.cli import main

    opp, _ = make_opp(cfg)
    ledger.open_paper(opp, 20.0, status="missed")
    monkeypatch.chdir(tmp_path)
    cfg_file = tmp_path / "c.toml"
    cfg_file.write_text(f'db_path = "{cfg.db_path}"\n')
    main(["-c", str(cfg_file), "void-paper", "1"])
    assert ledger.paper_trades()[0]["status"] == "void"
    assert evaluate_gate(ledger, cfg.gate).stats["miss_rate"] == 0

import pytest

from skinbot.config import Config, VenueFees
from skinbot.evaluator import bid_price, evaluate
from skinbot.fees import break_even_sell_price, max_buy_price, net_proceeds
from skinbot.models import Listing, Sticker, wear_tier
from skinbot.pricing import PatternRule, PriceBook, float_bucket, hold_risk_charge

from conftest import NOW, sales, stats

NAME = "AK-47 | Redline (Field-Tested)"


def listing(price, **kw):
    return Listing(venue="csfloat", listing_id="1", market_hash_name=kw.pop("name", NAME), price=price, **kw)


# ---- fees -------------------------------------------------------------------


def test_csfloat_net_proceeds():
    fees = Config().fees["csfloat"]
    assert net_proceeds(58.0, fees) == pytest.approx(58 * 0.98 * 0.975)


def test_skinport_high_value_tier():
    fees = Config().fees["skinport"]
    assert net_proceeds(100, fees) == pytest.approx(92.0)
    assert net_proceeds(1000, fees) == pytest.approx(940.0)


def test_break_even_round_trips():
    for venue, fees in Config().fees.items():
        price = break_even_sell_price(50.0, fees)
        assert net_proceeds(price, fees) == pytest.approx(50.0), venue


def test_max_buy_price_hits_margin():
    fees = VenueFees(sell_fee=0.02, withdraw_fee=0.025)
    bid = max_buy_price(100.0, fees, VenueFees(sell_fee=0.02), min_margin=0.10)
    assert net_proceeds(100.0, fees) / bid == pytest.approx(1.10)


# ---- wear / buckets ---------------------------------------------------------


def test_wear_tiers_and_buckets():
    assert wear_tier(0.069)[0] == "Factory New"
    assert wear_tier(0.07)[0] == "Minimal Wear"
    assert wear_tier(1.0)[0] == "Battle-Scarred"
    assert float_bucket(0.151) == 0
    assert float_bucket(0.379) == 4


# ---- valuation --------------------------------------------------------------


def book(cfg=None, **kw):
    return PriceBook((cfg or Config()).pricing, now=NOW, **kw)


def test_skinport_reference_converted_to_csfloat_terms():
    b = book(stats={NAME: stats()})
    v = b.value(listing(20))
    # conservative: min(7d, 30d) median, divided by the Skinport premium
    assert v.base_value == pytest.approx(28.4 / 1.094)
    assert v.confidence == "high"


def test_own_sales_take_priority():
    own = sales(NAME, [25.0] * 12)
    v = book(stats={NAME: stats()}, own_sales=own).value(listing(20))
    assert v.base_value == pytest.approx(25.0)
    assert "own CSFloat sales" in v.reasons[0]


def test_illiquid_is_low_confidence():
    v = book(stats={NAME: stats(vol=3)}).value(listing(20))
    assert v.confidence == "low"


def test_float_premium_learned_from_own_sales():
    floats = [0.151, 0.152, 0.153, 0.154, 0.155, 0.156, 0.157, 0.158] + [0.30] * 8 + [0.35] * 8
    prices = [30.0] * 8 + [20.0] * 16
    own = sales(NAME, prices, floats=floats)
    v = book(own_sales=own).value(listing(20, float_value=0.152))
    assert v.float_multiplier == pytest.approx(30 / 20)
    assert v.fair_value == pytest.approx(20 * 1.5)


def test_top_float_without_data_asks_for_review():
    v = book(stats={NAME: stats()}).value(listing(20, float_value=0.151))
    assert v.float_multiplier == 1.0
    assert any("review by hand" in r for r in v.reasons)


def test_sticker_credit_ignores_scraped_and_cheap():
    stickers = [Sticker("good", wear=0.0, price=100.0), Sticker("scraped", wear=0.3, price=1000.0),
                Sticker("cheap", wear=0.0, price=1.0)]
    v = book(stats={NAME: stats()}).value(listing(20, stickers=stickers))
    assert v.sticker_credit == pytest.approx(100 * 0.02)


def test_doppler_phase_is_never_priced_from_the_all_phase_median():
    name = "★ Karambit | Doppler (Factory New)"
    l = listing(500, name=name, paint_index=415)
    assert l.variant == "Ruby"
    assert book(stats={name: stats(name=name, m7=900, m30=950)}).value(l) is None


def test_doppler_phase_priced_from_own_phase_sales():
    name = "★ Karambit | Doppler (Factory New)"
    own = sales(name, [2000.0] * 12, paint_index=415) + sales(name, [800.0] * 12, paint_index=418)
    v = book(own_sales=own).value(listing(500, name=name, paint_index=415))
    assert v.base_value == pytest.approx(2000.0)


def test_pattern_match_is_flagged_for_review():
    rule = PatternRule(NAME, {661}, "blue gem", 3.0)
    v = book(stats={NAME: stats()}, patterns=[rule]).value(listing(20, paint_seed=661))
    assert v.pattern_note == "blue gem" and v.confidence == "low"
    assert v.fair_value == pytest.approx(28.4 / 1.094 * 3.0)


def test_hold_risk_charge_grows_with_falling_market():
    cfg = Config().pricing
    flat = hold_risk_charge(100, cfg, 0.04)
    cfg.weekly_drift = -0.05
    assert hold_risk_charge(100, cfg, 0.04) > flat


# ---- evaluator --------------------------------------------------------------


def test_deal_is_flagged_and_bad_price_is_not():
    cfg = Config()
    b = book(cfg, stats={NAME: stats()})
    good = evaluate(listing(20.0), b, cfg)
    assert good.flagged and good.margin >= cfg.scan.min_margin
    bad = evaluate(listing(25.0), b, cfg)
    assert not bad.flagged


def test_evaluator_picks_best_exit():
    cfg = Config()
    opp = evaluate(listing(20.0), book(cfg, stats={NAME: stats()}), cfg)
    # CSFloat keeps ~95.5% vs Skinport 92% of a 9.4% higher price -> Skinport slightly ahead
    assert opp.sell_venue in ("csfloat", "skinport")
    others = []
    for v in cfg.scan.sell_venues:
        cfg.scan.sell_venues = [v]
        others.append(evaluate(listing(20.0), book(cfg, stats={NAME: stats()}), cfg).net_profit)
    assert opp.net_profit == pytest.approx(max(others))


def test_auction_and_suspicious_listings():
    cfg = Config()
    b = book(cfg, stats={NAME: stats()})
    assert not evaluate(listing(20.0, is_auction=True), b, cfg).flagged
    cheap = evaluate(listing(6.0), b, cfg)
    assert cheap.valuation.confidence == "low"
    assert any("check it by hand" in r for r in cheap.reasons)


def test_bid_price_respects_margin():
    cfg = Config()
    b = book(cfg, stats={NAME: stats()})
    v = b.value(listing(0))
    bid = bid_price(v.fair_value, b, cfg, "csfloat", "csfloat", v.weekly_vol)
    opp = evaluate(listing(round(bid - 0.01, 2)), b, cfg)
    assert opp.margin >= cfg.scan.min_margin - 1e-6


def test_unknown_doppler_index_is_never_phase_blind():
    from skinbot.models import Listing, doppler_variant
    assert doppler_variant("Glock-18 | Gamma Doppler (Factory New)", 1120) == "Phase 1"
    assert doppler_variant("★ Karambit | Doppler (Factory New)", 99999) == "paint 99999"
    assert doppler_variant("AK-47 | Redline (Field-Tested)", 1120) is None


def test_no_sticker_credit_on_souvenirs_or_thin_sticker_prices():
    gold = [Sticker("sdy (Gold)", wear=0.0, price=2500.0)]
    name = "Souvenir Sawed-Off | Sage Spray (Field-Tested)"
    v = book(stats={name: stats(name=name)}).value(listing(5, name=name, stickers=gold))
    assert v.sticker_credit == 0
    thin = [Sticker("rare", wear=0.0, price=2500.0, listings=1)]
    v = book(stats={NAME: stats()}).value(listing(20, stickers=thin))
    assert v.sticker_credit == 0

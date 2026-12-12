from datetime import timedelta

from skinbot.cli import main
from skinbot.ledger import Ledger, iso, utcnow
from skinbot.pricing import PriceBook
from skinbot.selling import plan_sales
from skinbot.updates import UpdateWatcher, parse_build_id, parse_news

from conftest import stats

NAME = "AK-47 | Redline (Field-Tested)"


class FakeHttp:
    def __init__(self, payloads):
        self.payloads = payloads

    def get(self, url, **kw):
        return self.payloads.pop(0)


def build(b):
    return {"data": {"730": {"depots": {"branches": {"public": {"buildid": b}}}}}}


def test_parsers():
    assert parse_build_id(build("123")) == "123"
    assert parse_build_id({}) is None
    assert parse_news({"appnews": {"newsitems": [{"gid": "1"}]}}) == [{"gid": "1"}]


def test_new_build_pauses_and_logs_update(ledger):
    w = UpdateWatcher(ledger, 24, http=FakeHttp([build("1"), build("1"), build("2")]))
    assert w.check_build() is None  # first sighting just records it
    assert w.check_build() is None
    assert "New CS2 build 2" in w.check_build()
    assert len(ledger.events("update")) == 1
    assert ledger.get("paused_until")


def test_sell_plan(cfg, ledger):
    book = PriceBook(cfg.pricing, stats={NAME: stats()})
    tid = ledger.record_buy("csfloat", "1", NAME, NAME, 20.0, 20.0, hold_days=7)
    assert "trade-protected" in plan_sales(ledger, book, cfg)[0].note
    ledger.db.execute("UPDATE trades SET tradable_at=? WHERE id=?", (iso(utcnow() - timedelta(hours=1)), tid))
    s = plan_sales(ledger, book, cfg)[0]
    assert s.profit > 0 and s.venue in ("csfloat", "skinport")
    # Long-stuck item at a loss: allowed below break-even with a note.
    ledger.db.execute("UPDATE trades SET cost=40, tradable_at=? WHERE id=?",
                      (iso(utcnow() - timedelta(days=20)), tid))
    s = plan_sales(ledger, book, cfg)[0]
    assert "stuck" in s.note and s.profit < 0


def test_cli_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["init"])
    assert (tmp_path / "config.toml").exists()
    Ledger("skinbot.db").save_stats([stats()])
    main(["value", NAME, "20"])
    assert "DEAL" in capsys.readouterr().out
    main(["record-buy", NAME, "20"])
    main(["record-sale", "1", "27"])
    main(["report"])
    out = capsys.readouterr().out
    assert "sold 1" in out
    main(["gate"])
    assert "NOT PASSED" in capsys.readouterr().out
    main(["kill", "on"])
    assert (tmp_path / "KILL").exists()
    main(["kill", "off"])
    assert not (tmp_path / "KILL").exists()


def test_cli_deals(tmp_path, monkeypatch, capsys, cfg):
    from skinbot.evaluator import evaluate
    from skinbot.models import Listing

    monkeypatch.chdir(tmp_path)
    main(["deals"])
    assert "no deals" in capsys.readouterr().out
    led = Ledger("skinbot.db")
    book = PriceBook(cfg.pricing, stats={NAME: stats()})
    opp = evaluate(Listing("csfloat", "42", NAME, 20.0, url="https://csfloat.com/item/42"), book, cfg)
    led.save_opportunity(opp)
    led.open_paper(opp, 20.3)
    main(["deals"])
    out = capsys.readouterr().out
    assert NAME in out and "paper-bought" in out and "item/42" in out


def test_digest_content_and_schedule(cfg, ledger):
    from datetime import datetime, timezone

    from skinbot.digest import build_digest, digest_due, mark_sent
    from skinbot.evaluator import evaluate
    from skinbot.models import Listing

    book = PriceBook(cfg.pricing, stats={NAME: stats()})
    opp = evaluate(Listing("csfloat", "1", NAME, 20.0), book, cfg)
    ledger.save_opportunity(opp)
    ledger.open_paper(opp, 20.3)
    ledger.open_paper(opp, 20.3, status="missed")
    text = build_digest(ledger, cfg)
    assert "1 deal(s) flagged, 1 paper-bought, 1 gone" in text
    assert "trades 0/100" in text and "update survived no" in text

    morning = datetime(2026, 12, 8, 8, tzinfo=timezone.utc)
    evening = datetime(2026, 12, 8, 21, 5, tzinfo=timezone.utc)
    assert not digest_due(ledger, 21, morning)
    assert digest_due(ledger, 21, evening)
    mark_sent(ledger, evening)
    assert not digest_due(ledger, 21, evening)
    assert digest_due(ledger, 21, datetime(2026, 12, 9, 22, tzinfo=timezone.utc))


def test_esports_news_does_not_pause_but_economy_news_does():
    from skinbot.updates import is_economy_relevant

    assert not is_economy_relevant("The PGL Singapore Major Grand Finals")
    assert not is_economy_relevant("Major Pick'em is live")
    assert is_economy_relevant("Release Notes for 12/11/2026")
    assert is_economy_relevant("Major sticker capsule now available")
    assert is_economy_relevant("Introducing the Armory")

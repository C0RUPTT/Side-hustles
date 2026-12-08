import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from skinbot.config import Config
from skinbot.ledger import Ledger, iso
from skinbot.models import SaleRecord, SaleStats

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def load(name):
    return json.loads((FIX / name).read_text())


@pytest.fixture
def cfg(tmp_path):
    c = Config()
    c.db_path = str(tmp_path / "test.db")
    c.risk.kill_switch_file = str(tmp_path / "KILL")
    c.scan.reaction_delay_seconds = 0
    return c


@pytest.fixture
def ledger(cfg):
    led = Ledger(cfg.db_path)
    yield led
    led.close()


def stats(name="AK-47 | Redline (Field-Tested)", m7=28.4, m30=29.0, vol=140):
    return SaleStats(market_hash_name=name, source="skinport", median_7d=m7, median_30d=m30, volume_7d=vol)


def sales(name, prices, floats=None, days_ago=1.0, paint_index=None, now=NOW):
    out = []
    for i, p in enumerate(prices):
        out.append(SaleRecord(venue="csfloat", market_hash_name=name, price=p,
                              sold_at=iso(now - timedelta(days=days_ago, minutes=i)),
                              float_value=floats[i] if floats else None, paint_index=paint_index))
    return out

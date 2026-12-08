"""SQLite storage: market data we collect, paper trades, real trades, events.

The listings and sales we log are the bot's own pricing dataset; the longer it
runs, the better its attribute-aware prices get.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from .models import Listing, Opportunity, SaleRecord, SaleStats

SCHEMA = """
CREATE TABLE IF NOT EXISTS ref_stats (
    market_hash_name TEXT PRIMARY KEY,
    source TEXT, median_7d REAL, median_30d REAL, min_7d REAL, max_7d REAL,
    volume_7d INTEGER, volume_30d INTEGER, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS ref_history (
    market_hash_name TEXT, median_7d REAL, taken_at TEXT
);
CREATE INDEX IF NOT EXISTS ref_history_name ON ref_history(market_hash_name, taken_at);
CREATE TABLE IF NOT EXISTS sales (
    venue TEXT, sale_id TEXT, market_hash_name TEXT, price REAL, sold_at TEXT,
    float_value REAL, paint_index INTEGER, paint_seed INTEGER,
    PRIMARY KEY (venue, sale_id)
);
CREATE INDEX IF NOT EXISTS sales_name ON sales(market_hash_name, sold_at);
CREATE TABLE IF NOT EXISTS listings_seen (
    venue TEXT, listing_id TEXT, market_hash_name TEXT, price REAL,
    float_value REAL, paint_seed INTEGER, paint_index INTEGER,
    created_at TEXT, seen_at TEXT, raw TEXT,
    PRIMARY KEY (venue, listing_id)
);
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venue TEXT, listing_id TEXT, market_hash_name TEXT, price REAL,
    fair_value REAL, sell_venue TEXT, net_profit REAL, margin REAL,
    confidence TEXT, flagged INTEGER, reasons TEXT, url TEXT, seen_at TEXT
);
CREATE TABLE IF NOT EXISTS paper_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT,               -- snipe | bid
    venue TEXT, listing_id TEXT, market_hash_name TEXT, price_key TEXT,
    paint_index INTEGER, buy_price REAL, cost REAL, fair_value REAL, base_value REAL,
    sell_venue TEXT, expected_profit REAL, confidence TEXT,
    status TEXT,             -- open | missed | closed
    opened_at TEXT, closed_at TEXT, exit_price REAL, realized_profit REAL
);
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venue TEXT, listing_id TEXT, market_hash_name TEXT, price_key TEXT,
    buy_price REAL, cost REAL, bought_at TEXT, tradable_at TEXT,
    status TEXT,             -- held | listed | sold
    sell_venue TEXT, list_price REAL, sold_price REAL, sold_at TEXT,
    net_proceeds REAL, profit REAL, mode TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, detail TEXT, at TEXT
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
"""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


class Ledger:
    def __init__(self, path: str = "skinbot.db"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    # ---- key/value state ----------------------------------------------

    def get(self, key: str, default: str | None = None) -> str | None:
        row = self.db.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO kv(key, value) VALUES (?, ?)", (key, value))
        self.db.commit()

    # ---- reference prices ---------------------------------------------

    def save_stats(self, stats: Iterable[SaleStats]) -> int:
        now = iso(utcnow())
        n = 0
        for s in stats:
            self.db.execute(
                "INSERT OR REPLACE INTO ref_stats VALUES (?,?,?,?,?,?,?,?,?)",
                (s.market_hash_name, s.source, s.median_7d, s.median_30d, s.min_7d, s.max_7d,
                 s.volume_7d, s.volume_30d, s.updated_at or now),
            )
            if s.median_7d:
                self.db.execute("INSERT INTO ref_history VALUES (?,?,?)", (s.market_hash_name, s.median_7d, now))
            n += 1
        self.db.commit()
        return n

    def load_stats(self) -> dict[str, SaleStats]:
        out = {}
        for r in self.db.execute("SELECT * FROM ref_stats"):
            out[r["market_hash_name"]] = SaleStats(**dict(r))
        return out

    def ref_history_pairs(self, older_than: datetime, newer_than: datetime) -> list[tuple[str, float, float]]:
        """For each item: (name, median at latest snapshot before older_than, latest median)."""
        rows = self.db.execute(
            """
            WITH old AS (
              SELECT market_hash_name, median_7d, MAX(taken_at) FROM ref_history
              WHERE taken_at <= ? GROUP BY market_hash_name
            ), new AS (
              SELECT market_hash_name, median_7d, MAX(taken_at) FROM ref_history
              WHERE taken_at >= ? GROUP BY market_hash_name
            )
            SELECT old.market_hash_name AS name, old.median_7d AS old_m, new.median_7d AS new_m
            FROM old JOIN new USING (market_hash_name)
            """,
            (iso(older_than), iso(newer_than)),
        ).fetchall()
        return [(r["name"], r["old_m"], r["new_m"]) for r in rows]

    # ---- sales & listings ---------------------------------------------

    def save_sales(self, sales: Iterable[tuple[str, SaleRecord]]) -> int:
        n = 0
        for sale_id, s in sales:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO sales VALUES (?,?,?,?,?,?,?,?)",
                (s.venue, sale_id, s.market_hash_name, s.price, s.sold_at, s.float_value, s.paint_index, s.paint_seed),
            )
            n += cur.rowcount
        self.db.commit()
        return n

    def load_sales(self, since_days: int = 60) -> list[SaleRecord]:
        cutoff = iso(utcnow() - timedelta(days=since_days))
        rows = self.db.execute(
            "SELECT venue, market_hash_name, price, sold_at, float_value, paint_index, paint_seed "
            "FROM sales WHERE sold_at >= ?",
            (cutoff,),
        )
        return [SaleRecord(**dict(r)) for r in rows]

    def save_listing(self, l: Listing, raw: dict[str, Any] | None = None) -> bool:
        cur = self.db.execute(
            "INSERT OR IGNORE INTO listings_seen VALUES (?,?,?,?,?,?,?,?,?,?)",
            (l.venue, l.listing_id, l.market_hash_name, l.price, l.float_value, l.paint_seed,
             l.paint_index, l.created_at, iso(utcnow()), json.dumps(raw) if raw else None),
        )
        self.db.commit()
        return cur.rowcount > 0

    # ---- opportunities ------------------------------------------------

    def save_opportunity(self, o: Opportunity) -> int:
        l = o.listing
        cur = self.db.execute(
            "INSERT INTO opportunities(venue, listing_id, market_hash_name, price, fair_value, sell_venue,"
            " net_profit, margin, confidence, flagged, reasons, url, seen_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (l.venue, l.listing_id, l.market_hash_name, l.price, o.valuation.fair_value, o.sell_venue,
             o.net_profit, o.margin, o.valuation.confidence, int(o.flagged), "; ".join(o.reasons), l.url,
             iso(utcnow())),
        )
        self.db.commit()
        return cur.lastrowid

    # ---- paper trades -------------------------------------------------

    def open_paper(self, o: Opportunity, cost: float, kind: str = "snipe", status: str = "open",
                   at: datetime | None = None) -> int:
        l = o.listing
        cur = self.db.execute(
            "INSERT INTO paper_trades(kind, venue, listing_id, market_hash_name, price_key, paint_index,"
            " buy_price, cost, fair_value, base_value, sell_venue, expected_profit, confidence, status, opened_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (kind, l.venue, l.listing_id, l.market_hash_name, l.price_key, l.paint_index, l.price, cost,
             o.valuation.fair_value, o.valuation.base_value, o.sell_venue, o.net_profit,
             o.valuation.confidence, status, iso(at or utcnow())),
        )
        self.db.commit()
        return cur.lastrowid

    def paper_trades(self, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self.db.execute("SELECT * FROM paper_trades WHERE status=?", (status,)).fetchall()
        return self.db.execute("SELECT * FROM paper_trades").fetchall()

    def close_paper(self, trade_id: int, exit_price: float, profit: float, at: datetime | None = None) -> None:
        self.db.execute(
            "UPDATE paper_trades SET status='closed', closed_at=?, exit_price=?, realized_profit=? WHERE id=?",
            (iso(at or utcnow()), exit_price, profit, trade_id),
        )
        self.db.commit()

    # ---- real trades --------------------------------------------------

    def record_buy(self, venue: str, listing_id: str, name: str, key: str, price: float, cost: float,
                   hold_days: float = 7, mode: str = "manual") -> int:
        now = utcnow()
        cur = self.db.execute(
            "INSERT INTO trades(venue, listing_id, market_hash_name, price_key, buy_price, cost, bought_at,"
            " tradable_at, status, mode) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (venue, listing_id, name, key, price, cost, iso(now), iso(now + timedelta(days=hold_days)), "held", mode),
        )
        self.db.commit()
        return cur.lastrowid

    def record_list(self, trade_id: int, venue: str, price: float) -> None:
        self.db.execute("UPDATE trades SET status='listed', sell_venue=?, list_price=? WHERE id=?",
                        (venue, price, trade_id))
        self.db.commit()

    def record_sale(self, trade_id: int, venue: str, price: float, proceeds: float) -> None:
        row = self.db.execute("SELECT cost FROM trades WHERE id=?", (trade_id,)).fetchone()
        if row is None:
            raise ValueError(f"No trade {trade_id}")
        self.db.execute(
            "UPDATE trades SET status='sold', sell_venue=?, sold_price=?, sold_at=?, net_proceeds=?, profit=?"
            " WHERE id=?",
            (venue, price, iso(utcnow()), proceeds, proceeds - row["cost"], trade_id),
        )
        self.db.commit()

    def trades(self, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self.db.execute("SELECT * FROM trades WHERE status=?", (status,)).fetchall()
        return self.db.execute("SELECT * FROM trades").fetchall()

    def spend_since(self, since: datetime, include_paper: bool = False) -> float:
        row = self.db.execute("SELECT COALESCE(SUM(cost),0) AS s FROM trades WHERE bought_at >= ?",
                              (iso(since),)).fetchone()
        total = row["s"]
        if include_paper:
            row = self.db.execute(
                "SELECT COALESCE(SUM(cost),0) AS s FROM paper_trades WHERE opened_at >= ? AND status != 'missed'",
                (iso(since),)).fetchone()
            total += row["s"]
        return total

    def realized_since(self, since: datetime) -> float:
        row = self.db.execute("SELECT COALESCE(SUM(profit),0) AS p FROM trades WHERE sold_at >= ?",
                              (iso(since),)).fetchone()
        return row["p"]

    # ---- events -------------------------------------------------------

    def log_event(self, kind: str, detail: str, at: datetime | None = None) -> None:
        self.db.execute("INSERT INTO events(kind, detail, at) VALUES (?,?,?)", (kind, detail, iso(at or utcnow())))
        self.db.commit()

    def events(self, kind: str | None = None, since: datetime | None = None) -> list[sqlite3.Row]:
        q = "SELECT * FROM events WHERE 1=1"
        args: list[Any] = []
        if kind:
            q += " AND kind=?"
            args.append(kind)
        if since:
            q += " AND at >= ?"
            args.append(iso(since))
        return self.db.execute(q + " ORDER BY at", args).fetchall()

"""Detects CS2 updates and market shocks, and pauses buying when they happen.

Valve's big economy changes (Oct 2025 knife trade-ups, the end of the rare
drop pool) often came with little or no warning, so three signals are used:
  1. A new public game build (via api.steamcmd.net).
  2. A new official CS2 announcement (Steam news API).
  3. A market shock: many tracked items moving sharply in a day.
Any of them sets a pause and logs an event. Events also count toward the proof
gate, which wants the bot to have lived through at least one update.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .ledger import Ledger, iso, utcnow
from .net import Http

STEAMCMD_INFO = "https://api.steamcmd.net/v1/info/730"
STEAM_NEWS = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"

PAUSE_KEY = "paused_until"

# Tournament news (a Major's grand final, Pick'em, qualifiers) does not change
# the skin economy, so it should not pause buying. Game builds and market shocks
# still pause on their own, so a real update hidden in esports news is caught.
ESPORTS_WORDS = ("grand final", "pick'em", "pickem", "playoff", "qualifier", "champions", "major")
ECONOMY_WORDS = ("update", "release notes", "case", "armory", "trade", "operation", "collection", "capsule")


def is_economy_relevant(title: str) -> bool:
    t = title.lower()
    if any(w in t for w in ECONOMY_WORDS):
        return True
    return not any(w in t for w in ESPORTS_WORDS)


def parse_build_id(payload: dict[str, Any]) -> str | None:
    try:
        return str(payload["data"]["730"]["depots"]["branches"]["public"]["buildid"])
    except (KeyError, TypeError):
        return None


def parse_news(payload: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        return list(payload["appnews"]["newsitems"])
    except (KeyError, TypeError):
        return []


def set_pause(ledger: Ledger, hours: float, reason: str) -> datetime:
    until = utcnow() + timedelta(hours=hours)
    current = paused_until(ledger)
    if current is None or until > current:
        ledger.set(PAUSE_KEY, iso(until))
    ledger.log_event("pause", f"{reason} (until {iso(until)})")
    return until


def paused_until(ledger: Ledger) -> datetime | None:
    v = ledger.get(PAUSE_KEY)
    if not v:
        return None
    dt = datetime.fromisoformat(v)
    return dt if dt > utcnow() else None


class UpdateWatcher:
    def __init__(self, ledger: Ledger, pause_hours: float, http: Http | None = None):
        self.ledger = ledger
        self.pause_hours = pause_hours
        self.http = http or Http(min_interval=1.0)

    def check_build(self) -> str | None:
        build = parse_build_id(self.http.get(STEAMCMD_INFO))
        if build is None:
            return None
        last = self.ledger.get("last_build")
        self.ledger.set("last_build", build)
        if last and last != build:
            self.ledger.log_event("update", f"CS2 build {last} -> {build}")
            set_pause(self.ledger, self.pause_hours, f"new CS2 build {build}")
            return f"New CS2 build {build} (was {last}). Buying paused {self.pause_hours:g}h."
        return None

    def check_news(self) -> str | None:
        items = parse_news(
            self.http.get(STEAM_NEWS, params={"appid": 730, "count": 5, "feeds": "steam_community_announcements"})
        )
        if not items:
            return None
        newest = max(items, key=lambda i: i.get("date", 0))
        gid = str(newest.get("gid"))
        last = self.ledger.get("last_news_gid")
        self.ledger.set("last_news_gid", gid)
        if last and last != gid:
            title = newest.get("title", "CS2 announcement")
            if not is_economy_relevant(title):
                self.ledger.log_event("news", f"esports announcement, no pause: {title}")
                return None
            self.ledger.log_event("update", f"announcement: {title}")
            set_pause(self.ledger, self.pause_hours, f"announcement: {title}")
            return f"CS2 announcement: {title}. Buying paused {self.pause_hours:g}h."
        return None


def detect_shock(ledger: Ledger, move: float = 0.15, share: float = 0.10, min_items: int = 50,
                 now: datetime | None = None) -> tuple[bool, float]:
    """True if more than `share` of tracked items moved more than `move` in ~24h."""
    now = now or utcnow()
    pairs = ledger.ref_history_pairs(older_than=now - timedelta(hours=20), newer_than=now - timedelta(hours=2))
    pairs = [(n, o, c) for n, o, c in pairs if o and c]
    if len(pairs) < min_items:
        return False, 0.0
    moved = sum(1 for _, o, c in pairs if abs(c / o - 1) > move)
    frac = moved / len(pairs)
    return frac > share, frac

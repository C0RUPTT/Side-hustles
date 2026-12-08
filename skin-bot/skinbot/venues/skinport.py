"""Skinport public API: completed-sale statistics (no key needed).

Limit is 8 requests per 5 minutes, and responses are cached on Skinport's side,
so this is a price reference, not a sniping feed. Responses must be requested
with Brotli compression (requires the `brotli` package).
"""

from __future__ import annotations

from typing import Any

from ..models import SaleStats
from ..net import Http

BASE = "https://api.skinport.com/v1"


def parse_history(rows: list[dict[str, Any]]) -> list[SaleStats]:
    out = []
    for r in rows:
        name = r.get("market_hash_name")
        if not name:
            continue
        d7 = r.get("last_7_days") or {}
        d30 = r.get("last_30_days") or {}
        out.append(
            SaleStats(
                market_hash_name=name,
                source="skinport",
                median_7d=d7.get("median"),
                median_30d=d30.get("median"),
                min_7d=d7.get("min"),
                max_7d=d7.get("max"),
                volume_7d=int(d7.get("volume") or 0),
                volume_30d=int(d30.get("volume") or 0),
            )
        )
    return out


class Skinport:
    def __init__(self, currency: str = "USD", http: Http | None = None):
        self.currency = currency
        # 8 requests / 5 min -> one every 38s to stay safely under.
        self.http = http or Http(min_interval=38.0, headers={"Accept-Encoding": "br"})

    def sales_history(self) -> list[SaleStats]:
        rows = self.http.get(f"{BASE}/sales/history", params={"app_id": 730, "currency": self.currency})
        return parse_history(rows or [])

    def items(self) -> list[dict[str, Any]]:
        """Current lowest asks and quantities per item (useful when choosing where to sell)."""
        return self.http.get(f"{BASE}/items", params={"app_id": 730, "currency": self.currency, "tradable": 0}) or []

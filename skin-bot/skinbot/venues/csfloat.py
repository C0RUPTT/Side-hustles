"""CSFloat client.

IMPORTANT: CSFloat's API is only partly documented and this session could not
reach it, so the endpoints and field names below are based on public client
libraries and docs as remembered, not tested against the live API. The parser is
deliberately tolerant. Before going live, run `skinbot check-csfloat` and
compare the printed raw listing with what parse_listing expects.

Prices on CSFloat's API are in US cents.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..models import Listing, SaleRecord, Sticker
from ..net import Http, HttpError

BASE = "https://csfloat.com/api/v1"


def _cents(v: Any) -> float | None:
    return None if v is None else round(float(v) / 100.0, 2)


def parse_listing(d: dict[str, Any]) -> Listing | None:
    item = d.get("item") or {}
    name = item.get("market_hash_name")
    price = d.get("price")
    if not name or price is None:
        return None
    stickers = []
    for s in item.get("stickers") or []:
        ref = s.get("reference") or {}
        stickers.append(
            Sticker(
                name=s.get("name", ""),
                slot=s.get("slot"),
                wear=float(s.get("wear") or 0.0),
                price=_cents(ref.get("price")),
                listings=ref.get("quantity"),
            )
        )
    ref = d.get("reference") or {}
    seller = d.get("seller") or {}
    sstats = seller.get("statistics") or {}
    median_secs = sstats.get("median_trade_time")
    lid = str(d.get("id"))
    return Listing(
        venue="csfloat",
        listing_id=lid,
        market_hash_name=name,
        price=_cents(price),
        float_value=item.get("float_value"),
        paint_seed=item.get("paint_seed"),
        paint_index=item.get("paint_index"),
        def_index=item.get("def_index"),
        stickers=stickers,
        inspect_link=item.get("inspect_link"),
        url=f"https://csfloat.com/item/{lid}",
        created_at=d.get("created_at"),
        venue_estimate=_cents(ref.get("predicted_price") or ref.get("base_price")),
        is_auction=d.get("type") == "auction",
        seller_online=seller.get("online"),
        seller_away=seller.get("away"),
        seller_trades=sstats.get("total_trades"),
        seller_failed_trades=sstats.get("total_failed_trades"),
        seller_median_trade_minutes=(median_secs / 60.0) if median_secs is not None else None,
    )


def parse_sale(d: dict[str, Any]) -> tuple[str, SaleRecord] | None:
    listing = parse_listing(d)
    sold_at = d.get("sold_at") or d.get("updated_at") or d.get("created_at")
    if listing is None or not sold_at:
        return None
    return listing.listing_id, SaleRecord(
        venue="csfloat",
        market_hash_name=listing.market_hash_name,
        price=listing.price,
        sold_at=sold_at,
        float_value=listing.float_value,
        paint_index=listing.paint_index,
        paint_seed=listing.paint_seed,
    )


def _rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "listings", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


class CSFloat:
    def __init__(self, api_key: str, http: Http | None = None, min_interval: float = 1.0):
        if not api_key:
            raise ValueError("CSFloat API key is missing (set csfloat_api_key or CSFLOAT_API_KEY)")
        self.http = http or Http(min_interval=min_interval, headers={"Authorization": api_key})

    def newest_listings(self, min_price: float, max_price: float, limit: int = 50) -> list[tuple[Listing, dict]]:
        payload = self.http.get(
            f"{BASE}/listings",
            params={
                "sort_by": "most_recent",
                "type": "buy_now",
                "limit": limit,
                "min_price": int(min_price * 100),
                "max_price": int(max_price * 100),
            },
        )
        out = []
        for row in _rows(payload):
            l = parse_listing(row)
            if l:
                out.append((l, row))
        return out

    def listing_active(self, listing_id: str) -> bool:
        try:
            d = self.http.get(f"{BASE}/listings/{listing_id}")
        except HttpError as e:
            if e.status in (404, 410):
                return False
            raise
        return isinstance(d, dict) and d.get("state", "listed") == "listed"

    def sales(self, market_hash_name: str) -> list[tuple[str, SaleRecord]]:
        payload = self.http.get(f"{BASE}/history/{quote(market_hash_name, safe='')}/sales")
        out = []
        for row in _rows(payload):
            s = parse_sale(row)
            if s:
                out.append(s)
        return out

    # ---- money-moving calls: only used in auto mode ----------------------

    def buy(self, listing_id: str, price: float) -> Any:
        """Buy a listing at its exact price. UNVERIFIED endpoint shape."""
        return self.http.post(
            f"{BASE}/listings/buy",
            json={"total_price": int(round(price * 100)), "contract_ids": [listing_id]},
        )

    def create_buy_order(self, market_hash_name: str, max_price: float, quantity: int = 1) -> Any:
        """Place a standing buy order. UNVERIFIED endpoint shape."""
        return self.http.post(
            f"{BASE}/buy-orders",
            json={"market_hash_name": market_hash_name, "max_price": int(max_price * 100), "quantity": quantity},
        )

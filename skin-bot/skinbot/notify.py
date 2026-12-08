"""Alerts to a Discord webhook (works on your phone via the Discord app)."""

from __future__ import annotations

import logging

import requests

from .models import Opportunity

log = logging.getLogger(__name__)


def format_opportunity(o: Opportunity, mode: str) -> str:
    l = o.listing
    v = o.valuation
    lines = [
        f"**{l.market_hash_name}** {('(' + l.variant + ')') if l.variant else ''}".strip(),
        f"Price ${l.price:.2f} -> fair ${v.fair_value:.2f} | sell on {o.sell_venue} ~${o.expected_sell_price:.2f}",
        f"Net profit ${o.net_profit:.2f} ({o.margin:.1%}) after fees and ${o.risk_charge:.2f} hold risk",
        f"Confidence: {v.confidence}",
    ]
    if l.float_value is not None:
        lines.append(f"Float {l.float_value:.5f}  Seed {l.paint_seed}")
    if o.reasons:
        lines.append("Why: " + "; ".join(o.reasons))
    if l.url:
        lines.append(l.url)
    lines.append(f"[{mode} mode]")
    return "\n".join(lines)


class Notifier:
    def __init__(self, webhook: str = ""):
        self.webhook = webhook

    def send(self, text: str) -> None:
        print(text, flush=True)
        if not self.webhook:
            return
        try:
            r = requests.post(self.webhook, json={"content": text[:1900]}, timeout=10)
        except requests.RequestException as e:  # alerts must never crash the bot
            log.warning("Discord alert failed: %s", e)
            return
        if r.status_code >= 400:
            log.warning("Discord rejected the alert (HTTP %s): check discord_webhook in config.toml",
                        r.status_code)

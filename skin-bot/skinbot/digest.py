"""Daily summary sent to Discord: what the bot did and how close the proof is."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from .config import Config
from .gate import evaluate_gate
from .ledger import Ledger, iso, utcnow
from .updates import paused_until

LAST_KEY = "last_digest_date"


def build_digest(ledger: Ledger, cfg: Config, now: datetime | None = None) -> str:
    now = now or utcnow()
    since = iso(now - timedelta(days=1))
    db = ledger.db

    deals = db.execute("SELECT COUNT(*) AS n FROM opportunities WHERE seen_at >= ?", (since,)).fetchone()["n"]
    opened = db.execute(
        "SELECT status, COUNT(*) AS n, COALESCE(SUM(cost),0) AS c FROM paper_trades WHERE opened_at >= ?"
        " GROUP BY status", (since,)).fetchall()
    by = {r["status"]: r for r in opened}
    bought = by["open"]["n"] if "open" in by else 0
    bought += by["closed"]["n"] if "closed" in by else 0
    missed = by["missed"]["n"] if "missed" in by else 0
    closed_today = db.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(realized_profit),0) AS p FROM paper_trades"
        " WHERE status='closed' AND closed_at >= ?", (since,)).fetchone()
    open_now = db.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(cost),0) AS c FROM paper_trades WHERE status='open'").fetchone()
    sales = db.execute("SELECT COUNT(*) AS n FROM sales").fetchone()["n"]
    sales_today = db.execute("SELECT COUNT(*) AS n FROM sales WHERE sold_at >= ?", (since,)).fetchone()["n"]

    gate = evaluate_gate(ledger, cfg.gate)
    st = gate.stats
    g = cfg.gate

    lines = [
        f"📊 **skinbot daily summary** ({cfg.auto_buy.mode} mode)",
        f"Last 24h: {deals} deal(s) flagged, {bought} paper-bought, {missed} gone before we could react",
        f"Closed today: {closed_today['n']} paper trade(s), profit ${closed_today['p']:.2f}",
        f"Open paper positions: {open_now['n']} (${open_now['c']:.2f} tied up)",
    ]
    if st["closed"]:
        lines.append(
            f"All closed paper trades: {st['closed']:.0f}, profit ${st['total_profit']:.2f}, "
            f"margin {st['avg_margin']:.1%}, win rate {st['win_rate']:.0%}"
        )
    update_ok = next((ok for name, ok, _ in gate.checks if name == "survived a CS2 update"), True)
    lines.append(
        f"Proof gate: {'PASSED ✅' if gate.passed else 'not yet'} | trades {st['closed']:.0f}/{g.min_closed_trades}"
        f" | days {st['days']:.0f}/{g.min_days} | update survived {'yes' if update_ok else 'no'}"
    )

    live = ledger.trades()
    if live:
        sold = [t for t in live if t["status"] == "sold"]
        held = [t for t in live if t["status"] != "sold"]
        profit = sum(t["profit"] for t in sold)
        lines.append(f"Live: {len(held)} held (${sum(t['cost'] for t in held):.2f}), "
                     f"{len(sold)} sold, profit ${profit:.2f}")

    lines.append(f"Pricing data: {sales} CSFloat sales logged ({sales_today} from the last 24h)")
    until = paused_until(ledger)
    if until:
        lines.append(f"⏸️ Buying paused until {until:%Y-%m-%d %H:%M} UTC")
    if Path(cfg.risk.kill_switch_file).exists():
        lines.append("🛑 Kill switch is ON")
    return "\n".join(lines)


def digest_due(ledger: Ledger, hour: int, local_now: datetime | None = None) -> bool:
    """True once per local day, at or after `hour` (laptop's local time)."""
    local_now = local_now or datetime.now().astimezone()
    if local_now.hour < hour:
        return False
    return ledger.get(LAST_KEY) != local_now.date().isoformat()


def mark_sent(ledger: Ledger, local_now: datetime | None = None) -> None:
    local_now = local_now or datetime.now().astimezone()
    ledger.set(LAST_KEY, local_now.date().isoformat())

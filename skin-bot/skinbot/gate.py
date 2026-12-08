"""The proof gate: auto-buy stays off until paper trading clears every check."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .config import GateConfig
from .ledger import Ledger
from .pricing import _parse_ts


@dataclass
class GateResult:
    passed: bool
    checks: list[tuple[str, bool, str]] = field(default_factory=list)
    stats: dict[str, float] = field(default_factory=dict)

    def render(self) -> str:
        lines = [f"PROOF GATE: {'PASSED' if self.passed else 'NOT PASSED'}"]
        for name, ok, detail in self.checks:
            lines.append(f"  [{'x' if ok else ' '}] {name}: {detail}")
        return "\n".join(lines)


def evaluate_gate(ledger: Ledger, cfg: GateConfig) -> GateResult:
    trades = ledger.paper_trades()
    closed = [t for t in trades if t["status"] == "closed"]
    snipes = [t for t in trades if t["kind"] == "snipe" and t["status"] != "void"]
    missed = [t for t in snipes if t["status"] == "missed"]

    profits = [t["realized_profit"] for t in closed]
    costs = [t["cost"] for t in closed]
    n = len(closed)
    total = sum(profits)
    avg_margin = (total / sum(costs)) if costs else 0.0
    win_rate = (sum(1 for p in profits if p > 0) / n) if n else 0.0
    miss_rate = (len(missed) / len(snipes)) if snipes else 0.0

    if n:
        first = min(_parse_ts(t["opened_at"]) for t in closed)
        last = max(_parse_ts(t["closed_at"]) for t in closed)
        days = (last - first).total_seconds() / 86400
    else:
        first = last = None
        days = 0.0

    top_n = max(1, int(round(n * 0.05))) if n else 0
    top_profit = sum(sorted(profits, reverse=True)[:top_n]) if n else 0.0
    top_share = (top_profit / total) if total > 0 else 1.0

    # Worst peak-to-trough drop in cumulative paper profit, in closing order.
    cum, peak, max_dd = 0.0, 0.0, 0.0
    for t in sorted(closed, key=lambda t: t["closed_at"]):
        cum += t["realized_profit"]
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)

    updates = []
    if first is not None:
        updates = [e for e in ledger.events("update") if first <= _parse_ts(e["at"]) <= last]

    checks = [
        ("closed trades", n >= cfg.min_closed_trades, f"{n} (need {cfg.min_closed_trades})"),
        ("days of history", days >= cfg.min_days, f"{days:.0f} (need {cfg.min_days})"),
        ("total profit", total > 0, f"${total:.2f}"),
        ("avg margin on cost", avg_margin >= cfg.min_avg_margin, f"{avg_margin:.1%} (need {cfg.min_avg_margin:.0%})"),
        ("win rate", win_rate >= cfg.min_win_rate, f"{win_rate:.0%} (need {cfg.min_win_rate:.0%})"),
        ("not carried by a few lucky trades", top_share <= cfg.max_top5_share,
         f"top 5% of trades = {top_share:.0%} of profit (max {cfg.max_top5_share:.0%})"),
        ("snipes winnable", miss_rate <= cfg.max_miss_rate,
         f"{miss_rate:.0%} of snipes gone before we could react (max {cfg.max_miss_rate:.0%})"),
    ]
    if cfg.require_update_event:
        checks.append(("survived a CS2 update", bool(updates), f"{len(updates)} update(s) during the test"))

    stats = {
        "closed": n, "total_profit": total, "avg_margin": avg_margin, "win_rate": win_rate,
        "miss_rate": miss_rate, "days": days, "top5_share": top_share, "max_drawdown": max_dd,
        "median_profit": statistics.median(profits) if profits else 0.0,
    }
    return GateResult(passed=all(ok for _, ok, _ in checks), checks=checks, stats=stats)

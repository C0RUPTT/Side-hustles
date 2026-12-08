"""Command line: `skinbot <command>`. Run `skinbot -h` for the list."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path

from .config import load_config
from .evaluator import evaluate
from .fees import buy_cost, net_proceeds
from .gate import evaluate_gate
from .ledger import Ledger
from .models import Listing
from .paper import resolve_paper
from .updates import paused_until, set_pause

HERE = Path(__file__).resolve().parent.parent


def _bot(cfg):
    from .engine import Bot

    return Bot(cfg)


def cmd_init(args, cfg) -> None:
    for src, dst in (("config.example.toml", "config.toml"), ("patterns.example.toml", "patterns.toml")):
        if Path(dst).exists():
            print(f"{dst} already exists, leaving it alone")
        elif (HERE / src).exists():
            shutil.copy(HERE / src, dst)
            print(f"created {dst}")
    Ledger(cfg.db_path).close()
    print(f"database ready at {cfg.db_path}")


def cmd_refs(args, cfg) -> None:
    print(f"saved {_bot(cfg).refresh_refs()} Skinport reference prices")


def cmd_sales(args, cfg) -> None:
    print(f"logged {_bot(cfg).collect_sales(args.batch)} new CSFloat sales")


def cmd_scan(args, cfg) -> None:
    bot = _bot(cfg)
    opps = bot.scan_once()
    print(f"{len(opps)} deal(s) flagged")


def cmd_run(args, cfg) -> None:
    _bot(cfg).run()


def cmd_resolve(args, cfg) -> None:
    bot = _bot(cfg)
    closed = resolve_paper(bot.ledger, bot.book, cfg)
    print(f"closed {len(closed)} paper trade(s); profit ${sum(p for _, p in closed):.2f}")


def cmd_gate(args, cfg) -> None:
    result = evaluate_gate(Ledger(cfg.db_path), cfg.gate)
    print(result.render())
    print(json.dumps({k: round(v, 4) for k, v in result.stats.items()}, indent=2))


def cmd_report(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    paper = ledger.paper_trades()
    by = {"open": 0, "missed": 0, "closed": 0, "void": 0}
    for t in paper:
        by[t["status"]] = by.get(t["status"], 0) + 1
    closed = [t for t in paper if t["status"] == "closed"]
    print("PAPER")
    print(f"  open {by['open']}  closed {by['closed']}  missed {by['missed']}  voided {by['void']}")
    if closed:
        p = sum(t["realized_profit"] for t in closed)
        c = sum(t["cost"] for t in closed)
        exp = sum(t["expected_profit"] for t in closed)
        print(f"  realised ${p:.2f} on ${c:.2f} ({p / c:.1%})   expected at buy time ${exp:.2f}")
        for kind in ("snipe", "bid"):
            k = [t for t in closed if t["kind"] == kind]
            if k:
                print(f"  {kind}: {len(k)} trades, ${sum(t['realized_profit'] for t in k):.2f}")
    live = ledger.trades()
    sold = [t for t in live if t["status"] == "sold"]
    print("LIVE")
    print(f"  holding {sum(1 for t in live if t['status'] != 'sold')}  sold {len(sold)}")
    if sold:
        p = sum(t["profit"] for t in sold)
        c = sum(t["cost"] for t in sold)
        print(f"  realised ${p:.2f} on ${c:.2f} ({p / c:.1%})")
    tied = sum(t["cost"] for t in live if t["status"] != "sold")
    print(f"  money tied up in holds/listings: ${tied:.2f}")
    until = paused_until(ledger)
    print(f"buying paused until {until:%Y-%m-%d %H:%M} UTC" if until else "buying not paused")
    if Path(cfg.risk.kill_switch_file).exists():
        print("KILL SWITCH IS ON")


def cmd_deals(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    rows = ledger.db.execute(
        "SELECT o.*, (SELECT status FROM paper_trades p WHERE p.venue=o.venue AND p.listing_id=o.listing_id"
        " ORDER BY p.id DESC LIMIT 1) AS paper_status"
        " FROM opportunities o ORDER BY o.id DESC LIMIT ?", (args.n,)).fetchall()
    if not rows:
        print("no deals flagged yet")
    for r in rows:
        paper = {"open": "paper-bought", "missed": "gone before we could react", "void": "voided",
                 None: "not paper-traded (low confidence or risk limits)"}.get(
            r["paper_status"], r["paper_status"])
        print(f"{r['seen_at']}  {r['market_hash_name']}")
        print(f"    ${r['price']:.2f} vs fair ${r['fair_value']:.2f} -> net ${r['net_profit']:.2f}"
              f" ({r['margin']:.1%}) selling on {r['sell_venue']}, confidence {r['confidence']}, {paper}")
        if r["reasons"]:
            print(f"    why: {r['reasons']}")
        if r["url"]:
            print(f"    {r['url']}")


def cmd_void_paper(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    ids = args.ids
    if args.low_confidence:
        ids += [r["id"] for r in ledger.db.execute("SELECT id FROM paper_trades WHERE confidence='low'")]
    for tid in ids:
        ledger.db.execute("UPDATE paper_trades SET status='void' WHERE id=?", (tid,))
    ledger.db.commit()
    print(f"voided {len(ids)} paper trade(s); they no longer count anywhere")


def cmd_digest(args, cfg) -> None:
    from .digest import build_digest
    from .notify import Notifier

    text = build_digest(Ledger(cfg.db_path), cfg)
    if args.send:
        Notifier(cfg.discord_webhook).send(text)
    else:
        print(text)


def cmd_kill(args, cfg) -> None:
    path = Path(cfg.risk.kill_switch_file)
    if args.state == "on":
        path.write_text("stop\n")
        print("kill switch ON: no buying (paper or real) until `skinbot kill off`")
    else:
        path.unlink(missing_ok=True)
        print("kill switch off")


def cmd_pause(args, cfg) -> None:
    until = set_pause(Ledger(cfg.db_path), args.hours, "manual pause")
    print(f"paused until {until:%Y-%m-%d %H:%M} UTC")


def cmd_resume(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    ledger.set("paused_until", "")
    ledger.log_event("resume", "manual resume")
    print("pause cleared")


def cmd_value(args, cfg) -> None:
    bot = _bot(cfg)
    listing = Listing(venue="csfloat", listing_id="manual", market_hash_name=args.name, price=args.price,
                      float_value=args.float, paint_seed=args.seed, paint_index=args.paint_index)
    opp = evaluate(listing, bot.book, cfg)
    if opp is None:
        print("no price data for that item (run `skinbot refs` first)")
        return
    v = opp.valuation
    print(f"fair value ${v.fair_value:.2f} (base ${v.base_value:.2f}, float x{v.float_multiplier:.2f}, "
          f"stickers ${v.sticker_credit:.2f}) confidence {v.confidence}")
    print(f"best exit: {opp.sell_venue} at ~${opp.expected_sell_price:.2f} -> keep ${opp.net_proceeds:.2f}")
    print(f"at ${args.price:.2f}: net ${opp.net_profit:.2f} ({opp.margin:.1%}) after ${opp.risk_charge:.2f} hold risk"
          f" -> {'DEAL' if opp.flagged else 'pass'}")
    for r in opp.reasons:
        print(f"  - {r}")


def cmd_record_buy(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    listing = Listing(venue=args.venue, listing_id=args.listing_id or "manual", market_hash_name=args.name,
                      price=args.price, paint_index=args.paint_index)
    tid = ledger.record_buy(args.venue, listing.listing_id, args.name, listing.price_key, args.price,
                            buy_cost(args.price, cfg.fees[args.venue]), hold_days=args.hold_days)
    print(f"recorded trade #{tid}")


def cmd_record_sale(args, cfg) -> None:
    ledger = Ledger(cfg.db_path)
    proceeds = net_proceeds(args.price, cfg.fees[args.venue])
    ledger.record_sale(args.trade_id, args.venue, args.price, proceeds)
    print(f"trade #{args.trade_id} sold; you keep ${proceeds:.2f}")


def cmd_sell_plan(args, cfg) -> None:
    from .selling import plan_sales

    bot = _bot(cfg)
    rows = plan_sales(bot.ledger, bot.book, cfg)
    if not rows:
        print("nothing held")
    for s in rows:
        if s.venue == "-":
            print(f"#{s.trade_id} {s.name}: {s.note}")
        else:
            print(f"#{s.trade_id} {s.name}: list on {s.venue} at ${s.price:.2f} -> keep ${s.proceeds:.2f}"
                  f" (profit ${s.profit:.2f}) {s.note}")


def cmd_check_csfloat(args, cfg) -> None:
    """Print one raw listing and how we parsed it, to verify the API format."""
    bot = _bot(cfg)
    rows = bot.csfloat.newest_listings(cfg.scan.min_price, cfg.scan.max_price, limit=1)
    if not rows:
        print("no listings returned; check the API key and the raw response format")
        return
    listing, raw = rows[0]
    print(json.dumps(raw, indent=2)[:4000])
    print("\nPARSED:", listing)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="skinbot", description="CS2 skin deal finder with a proof gate")
    p.add_argument("-c", "--config", default="config.toml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create config.toml, patterns.toml and the database").set_defaults(fn=cmd_init)
    sub.add_parser("refs", help="refresh Skinport sale stats").set_defaults(fn=cmd_refs)
    s = sub.add_parser("sales", help="log CSFloat sales for the next watchlist items")
    s.add_argument("--batch", type=int, default=10)
    s.set_defaults(fn=cmd_sales)
    sub.add_parser("scan", help="check new CSFloat listings once").set_defaults(fn=cmd_scan)
    sub.add_parser("run", help="run everything continuously").set_defaults(fn=cmd_run)
    sub.add_parser("resolve", help="close paper trades whose hold has ended").set_defaults(fn=cmd_resolve)
    sub.add_parser("gate", help="show whether auto-buy has been earned").set_defaults(fn=cmd_gate)
    sub.add_parser("report", help="paper and live profit summary").set_defaults(fn=cmd_report)
    d = sub.add_parser("deals", help="show the most recent flagged deals")
    d.add_argument("-n", type=int, default=10)
    d.set_defaults(fn=cmd_deals)
    sub.add_parser("sell-plan", help="where and at what price to list held items").set_defaults(fn=cmd_sell_plan)
    sub.add_parser("check-csfloat", help="show a raw CSFloat listing to verify parsing").set_defaults(
        fn=cmd_check_csfloat)

    dg = sub.add_parser("digest", help="show the daily summary (--send to post it to Discord)")
    dg.add_argument("--send", action="store_true")
    dg.set_defaults(fn=cmd_digest)
    vp = sub.add_parser("void-paper", help="remove bad paper trades from the stats")
    vp.add_argument("ids", type=int, nargs="*", default=[])
    vp.add_argument("--low-confidence", action="store_true", help="void every low-confidence paper trade")
    vp.set_defaults(fn=cmd_void_paper)
    k = sub.add_parser("kill", help="emergency stop for all buying")
    k.add_argument("state", choices=["on", "off"])
    k.set_defaults(fn=cmd_kill)
    pa = sub.add_parser("pause", help="pause buying for some hours")
    pa.add_argument("hours", type=float)
    pa.set_defaults(fn=cmd_pause)
    sub.add_parser("resume", help="clear a pause").set_defaults(fn=cmd_resume)

    v = sub.add_parser("value", help="value an item and test a price")
    v.add_argument("name", help='market name, e.g. "AK-47 | Redline (Field-Tested)"')
    v.add_argument("price", type=float)
    v.add_argument("--float", type=float)
    v.add_argument("--seed", type=int)
    v.add_argument("--paint-index", type=int)
    v.set_defaults(fn=cmd_value)

    b = sub.add_parser("record-buy", help="log a purchase you made by hand")
    b.add_argument("name")
    b.add_argument("price", type=float)
    b.add_argument("--venue", default="csfloat")
    b.add_argument("--listing-id")
    b.add_argument("--paint-index", type=int)
    b.add_argument("--hold-days", type=float, default=7)
    b.set_defaults(fn=cmd_record_buy)
    rs = sub.add_parser("record-sale", help="log a sale")
    rs.add_argument("trade_id", type=int)
    rs.add_argument("price", type=float)
    rs.add_argument("--venue", default="csfloat")
    rs.set_defaults(fn=cmd_record_sale)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    try:
        args.fn(args, cfg)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()

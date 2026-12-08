# skinbot: CS2 skin deal finder with a proof gate

Finds underpriced CS2 skins on CSFloat, works out the real profit after every
fee and the 7-day trade-protection hold, and paper-trades them. It only
auto-buys once paper trading proves it makes money.

Background research: `../reports/CS2 skin bot profit strategies.md`.

## How it makes decisions

1. **Fair value of the exact item, not just its name.**
   - Prices come from completed sales, never asking prices.
   - Skinport's free sales stats are used at first, converted to CSFloat
     terms (Skinport buyers pay about 9.4% more).
   - Over time the bot builds its own CSFloat sales dataset. That lets it price
     Doppler phases separately and learn real float premiums from data instead
     of guessing.
   - Unscraped stickers add a small, tiered credit; scraped stickers add nothing.
   - Known valuable patterns (`patterns.toml`) always alert you and are never
     auto-bought.
2. **All-in profit.** Each deal is scored as:

   resale price − sell fee − payout fee − buy cost − **hold-risk charge**

   - The hold-risk charge covers how much the item's price could move during
     the hold, plus the current downtrend.
   - The bot picks whichever exit (CSFloat or Skinport) keeps the most money.
   - With default settings you break even at about 9% under fair value. The bot
     flags deals at about 13% or more under.
3. **Risk limits on every buy, paper or real:**
   - caps per item, per day, and on total money tied up in holds;
   - a maximum number of copies of the same item;
   - a daily loss stop;
   - a kill switch;
   - an automatic 48-hour pause when CS2 updates or many prices jump at once.
4. **Paper trading**, with two ways in:
   - **Snipes** count only if the listing was *still up* a few seconds later,
     because you'd lose most races to faster bots.
   - **Buy orders** count only if a real sale happened at or below the bid.

   Each paper position is closed after the hold, at the price at that time,
   minus real fees.
5. **The proof gate** (`skinbot gate`). Auto-buy stays locked until all of these
   hold:
   - 100+ closed paper trades over 42+ days;
   - total profit above zero;
   - average margin of at least 3%;
   - win rate of at least 55%;
   - the top 5% of trades bring in less than half of the profit;
   - snipes are actually winnable;
   - the bot has lived through at least one CS2 update.
6. **Staged auto-buy.**
   - It starts at 25% of the risk caps, and only for high-confidence items under
     $50.
   - It moves to full caps after 20 live sales.
   - If live profit falls under half of what paper trading showed, it drops
     back to alerts by itself.

## Before you go live: things I could not verify

My build environment could not reach CSFloat or Skinport, and the research came
from second-hand sources. Check these yourself:

- [ ] **Fees.** Check each fee in `config.toml` against CSFloat's and Skinport's own fee pages.
- [ ] **CSFloat API format.** Run `skinbot check-csfloat` and compare the raw JSON with
  the parsed result. Fix `skinbot/venues/csfloat.py` if field names differ.
- [ ] **CSFloat buy endpoints.** `buy()` and `create_buy_order()` follow what's
  publicly known about CSFloat's API but have never been run. Test with one cheap item by hand first.
- [ ] **CSFloat's terms on automated buying.** If they forbid it, stay in `alert` mode, which
  still gets you most of the benefit: you just click buy yourself.
- [ ] **Pattern seeds** in `patterns.toml`. Check them on a pattern database.

## Setup

Use a **separate Steam account just for trading**, with the Steam Mobile
Authenticator on (Steam needs it active for a while before trading is allowed).
Never paste your Steam API key into any site you don't trust. Stolen API keys
are the main way trading accounts get emptied.

```bash
cd skin-bot
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
skinbot init          # creates config.toml, patterns.toml, skinbot.db
```

Then fill in two fields in `config.toml`, or set them as the environment
variables `CSFLOAT_API_KEY` and `DISCORD_WEBHOOK`:

- `csfloat_api_key`: from CSFloat, under Profile → Developers.
- `discord_webhook`: from a Discord channel, under Edit channel → Integrations →
  Webhooks. Alerts then reach your phone.

The bot runs best around the clock: on a PC you leave on, or on a cheap VPS
(about $5/month).

## Daily use

```bash
skinbot run                 # everything, continuously (Ctrl+C to stop)

skinbot report              # paper and live profit, money tied up
skinbot gate                # has auto-buy been earned yet?
skinbot value "AK-47 | Redline (Field-Tested)" 21.50 --float 0.151
skinbot kill on|off         # emergency stop
skinbot pause 24 / resume
```

`skinbot run` handles these on a schedule:

| Job | How often |
|---|---|
| Refresh Skinport sale stats; check for market shocks | every 30 min |
| Log CSFloat sales for 10 watchlist items (builds the pricing dataset) | every 2 min |
| Check for new CS2 builds and announcements | every 5 min |
| Refresh paper buy orders; close finished paper trades | hourly |
| Scan new CSFloat listings | every 10 s |

### The path to auto-buy

1. **`mode = "paper"`** (the default). Let it run for 6+ weeks. Check
   `skinbot report` weekly and compare *expected* profit with *realised*
   profit. If realised profit is much lower, the pricing is too optimistic:
   raise `risk_z` or `min_margin`.
2. **`mode = "alert"`**. Deals are sent to Discord and you buy by hand. Log
   each purchase with `skinbot record-buy` and each sale with
   `skinbot record-sale`, then use `skinbot sell-plan` to see where to list
   and at what price.
3. **`mode = "auto"`**. This only takes effect once `skinbot gate` says PASSED.
   Until then the bot alerts instead.

## Tuning tips

- Losing money in paper trading? Raise `pricing.risk_z` (more caution) or `scan.min_margin`.
- Most snipes "missed"? You're losing races. Put more weight on buy orders and on
  attribute deals (float, stickers, phases), which other bots price badly.
- Money stuck in holds? Lower `risk.max_open_exposure` or narrow the price range.
- The market changed direction? Update `pricing.weekly_drift`.

## Not built yet (next steps)

- **DMarket**: a second venue for buy orders. It openly supports API trading.
- **Trade-up value as a price floor**: flag skins priced below their worth as trade-up inputs.
- **Fade % and blue-gem % calculators**: open-source ones exist, so pattern deals can be scored
  automatically instead of only alerted.
- **Auto-listing** of items once their hold ends. Right now `sell-plan` tells you the price and you list by hand.
- **Buff/Youpin prices as an early signal**: Chinese markets often move first.
- **SteamDB game-file diffs**: to catch economy changes before patch notes.

## Tests

```bash
python -m pytest -q
```

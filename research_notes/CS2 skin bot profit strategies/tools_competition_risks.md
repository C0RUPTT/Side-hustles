# CS2 Skin Trading Bots: Tools, Competition, Data Services and Risks (researched 2026-12-08)

> Method note: direct page fetches were blocked by this session's network sandbox (csboard.com, cswatcher.com, pricempire.com, caserush.gg all failed to resolve). Every finding below comes from web-search result summaries and snippets, not full-page reads. Treat exact prices and figures as "seen in search snippets, re-check the live page". Most sources are skin-marketplace or affiliate blogs with a commercial interest. Few primary Valve sources surfaced.

## 1. Existing sniping/arbitrage tools and services: what they do, cost, speed

### Takeaway
Sniping on CSFloat is a crowded, latency-driven race. Cheap alert services cost about $5-60/month, and self-built pollers report discovery latency of a few seconds at best. Genuinely underpriced listings reportedly vanish within seconds. Open-source sniper code exists but is generic. Speed alone is not a moat.

### Cited Findings
**Alert / snipe services (prices as seen in search snippets, late 2026)**
- CSWatcher: CSFloat-focused sniping and alert tool with a free plan. One page lists Starter $5/mo, Pro $25/mo and Max $60/mo, another shows $7/$19/$45 tiers (prices conflict). It also has a BUFF163 alerts page that scores Buff listings against CSFloat prices. — [CSWatcher plans](https://cswatcher.com/plans); [CSWatcher alerts guide](https://cswatcher.com/guides/csfloat-alerts)
- CSWatcher's own guide claims genuinely underpriced CSFloat listings are taken "within seconds of appearing". This is a vendor claim with no measured figure. — [CSWatcher buy orders vs sniping](https://cswatcher.com/guides/csfloat-buy-orders)
- CS2 Skins Sniping (Patreon/Discord): €5/mo for deals 5-15% below price, €15/mo for deals up to 60% on premium items, €30/mo top tier with a private channel. The listing is about 9 months old. — [Patreon](https://www.patreon.com/cw/CS2SkinsSniping)
- Skin Alerts: Discord "Pro" alerts 24/7 across Gamerpay, Skinbid, CSFloat, CSGOEmpire, Bitskins, Skinbaron, Skinthunder and Buff.market, about $9.99 (the page's pricing is inconsistent). — [skinalerts.com](https://skinalerts.com/)
- CS2Locker "CS2 Deals Bot": free live underpriced-skin scanner. Paid tiers unlock instant snipe alerts and Discord pings. No prices published. — [cs2locker.com/live-deals](https://cs2locker.com/live-deals)
- HourlyBoost "Steam Market Sniper": price-drop alerts for Steam Community Market. — [hourlyboost.com](https://hourlyboost.com/steam-market-sniper)
- CS2 Monitor (cs2portfol.io): checks Steam, Skinport and CSFloat 4 times a day for $2.97 per 3 months. That is portfolio tracking, too slow for sniping. — [cs2portfol.io](https://cs2portfol.io/)

**Browser extensions / price comparison**
- Steam Inventory Helper (SIH): free extension. The optional paid tier (SIH.Black / subscription) is about $2.49/mo, cheaper on longer terms, and adds a customizable market panel, no ads and more marketplaces in price comparison. The Edge add-on was at v2.11.12, updated 2026-09-24. — [SIH subscription terms](https://sih.app/subscription-terms); [Edge add-on](https://microsoftedge.microsoft.com/addons/detail/klkfekpaenlpkkkflaboioemamggliab); [sih.app](https://sih.app/)
- BetterFloat (GODrums): community CSFloat/Skinport/Buff extension whose wiki documents the CSFloat API. — [BetterFloat wiki](https://github-wiki-see.page/m/GODrums/BetterFloat/wiki/CSFloat-API-Documentation)

**Paid / grey-market bots**
- ElitePvPers sale (2025) of a CSFloat sniper Chrome extension: randomized refresh of 26 s (default) to 43 s, purchase in 1-2 s after detection, max-float filter (e.g. 0.07). The thread notes automated buying may violate CSFloat ToS. — [elitepvpers 1](https://www.elitepvpers.com/forum/counter-strike-trading/5325868-csfloat-market-sniper-bot.html); [elitepvpers 2](https://www.elitepvpers.com/forum/counter-strike-trading/5326431-csfloat-skins-bot-easy-profit.html)
- A user-made Prezi (March 2026, unverifiable) describes a CSFloat bot polling about every 3 s with about 1,650 ms average discovery latency. — [Prezi](https://prezi.com/p/kdllbvgeugpf/csfloat-sniping-system-mechanics--speed-progression/)

**Open-source building blocks (GitHub)**
- sotolko/csgo-market-sniper: monitors chosen skins and auto-buys them, with float and pattern filters. — [GitHub](https://github.com/sotolko/csgo-market-sniper)
- CSFloat API clients: JA-Marshall/cs-float-scripts (Python), Bios-Marcel/csfloat_go, themod161/cs-float-api. — [cs-float-scripts](https://github.com/JA-Marshall/cs-float-scripts); [csfloat_go](https://pkg.go.dev/github.com/Bios-Marcel/csfloat_go); [cs-float-api](https://github.com/themod161/cs-float-api)
- csfloat/inspect (the Steam game coordinator inspect server that powered the CSFloat inspect API): archived (read-only) on 2026-03-25. — [GitHub csfloat/inspect](https://github.com/csfloat/inspect)
- chescos/csgo-fade-percentage-calculator (seed to Fade %, covering Fade, Amber Fade and Acid Fade) and csgo-blue-gem-calculator (seed to blue %), both MIT. — [GitHub fade calc](https://github.com/chescos/csgo-fade-percentage-calculator); [npm ~chescos](https://www.npmjs.com/~chescos)
- CS2BlueGem public API (paid): paint-seed pricing and blue %. Playside blue % is on the Intermediate tier, backside blue % only on Ultimate. — [CS2BlueGem API](https://app.csgobluegem.com/api/index.html)
- Masked inspect link codecs: vlydev/cs2-masked-inspect-ts and -go, Helyux/cs2inspect (Python, offline decode of float, stickers and charms), cs2-inspect-lib (updated for the September 2026 item-data changes). — [ts](https://github.com/vlydev/cs2-masked-inspect-ts); [go](https://pkg.go.dev/github.com/vlydev/cs2-masked-inspect-go/cs2inspect); [Helyux](https://github.com/Helyux/cs2inspect); [cs2-inspect-lib](https://sak0a.github.io/cs2-inspect-lib/)
- Pattern/seed reference databases: csgoluck pattern DB, SteamAnalyst blue gem guide. — [csgoluck](https://wiki.csgoluck.com/pattern-database/); [SteamAnalyst](https://www.steamanalyst.com/guides/blue-gem)

### Inferences
- At $5-60/mo, alerts for "X% below reference" deals are commoditized. Hundreds or thousands of people likely get the same ping, so a bot that only does threshold discounts against a public reference price competes with every alert subscriber plus every private poller.
- Polling intervals of about 1-3 s are practical floors given rate limits (section 2). Whoever has a better-tuned poll loop, more API keys/accounts or a push feed wins simple snipes, so a solo builder should not expect to win pure-speed races on liquid items.

### Gaps
- No independent measurement of median listing-survival time on CSFloat or Skinport. All "seconds" claims are vendor or anecdotal.
- Could not confirm the current prices for Pricempire's, csgoskins.gg's or SteamAnalyst's own alert products, or for Buff utilities. No current info on the csgotrader extension's price source.
- No Reddit r/csgomarketforum or r/csgotrading threads surfaced in search.

## 2. Pricing data sources: free vs paid

### Takeaway
Free reference data exists (Skinport aggregates, an unofficial CSFloat API, Steam price history), but it is rate-limited or aggregated. Pricempire is the main paid aggregator, with history only on Enterprise. Several newer wrappers (cs2.sh, cs2cap, cspriceapi, Skinbase) compete with it.

### Cited Findings
- Pricempire: free "Trader" plan with 1,000 API calls/mo. API plan $119.90/mo (10,000 calls/mo). Enterprise $239.90/mo (100,000 calls/mo). Historical prices and the price feed require Enterprise. Extra calls cost $23.98 per 1k on API and $4.80 per 1k on Enterprise. — [Pricempire subscribe](https://pricempire.com/subscribe); [Pricempire API](https://pricempire.com/api)
- Discrepancy: Skinbase reports $99.90/$199.90 per month on annual billing, and says Pricempire's own page lists both 10k and 300k calls/mo for the API plan. — [Skinbase comparison](https://skinbase.io/blog/skinbase-api-vs-cs2-price-apis)
- Pricempire on X offered a free 6-month pricing subscription ("worth $1,200") to traders connecting to its Skins API, via a Discord ticket. Current status unconfirmed. — [X post](https://x.com/pricempire/status/2108242838420934991)
- Alternatives and comparisons: cs2cap (a measured comparison vs Pricempire), cs2.sh (a Skinport/CSFloat wrapper with OHLC candles since 2025-12-24), cspriceapi.com (CSFloat listings/history as JSON), Skinbase API. — [cs2cap](https://cs2cap.com/cs2cap-vs-pricempire); [cs2.sh Skinport](https://cs2.sh/skinport-api); [cs2.sh vs CSFloat](https://cs2.sh/resources/cs2sh-vs-csfloat-api); [cspriceapi](https://cspriceapi.com/csfloat-api)
- Skinport official API: `/v1/sales/history` is aggregated (min, max, avg and median price plus volume over 24h/7d/30d/90d), not per-sale. No auth needed. Rate limit 8 requests per 5 minutes, shared with `/v1/items`. 5-minute cache. Requires `Accept-Encoding: br`. — [Skinport docs: history](https://docs.skinport.com/sales/history); [Skinport docs: items](https://docs.skinport.com/items)
- The official Skinport API has no timestamped per-sale history endpoint (per cs2.sh). — [cs2.sh comparison](https://cs2.sh/resources/cs2sh-vs-skinport-api)
- CSFloat API: largely undocumented. `v1/listings` takes `sort_by` = `most_recent` / `highest_discount`. Older docs give limit ≤30; a newer summary says cursor-paginated, max 50. Rate limits disagree: "5 req/min" on listings (old BetterFloat wiki), "unknown" (one library), or per-route limits exposed via X-RateLimit-* headers, where reads are generous and mutations (buy, offer) are strict (unofficial docs). No published numeric allowance; 429s are returned. — [BetterFloat wiki](https://github-wiki-see.page/m/GODrums/BetterFloat/wiki/CSFloat-API-Documentation); [csfloatapi.com conventions](https://csfloatapi.com/conventions/); [cs-float-scripts](https://github.com/JA-Marshall/cs-float-scripts)

### Inferences
- Skinport's 8 requests per 5 min plus 5-minute cache makes its official API useless for sniping Skinport itself. It is only good for reference pricing. Skinport snipers presumably use the site's websocket/web feed instead (unverified).
- Cheapest viable stack for a hobby bot: free Skinport aggregates plus CSFloat API (own key) plus Steam priceoverview/history as reference, then Pricempire's free 1k calls for occasional cross-checks. Paid history is only needed for backtesting.

### Gaps
- Did not confirm the current terms of the Steam market price history endpoint (`pricehistory` needs a logged-in session; its rate limits are anecdotal).
- No data on csgotrader's free price JSON in this pass.
- CSFloat's official ToS text on automation could not be retrieved.

## 3. How float/paint seed is obtained in CS2 now (2025-2026 changes)

### Takeaway
Since roughly March 2026, Valve has served "masked" inspect links that embed the item's protobuf data (float, seed, stickers, charms) inside the link. Float can now be decoded offline without a game coordinator bot for fresh links. Older links and some market-history links still need a GC bot or no longer work. The classic csfloat/inspect server was archived on 2026-03-25.

### Cited Findings
- Valve merged the market and inventory inspect formats into one "masked" format. Since March 2026, inventory and market links are masked. The payload is a key byte, then protobuf XOR'd with the key, then a 4-byte checksum (tool-generated links use key 0x00). — [vlydev masked inspect TS](https://github.com/vlydev/cs2-masked-inspect-ts); [McKay Dev forum](https://dev.doctormckay.com/topic/5926-new-cs2-inspect-links/)
- node-globaloffensive v3.3.0 added support for the new links. The same thread notes market history may no longer expose valid inspect links for non-common items. — [McKay Dev forum](https://dev.doctormckay.com/topic/5926-new-cs2-inspect-links/)
- Helyux/cs2inspect fully supports masked links, with offline enrichment of stickers, floats and charms. — [GitHub Helyux](https://github.com/Helyux/cs2inspect)
- A September 2026 game update added multiple custom names, pet food expiration and "opaque item data" fields, and decoders had to update. — [cs2-inspect-lib](https://sak0a.github.io/cs2-inspect-lib/)
- Around March 2026, users reported "item cannot be inspected" failures on CSFloat, Buff163 and Skinport previews. Links copied before March 2026 reportedly lack embedded data and need a Steam bot. Causes cited (GC issues, rate limiting, old link format) are speculation, and Valve made no statement. — [CSBoard blog](https://csboard.com/en/blog/cs2-inspect-link-crisis); [daddyskins](https://daddyskins.com/blog/counterpedia/csfloat-item-cannot-be-inspected-cs2-bug-fix/); [cs2tradeup.gg](https://cs2tradeup.gg/cs2-float-checker)
- Historical context: in April 2023 Valve heavily rate-limited GC inspect requests. CSFloat's public inspect API then blocked bots to prioritize extension users, and maintainers suggested proxies and many accounts. — [CSFloat on X](https://twitter.com/csfloatcom/status/1648717278589112320); [csfloat/inspect issue #131](https://github.com/csfloat/inspect/issues/131)

### Inferences
- For live listings on Steam Market or marketplaces that expose fresh masked links, float and seed can be decoded locally in microseconds. This removes the old GC-bot bottleneck and levels the field. Expect more competition on float/pattern sniping on Steam Market than in 2023-2025.
- Where the marketplace already shows float and seed (CSFloat, Skinport), inspect decoding is unnecessary. Its value is for Steam Market and for sites that hide attributes.

### Gaps
- No official Valve patch note found for the masked-link change. The March 2026 date rests on community sources.
- Unclear whether GC inspect requests still work at all for old-format links in December 2026, and at what rate limits.

## 4. Risks and mitigations

### Takeaway
The biggest practical risks are account takeover via API-key phishing, the 7-day trade-reversal window (CS2 Trade Protection, since July 2025), Valve's appetite for mass bans of automated accounts, platform/ToS bans, marketplace shutdowns (BitSkins, May 2026), Valve-driven price shocks (the October 2025 knife trade-up crash), and taxes. All are manageable with account separation, limits and bookkeeping.

### Cited Findings
**API key phishing / trade hijack**
- A phishing site steals the login and creates a Steam Web API key. A bot then watches trades, cancels the genuine offer and sends a near-identical one from a clone account. The mobile confirmation looks legitimate. Red flags: offer cancels and reappears, partner account is days old, an API key you didn't create. Legit sites don't need your API key. Fix: revoke at steamcommunity.com/dev/apikey, change password, deauthorize devices, verify recipient in the mobile app. — [DEV Community](https://dev.to/taczcs/how-the-cs2-steam-api-scam-works-and-how-to-remove-it-46pf); [SkinsMonkey 2026 guide](https://skinsmonkey.com/blog/how-to-avoid-cs2-scams-ultimate-2026-guide/); [cs2.io scam protection](https://cs2.io/en/guides/scam-protection); [Steam forum victims](https://steamcommunity.com/app/730/discussions/0/594019839913263814)
- Other patterns: fake sites, QR-code login hijack, fake bots, fake gambling sites. — [cs2.io](https://cs2.io/en/guides/scam-protection); [cs2skinprices](https://cs2skinprices.com/trading/cs2-skin-scams); [csdrop](https://blog.csdrop.com/cs2-gambling-scams-a-complete-guide-to-spotting-fake-betting-sites/)

**Trade reversals (Steam Trade Protection)**
- Live for CS2 since July 2025. Items received in trades are locked for 7 days and can't be re-traded or sold on Steam Market, and the sender can reverse during that window. Reversal is all-or-nothing for eligible trades in the prior 7 days. The reverser reportedly gets a 30-day trade/market restriction that Support can't lift. Some marketplaces now hold seller payouts 7 days in escrow. — [lis-skins](https://lis-skins.com/blog/steam-trade-protection/); [SteamAnalyst trade holds (2026)](https://www.steamanalyst.com/guides/trade-holds-bans); [Skinvault](https://skinvault.gg/blog/cs2-trade-protection-explained/); [tradeit.gg](https://tradeit.gg/blog/trade-protected-items/); [caserush](https://www.caserush.gg/learn/cs2-trade-protection-explained)
- These sources are third-party, not Valve docs. The 30-day penalty is unverified against Valve's FAQ.

**Automation and Steam bans**
- On 2026-03-26 Valve banned about 960,000 CS2 farming-bot accounts in one action (CS2 lead Ido Magal). Bans are "permanent, non-negotiable". Inventories on banned accounts become untradeable. Trackers report further waves on 2026-06-19 and 2026-08-06 (case-farm), unverified. — [PCGamesN](https://www.pcgamesn.com/counter-strike-2/cs2-ban-wave-farming-bots); [esports-news.co.uk](https://esports-news.co.uk/2026/03/27/cs2-bots-banned/); [esportslegal.news](https://esportslegal.news/2026/04/01/valve-1-million-accounts-cs2-ban-wave/); [vac-ban.com](https://vac-ban.com/ban-history)
- A Steam forum thread reports a trade ban after years of CSFloat buying and selling (anecdote, cause unknown). — [Steam forum](https://steamcommunity.com/discussions/forum/1/601904257990420691)
- No source found showing Valve specifically targeting market-buying bots in 2026 (gap).

**Marketplace ToS / platform risk**
- Automated buying "may violate CSFloat ToS" (seller thread). Unofficial CSFloat docs say mutation routes (buy/offer) are tightly rate-limited. — [elitepvpers](https://www.elitepvpers.com/forum/counter-strike-trading/5325868-csfloat-market-sniper-bot.html); [csfloatapi.com](https://csfloatapi.com/conventions/)
- BitSkins announced a shutdown on 2026-05-30, citing "legal and technical constraints", with a withdrawal window followed by going offline. Items in active listings may be locked until delisted. — [cs2gambling.com](https://cs2gambling.com/news/bitskins-shuts-down-cs2-marketplace-closure)
- Buff163 is largely closed to foreigners (selling to foreigners closed May 2024, per a third party). Top-up credit is not withdrawable, only sale proceeds. — [cs2skinsmarket](https://cs2skinsmarket.gg/marketplaces/buff-163/); [counterstrikeonline](https://counterstrikeonline.org/markets/buff163); [cs2-inventory](https://cs2-inventory.com/en/blog/how-to-use-buff163-from-eu-or-us)
- Third-party sites can freeze funds, change fees, exit or lose banking, and recourse is a support ticket. — [esportnow](https://esportnow.gg/cs2/news/how-to-trade-cs2-skins-safely-2026-guide)

**Valve-driven market shocks**
- The 2025-10-23 patch allowed 5 Covert skins to be traded up into a knife or gloves. Knife prices fell about 50-60% within hours, while Covert skins rose. Market-cap loss estimates vary widely ($2bn per esports-news vs a $609M to $337M segment per csmarketcap), and Lis-Skins disputed calling it a "crash". — [esports-news.co.uk](https://esports-news.co.uk/2025/10/23/counter-strike-skins-market-losses-2bn-of-value-overnight-after-knife-trade-up-update/); [csmarketcap](https://csmarketcap.com/blog/market-insights/cs2-knife-trade-up-update-the-272m-market-crash); [lis-skins](https://lis-skins.com/blog/what-will-happen-to-the-skin-market-after-the-cs2-update/); [esports.gg](https://esports.gg/news/counter-strike-2/knives-trade-up-contracts-cs2-update/)

**Tax**
- Skins are generally treated as property, so each disposal can be a taxable event (vendor blog, not authoritative). — [floatpeak](https://floatpeak.com/trading/cs2-skin-trading-tax-guide/)
- Germany: private sales of "other assets" within 12 months fall under §23 EStG at the personal income-tax rate (tax-free after 12 months). Floatpeak cites a €600 threshold and a 25% rate, which conflicts with the §23 text. The threshold is believed raised to €1,000 for recent years (unverified). A high-frequency bot could also be classed as a commercial trade (Gewerbe) — inference, not sourced. — [JustAnswer DE](https://www.justanswer.de/steuerberater/rtruk-hallo-ich-bin-sammler-von-virtuellen-g-tern-cs-go-skins.html); [floatpeak](https://floatpeak.com/trading/cs2-skin-trading-tax-guide/)
- US: a marketing site claims casual sales "typically don't trigger obligations", with no IRS citation, so it is unreliable. — [rapidskins](https://www.rapidskins.com/blog/is-selling-cs2-skins-legal)

### Inferences (mitigation checklist)
- **Account separation:** run the bot on a dedicated trading Steam account with Steam Guard Mobile, never the main inventory account. Keep minimal value on it and sweep profits out.
- **API key hygiene:** never enter Steam credentials or the API key on third-party sites. Periodically check steamcommunity.com/dev/apikey for unknown keys (alert if one appears). Store marketplace API keys in a secrets manager and rotate them.
- **Trade confirmation:** if using automated confirmations (e.g. steam-totp / shared_secret), whitelist only expected counterparties and items. This is a high-value secret, so isolate it.
- **Reversal risk:** for anything bought peer-to-peer with Trade Protection, count capital as locked for 7 days and model the reversal probability. Prefer platforms that escrow seller payout so the marketplace absorbs the reversal risk.
- **ToS/ban risk:** stay within documented rate limits, honor 429/X-RateLimit headers, add human-like jitter, cap daily buys, and avoid Steam Community Market automation at scale.
- **Platform risk:** keep only working balances on any single marketplace, withdraw regularly, and diversify across 2-3 venues.
- **Event risk:** monitor CS2 patch notes and Valve blog. Halt buying automatically on a major update (a kill switch on big index moves).
- **Tax:** log every buy and sell (timestamp, price, fees, platform) from day one, consult a local tax adviser, and avoid gambling-site deposits and withdrawals.

### Gaps
- No primary Valve doc retrieved for Trade Protection details or for Steam Subscriber Agreement automation clauses.
- No authoritative IRS, UK HMRC or EU guidance specific to skins was found. Chargeback mechanics (card payments to marketplaces) were not researched in this pass.

## 5. Where competition is lowest

### Takeaway
No hard data exists on competition by niche. Indirect evidence suggests generic "X% under reference" snipes on liquid items are the most contested, while items whose value depends on complex attributes (pattern seeds, fade %, sticker combos, charms) and slower or less-indexed venues are less contested but riskier to price.

### Cited Findings
- Off-the-shelf bots and alert services key on discount vs reference price plus simple float thresholds, e.g. a max-float filter of 0.07. — [elitepvpers](https://www.elitepvpers.com/forum/counter-strike-trading/5325868-csfloat-market-sniper-bot.html); [csgo-market-sniper](https://github.com/sotolko/csgo-market-sniper); [CSWatcher](https://cswatcher.com/guides/csfloat-alerts)
- Low float only adds value on certain items, e.g. no premium for a low-float FT AK-47 Elite Build (2018 Steam thread, anecdotal). — [Steam forum](https://steamcommunity.com/app/730/discussions/0/364041517008577658)
- Pattern premiums are seed-specific and tiers are community-defined (e.g. AK-47 Case Hardened #661). Gating backside blue % behind CS2BlueGem's top tier implies the data is costly or scarce. — [SteamAnalyst blue gem](https://www.steamanalyst.com/guides/blue-gem); [CS2BlueGem API](https://app.csgobluegem.com/api/index.html)
- Since the October 2025 trade-up change, Covert skins have a new input-value floor. — [esports.gg](https://esports.gg/news/counter-strike-2/knives-trade-up-contracts-cs2-update/)

### Inferences (unverified, to test empirically)
- **Less contested:**
  - Pattern-dependent items priced by seed (Case Hardened blue %, Fade %, Doppler phases, Marble Fade patterns), especially mid-tier patterns the generic alert tools ignore.
  - Sticker/charm combos on cheap skins where the reference price ignores the applied items.
  - Steam Market listings with fresh masked links that marketplaces don't index.
  - Venues outside the alert services' coverage.
  - Off-peak hours for the dominant trader time zones (EU/CN evenings are likely busiest), which is untested.
- **Low-to-mid price range ($5-200):** a likely sweet spot. Professional snipers focus on high-value items, and very cheap items don't cover fees.
- **Trade-up input arbitrage** (buying Covert/Classified inputs below the expected trade-up value) is model-driven rather than speed-driven, but now heavily analyzed post-October 2025.
- **Most contested:** CSFloat `most_recent` listings at a big discount on liquid items, and low-float thresholds on popular skins.

### Gaps
- No data on time-of-day listing or snipe patterns, competitor counts per niche, or success rates for any strategy. Reddit market-forum threads were not reachable via search.
- Allowlist csboard.com, cswatcher.com, pricempire.com and caserush.gg in the session network settings to verify the pages above directly.

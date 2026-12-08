# CS2 Skin Marketplaces: Fees, Cash-out, APIs and Bot Rules (research as of 2026-12-08)

**How this was researched and what to trust.** The session's network blocked direct fetches of docs.skinport.com, docs.csfloat.com and csdb.gg (DNS refused). So nearly every number below comes from **web-search summaries of third-party review and aggregator sites**, not from the official fee pages, which I could not open. Fees on these sites change often, and the aggregators disagree with each other. Treat every fee here as **"reported, not verified"** and check it against the platform's own /fees page before coding it into a bot. Note also that "steamdb.com/en/markets/..." is a **third-party review site**. It is not the well-known SteamDB (steamdb.info), and its trust level is unknown.

---

## 1. Fees, cash-out methods and payout delays per marketplace

### Takeaway
On reported figures, the cheapest venues to sell on are YouPin (about 1%, China-only cash-out), CSFloat (2%), Buff163 / BUFF Market (about 2.5–3%) and DMarket (2% on liquid items). Steam is the most expensive at 15%, and its proceeds can't be cashed out. Buyer fees are about 0% almost everywhere. Since Valve's Trade Protection change in July 2025, essentially every P2P venue holds the seller's money for about 7–8 days. **BitSkins reportedly shut its CS2 market on 30 June 2026**, so a bot should drop it.

### Cited Findings

**CSFloat (P2P)**
- Seller fee 2%, buyer fee 0%. The 2026 comparison pages all show this, and no 2026 fee change was found — [skinedge.net](https://skinedge.net/compare/cs2-marketplace-fee-comparison); [cs2skinsmarket.gg](https://cs2skinsmarket.gg/cheapest-cs2-skin-marketplace/); [csdb.gg CSFloat review](https://csdb.gg/trading-site/csfloat/)
- Cash-out goes to a bank via Stripe or as USDC on Polygon. The payout fee is tiered from 0.5% to 2.5% and falls as cumulative sales volume rises. USDC is reportedly free of gas fees — [csdb.gg CSFloat](https://csdb.gg/trading-site/csfloat/); [steamdb.com (3rd-party) CSFloat](https://www.steamdb.com/en/markets/csfloat)
- Conflict: one review lists a 0.5% withdrawal fee plus PayPal and Ethereum options, with PayPal adding 2–4%. SteamAnalyst lists PayPal, crypto and bank. Neither is primary — [sih.app](https://sih.app/reviews/csfloat); [SteamAnalyst](https://www.steamanalyst.com/guides/marketplaces/csfloat)
- One estimate puts the all-in cost including withdrawal at about 2–4% — [search summary of 2026 comparisons, e.g. betrefs.gg](https://betrefs.gg/cs2-trading-fees)
- Seller proceeds are held until the 7-day Trade Protection window closes — [steamdb.com (3rd-party) CSFloat](https://www.steamdb.com/en/markets/csfloat)

**Skinport (bot-held / escrow)**
- Standard seller fee was cut from 12% to 8% in July 2025, with a tracker dating it 18 July 2025. Items of €1,000 or more pay 6% (one source says USD/EUR 1,000+). Private listings were cut from 6% to 2% and don't appear in the public market — [Skinport blog: Lower fees for everybody](https://skinport.com/blog/lower-fees-for-everybody); [Skinport blog: private listings](https://skinport.com/blog/lower-fees-private-listings); [csdb fee tracker](https://csdb.gg/trading-sites/fee-tracker/)
- Buyer fee 0%. Cash-out reportedly by bank transfer only, with a 0% payout fee — [csdb.gg Skinport](https://csdb.gg/trading-site/skinport/)
- Skinport already holds the item when it sells, so a sale isn't exposed to trade reversal. Cash-out timing depends on payout processing and KYC — [steamdb.com (3rd-party) Skinport](https://www.steamdb.com/en/markets/skinport)
- A price-basket study found the same basket cost 9.4% more on Skinport than on CSFloat — [search summary of 2026 comparisons](https://cs2skinsmarket.gg/cheapest-cs2-skin-marketplace/)

**Buff163 (NetEase, China) and BUFF Market (international)**
- Seller fee is reported at 2.5% by a SteamAnalyst guide updated April 2026. The steamdb.com review (verified 2 July 2026) says 3% in one place and 2.5% in its fee matrix, so the figure is unconfirmed — [steamdb.com (3rd-party) Buff163](https://www.steamdb.com/en/markets/buff163); [SteamAnalyst how to use Buff163](https://www.steamanalyst.com/guides/how-to-use-buff163)
- Non-Chinese users reportedly can't withdraw fiat. Withdrawal via Alipay or WeChat is limited to verified Chinese residents, and listing reportedly needs a Chinese bank account or Alipay. Buff163 has reportedly blocked non-Chinese sellers since May 2024 — [steamdb.com Buff163](https://www.steamdb.com/en/markets/buff163); [Sportskeeda](https://www.sportskeeda.com/esports/news-popular-cs2-skins-marketplace-buff163-reportedly-halts-sales-outside-china)
- BUFF Market, the international version with global payment support, charges a seller fee of about 2.5% — [search summary of 2026 comparisons, e.g. csmarketcap](https://csmarketcap.com/blog/tips-for-beginners/best-cs2-skin-markets-compared-2026-fees-safety-where-to-sell)

**Youpin898 (UU / 悠悠有品)**
- Seller fee 1%, no buyer fee, no deposit or withdrawal fee. Payouts are in RMB to Alipay, WeChat Pay or a Chinese bank. Funds release after Steam holds of up to 8 days (15 days on unsecured accounts). The page was verified 1 July 2026 — [steamdb.com (3rd-party) Youpin](https://steamdb.com/en/markets/youpin); [SteamAnalyst Youpin](https://www.steamanalyst.com/marketplace/youpin); [Pricempire Youpin](https://pricempire.com/cs2-marketplaces/youpin)
- No source covered the rental/lease terms. ECOSteam, a Chinese newcomer, offers skin rental with a 0% seller fee and a 1% withdrawal fee — [SteamAnalyst ECOSteam](https://www.steamanalyst.com/marketplace/ecosteam)

**DMarket**
- Seller fees conflict:
  - one source says 2% on standard CS2 items
  - another says 2% on liquid items and up to 10% on illiquid ones
  - another lists tiers of 7% standard, 5% high-volume and 3% premium
  - another gives a 5–8% range
  
  DMarket's own blog posts announce fee reductions, but the current numbers weren't retrieved — [DMarket blog: understanding fees](https://dmarket.com/blog/understanding-fees-on-dmarket); [DMarket blog: new decreased sell fees](https://dmarket.com/blog/new-decreased-sell-fees-on-dmarket/); [csmarketcap DMarket](https://csmarketcap.com/markets/dmarket); [Pricempire DMarket](https://pricempire.com/cs2-marketplaces/dmarket)
- Targets (buy orders): DMarket says the buyer pays exactly the posted Target amount, with no added fee. A third-party guide says filling a Target costs the seller 5% instead of 2%. These are unreconciled — [DMarket blog](https://dmarket.com/blog/understanding-fees-on-dmarket); [SteamAnalyst DMarket guide](https://www.steamanalyst.com/guides/how-to-use-dmarket)
- Withdrawal: DMarket says it adds no fee on cash-outs and shows the rate on the withdrawal screen. Aggregators list 2% or 2.5%, and fees vary by region and method — [DMarket blog](https://dmarket.com/blog/understanding-fees-on-dmarket); [csmarketcap DMarket](https://csmarketcap.com/markets/dmarket)

**Waxpeer (P2P, crypto)**
- Seller fee is commonly 6%. One review gives tiers of 6% for new users, 5% for regulars and 4% for high volume. The ToS reportedly allows 0–20% — [csdb.gg Waxpeer](https://csdb.gg/trading-site/waxpeer/); [skinbase.io Waxpeer](https://skinbase.io/cs2-marketplaces/waxpeer); [SteamAnalyst Waxpeer](https://www.steamanalyst.com/guides/marketplaces/waxpeer)
- Cash-out is mainly crypto (USDT TRC-20/ERC-20, LTC, TRX), with a reported 2% fee; another source says 0%. A newer review reports that **PayPal and zero-fee Steam-balance withdrawals were added in March 2026**, but this is unverified. There are chronic complaints about delays, and the trust score is 2.6/5 on one site versus 4.5 on Trustpilot per another — [csdb.gg Waxpeer](https://csdb.gg/trading-site/waxpeer/); [steamdb.com Waxpeer](https://steamdb.com/en/markets/waxpeer); [csdb Waxpeer review](https://csdb.gg/waxpeer/review)

**Market.CSGO (market.csgo.com, formerly csgo.tm)**
- Seller fee is mostly reported at 5% with a 0% buyer fee. An older guide says 2%, which is probably outdated — [csdb.gg Market.CSGO](https://csdb.gg/trading-site/market-csgo/); [SteamAnalyst Market.CSGO](https://www.steamanalyst.com/guides/marketplaces/csgomarket); [steamdb.com csgotm](https://www.steamdb.com/en/markets/csgotm)
- Withdrawal sources conflict. One says 5% of the amount, with fixed fees on small sums. Another says the platform takes no commission but the processor takes 1–5%, plus crypto network fees. All agree the exact fee is shown before you confirm — [sih.app Market.CSGO](https://sih.app/reviews/marketcsgo); [csdb promo/review page, updated Aug 2026](https://csdb.gg/trading-site/market-csgo/promo-code/)

**Steam Community Market**
- The fee is a 5% Steam fee plus a 10% CS2 game fee, about 15% in total. Valve's FAQ frames it as added on top of the seller's asking price, so the buyer pays it. In practice the seller nets about 85% of the buyer price — [Steam Support FAQ](https://help.steampowered.com/faqs/view/61F0-72B7-9A18-C70B); [csdb Steam](https://csdb.gg/trading-site/steam/); [SteamAnalyst Steam](https://www.steamanalyst.com/marketplace/steam)
- Proceeds stay in the Steam Wallet. You cannot withdraw cash — [Steam Support FAQ](https://help.steampowered.com/faqs/view/61F0-72B7-9A18-C70B); [SteamAnalyst how to use Steam Market](https://www.steamanalyst.com/guides/how-to-use-steam-market)
- The third-party marketplaces tracked by steamdb.com have a median seller fee of 3%, against Steam's 15% — [steamdb.com statistics](https://www.steamdb.com/en/skins/cs2/statistics)

**BitSkins**
- Reportedly **shut down its CS2 marketplace on 30 June 2026**, disabling automated withdrawals, with legal and VAT pressures cited. Earlier, in March 2026, it had a 10% seller fee and a 4% withdrawal fee — [steamdb.com BitSkins](https://steamdb.com/en/markets/bitskins); [csdb rankings](https://csdb.gg/roulette-sites/); [skinbase.io BitSkins (Mar 2026)](https://skinbase.io/cs2-marketplaces/bitskins)

**CS.Money (bot trading plus a marketplace)**
- Marketplace sales cost 5%, or 3% above $1,000. The bot-trade spread isn't published. Cash-out is reportedly by Visa only, with a $10 minimum, and is not available in the US, Canada or South Korea. There was a reported $10M bot-inventory hack in 2022 — [csdb CS.Money](https://csdb.gg/trading-site/cs-money/); [take.skin](https://take.skin/blog/is-cs-money-legit)

**Tradeit.gg (bot trading)**
- No published fee table. The effective spread is estimated at 5–13% by csdb and 5–7% by SteamAnalyst. There is no direct balance withdrawal; the flip loop takes about 7–14 days. An older source says crypto-only cash-out — [csdb Tradeit](https://csdb.gg/trading-site/tradeit-gg/); [SteamAnalyst Tradeit](https://www.steamanalyst.com/guides/marketplaces/tradeit); [csgoskins.gg Tradeit](https://csgoskins.gg/markets/tradeitgg)

**White.market**
- Seller fee 5%, buyer fee 0%. Cash-out is crypto only per the official FAQ, with no verified fiat route — [csdb waxpeer-vs-whitemarket](https://csdb.gg/trading-sites/compare/waxpeer-vs-whitemarket/)

**SkinBaron (EU)**
- Items under €999 reportedly pay a 15% seller fee, the same as Steam. Items of €999 or more pay 2%. Payout is by bank — [search summary; eneba hub](https://www.eneba.com/hub/?p=71588) (low confidence)

**Lis-skins**
- Seller fee sources conflict. SteamAnalyst says 5%. steamdb.com says 10% for instant sales, crypto withdrawal at 0.4% plus the network fee, and bank card at 3.5% + €0.50. Payouts wait out the 8-day window until the account passes KYC and has $50 in cumulative sales. One source claims an effective cut of about 40%, which is likely outdated — [SteamAnalyst Lis-skins](https://www.steamanalyst.com/guides/marketplaces/lisskins); [steamdb.com Lis-skins](https://www.steamdb.com/en/markets/lis-skins); [csmarketcap Lis-skins](https://csmarketcap.com/markets/lis-skins)

**Newcomers and others named in 2026 comparisons:** BUFF Market (international Buff), ECOSteam (China, rental), GamerPay, CSBoard (P2P), SkinsMonkey, CS.Deals, C5Game (China) — [csdb comparison pages](https://csdb.gg/trading-sites/compare/csfloat-vs-gamerpay/); [SteamAnalyst ECOSteam](https://www.steamanalyst.com/marketplace/ecosteam); [SteamAnalyst c5game comparison](https://www.steamanalyst.com/cheaper-than-chinese-markets?vs=c5game). Their fees were not researched in detail.

### Inferences
- For a Western bot, the realistic venues for selling to cash are CSFloat (2% plus 0.5–2.5% payout), Skinport (8% / 6% / 2% private, free bank payout), DMarket, Market.CSGO and Waxpeer (5–6%, crypto). Buff and YouPin are cheapest but need a Chinese identity or Alipay to cash out.
- Steam is useful as a sell venue only if you need wallet balance. The 15% fee makes it a buy-side or price-reference venue.
- Model fees per venue as `seller_fee(price, tier, private) + payout_fee(method, volume)`. Then treat capital as locked for about 8 days per round trip.

### Gaps
- None of the official fee pages (csfloat.com/fees, skinport.com/fees, dmarket fees, waxpeer, market.csgo.com/fees) could be fetched. Every number above is secondary.
- No reliable minimum or maximum withdrawal limits were found for most venues. The only one is CS.Money's $10 minimum.
- I couldn't confirm DMarket's current fee formula, SkinBaron's 15% tier, or Waxpeer's March 2026 PayPal option.

---

## 2. Public APIs: what they expose, rate limits, caching, auth

### Takeaway
CSFloat, Skinport, DMarket, Waxpeer and Market.CSGO all have APIs and are commonly used by bots. Skinport's public data API is heavily rate-limited (8 requests per 5 minutes on /v1/items) and is cached. CSFloat needs an API key in a header and exposes listings and buy orders. Buff and YouPin have no official public API that I could find; people use scrapers. No official rate-limit numbers were retrieved for CSFloat, DMarket, Waxpeer or Market.CSGO.

### Cited Findings
- **Skinport:** `GET /v1/items` needs no auth and allows **8 requests per 5 minutes**. The docs tell you to rely on cached responses. The exact cache duration, commonly cited as 5 minutes, was **not confirmed**: the docs' Cache section text was empty in the search snippet — [docs.skinport.com/items](https://docs.skinport.com/items). An API key from account settings is used for authenticated calls, according to an unofficial wrapper — [PyPI skinport.py](https://pypi.org/project/skinport.py/)
- **CSFloat:** official API documented at csfloat.com/api. It covers listings, item details and user data, and needs authentication. Wrappers authenticate with an API key in a header (`X-API-Key` or Authorization). Exceeding the rate limit returns HTTP 429, and a Node SDK parses limit/remaining/reset headers, but no numbers were found. Unofficial Rust and Python wrappers expose buy orders for a listing, your own buy orders, and creating and deleting buy orders — [cspriceapi CSFloat](https://cspriceapi.com/csfloat-api); [csfloat-node-sdk docs](https://csfloat-node-sdk.vercel.app/docs/getting-started); [csfloat-rs client](https://docs.rs/csfloat-rs/0.2.0/src/csfloat_rs/client.rs.html); [PyPI csfloat-api](https://pypi.org/project/csfloat-api/1.0.1)
- **DMarket:** an official Trading API at api.dmarket.com with an OpenAPI/Swagger spec. It covers buying, inventory and targets (buy orders), and API keys are generated in account settings. DMarket markets it explicitly for automated trading — [DMarket swagger](https://docs.dmarket.com/v1/swagger.html); [DMarket blog: API for automated trading](https://dmarket.com/blog/dmarket-api-for-automated-trading); [apis.io DMarket Buy Items API](https://apis.io/apis/dmarket/dmarket-buy-items-api/)
- **Waxpeer:** official docs at api.waxpeer.com/docs. The Node wrapper documents the API plus a **trade websocket**. Waxpeer is "popular among bot traders and automated trading systems" and is used to list inventory at volume — [npm waxpeer](https://www.npmjs.org/package/waxpeer); [@darkgl/waxpeer README](https://app.unpkg.com/@darkgl/waxpeer@1.8.9/files/README.md); [SteamAnalyst Waxpeer](https://www.steamanalyst.com/guides/marketplaces/waxpeer)
- **Market.CSGO:** API v2 docs at market.csgo.com/docs-v2, with community Node and Python wrappers — [GitHub malsatin/market-csgo-api](https://github.com/malsatin/market-csgo-api); [GitHub OliverTrust/csgo_market_api](https://github.com/OliverTrust/csgo_market_api)
- **Buff163:** I found no official public API. Commercial scrapers exist, e.g. an Apify Buff163 scraper — [Apify Buff163 scraper](https://apify.com/plum_vegetable/buff163-scraper)
- **Aggregators:** paid price APIs such as cspriceapi.com aggregate CSFloat, Steam and other venues — [cspriceapi](https://cspriceapi.com/steam-api)
- A community collection of CS2 marketplace API docs exists on GitHub — [tavindev/API-Docs](https://github.com/tavindev/API-Docs)

### Inferences
- Skinport's 8 requests per 5 minutes on cached data makes it unsuitable as a real-time sniping feed. It's fine for periodic price snapshots. Fast reaction would need its websocket sale feed or the site itself, which I could not verify.
- CSFloat (float, paint seed and stickers per listing, plus buy orders) and DMarket and Waxpeer (purchase endpoints, websockets) are the most bot-friendly data and execution venues.

### Gaps
- No official rate-limit figures for CSFloat, DMarket, Waxpeer or Market.CSGO. The official docs couldn't be fetched.
- I couldn't verify whether Skinport has a purchase or listing API (my belief is that its public API is read-only, but that is unverified), or the details of the Skinport sales-history endpoint and websocket.
- I couldn't confirm which APIs expose float, paint seed and stickers, apart from CSFloat, where they're implied by the product.

---

## 3. Terms of service on automated trading / bots

### Takeaway
DMarket, Waxpeer and Market.CSGO openly market their APIs for automated trading. CS.Money's ToS prohibits automated tools "not provided by the platform". I couldn't retrieve CSFloat's, Skinport's or Buff's terms on bots, so that remains unverified. Steam-side bot risk is real but poorly sourced.

### Cited Findings
- DMarket promotes its API for automated trading — [DMarket blog](https://dmarket.com/blog/dmarket-api-for-automated-trading)
- Waxpeer's API is popular among bot traders and automated systems — [SteamAnalyst Waxpeer](https://www.steamanalyst.com/guides/marketplaces/waxpeer)
- CS.Money's terms prohibit robots, scrapers or other automated tools not provided by the platform for access or data extraction — [CS.Money ToS](https://cs.money/de/tos/)
- A competitor blog claims Steam's Subscriber Agreement bans automated trading services, at the risk of a permanent ban and loss of inventory. This is a self-interested source and unverified — [csboard.com blog](https://csboard.com/en/blog/cs2-skin-trading-bots-are-dead-why-p2p-is-the-only-safe-way-to-trade-in-2026)
- Steam game bans are permanent and Steam doesn't disclose the reason, but the page doesn't mention trading bots — [Steam Support](https://help.steampowered.com/faqs/view/07AF-502E-A104-BD4B)

### Inferences
- Using official API keys within published rate limits on venues that advertise APIs (DMarket, Waxpeer, Market.CSGO, CSFloat) is the lowest-risk path. Scraping sites like Buff or CS.Money risks account action.

### Gaps
- I couldn't retrieve the ToS for CSFloat, Skinport, Buff163, YouPin, DMarket, Waxpeer or Market.CSGO, and found no documented bot bans or API-key revocations.

---

## 4. Buy orders / bids

### Takeaway
Confirmed buy-order venues are DMarket ("Targets"), CSFloat (buy orders exposed via the API) and Steam (native buy orders). For the others, I found no information in this pass.

### Cited Findings
- DMarket Targets: the buyer pays the posted amount with no added fee. A seller fee for filling a Target is possibly 5% (disputed) — [DMarket blog](https://dmarket.com/blog/understanding-fees-on-dmarket); [SteamAnalyst](https://www.steamanalyst.com/guides/how-to-use-dmarket)
- CSFloat buy orders can be created, listed and deleted through API wrappers — [csfloat-rs](https://docs.rs/csfloat-rs/0.2.0/src/csfloat_rs/client.rs.html)

### Gaps
- Buy-order support on Skinport, Waxpeer, Market.CSGO, Buff (which my background knowledge says has 求购, i.e. buy orders) and YouPin was not verified in this pass.

---

## 5. Volume / liquidity and cross-venue price differences

### Takeaway
There is no reliable 2026 market-share split by venue. The total CS2 item market was about $5.19B on 23 November 2026 per Pricempire, down about $5.2B from its October 2025 record. Buff and CSFloat are usually the cheapest places to buy. Steam trades at a premium (one snapshot showed it about 27% above CSFloat), but its 15% fee and wallet-only proceeds offset that premium.

### Cited Findings
- Pricempire put the CS2 item market at $5.19B on 23 November 2026. That is $5.2B below the October 2025 record and the lowest since December 2024. CSMarketCap's figures differ (its record was $8.71B in March 2026) — [steamdb.com market below crash](https://steamdb.com/en/cs2/cs2-skin-market-below-crash-bottom)
- Skin trading volume was $4.2B in 2025, up 20% year on year — [Streams Charts](https://streamscharts.com/news/how-has-cs2-skin-economy-shaped-streaming-trends)
- Across three sites in a November 2026 CSMarketCap sample, MarketCSGO had 75.2% of items sold and 58.9% of money. This was a narrow sample — [csmarketcap blog](https://csmarketcap.com/de/blog/market-insights/we-checked-where-the-money-really-goes-in-cs2)
- In a single-item snapshot on 26 June 2026, Steam was about 27% above CSFloat, and Buff163 was about 2% above CSFloat — [steamdb.com souvenir package](https://steamdb.com/th/skins/cs2/souvenir-packages/austin-2025-inferno-souvenir-package)
- Buff163 often has the lowest prices on popular skins, while Steam can be cheaper on low-demand items. Steam prices all items with the same name identically, regardless of float or pattern, whereas Buff and CSFloat price individual attributes — [arbitrage guide (low-quality)](https://gratorama777-com.pages.dev/market-arbitrage-guide)
- SteamAnalyst runs a live "cheaper than Chinese markets" comparison tool against Buff163 and C5Game — [SteamAnalyst](https://www.steamanalyst.com/cheaper-than-chinese-markets?vs=buff163)

### Gaps
- No per-venue volume share for Buff, YouPin, CSFloat or Steam was found. No systematic Buff:CSFloat:Steam ratio was found; the ones above are single snapshots.

---

## 6. Valve Trade Protection (July 2025) and its effect on markets

### Takeaway
Since 16 July 2025, trades of CS2 items can be reversed for 7 days, and protected items can't be traded onward or modified during that window. Marketplaces responded by holding seller payouts for about 7–8 days. Instant cash-out effectively no longer exists. Bot-held venues such as Skinport are less exposed to reversals at the point of sale.

### Cited Findings
- Released 16 July 2025. Users can reverse CS2 trades made in the last 7 days from their Trade History page, and protected items can't be traded or modified during that window — [PC Gamer](https://www.pcgamer.com/games/fps/steam-will-let-you-reverse-your-last-7-days-of-cs2-and-soon-other-trades-if-you-accidentally-swap-your-usd10-000-ak-47-for-some-magic-beans); [Strafe](https://www.strafe.com/news/read/what-is-trade-protection-counter-strikes-new-anti-scamming-measure/)
- In the launch week, tracked marketplaces recorded 5.72M sales worth $258M, down from 8.97M sales worth $378M the week before, and recovered within weeks. This is single-source — [csmarketcap](https://csmarketcap.com/de/blog/valves-7-day-trade-lock-cut-cs2-trading-by-a-third-in-one-week)
- "Since July 2025 all platforms have a mandatory 7-day hold", with no instant cash-out in 2026 — [eneba hub](https://www.eneba.com/hub/?p=72466)
- The worst case is about 8 days — [steamdb.com Skinport](https://www.steamdb.com/en/markets/skinport); Youpin: up to 8 days, 15 on unsecured accounts — [steamdb.com Youpin](https://steamdb.com/en/markets/youpin)
- CS.Money says trades through its own bots can't be cancelled by the platform — [CS.Money trade protection FAQ](https://cs.money/jp/faq/trade-protection/)
- Sources conflict on whether the protection applies to Steam Community Market sales — [search summary](https://allthings.how/cs2-steam-market-trade-cooldown-change-explained/)

### Inferences
- A bot's capital turns over at most about every 8 days per P2P flip, so annualised return depends on the hold more than on fee differences. Venues that sell from bot-held stock, such as Skinport, let you sell instantly once the item is deposited.

### Gaps
- No primary-source description of each marketplace's current hold or settlement mechanics. "Trade-locked item" sale features weren't verified.

---

## 7. Steam balance to cash

### Takeaway
Steam Wallet funds can't be withdrawn. Proceeds of about 85% are wallet-only. Third-party venues, including Waxpeer's reported March 2026 Steam-balance option, are how traders convert. I found no sourced current market rate for converting Steam balance to cash.

### Cited Findings
- Wallet-only, no cash withdrawal — [Steam Support FAQ](https://help.steampowered.com/faqs/view/61F0-72B7-9A18-C70B)
- Waxpeer reportedly offers zero-fee Steam-balance withdrawals (March 2026, unverified) — [search summary](https://csdb.gg/trading-site/waxpeer/)

### Gaps
- No sourced balance-to-cash rate. My background knowledge suggests roughly 60–75% historically, but that is **unverified** and shouldn't be used without a source.

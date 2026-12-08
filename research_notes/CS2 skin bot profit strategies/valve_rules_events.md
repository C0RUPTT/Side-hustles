# Valve CS2 Trading Rules and Price-Moving Events (as of 8 Dec 2026)

Research method note: Direct page fetches were blocked in this session (pcgamer.com, steamdb.com, talkesport.com did not resolve), so findings below are from search-engine result summaries of the linked pages. Treat exact figures as approximate and verify against the primary page before coding them into a bot. Many sources are skin-marketplace blogs with a commercial interest. Note also: "steamdb.com" is NOT the well-known SteamDB (steamdb.info); its figures are flagged as lower-confidence.

### Master timeline (dated, quick reference)
| Date | Event | Market effect (approx.) |
|---|---|---|
| 2 Oct 2024 | The Armory launched (~$15.99 pass, charms, Armory-only collections) | New supply channel; collections rotate out later |
| Oct 2024 (per one source) | 7-day re-trade / re-market restriction on CS2 items bought from store, trade offers, or Community Market | Constant 7-day capital lock |
| 15-16 Jul 2025 | Steam Trade Protection for CS2 goes live (7-day protected status, reversible trades) | Replaced classic trade-hold model for CS2; resale delayed 7 days |
| Oct 2025 | Armory rotation: Train 2025, Sport & Field, Sugarface 2, Elemental Craft removed (one guide) | Removal = supply stop |
| ~Oct 2025 | Valve reportedly bars skin-gambling sponsors at official CS2 events (single-outlet report) | Sentiment |
| 22/23 Oct 2025 | Trade-up change: 5 Covert -> knife/gloves of a collection in the contract | Market cap ~$6.08B -> ~$3.08B low (Pricempire via Tom's Hardware); knives/gloves -20% to -60%; Coverts spiked several hundred % |
| Oct 2025 | Pricempire market-cap record ~$10.41B (per steamdb.com; conflicts with $6B figures, likely different methodology) | |
| 17 Dec 2025 or 8-9 Jan 2026 | Rare drop pool (legacy cases from weekly care package) silently set to zero; no patch note | Legacy cases +double digits, some >60% in a month |
| 11/12 Mar 2026 | Sealed Dead Hand Terminal; 22 new gloves (first since Dec 2020); Recoil Case removed from active pool | Older gloves -3% to -9% (some >10%; one low-quality source says -15 to -35%); launch gloves inflated by 7-day lock |
| Apr 2026 | Market peak (CSlytics); mid-April Armory rotation (Train 2025, Sport & Field + stickers) | |
| 22 Apr 2026 | Trade offers containing CS2 items capped at 1,000 items | Bulk-transfer friction for bots/storage accounts |
| 21-22 May 2026 | IEM Cologne Major shop rework: no capsules, demand-priced (token) stickers, Souvenir-O-Matic; random souvenir drops ended | Full top-100 sticker set ~$19,447; most expensive sticker ~$1,522 |
| Late Jun 2026 (unconfirmed, one source) | Trade-protection unlock time moved from fixed daily time to hour-of-trade | Affects resale timing |
| Sep 2026 (unconfirmed, one source) | Valve cease-and-desist to a skinchanger operation | |
| Oct 2026 | Knife-trade-up anniversary: plain knives still 40-55% below Oct 2025 | |
| 24 Nov - 13 Dec 2026 | PGL Major Singapore: fixed-price stickers (Paper/Foil/Holo/Gold) in Major Hub, fixed-price Souvenir-O-Matic | Ongoing at time of writing |
| Apr -> Dec 2026 | Broad slump: Steam Market prices -42.7% from April peak (CSlytics); 7 cases ~-67%; Kilowatt $0.43 -> $0.09; Pricempire total $5.19B on 23 Nov 2026 | Lowest since Dec 2024 |

## 1. How Steam Trade Protection, trade holds and market holds work now

### Takeaway
Since 15-16 July 2025, CS2 items in trades arrive instantly but are "Trade Protected" for 7 days (cannot be re-traded, sold, consumed or modified), and within that window trades can be reversed, all-or-nothing, at the cost of a 30-day trade/market lock for the account that reverses. For a bot this means every acquired item is illiquid for 7 days and carries counterparty reversal risk until protection lifts. The only confirmed later rule change is the 1,000-item cap on trade offers (22 April 2026).

### Cited Findings
- Trade Protection for CS2 went live July 2025; received items are marked "Trade Protected" for seven days and cannot be traded again, consumed, or modified during that time; after 7 days they are freely tradable/sellable — [PC Gamer](https://www.pcgamer.com/games/fps/steam-will-let-you-reverse-your-last-7-days-of-cs2-and-soon-other-trades-if-you-accidentally-swap-your-usd10-000-ak-47-for-some-magic-beans); [Dot Esports](https://dotesports.com/counter-strike/news/cs2-skin-collectors-can-finally-breathe-a-sigh-of-relief-thanks-to-new-steam-feature)
- Launch date given as July 15, 2025 by some and July 16, 2025 by others — [cs2news/bo3 coverage summarized via](https://bo3.gg/news/cs2-update-fixes-character-textures-and-caps-trade-offers-at-1000-items); [exitlag guide](https://www.exitlag.com/blog/steam-account-security-for-cs2/)
- Reversal is all-or-nothing: starting a reversal unwinds ALL trades containing Trade Protected items from the previous seven days, including unrelated legitimate trades — [Skinport](https://skinport.com/blog/how-to-reverse-cs2-trades); [csdb.gg](https://csdb.gg/cs2-trade-protection-update/)
- The account that initiates a reversal is locked from trading and the Community Market for 30 days; Steam Support reportedly cannot remove it; trade partners do not get the cooldown — [Skinport](https://skinport.com/blog/how-to-reverse-cs2-trades); [skinsmonkey](https://skinsmonkey.com/blog/cs2-trading-sites-trade-protection/)
- Reversal returns items only; money paid off-Steam (third-party site, PayPal, crypto) is not recovered — this is the main scam vector against sellers ("reversal scams") — [skinsmonkey](https://skinsmonkey.com/blog/cs2-trading-sites-trade-protection/); [lis-skins](https://lis-skins.com/blog/steam-trade-protection/)
- Reversal is distinct from undoing a completed Steam Community Market purchase — [PC Gamer](https://www.pcgamer.com/games/fps/steam-will-let-you-reverse-your-last-7-days-of-cs2-and-soon-other-trades-if-you-accidentally-swap-your-usd10-000-ak-47-for-some-magic-beans)
- Conflict on who can reverse: CSGOEmpire's notice says "either the sender or receiver can reverse"; most others say the initiating (victim) account reverses — [CSGOEmpire help](https://help.csgoempire.com/en/articles/11792613-trade-protection-update) vs [csdb.gg](https://csdb.gg/cs2-trade-protection-update/)
- Valve said it plans to extend Trade Protection to other games; one source says all items in a trade must share the same protection level, which blocks CS2-for-non-protected-game trades — [PC Gamer](https://www.pcgamer.com/games/fps/steam-will-let-you-reverse-your-last-7-days-of-cs2-and-soon-other-trades-if-you-accidentally-swap-your-usd10-000-ak-47-for-some-magic-beans); [tradeit.gg](https://tradeit.gg/blog/trade-protected-items/)
- CS2 items are not subject to classic escrow trade holds under the new system (Trade Protection is separate; other games still use trade holds) — [csdb.gg](https://csdb.gg/cs2-trade-protection-update/); [tradeit.gg](https://tradeit.gg/blog/trade-protected-items/)
- Classic Steam trade holds (still relevant for non-CS2 items/account state): up to 15 days; no hold once the Mobile Authenticator has been enabled 7 days; trades within first 7 days of adding authenticator can get up to 15-day hold; without Steam Guard enabled for 15 days you cannot trade or use the Community Market — [Steam Support](https://help.steampowered.com/en/faqs/view/34A1-EA3F-83ED-54AB); [Steam Support](https://help.steampowered.com/faqs/view/451E-96B3-D194-50FC)
- Separate 7-day re-trade/re-market restriction on CS2 items acquired from in-game store, trade offers and Community Market, dating from the Oct 2024 Armory update — [tradeit.gg](https://tradeit.gg/blog/trade-protected-items/) (single source; verify)
- 22 April 2026 patch (MISC): "Trade offers containing Counter-Strike 2 items are now limited to 1,000 items" — [bo3.gg](https://bo3.gg/news/cs2-update-fixes-character-textures-and-caps-trade-offers-at-1000-items); [xpgained](https://xpgained.co.uk/patch-notes/cs2-counter-strike-2-update-patch-notes-22nd-april-2026)
- Unconfirmed: a late-June 2026 change moved protection expiry from a single fixed daily time to the hour of the trade — single source summarized in search results ([csdb.gg](https://csdb.gg/cs2-trade-protection-update/)); UNVERIFIED
- Reversal is framed as a security-recovery tool for compromised accounts, not buyer's remorse — [csdb.gg](https://csdb.gg/cs2-trade-protection-update/)
- Launch gloves from the Dead Hand Terminal (Mar 2026) carried a 7-day trade lock that briefly suppressed Steam Market supply and inflated prices — [skinvs](https://www.skinvs.com/articles/dead-hand-gloves-ranked-by-real-market-price)

### Inferences
- Bot risk model: any item bought via trade is (a) unsellable for 7 days (price risk over 7 days), (b) reversible by the seller for 7 days. Pay-out to sellers for off-Steam purchases should ideally be deferred until protection expires, or priced with a reversal-risk premium. Major P2P marketplaces moved to such "pay after 7 days" models after July 2025 (consistent with the marketplace notices above).
- Because one reversal unwinds every protected trade in the last 7 days, an account trading with many counterparties is exposed to collateral unwinds; segregating inventory across accounts reduces blast radius, but the 1,000-item cap limits bulk moves between accounts.
- New-item launches (new cases/gloves) carry a 7-day supply drought on Steam Market that inflates early prices; a bot can short (sell/pre-sell) into that once locks clear.

### Gaps
- Could not retrieve Valve's own Trade Protection FAQ text; exact rules (who can reverse, unlock-time granularity, interaction with Market purchases) are from third-party summaries.
- No confirmed data on whether Valve changed the 30-day penalty or the 7-day window since launch.
- New-account restrictions specific to Trade Protection (e.g., limited accounts, $5 spend requirement) were not confirmed in sources found.

## 2. CS2 updates 2024-2026 that moved prices (magnitudes and speed)

### Takeaway
The single largest shock was the 22/23 Oct 2025 trade-up change (5 Covert -> knife/gloves): within hours, knives/gloves fell roughly 20-60% and total market cap roughly halved from ~$6B, while Covert skins spiked several hundred percent; a year later plain knives remain 40-55% below pre-update. Other notable movers were silent drop-pool removals (legacy cases +double digits), new glove release (older gloves single-digit to ~10% down), the Major shop rework (capsules gone, souvenir drops gone), and a broad 2026 demand slump (-42.7% since April).

### Cited Findings
**Oct 2025 knife/glove trade-up**
- Valve's update let players trade five Covert skins for a knife or gloves from a collection in the contract; date given as 22 Oct 2025 (most) or 23 Oct 2025 — [HLTV](https://www.hltv.org/news/43004/knife-trade-ups-and-return-of-retakes-headline-cs2-update); [Sportskeeda](https://www.sportskeeda.com/esports/why-cs2-skins-market-crash-today-october-23-2025-nearly-2-billion-market-cap-loss-explained)
- Pricempire market cap peaked at over $6.08B right before, then fell to a low of ~$3.08B — [Tom's Hardware](https://www.tomshardware.com/video-games/ludicrous-usd6-billion-counter-strike-2-skins-market-crashes-loses-usd3-billion-overnight-game-update-destroys-inventories-collapses-market)
- Other loss estimates: ~$1.7B ([Outlook Respawn](https://respawn.outlookindia.com/esports/esports-news/cs2-skin-market-loses-17-billion-in-value-after-valve-update)), ~$2B ([Notebookcheck](https://www.notebookcheck.net/Counter-Strike-2-patch-ravages-an-eye-watering-2B-from-skin-market-as-knives-gloves-become-craftable.1146430.0.html); [esports-news.co.uk](https://esports-news.co.uk/2025/10/23/counter-strike-skins-market-losses-2bn-of-value-overnight-after-knife-trade-up-update))
- Popular knives fell 20% to over 50% in the first day; one tracker shows a knife market-cap segment falling $609M -> $337M (-45%) — [esports.net](https://www.esports.net/wiki/guides/cs2-knives-skin-market-crash/); [Beebom](https://beebom.com/controversial-cs2-update-triggers-counter-strike-skin-market-crash-wiping-2-billion); headline claim "60% overnight" from [cs2skinsmarket.gg](https://cs2skinsmarket.gg/cs2-tradeup-5-covert-to-knife-or-gloves/)
- Projections had knife/glove prices stabilising at roughly half previous value — [Club386](https://www.club386.com/projections-estimate-cs2-knife-and-glove-prices-will-stabilise-at-half-their-previous-value/)
- Covert prices spiked as buyers stockpiled trade-up inputs — [white.market](https://white.market/blog/trading/tradeupknives); [PC Gamer](https://www.pcgamer.com/games/fps/valves-latest-counter-strike-2-update-flashbangs-entire-skins-market-headshots-speculators-and-clutch-defuses-inflationary-market-prices)
- One year later: knife/glove prices roughly halved within days; many standard knives still below pre-update; ordinary (non-rare-pattern) knives 40-55% below Oct 2025; many Coverts still several hundred % above pre-update; market back to ~$6B by Oct 2026 (gamertweak claim) — [gamertweak](https://gamertweak.com/one-year-after-valves-trade-up-update-where-the-cs2-skin-market-stands-now/); [key-drop](https://key-drop.com/blog/cs2-knife-trade-ups-one-year-later/)
- Valve gave no comment beyond the patch notes as of 27 Oct 2025 — [Sportskeeda via search](https://www.sportskeeda.com/esports/why-cs2-skins-market-crash-today-october-23-2025-nearly-2-billion-market-cap-loss-explained)
- Case openings surged: ~31M cases opened in Oct 2025, highest monthly total since launch — [skin.club](https://community.skin.club/en/news/cs2-market-is-falling-but-case-openings-are-reaching-record-levels)
- Cheapest knife trade-up input cost ~$104-115 (snapshots; ~$115 as of 1 Dec 2026) — [cs2tradeup.gg](https://cs2tradeup.gg/cheapest-knife-trade-up-cs2)

**Armory / charms (Oct 2024 onward)**
- The Armory launched 2 Oct 2024 as a battle-pass-like system with charms and collections; ~$15.99 — [Sportskeeda patch notes](https://www.sportskeeda.com/esports/cs2-patch-notes-october-2-2024-the-armory-map-fixes); [Insider Gaming](https://insider-gaming.com/cs2-the-armory-update-charms-battle-pass/)
- Rotations: Oct 2025 removal of Train 2025, Sport and Field, Sugarface 2, Elemental Craft (csrated timeline); mid-April 2026 rotation of Train 2025 and Sport & Field plus stickers (sources conflict on which date each left) — [csrated](https://csrated.com/guides/cs2-armory-pass-worth-it/); [skinvs](https://www.skinvs.com/articles/cs2-armory-pass-update-2026-removals-next-rotation-market-impact)
- "Discontinued collections often see immediate price spikes" — general claim, not measured — [skinvs](https://www.skinvs.com/articles/cs2-armory-pass-update-2026-removals-next-rotation-market-impact)
- Valve "Call to Arms(ory)" programme offering up to $35,000 payouts for workshop skins/stickers/charms — [Notebookcheck](https://www.notebookcheck.net/Valve-s-new-CS2-Call-to-Arms-ory-update-offers-up-to-35-000-payouts-for-future-weapon-skins-stickers-and-charms.1180442.0.html)

**Drop pool changes**
- Rare drop pool (legacy cases in weekly care package) stopped: 17 Dec 2025 (one source) or 8-9 Jan 2026 (trackers); no patch note or Valve statement — [skin.land](https://skin.land/blog/cs2-rare-drop-pool-explained/); [sportsdunia](https://www.sportsdunia.com/gaming/counter-strike-2-valve-remove-rare-cases-from-active-drop-pool)
- After removal, many cases posted strong double-digit 7- and 30-day gains, some legacy containers >60% in a month — [skin.club](https://community.skin.club/en/news/cs2-case-market-surges-after-drop-removal)
- Recoil Case removed from active pool (Mar 2026) and its price jumped — [escorenews](https://escorenews.com/en/csgo/news/76587-recoil-case-is-reportedly-removed-from-active-weekly-drop-in-cs2-as-its-price-jumps-up); [cs2central](https://cs2central.gg/blog/cs2-rare-cases-removed-from-drops/)
- Conflict on active pool: steamdb.com tracker lists Kilowatt, Revolution, Recoil, Dreams & Nightmares, Fracture as of 12 Nov 2026; others list Dead Hand Terminal and Sealed Genesis as active and Recoil removed — [steamdb.com](https://steamdb.com/en/skins/cs2/drop-pool) vs [skinsmonkey](https://skinsmonkey.com/blog/how-to-get-csgo-cases/)

**New case/gloves (Mar 2026)**
- Sealed Dead Hand Terminal released 11 or 12 Mar 2026 with 22 new gloves, first new gloves since Broken Fang (Dec 2020); Terminal purchase capped by the $2,000 Steam wallet limit — [waste.gg](https://waste.gg/en/blog/cs2-dead-hand-terminal-guide); [skinvs](https://www.skinvs.com/articles/dead-hand-gloves-ranked-by-real-market-price)
- Launch-day FN glove offers ~$200-300; some later resell for $2,000+; Sport Gloves | Ultra Violent FN >$6,000 — [skinvs](https://www.skinvs.com/articles/dead-hand-gloves-ranked-by-real-market-price)
- Older gloves fell 3-9%, some expensive pairs >10% — [geekvibesnation](https://geekvibesnation.com/valve-cs2-loot-boxes-lawsuit/); (15-35% claim from lower-quality [accio](https://www.accio.com/blog/cs2-dead-hand-collection-transforms-digital-asset-markets))
- Two months in: autosnipers and mil-specs -25 to -35%; AWP Queen's Gambit and gloves held value — [skinpulse](https://skinpulse.pro/news/sealed-dead-hand-terminal-two-months-skins-value/)
- Terminal itself later ~$0.17 on Steam (30-day median $0.18) — [clash.gg](https://stash.clash.gg/case/458/Sealed-Dead-Hand-Terminal)
- Commentary links the Terminal design to loot-box lawsuits/legislation pressure — [geekvibesnation](https://geekvibesnation.com/valve-cs2-loot-boxes-lawsuit/); [Gila Herald](https://gilaherald.com/counter-strike-2/)

**Souvenirs / Major shop (May 2026)**
- Random souvenir drops and sticker capsules scrapped; Souvenir-O-Matic turns an owned skin into a souvenir tied to a match — [CSDROP wiki](https://wiki.csdrop.com/guides/cs2-souvenir-skins-souvenir-o-matic-major-shop); [blix.gg](https://blix.gg/blog/news/cs-2/what-happened-to-cs2-souvenir-packages-cologne-2026/)
- Unopened souvenir packages rose ~$2.50 -> $5+ and cheap souvenir skins "exploded" (single guide; unverified) — [cs2central](https://cs2central.gg/blog/cs2-souvenir-trade-up-contracts/)

**2026 slump**
- Steam Market prices -42.7% since April 2026 peak (CSlytics); seven cases lost ~two-thirds since April; Kilowatt avg $0.43 (Apr) -> $0.09 (early Dec) — [TalkEsport](https://www.talkesport.com/news/cs2/cs2-skin-market-crash-2026-steam-market-data-reasons-valve/)
- Concurrent players ~1.08M (Feb 2026) -> ~759k (Nov 2026); farm accounts dumping weekly drops cited as a cause — [TalkEsport](https://www.talkesport.com/news/cs2/cs2-skin-market-crash-2026-steam-market-data-reasons-valve/)
- Pricempire total $5.19B on 23 Nov 2026, vs record $10.41B in Oct 2025, lowest since Dec 2024 — [steamdb.com](https://steamdb.com/en/cs2/cs2-skin-market-below-crash-bottom) (low confidence; record figure conflicts with the ~$6B peak cited by Tom's Hardware)
- CSGAIN index week of 16-22 Nov 2026: 65.1 (-1.6%) — [csgain](https://csgain.com/blog/cs2-skin-market-report-2026-week-47)
- Conflict: one guide claims new highs ~$7.1B by July 2026 — [cs2code](https://cs2code.com/cs2-skin-market-2026-prices-crashes-trading-analysis)

### Inferences
- Event-response speed: the Oct 2025 shock repriced within hours of the patch going live (prices "moved within hours"), then knives kept drifting lower for a year; no full recovery. Bots need sub-hour reaction to patch deployment, not day-level.
- Supply-stop events (drop-pool removals, Armory rotations, souvenir drop end) push prices up over days-weeks (double digits, sometimes >60%/month); supply-add events (new case, new glove set, crafting paths) push substitutes down.
- Mechanic changes create relative-value trades: Covert inputs vs knife outputs are now linked by an arbitrage (trade-up EV); a bot should compute trade-up EV continuously.
- Market-cap figures differ widely by tracker (Pricempire $6B vs "$10.41B"); use relative changes from one consistent source.

### Gaps
- No reliable per-item time series for recovery curves after each event; recovery durations are anecdotal.
- Did not find the full "seven reasons" list for the 2026 slump (page not fetchable).
- Sealed Genesis case release date and price curve not found.
- Operations: no 2024-2026 operation confirmed in sources found.

## 3. Recurring patterns: Majors, new cases, drop-pool exits, holidays, Chinese market, bans

### Takeaway
The classic Major capsule curve (launch ~$0.99-1.49, 75%-off post-final sale to ~$0.25, multi-year 5-15x) no longer applies in 2026: Cologne (June 2026) used demand-priced token stickers, and PGL Singapore (24 Nov-13 Dec 2026) uses fixed-price stickers in the Major Hub. New cases follow a launch premium then collapse to cents while in the active pool; leaving the pool reverses this. Seasonal/Chinese-market patterns are widely asserted but unquantified in sources found.

### Cited Findings
- Old capsule curve: capsules launch $0.99-1.49 during group stage; after grand final Valve runs a 75% off sale to ~$0.25; well-chosen capsules 5-15x after 2-5 years — [cs2locker](https://cs2locker.com/blog/cs2-sticker-investment-guide); [cs2bet.io](https://www.cs2bet.io/cs2-stickers/)
- Cologne 2026 (update 21/22 May 2026): capsules replaced by demand-driven token pricing; if a sticker's price falls >25 tokens within 24h of purchase the buyer is refunded the difference — [skinvs](https://www.skinvs.com/articles/cs2-cologne-2026-sticker-shop-revolution); [EGW](https://egamersworld.com/counterstrike/news/34944/valve-overhauls-cs2-major-store-for-iem-cologne-20-4Fmm2iIdE)
- Top-100 Cologne sticker set cost $19,447.37; most expensive sticker $1,522 (5 Jun 2026) — [gHacks](https://www.ghacks.net/2026/06/05/counter-strike-2-cologne-major-sticker-set-reaches-19447-under-new-demand-based-pricing-system/); [GamesRadar](https://www.gamesradar.com/games/fps/thanks-valve-a-set-of-counter-strike-2-cologne-major-stickers-now-costs-nearly-usd20-000/)
- Cologne shop reportedly available until 29 Sep 2026 (sources conflict) — search summary of [tested.gg](https://tested.gg/blog/cs2-cologne-major-2026-sticker-trading)
- PGL Major Singapore 24 Nov-13 Dec 2026: stickers bought directly in the Major Hub at fixed prices in Paper/Foil/Holo/Gold; Souvenir-O-Matic returns at fixed price by weapon rarity — [cs2tradeup.gg](https://cs2tradeup.gg/cs2-major); [farmskins](https://farmskins.com/articles/skins/stickers/major-stickers-after-valve-s-rework)
- New case example: Dead Hand Terminal gloves launched ~$200-300 then some rose to $2,000+ (7-day lock suppressed supply); Terminal itself ~$0.17 months later — [skinvs](https://www.skinvs.com/articles/dead-hand-gloves-ranked-by-real-market-price); [clash.gg](https://stash.clash.gg/case/458/Sealed-Dead-Hand-Terminal)
- Active-pool cases trade at cents (Kilowatt $0.06-0.22, Nov 2026); discontinued cases far higher (CS:GO Weapon Case $149.79 on 5 Nov 2026); key $2.49 — [cs2skinprices](https://cs2skinprices.com/cases/cs2-case-prices); [csgodatabase](https://www.csgodatabase.com/cases/)
- Chinese market (Buff163, Youpin) is "one of the main factors in price formation"; prices often rise first on Buff/Youpin; mass buyouts of rare skins alleged as manipulation (opinion) — [bo3.gg](https://bo3.gg/news/chinese-traders-are-massively-manipulating-prices-of-cs2-skins)
- Seasonal anecdotes: early-year rises attributed to Chinese New Year; dips around Steam sales but "not as big as in the past" (forum opinion) — [Steam Community](https://steamcommunity.com/app/730/discussions/0/594018503760051609); [Steam Community](https://steamcommunity.com/app/730/discussions/0/604146450928036381)
- Youpin price for M4A1-S Printstream FT ~¥837.5, 90-day -32% (late Nov 2026) — [cspriceapi](https://cspriceapi.com/youpin-api)
- Bot/farm account dumping of weekly drops cited as a 2026 price-pressure factor — [TalkEsport](https://www.talkesport.com/news/cs2/cs2-skin-market-crash-2026-steam-market-data-reasons-valve/)

### Inferences
- Major-related opportunity shifted from capsule-speculation to (a) Cologne-style dynamic pricing (refund rule limits downside within 24h) and (b) souvenir crafting demand for base skins (Souvenir-O-Matic consumes owned skins, so popular base skins for souvenir crafting may get bid during Major windows). Singapore shop closing on/after 13 Dec 2026 is the next scheduled supply-stop for its stickers.
- Model drop-pool exit as a positive supply shock for the exiting case (Recoil jump in Mar 2026; legacy cases +60%/month after rare-pool end).
- Steam Winter Sale (typically late Dec) and Chinese New Year (mid-Feb 2027) are plausible liquidity/seasonality events but should be validated on the bot's own historical data; sources offer no magnitudes.

### Gaps
- No quantified seasonal studies (Steam sales, CNY) found.
- No source on Valve mass-banning trading/farm bot accounts in 2024-2026 or on resulting price effects.
- No price curve data for Cologne token stickers after the shop closed.

## 4. Valve actions against bots, manipulation, third-party sites; API/trade-offer changes

### Takeaway
No reliable reporting of Valve mass-banning CS2 trading bots in 2024-2026 was found. Confirmed or reported Valve actions are structural: Trade Protection (anti-scam, Jul 2025), the 1,000-item trade-offer cap (Apr 2026), hiding pre-release branches from SteamDB, a reported ban on skin-gambling sponsors at official events (Oct 2025), and a reported skinchanger cease-and-desist (Sep 2026, unverified). API-key phishing (trade redirection) remains the main threat to bot accounts.

### Cited Findings
- No reliable 2025-2026 reports of Valve banning CS2 trading bots; trading with bots is not a VAC offense (marketplace claim) — [skinsmonkey](https://skinsmonkey.com/blog/bot-trading-what-is-it-and-how-to-do-it/)
- A marketplace says Steam updated the API and removed the ability to check active trade offers in CS2 (unverified, single source) — [market.csgo.com API](https://market.csgo.com/en/api)
- API-key scam: stolen Steam Web API key lets scammers cancel legitimate offers and send look-alike redirected offers; advice is to revoke any key you did not create — [cs2sell](https://cs2sell.com/blog/steam-api-key-scam); [skinsmonkey](https://skinsmonkey.com/blog/hot-to-avoid-scams-on-steam)
- 1,000-item cap on CS2 trade offers (22 Apr 2026); Valve gave no reasoning; "targets bulk trading and bot abuse" is outlet speculation — [cs2news](https://cs2news.com/news/valve-limits-cs2-trade-offers-to-1,000-items-what-it-means-for-the-skin-market)
- Valve reportedly banning skin-gambling sponsors from official CS2 tournaments (Oct 2025, single outlet relaying a journalist) — [Outlook Respawn](https://respawn.outlookindia.com/esports/esports-news/valve-reportedly-cracks-down-on-cs2-skin-gambling)
- Valve cease-and-desist to a CS2 skinchanger platform (Sep 2026; single gambling-news source, unverified) — [cs2gambling.com](https://cs2gambling.com/news/valve-cease-and-desist-cs2-skinchanger-platform-2026)
- Historical precedent: 2016 cease-and-desist to 23+ (later 40+) gambling sites ordering them to stop commercial use of Steam accounts — [PC Gamer](https://pcgamer.com/valve-issues-cease-and-desist-orders-to-more-than-20-csgo-gambling-sites); [Kotaku](https://kotaku.com/valve-issues-cease-and-desist-letter-to-23-counter-stri-1783975845)
- Dataminers found strings for a possible mobile-app verification step for some Steam purchases — [escorenews](https://escorenews.com/en/csgo/news/70204-dataminer-valve-might-add-additional-verification-in-steam-for-buying-cs2-skins-and-other-items)

### Inferences
- Main regulatory risk to a bot is Steam Subscriber Agreement enforcement (commercial use of accounts), which Valve historically applied to gambling sites rather than to individual traders; keep the bot away from gambling-site integrations.
- Operational hardening: never expose the API key; monitor for unknown keys; the 1,000-item cap and 7-day protection both raise the cost of mass inventory movement.

### Gaps
- Could not verify any Steam Web API key policy change in 2024-2026 from a Valve source.
- No data found on Valve market-manipulation enforcement (e.g., Community Market buy-order limits) in 2024-2026.

## 5. Detecting upcoming events early

### Takeaway
Big CS2 market events usually land with no advance notice (the Oct 2025 trade-up and the rare-drop-pool change had none; the latter had no patch note at all), so detection must be near-real-time: watch SteamDB depot/build changes and datamines, the CS2 blog/patch notes, and market-side anomalies (drop-pool trackers, case price jumps). Valve has reduced pre-release visibility by making beta branches fully private.

### Cited Findings
- Rare-drop-pool removal came with no patch note, blog post or in-game message; detected by case farmers/trackers seeing zero drops — [skin.land](https://skin.land/blog/cs2-rare-drop-pool-explained/)
- SteamDB depot activity can hint at changes (e.g., all game apps updated at once), but Valve converted password-protected branches to fully private, limiting what SteamDB shows — [dust2.us](https://dust2.us/news/57256/valve-applies-new-change-that-hides-pre-release-cs2-updates); [esports.ru](https://esports.ru/counter-strike-2/news/thour-zafiksiroval-obnovlenie-igrovykh-paketov-cs2-no-isklyuchil-svyaz-s-cache-ili-operacziej/)
- Datamines have previewed features (Retake return, Cache rework, in-game skin "gambling", Night Ancient) — later the Oct 2025 update did bring retakes back alongside knife trade-ups — [ggscore](https://ggscore.com/en/csgo/news/70739); [HLTV](https://www.hltv.org/news/43004/knife-trade-ups-and-return-of-retakes-headline-cs2-update)
- Pricempire market-cap peaked right before the Oct 2025 announcement (no apparent pre-leak) — [Tom's Hardware](https://www.tomshardware.com/video-games/ludicrous-usd6-billion-counter-strike-2-skins-market-crashes-loses-usd3-billion-overnight-game-update-destroys-inventories-collapses-market)
- Major-shop changes were announced ~2-3 weeks before Cologne (21/22 May 2026) — [EGW](https://egamersworld.com/counterstrike/news/34944/valve-overhauls-cs2-major-store-for-iem-cologne-20-4Fmm2iIdE)

### Inferences
- Recommended signal stack: (1) poll SteamDB app 730 builds/depots + CS2 blog/RSS + Steam news API every few minutes; (2) diff items_game.txt / localization files on each build (datamining) for new crates, trade-up rules, loot lists; (3) monitor drop-pool trackers and sudden case-price/volume spikes as proxy for silent changes; (4) watch Buff/Youpin lead-lag vs Steam; (5) calendar known events (Major shop open/close dates, Steam sales, CNY).
- Expect no warning for economy changes; build automated "patch-detected" kill-switch to pause buying and widen spreads until the patch is parsed.

### Gaps
- No source quantifying lead time between SteamDB build appearance and live economy changes.
- Did not find official detail of what Valve publishes in patch notes vs ships silently.

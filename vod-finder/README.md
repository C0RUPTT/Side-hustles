# Overwatch VOD lead finder

Finds Reddit posts where people ask for gameplay reviews, scores each one, and shows a starter reply for
the best ones. **It never posts anything.** You open the link, rewrite the starter
in your own words (r/OverwatchUniversity removes AI-written text), add one thing from their post, and comment.

**Use the browser script (`vod-leads.user.js`).** As of Dec 2026 Reddit sends every request that doesn't come
from a logged-in browser to its login page (logged-out feeds, private feed keys), and new API apps are
blocked ("max clients reached"). So the background `finder.py` can't read Reddit right now; it's kept in
case API access opens up again.

The browser script runs only in your own logged-in Brave, on pages you open. On your `vodleads` custom feed
it badges every post: green with a starter reply and a copy button for leads, faded for the rest. It
fetches the text of likely posts one per second. It never posts, votes or messages.

## Install the browser script (once)
1. In Brave, install the **Violentmonkey** extension from the Chrome Web Store.
2. Open `brave://extensions` → Violentmonkey → Details → turn on **Allow user scripts** (if the switch is there).
3. On the laptop: `kate ~/bots/Side-hustles/vod-finder/vod-leads.user.js`, then Ctrl+A, Ctrl+C.
4. Violentmonkey icon → **+** (create a new script) → select all, paste over the template → **Save & Close**.

## Use it
Open `https://old.reddit.com/user/Ok-Succotash-4399/m/vodleads/new/` (bookmark it). It switches to 100 posts per page,
loads more pages on its own until posts are over 24h old, and lists every lead in a box at the top. Wait for the
badges. For each green one: open it, rewrite the starter in your own words, add one thing from their post,
comment. It also works when you browse the 6 subs directly on old.reddit.com.

To update after a `git pull`: copy the file again and paste it over the old script in Violentmonkey.

## What it looks at
- Subreddits: r/OverwatchUniversity, r/TracerMains, r/SojournMains, r/Cassidymains, r/GenjiMains, r/Overwatch.
  r/Competitiveoverwatch is skipped (its rules ban VOD-review content).
- `finder.py` (when it can run) also searches all of Reddit for "vod review" overwatch and similar.

## How it scores (5+ is a lead)
| Signal | Points |
|---|---|
| Asks for help (vod, review, hardstuck, what am I doing wrong, feedback…) | +2 each, max +6 |
| Has a replay code | +3 |
| Tracer, Sojourn, Cassidy or Genji (or posted in their sub) | +2 |
| Other DPS hero | +1 |
| Bronze to Platinum | +2 |
| Support or tank only | −4 |
| Off-topic words (skin, meme, LFG, highlight…) | −4 |
| 3 or fewer comments so far (be early) | +1 |

Posts older than 24 hours are faded out.

## Tuning
Edit the lists at the top of `vod-leads.user.js` (and `finder.py` to keep them in step): `MIN_SCORE`, `TIPS`, the word lists.
Tests: `python3 -m pytest -q vod-finder/tests`.

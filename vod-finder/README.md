# Overwatch VOD lead finder

Checks Reddit every 20 minutes for people asking for gameplay reviews, scores each post, and sends the best
ones to Discord with a starter reply. **It never posts anything.** You open the link, rewrite the starter
in your own words (r/OverwatchUniversity removes AI-written text), add one thing from their post, and comment.

Runs on your laptop. It reads Reddit through the official API, using a free read-only app on your own
Reddit account (Reddit blocks logged-out feeds). About 9 requests per run, 2 seconds apart, far under
Reddit's limit of 100 a minute. It can't post, vote or message: the app only gets read access.

## What it looks at
- Subreddits: r/OverwatchUniversity, r/TracerMains, r/SojournMains, r/Cassidymains, r/GenjiMains, r/Overwatch.
  r/Competitiveoverwatch is skipped (its rules ban VOD-review content).
- Reddit-wide searches: "vod review" overwatch, "replay code" overwatch, overwatch hardstuck help.

## How it scores (score 5+ gets sent)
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

Posts older than 24 hours are skipped. At most 5 leads go out per run. Each post is sent once.

## Set up (on the laptop)

**1. Create a Reddit app (about 3 minutes).** Logged in to Reddit, open reddit.com/prefs/apps and click
"create another app" at the bottom.
- name: `ow-vod-finder`
- type: **script**
- description: personal read-only tool that finds posts asking for Overwatch reviews
- redirect uri: `http://localhost:8080` (required by the form, not used)

If Reddit first asks you to accept its developer terms or fill out an API access request, do that and say
it's personal, read-only and non-commercial. After you click "create app", the **client ID** is the short
string under the app name and the **secret** is next to "secret".

**2. Save them on the laptop** (only you can read this file):
```
nano ~/.config/ow-vod-finder.env
```
Put in these two lines with your values, then save (Ctrl+O, Enter, Ctrl+X):
```
REDDIT_CLIENT_ID=your_client_id
REDDIT_CLIENT_SECRET=your_secret
```
Then: `chmod 600 ~/.config/ow-vod-finder.env`

**3. Test and install**, from inside the repo folder:
```
git pull
python3 vod-finder/finder.py --dry-run   # see what it would send right now
bash vod-finder/install.sh               # run it every 20 minutes
```

It uses the skin bot's Discord webhook. To send leads to their own channel instead, make a new webhook in
Discord (channel settings → Integrations → Webhooks) and add this line under `[Service]` in
`~/.config/systemd/user/ow-vod-finder.service`: `Environment=VOD_DISCORD_WEBHOOK=<url>`.

Check it: `systemctl --user list-timers | grep vod` and `journalctl --user -u ow-vod-finder -n 20`.
Stop it: `systemctl --user disable --now ow-vod-finder.timer`.

## Tuning
Edit the lists at the top of `finder.py`: `SUBREDDITS`, `SEARCHES`, `MIN_SCORE`, `HERO_TIPS`.
Tests: `python3 -m pytest -q vod-finder/tests`.

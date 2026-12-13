# Overwatch VOD lead finder

Checks Reddit every 20 minutes for people asking for gameplay reviews, scores each post, and sends the best
ones to Discord with a starter reply. **It never posts anything.** You open the link, rewrite the starter
in your own words (r/OverwatchUniversity removes AI-written text), add one thing from their post, and comment.

Runs on your laptop, because Reddit blocks cloud servers. It reads public subreddit feeds while logged out:
about 9 small requests per run, 3 seconds apart.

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

Posts older than 24 hours are skipped. At most 5 leads go out per run. Each post is sent once.

## Set up (on the laptop)
```
cd ~/Side-hustles && git pull
python3 vod-finder/finder.py --dry-run          # see what it would send right now
mkdir -p ~/.config/systemd/user
cp vod-finder/ow-vod-finder.service vod-finder/ow-vod-finder.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ow-vod-finder.timer
```
It uses the skin bot's Discord webhook. To send leads to their own channel instead, make a new webhook in
Discord (channel settings → Integrations → Webhooks) and add this line under `[Service]` in the
`.service` file: `Environment=VOD_DISCORD_WEBHOOK=<url>`.

Check it: `systemctl --user list-timers | grep vod` and `journalctl --user -u ow-vod-finder -n 20`.
Stop it: `systemctl --user disable --now ow-vod-finder.timer`.

## Tuning
Edit the lists at the top of `finder.py`: `SUBREDDITS`, `SEARCHES`, `MIN_SCORE`, `HERO_TIPS`.
Tests: `python3 -m pytest -q vod-finder/tests`.

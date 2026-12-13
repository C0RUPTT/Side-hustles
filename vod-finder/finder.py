#!/usr/bin/env python3
"""Finds Reddit posts where someone wants their Overwatch gameplay reviewed,
and sends the best ones to Discord with a starter reply.

Runs on your own laptop (Reddit blocks cloud servers). It only reads public
subreddit feeds while logged out, a few requests every 20 minutes, and never
posts anything: you read the post, rewrite the starter in your own words, and
comment yourself.

Usage:
  python3 finder.py            # check now, send new matches to Discord
  python3 finder.py --dry-run  # print matches instead, don't mark them seen
  python3 finder.py --file feed.xml --dry-run   # score a saved feed (testing)
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEEN_FILE = HERE / "seen.json"
USER_AGENT = "linux:ow-vod-finder:0.1 (personal feed reader)"

# Where to look. r/Competitiveoverwatch is left out on purpose: its rules ban
# VOD-review content (see overwatch-coach/business/subreddit-rules.md).
SUBREDDITS = {
    "OverwatchUniversity": "Free-review comments OK on VOD posts. No Metafy link. Own words only (AI text is removed).",
    "TracerMains": "Free-review comments fine. No Metafy link.",
    "SojournMains": "Free-review comments fine. No Metafy link.",
    "Cassidymains": "Free-review comments fine.",
    "GenjiMains": "Free-review comments fine. No Metafy link.",
    "Overwatch": "Rules not checked yet: read the sidebar before commenting.",
}
# Searches across all of Reddit for review requests in other subs.
SEARCHES = ['"vod review" overwatch', '"replay code" overwatch', "overwatch hardstuck help"]

MAX_AGE_HOURS = 24          # older posts already have their answers
MIN_SCORE = 5               # below this it's probably not a review request
ATOM = {"a": "http://www.w3.org/2005/Atom"}

SCOPE_HEROES = {
    "tracer": "Tracer", "sojourn": "Sojourn", "cassidy": "Cassidy", "mccree": "Cassidy", "genji": "Genji",
}
OTHER_DPS = ["soldier", "ashe", "echo", "hanzo", "junkrat", "mei", "pharah", "reaper", "sombra", "symmetra",
             "torbjorn", "torb", "widow", "widowmaker", "bastion", "venture", "freja", "hazard"]
SUPPORT_TANK = ["ana", "baptiste", "bap", "brigitte", "brig", "illari", "juno", "kiriko", "lifeweaver", "lucio",
                "mercy", "moira", "zenyatta", "zen", "dva", "d.va", "doomfist", "junker queen", "mauga", "orisa",
                "ramattra", "reinhardt", "rein", "roadhog", "sigma", "winston", "wrecking ball", "zarya",
                "support main", "tank main", "as support", "as tank"]
REQUEST_WORDS = ["vod", "review", "replay code", "replay", "what am i doing wrong", "hardstuck", "hard stuck",
                 "stuck in", "improve", "critique", "feedback", "coach", "advice", "help me", "can't climb",
                 "cant climb", "losing streak"]
OFF_TOPIC = ["lfg", "looking for group", "duo partner", "meme", "skin", "bug report", "patch notes", "fan art",
             "fanart", "cosplay", "highlight", "potg", "play of the game"]
LOW_RANKS = ["bronze", "silver", "gold", "plat", "platinum"]
REPLAY_CODE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b")

# One concrete tip per hero, from business/principles.md. The starter reply
# opens with it so the comment is a real answer, not just an offer.
HERO_TIPS = {
    "Tracer": "recall is for fixing a mistake, so don't burn it before the fight starts, and don't die holding it",
    "Sojourn": "walk into aggressive spots and keep slide for getting out, and only take duels with rail charged",
    "Cassidy": "keep roll for escaping rather than repositioning, and punish whoever is standing in the open",
    "Genji": "go in only with a way out saved (dash, climb or deflect), and leave as soon as people walk at you",
}
GENERAL_TIP = ("most deaths at this level come from staying in a spot after you start taking damage: "
               "step to cover first, decide after")


@dataclass
class Post:
    id: str
    title: str
    url: str
    author: str
    sub: str
    body: str
    published: datetime
    score: int = 0
    reasons: list[str] = field(default_factory=list)
    hero: str | None = None
    rank: str | None = None
    code: str | None = None


# ---------- fetching ----------

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def feed_urls() -> list[tuple[str, str]]:
    urls = [(f"https://www.reddit.com/r/{s}/new/.rss?limit=50", s) for s in SUBREDDITS]
    for q in SEARCHES:
        qs = urllib.parse.urlencode({"q": q, "sort": "new", "t": "day"})
        urls.append((f"https://www.reddit.com/search.rss?{qs}", ""))
    return urls


# ---------- parsing ----------

def strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parse_feed(xml_bytes: bytes, default_sub: str = "") -> list[Post]:
    root = ET.fromstring(xml_bytes)
    posts = []
    for e in root.findall("a:entry", ATOM):
        pid = (e.findtext("a:id", "", ATOM) or "").strip()
        if not pid.startswith("t3_"):
            continue  # comments or other things
        link = e.find("a:link", ATOM)
        url = link.get("href", "") if link is not None else ""
        cat = e.find("a:category", ATOM)
        sub = cat.get("term", "") if cat is not None else default_sub
        when = e.findtext("a:published", "", ATOM) or e.findtext("a:updated", "", ATOM)
        try:
            published = datetime.fromisoformat(when.replace("Z", "+00:00"))
        except ValueError:
            published = datetime.now(timezone.utc)
        author = (e.findtext("a:author/a:name", "", ATOM) or "").removeprefix("/u/")
        posts.append(Post(
            id=pid, title=strip_html(e.findtext("a:title", "", ATOM)), url=url, author=author,
            sub=sub or default_sub, body=strip_html(e.findtext("a:content", "", ATOM)), published=published,
        ))
    return posts


# ---------- scoring ----------

def has_word(text: str, word: str) -> bool:
    return re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text) is not None


def score(p: Post) -> Post:
    text = f"{p.title} {p.body}".lower()
    s, why = 0, []

    hits = [w for w in REQUEST_WORDS if has_word(text, w)]
    if hits:
        s += min(6, 2 * len(hits))
        why.append("asks for help: " + ", ".join(hits[:3]))

    code = REPLAY_CODE.search(f"{p.title} {p.body}")
    if code and not code.group(0).isdigit():
        p.code = code.group(0)
        s += 3
        why.append(f"replay code {p.code}")

    for key, name in SCOPE_HEROES.items():
        if has_word(text, key):
            p.hero = name
            break
    if p.hero:
        s += 2
        why.append(f"{p.hero} (your scripts read this hero)")
    elif any(has_word(text, h) for h in OTHER_DPS):
        s += 1
        why.append("other DPS (fundamentals review)")
    if p.sub.lower() in {"tracermains", "sojournmains", "cassidymains", "genjimains"} and not p.hero:
        p.hero = {"tracermains": "Tracer", "sojournmains": "Sojourn",
                  "cassidymains": "Cassidy", "genjimains": "Genji"}[p.sub.lower()]
        s += 2
        why.append(f"posted in r/{p.sub}")

    if not p.hero and any(has_word(text, h) for h in SUPPORT_TANK):
        s -= 4
        why.append("support/tank: out of scope")

    for r in LOW_RANKS:
        if has_word(text, r):
            p.rank = "Platinum" if r.startswith("plat") else r.title()
            s += 2
            why.append(f"{p.rank} (your target ranks)")
            break
    else:
        for r in ["diamond", "master", "grandmaster", "gm", "champion"]:
            if has_word(text, r):
                p.rank = r.title() if r != "gm" else "GM"
                why.append(f"{p.rank} (above your target ranks: still OK)")
                break

    off = [w for w in OFF_TOPIC if has_word(text, w)]
    if off:
        s -= 4
        why.append("looks off-topic: " + ", ".join(off[:2]))

    p.score, p.reasons = s, why
    return p


# ---------- reply starter ----------

def starter(p: Post) -> str:
    tip = HERO_TIPS.get(p.hero or "", GENERAL_TIP)
    ask = ("If you add the map and your username, I'll go through that code"
           if p.code else "If you send a replay code (plus map, hero and username), I'll go through it")
    who = f"on {p.hero} " if p.hero else ""
    return (f"One thing that helps a lot {who}is this: {tip}. "
            f"{ask} death by death and tell you the one pattern to fix first. Free, no strings.")


# ---------- state and output ----------

def load_seen() -> dict[str, str]:
    try:
        return json.loads(SEEN_FILE.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def save_seen(seen: dict[str, str]) -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    SEEN_FILE.write_text(json.dumps(seen, indent=0))


def webhook_url() -> str:
    for var in ("VOD_DISCORD_WEBHOOK", "DISCORD_WEBHOOK"):
        if os.environ.get(var):
            return os.environ[var]
    cfg = HERE.parent / "skin-bot" / "config.toml"
    if cfg.exists():
        try:
            return tomllib.loads(cfg.read_text()).get("discord_webhook", "") or ""
        except tomllib.TOMLDecodeError:
            return ""
    return ""


def format_post(p: Post) -> str:
    age_h = (datetime.now(timezone.utc) - p.published).total_seconds() / 3600
    rules = SUBREDDITS.get(p.sub, "Unfamiliar sub: read its rules before commenting.")
    return (
        f"🎯 **VOD lead** · r/{p.sub} · {age_h:.0f}h old · score {p.score}\n"
        f"**{p.title[:200]}** (u/{p.author})\n<{p.url}>\n"
        f"Why: {'; '.join(p.reasons)}\n"
        f"Rules: {rules}\n"
        f"Starter (rewrite in your own words, add one thing from their post):\n> {starter(p)}"
    )


def send(webhook: str, text: str) -> bool:
    data = json.dumps({"content": text[:1900]}).encode()
    req = urllib.request.Request(webhook, data=data,
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        urllib.request.urlopen(req, timeout=15)
        return True
    except urllib.error.URLError as e:
        print(f"Discord send failed: {e}", file=sys.stderr)
        return False


def find(feeds: list[tuple[bytes, str]], seen: dict[str, str]) -> list[Post]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    found: dict[str, Post] = {}
    for xml_bytes, sub in feeds:
        for p in parse_feed(xml_bytes, sub):
            if p.id in seen or p.id in found or p.published < cutoff:
                continue
            if p.sub.lower() == "competitiveoverwatch":
                continue
            if score(p).score >= MIN_SCORE:
                found[p.id] = p
    return sorted(found.values(), key=lambda p: -p.score)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print matches; don't send or mark seen")
    ap.add_argument("--file", help="score a saved Atom feed instead of fetching")
    args = ap.parse_args()

    feeds: list[tuple[bytes, str]] = []
    if args.file:
        feeds.append((Path(args.file).read_bytes(), ""))
    else:
        for url, sub in feed_urls():
            try:
                feeds.append((fetch(url), sub))
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"skip {url}: {e}", file=sys.stderr)
            time.sleep(3)  # be gentle

    seen = load_seen()
    matches = find(feeds, seen)
    if args.dry_run:
        for p in matches:
            print(format_post(p), "\n")
        print(f"{len(matches)} match(es)")
        return 0

    hook = webhook_url()
    if not hook:
        print("No Discord webhook: set VOD_DISCORD_WEBHOOK or discord_webhook in skin-bot/config.toml",
              file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc).isoformat()
    for p in matches[:5]:  # never flood your phone
        if send(hook, format_post(p)):
            seen[p.id] = now
        time.sleep(1)
    # Mark low scorers seen too, so they aren't re-scored every run. Matches
    # past the first 5 stay unseen and go out next run.
    waiting = {p.id for p in matches}
    for xml_bytes, sub in feeds:
        for p in parse_feed(xml_bytes, sub):
            if p.id not in waiting:
                seen.setdefault(p.id, now)
    save_seen(seen)
    print(f"sent {min(len(matches), 5)} lead(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

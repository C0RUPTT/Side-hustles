import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finder  # noqa: E402

AGES_H = {"t3_a1": 2, "t3_a2": 3, "t3_a3": 1, "t3_a4": 30, "t3_a5": 5}


def listing() -> bytes:
    data = json.loads((Path(__file__).parent / "sample_listing.json").read_text())
    for child in data["data"]["children"]:  # make ages relative to now
        child["data"]["created_utc"] = time.time() - AGES_H[child["data"]["name"]] * 3600
    return json.dumps(data).encode()


def test_finds_review_requests_and_skips_the_rest():
    matches = {p.id: p for p in finder.find([listing()], seen={})}
    assert "t3_a1" in matches          # gold Tracer with a replay code
    assert matches["t3_a1"].code == "K8XQ2P"
    assert matches["t3_a1"].hero == "Tracer" and matches["t3_a1"].rank == "Gold"
    assert "t3_a5" in matches          # other-DPS fundamentals review
    assert "t3_a2" not in matches      # support: out of scope
    assert "t3_a3" not in matches      # skin/highlight post
    assert "t3_a4" not in matches      # older than 24h
    assert list(matches)[0] == "t3_a1"  # best lead first


def test_html_entities_are_decoded():
    p = {p.id: p for p in finder.parse_listing(listing())}["t3_a1"]
    assert "can't" in p.body and p.url.startswith("https://www.reddit.com/r/")


def test_seen_posts_are_not_sent_again():
    assert finder.find([listing()], seen={"t3_a1": "x"})[0].id != "t3_a1"


def test_starter_opens_with_a_real_tip():
    p = finder.find([listing()], seen={})[0]
    text = finder.starter(p)
    assert "recall" in text and "code" in text

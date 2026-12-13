// ==UserScript==
// @name         OW VOD lead finder
// @namespace    side-hustles
// @version      0.6
// @description  Scores posts on your vodleads feed for "review my gameplay" requests and adds a starter reply. Never posts.
// @match        https://old.reddit.com/user/*/m/*
// @match        https://old.reddit.com/r/OverwatchUniversity/*
// @match        https://old.reddit.com/r/TracerMains/*
// @match        https://old.reddit.com/r/SojournMains/*
// @match        https://old.reddit.com/r/Cassidymains/*
// @match        https://old.reddit.com/r/CassidyMains/*
// @match        https://old.reddit.com/r/GenjiMains/*
// @match        https://old.reddit.com/r/Overwatch/*
// @grant        none
// ==/UserScript==

// Runs only in your own logged-in browser, on pages you open. It reads the
// post list on the page, fetches the text of likely posts (one per second),
// and adds a badge. You read the post, rewrite the starter in your own words
// (r/OverwatchUniversity removes AI-written text), and comment yourself.

(function () {
  "use strict";

  const MIN_SCORE = 5;
  const MAX_AGE_H = 24;
  const MAX_EXTRA_PAGES = 9;   // loads up to 10 pages of 100 posts, stopping at 24h old
  // Reddit answers "429 Too Many Requests" if a browser asks too fast, so:
  const TEXT_DELAY_MS = 4000;  // one post text every 4 seconds
  const MAX_TEXT_FETCHES = 20; // at most 20 post texts per page load
  const PAGE_DELAY_MS = 6000;  // 6 seconds between extra pages
  const COOLDOWN_MIN = 30;     // after a 429, no extra requests for 30 minutes
  const CACHE_KEY = "vodleads-text-cache";
  const COOL_KEY = "vodleads-cooldown-until";

  const RULES = {
    overwatchuniversity: "Free-review comment OK on VOD posts. No Metafy link. Own words only.",
    tracermains: "Free-review comments fine. No Metafy link.",
    sojournmains: "Free-review comments fine. No Metafy link.",
    cassidymains: "Free-review comments fine.",
    genjimains: "Free-review comments fine. No Metafy link.",
    overwatch: "Rules not checked yet: read the sidebar first.",
  };
  const HERO_SUB = { tracermains: "Tracer", sojournmains: "Sojourn", cassidymains: "Cassidy", genjimains: "Genji" };
  const SCOPE = { tracer: "Tracer", sojourn: "Sojourn", cassidy: "Cassidy", mccree: "Cassidy", genji: "Genji" };
  const OTHER_DPS = ["soldier", "ashe", "echo", "hanzo", "junkrat", "mei", "pharah", "reaper", "sombra", "symmetra",
    "torbjorn", "torb", "widow", "widowmaker", "bastion", "venture", "freja", "hazard"];
  const SUPPORT_TANK = ["ana", "baptiste", "bap", "brigitte", "brig", "illari", "juno", "kiriko", "lifeweaver", "lucio",
    "mercy", "moira", "zenyatta", "zen", "dva", "d.va", "doomfist", "junker queen", "mauga", "orisa", "ramattra",
    "reinhardt", "rein", "roadhog", "sigma", "winston", "wrecking ball", "zarya", "support main", "tank main",
    "as support", "as tank"];
  const REQUEST = ["vod", "review", "replay code", "replay", "what am i doing wrong", "hardstuck", "hard stuck",
    "stuck in", "improve", "critique", "feedback", "coach", "advice", "help me", "can't climb", "cant climb",
    "losing streak"];
  const OFF = ["lfg", "looking for group", "duo partner", "meme", "skin", "bug report", "patch notes", "fan art",
    "fanart", "cosplay", "highlight", "potg", "play of the game"];
  const LOW = ["bronze", "silver", "gold", "plat", "platinum"];
  const HIGH = ["diamond", "master", "grandmaster", "gm", "champion"];
  const CODE = /\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6}\b/;
  const TIPS = {
    Tracer: "recall is for fixing a mistake, so don't burn it before the fight starts, and don't die holding it",
    Sojourn: "walk into aggressive spots and keep slide for getting out, and only take duels with rail charged",
    Cassidy: "keep roll for escaping rather than repositioning, and punish whoever is standing in the open",
    Genji: "go in only with a way out saved (dash, climb or deflect), and leave as soon as people walk at you",
  };
  const GENERAL_TIP = "most deaths at this level come from staying in a spot after you start taking damage: " +
    "step to cover first, decide after";

  const esc = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const has = (text, w) => new RegExp(`(?<![a-z])${esc(w)}(?![a-z])`).test(text);

  function score(p) {
    const text = `${p.title} ${p.body}`.toLowerCase();
    let s = 0;
    const why = [];
    const hits = REQUEST.filter((w) => has(text, w));
    if (hits.length) { s += Math.min(6, 2 * hits.length); why.push("asks for help: " + hits.slice(0, 3).join(", ")); }
    const code = `${p.title} ${p.body}`.match(CODE);
    if (code && !/^\d+$/.test(code[0])) { p.code = code[0]; s += 3; why.push("replay code " + p.code); }
    p.hero = null;
    for (const k in SCOPE) if (has(text, k)) { p.hero = SCOPE[k]; break; }
    if (p.hero) { s += 2; why.push(p.hero + " (your scripts read this hero)"); }
    else if (OTHER_DPS.some((h) => has(text, h))) { s += 1; why.push("other DPS (fundamentals review)"); }
    if (!p.hero && HERO_SUB[p.sub]) { p.hero = HERO_SUB[p.sub]; s += 2; why.push("posted in r/" + p.subName); }
    if (!p.hero && SUPPORT_TANK.some((h) => has(text, h))) { s -= 4; why.push("support/tank: out of scope"); }
    const low = LOW.find((r) => has(text, r));
    if (low) { s += 2; why.push((low.startsWith("plat") ? "Platinum" : low) + " (your target ranks)"); }
    else { const hi = HIGH.find((r) => has(text, r)); if (hi) why.push(hi + " (above target, still OK)"); }
    const off = OFF.filter((w) => has(text, w));
    if (off.length) { s -= 4; why.push("looks off-topic: " + off.slice(0, 2).join(", ")); }
    if (p.comments <= 3) { s += 1; why.push(`only ${p.comments} comment(s): be early`); }
    p.score = s; p.why = why;
    return p;
  }

  function starter(p) {
    const tip = TIPS[p.hero] || GENERAL_TIP;
    const ask = p.code ? "If you add the map and your username, I'll go through that code"
      : "If you send a replay code (plus map, hero and username), I'll go through it";
    const who = p.hero ? `on ${p.hero} ` : "";
    return `One thing that helps a lot ${who}is this: ${tip}. ${ask} death by death and tell you the one pattern to fix first. Free, no strings.`;
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // Post texts are remembered for 2 days, so refreshing the page doesn't ask Reddit again.
  const cache = (() => { try { return JSON.parse(localStorage.getItem(CACHE_KEY) || "{}"); } catch (e) { return {}; } })();
  function saveCache() {
    const cutoff = Date.now() - 48 * 3.6e6;
    for (const k in cache) if (cache[k].t < cutoff) delete cache[k];
    try { localStorage.setItem(CACHE_KEY, JSON.stringify(cache)); } catch (e) { /* full: ignore */ }
  }
  const coolingDown = () => Date.now() < parseInt(localStorage.getItem(COOL_KEY) || "0", 10);
  function startCooldown() { localStorage.setItem(COOL_KEY, String(Date.now() + COOLDOWN_MIN * 60000)); }
  let fetches = 0;

  // Returns the post text, or null if it wasn't fetched (limit reached or cooling down).
  async function fetchBody(permalink) {
    if (cache[permalink]) return cache[permalink].body;
    if (coolingDown() || fetches >= MAX_TEXT_FETCHES) return null;
    fetches++;
    try {
      const r = await fetch(`${permalink}.json?raw_json=1&limit=1`, { credentials: "include" });
      if (r.status === 429) { startCooldown(); return null; }
      if (!r.ok) return null;
      const j = await r.json();
      const body = j[0].data.children[0].data.selftext || "";
      cache[permalink] = { body, t: Date.now() };
      saveCache();
      await sleep(TEXT_DELAY_MS);
      return body;
    } catch (e) { return null; }
  }

  function badge(thing, p) {
    const lead = p.score >= MIN_SCORE;
    const box = document.createElement("div");
    box.style.cssText = `margin:4px 0 6px;padding:6px 8px;border-radius:6px;font-size:12px;line-height:1.4;` +
      (lead ? "background:#e8f7ec;border:1px solid #2e9b4f;"
        : p.unchecked ? "background:#fff8e1;border:1px solid #e0b100;" : "background:#f4f4f4;border:1px solid #ddd;color:#777;");
    const head = document.createElement("div");
    const note = p.unchecked ? " · (post text not checked yet: open it to judge)" : "";
    head.innerHTML = `<b>${lead ? "🎯 VOD lead" : p.unchecked ? "maybe" : "not a lead"}</b> · score ${p.score} · ` +
      `${p.why.join("; ") || "no signals"}${note}`;
    box.appendChild(head);
    if (lead) {
      const rules = document.createElement("div");
      rules.textContent = "Rules: " + (RULES[p.sub] || "Unfamiliar sub: read its rules first.");
      const text = document.createElement("div");
      text.style.cssText = "margin-top:4px;font-style:italic;";
      text.textContent = starter(p);
      const btn = document.createElement("button");
      btn.textContent = "Copy starter (rewrite it in your words)";
      btn.style.cssText = "margin-top:4px;cursor:pointer;";
      btn.onclick = (e) => { e.preventDefault(); navigator.clipboard.writeText(starter(p)); btn.textContent = "Copied ✓"; };
      box.append(rules, text, btn);
    } else if (!p.unchecked) {
      thing.style.opacity = "0.45";
    }
    (thing.querySelector(".entry") || thing).appendChild(box);
  }

  function toPost(t, now) {
    return {
      el: t,
      title: (t.querySelector("a.title") || {}).textContent || "",
      permalink: t.getAttribute("data-permalink") || "",
      sub: (t.getAttribute("data-subreddit") || "").toLowerCase(),
      subName: t.getAttribute("data-subreddit") || "",
      comments: parseInt(t.getAttribute("data-comments-count") || "0", 10),
      ageH: (now - parseInt(t.getAttribute("data-timestamp") || `${now}`, 10)) / 3.6e6,
      body: "",
    };
  }

  // Summary bar at the top: every lead found so far, newest first, with links.
  let bar, list, status;
  const leads = [];
  function makeBar() {
    bar = document.createElement("div");
    bar.style.cssText = "position:sticky;top:0;z-index:999;background:#fff;border:2px solid #2e9b4f;border-radius:6px;" +
      "padding:8px 10px;margin:6px 0;font-size:13px;max-height:40vh;overflow:auto;";
    status = document.createElement("div");
    const toggle = document.createElement("button");
    toggle.textContent = "Show only leads";
    toggle.style.cssText = "margin-left:8px;cursor:pointer;";
    let only = false;
    toggle.onclick = () => {
      only = !only;
      toggle.textContent = only ? "Show everything" : "Show only leads";
      document.querySelectorAll("#siteTable > .thing.link").forEach((t) => {
        t.style.display = only && !t.dataset.vodLead ? "none" : "";
      });
    };
    const head = document.createElement("div");
    head.append(status, toggle);
    head.style.cssText = "display:flex;align-items:center;";
    list = document.createElement("ol");
    list.style.cssText = "margin:6px 0 0 18px;";
    bar.append(head, list);
    const table = document.getElementById("siteTable");
    table.parentNode.insertBefore(bar, table);
  }
  function addLead(p) {
    p.el.dataset.vodLead = "1";
    leads.push(p);
    const li = document.createElement("li");
    li.innerHTML = `<a href="${p.permalink}" target="_blank"></a> <span style="color:#666"></span>`;
    li.querySelector("a").textContent = p.title;
    li.querySelector("span").textContent = ` r/${p.subName} · ${p.ageH.toFixed(0)}h · ${p.comments} comments · score ${p.score}`;
    li.onclick = () => p.el.scrollIntoView({ behavior: "smooth", block: "center" });
    list.appendChild(li);
  }
  const setStatus = (t) => { status.innerHTML = `<b>🎯 ${leads.length} VOD lead(s)</b> · ${t}`; };

  // Ads and pinned posts can be months old and sit anywhere in the list, so
  // they must not count as "we've reached old posts".
  const isRegular = (t) => !t.classList.contains("promoted") && !t.classList.contains("stickied") &&
    t.getAttribute("data-promoted") !== "true" && !t.querySelector(".promoted-tag, .sponsored-tagline");
  let checked = 0;

  async function process(things) {
    const now = Date.now();
    const regular = things.filter(isRegular);
    things.filter((t) => !isRegular(t)).forEach((t) => { t.style.opacity = "0.25"; });
    // Newest first, so the page has reached old posts only if its LAST regular post is old.
    const last = regular[regular.length - 1];
    const reachedOld = !last || toPost(last, now).ageH > MAX_AGE_H;
    for (const t of regular) {
      const p = toPost(t, now);
      if (p.ageH > MAX_AGE_H) { t.style.opacity = "0.35"; continue; }
      checked++;
      if (p.sub === "competitiveoverwatch") { t.style.opacity = "0.35"; continue; }
      score(p);
      // Only fetch the text of posts whose title already shows a real signal
      // (help words, hero, rank: not just "few comments").
      const titleScore = p.score - (p.comments <= 3 ? 1 : 0);
      if (titleScore >= 2 && titleScore < MIN_SCORE + 3 && p.permalink && t_isSelf(p.el)) {
        const body = await fetchBody(p.permalink);
        if (body === null) p.unchecked = true;
        else { p.body = body; score(p); }
      }
      badge(p.el, p);
      if (p.score >= MIN_SCORE) addLead(p);
      setStatus(`checking posts… (${checked} so far)`);
    }
    return reachedOld;
  }

  // Loads the next page in the background and adds its posts to this one.
  async function loadNext(url) {
    if (coolingDown()) return null;
    const r = await fetch(url, { credentials: "include" });
    if (r.status === 429) { startCooldown(); return null; }
    if (!r.ok) return null;
    const doc = new DOMParser().parseFromString(await r.text(), "text/html");
    const things = [...doc.querySelectorAll("#siteTable > .thing.link")];
    const table = document.getElementById("siteTable");
    const added = things.map((t) => table.insertBefore(document.importNode(t, true), table.querySelector(".nav-buttons")));
    const next = doc.querySelector(".next-button a");
    return { things: added, next: next ? next.href : null };
  }

  async function run() {
    // Show 100 posts per page instead of 25.
    const url = new URL(location.href);
    if (!url.searchParams.has("limit") && !url.pathname.includes("/comments/")) {
      url.searchParams.set("limit", "100");
      location.replace(url.toString());
      return;
    }
    makeBar();
    setStatus("checking posts…");
    let reachedOld = await process([...document.querySelectorAll("#siteTable > .thing.link")]);
    let next = (document.querySelector(".next-button a") || {}).href;
    let pages = 0, stopped = false;
    while (!reachedOld && next && pages < MAX_EXTRA_PAGES) {
      setStatus(`${checked} posts checked · loading page ${pages + 2}…`);
      await sleep(PAGE_DELAY_MS);
      const res = await loadNext(next);
      if (!res) { stopped = true; break; }
      reachedOld = await process(res.things);
      next = res.next;
      pages++;
    }
    if (coolingDown()) {
      const mins = Math.ceil((parseInt(localStorage.getItem(COOL_KEY), 10) - Date.now()) / 60000);
      setStatus(`Reddit asked to slow down: titles only for the next ${mins} min. Yellow = open it to judge.`);
    } else if (stopped || (!reachedOld && next)) {
      setStatus(`${checked} posts checked over ${pages + 1} page(s), but not all of the last ${MAX_AGE_H}h yet. ` +
        "Click next at the bottom to check older ones.");
    } else {
      setStatus(`done: ${checked} posts from the last ${MAX_AGE_H}h checked over ${pages + 1} page(s). Refresh later for new posts.`);
    }
  }

  function t_isSelf(el) {
    return (el.getAttribute("data-domain") || "").startsWith("self.");
  }

  run();
})();

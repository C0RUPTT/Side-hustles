// ==UserScript==
// @name         OW VOD lead finder
// @namespace    side-hustles
// @version      0.4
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
  const MAX_EXTRA_PAGES = 4;   // loads up to 5 pages of 100 posts, stopping at 24h old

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

  async function fetchBody(permalink) {
    try {
      const r = await fetch(`${permalink}.json?raw_json=1&limit=1`, { credentials: "include" });
      if (!r.ok) return "";
      const j = await r.json();
      return j[0].data.children[0].data.selftext || "";
    } catch (e) { return ""; }
  }

  function badge(thing, p) {
    const lead = p.score >= MIN_SCORE;
    const box = document.createElement("div");
    box.style.cssText = `margin:4px 0 6px;padding:6px 8px;border-radius:6px;font-size:12px;line-height:1.4;` +
      (lead ? "background:#e8f7ec;border:1px solid #2e9b4f;" : "background:#f4f4f4;border:1px solid #ddd;color:#777;");
    const head = document.createElement("div");
    head.innerHTML = `<b>${lead ? "🎯 VOD lead" : "not a lead"}</b> · score ${p.score} · ${p.why.join("; ") || "no signals"}`;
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
    } else {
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

  async function process(things) {
    const now = Date.now();
    let reachedOld = false;
    for (const t of things) {
      const p = toPost(t, now);
      if (p.ageH > MAX_AGE_H) { reachedOld = true; t.style.opacity = "0.35"; continue; }
      if (p.sub === "competitiveoverwatch") { t.style.opacity = "0.35"; continue; }
      score(p);
      // Only fetch the text of posts that could still become a lead.
      if (p.score >= MIN_SCORE - 4 && p.permalink && t_isSelf(p.el)) {
        p.body = await fetchBody(p.permalink);
        score(p);
        await sleep(1000);
      }
      badge(p.el, p);
      if (p.score >= MIN_SCORE) addLead(p);
      setStatus("checking posts…");
    }
    return reachedOld;
  }

  // Loads the next page in the background and adds its posts to this one.
  async function loadNext(url) {
    const r = await fetch(url, { credentials: "include" });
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
    let pages = 0;
    while (!reachedOld && next && pages < MAX_EXTRA_PAGES) {
      setStatus(`loading page ${pages + 2}…`);
      await sleep(2000);
      const res = await loadNext(next);
      if (!res) break;
      reachedOld = await process(res.things);
      next = res.next;
      pages++;
    }
    setStatus(`done: checked everything from the last ${MAX_AGE_H}h. Refresh later for new posts.`);
  }

  function t_isSelf(el) {
    return (el.getAttribute("data-domain") || "").startsWith("self.");
  }

  run();
})();

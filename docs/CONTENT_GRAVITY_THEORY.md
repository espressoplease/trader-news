# Gravitational Theory of News Content & Editorial Taste

*A generalised, evidence-backed model of what belongs on `news.fyi` websites, how research agents source and structure it, and what gets rejected. Distilled from Boss Chat, F1 News Chat, and editorial directives across Trader News, Venture News, ML News, F1 News, and Political News (Nov 30 to Dec 31, 2026).*

---

## The Core Singularity

Every editorial critique across the entire network pulls toward one centre of mass:

> **Rare, primary-source, reader-first substance: hard to find elsewhere, accurate to the bone, and framed as complete stories rather than gossip or commodity feeds.**

Principles sit in **four gravitational orbits** based on how consistently they recur across verticals:
- **Ring 1 · Core Editorial Laws (`G 9.3 to 10.0`):** Hard editorial vetoes. Never once reversed. Breaking one makes a batch, archive, or vertical immediately fail.
- **Ring 2 · Structural Content Architecture (`G 7.9 to 8.9`):** The repeatable sourcing, taxonomy, archive, and enrichment grammar that turns every vertical into a lasting destination.
- **Ring 3 · Contextual Orbits (`G 5.8 to 6.5`):** Smart tradeoffs whose right answer depends on free source availability, viewport, or audience fluency.
- **Ring 4 · Active Editorial Tensions (`G 3.7 to 4.2`):** High-orbit areas where founder prompts pulled in opposite directions until the deeper unifying rule was named.

---

## Interactive Content Orbital Map & Editorial Evaluator

Click any node in the field to inspect its operational rule, instant rejection trigger, and real verbatim quotes from Boss Chat and F1 News Chat. Filter by orbit or content lens (`Sourcing & Taste`, `Depth & Archives`, `Packaging & Explainers`), tune any gravity weight (saved directly to this Cloud doc), or switch to the **Editorial Evaluator** tab to grade a daily batch, new vertical, archive page, or SmallDocs explainer in 20 seconds.

```sdoc-app
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gravitational Theory of News Content &amp; Editorial Evaluator</title>
  <style>
    :root {
      --bg: #f7f6f2;
      --paper: #ffffff;
      --paper-soft: #f2f0e9;
      --ink: #171717;
      --ink-2: #4a4a45;
      --muted: #72726a;
      --border: #e5e2d8;
      --border-strong: #d4d0c4;
      --core: #14532d;
      --core-bg: #e7f4ec;
      --struct: #1e40af;
      --struct-bg: #e8effc;
      --ctx: #92400e;
      --ctx-bg: #fef3dc;
      --tension: #9f1239;
      --tension-bg: #fde8ee;
      --accent: #18181b;
      --radius: 10px;
      --sdoc-app-background: #f7f6f2;
      --sdoc-app-color: #171717;
      --sdoc-app-border-color: #e5e2d8;
      --sdoc-app-padding: 0;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 14px;
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
    }

    .shell {
      max-width: 1120px;
      margin: 0 auto;
      padding: 16px;
    }

    .topbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 14px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 650;
      font-size: 15px;
      letter-spacing: -0.015em;
    }
    .brand svg { color: var(--core); flex-shrink: 0; }

    .mode-tabs {
      display: inline-flex;
      background: var(--paper-soft);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 2px;
      gap: 2px;
    }
    .mode-tab {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 30px;
      padding: 0 11px;
      border: 0;
      border-radius: 6px;
      background: transparent;
      color: var(--ink-2);
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
    }
    .mode-tab.active {
      background: var(--ink);
      color: #fff;
    }

    .save-bar {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      color: var(--muted);
    }
    .btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 30px;
      padding: 0 10px;
      border-radius: 7px;
      border: 1px solid var(--border-strong);
      background: var(--paper);
      color: var(--ink);
      font: inherit;
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
    }
    .btn:hover { background: var(--paper-soft); }
    .btn-primary {
      background: var(--ink);
      color: #fff;
      border-color: var(--ink);
    }
    .btn-primary:hover { background: #2c2c31; }

    .controls {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-bottom: 14px;
    }
    .pill-group {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 28px;
      padding: 0 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--paper);
      color: var(--ink-2);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
    }
    .pill:hover { border-color: var(--border-strong); }
    .pill.active {
      background: var(--ink);
      color: #fff;
      border-color: var(--ink);
    }
    .pill .swatch {
      width: 7px;
      height: 7px;
      border-radius: 50%;
    }

    .search-wrap {
      position: relative;
      margin-left: auto;
      min-width: 170px;
      flex: 0 1 220px;
    }
    .search-wrap svg {
      position: absolute;
      left: 9px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--muted);
      pointer-events: none;
    }
    .search-wrap input {
      width: 100%;
      height: 28px;
      padding: 0 10px 0 28px;
      border-radius: 7px;
      border: 1px solid var(--border-strong);
      background: var(--paper);
      color: var(--ink);
      font: inherit;
      font-size: 12.5px;
    }
    .search-wrap input:focus { outline: 2px solid #cbd5e1; outline-offset: 0; }

    .map-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.25fr) minmax(300px, 0.95fr);
      gap: 14px;
      align-items: start;
    }
    @media (max-width: 820px) {
      .map-grid { grid-template-columns: 1fr; }
      .search-wrap { margin-left: 0; flex: 1 1 100%; }
    }

    .stage-card, .inspector-card {
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
    }
    .stage-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
      font-size: 12px;
      color: var(--muted);
    }
    .stage-wrap {
      position: relative;
      width: 100%;
      aspect-ratio: 1 / 0.96;
      min-height: 360px;
      max-height: 600px;
      background: radial-gradient(circle at 50% 50%, #fdfcf8 0%, #f7f5ee 68%, #f1eee4 100%);
    }
    svg#orbital {
      width: 100%;
      height: 100%;
      display: block;
      user-select: none;
    }
    .ring-label {
      font-size: 10px;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      fill: #848176;
    }
    .node-group { cursor: pointer; }
    .node-group:focus { outline: none; }
    .node-label {
      font-size: 10.5px;
      font-weight: 550;
      fill: #262623;
      pointer-events: none;
    }
    .node-score {
      font-size: 9.5px;
      font-weight: 700;
      fill: #ffffff;
      pointer-events: none;
    }
    .dimmed { opacity: 0.18; }

    .inspector-body { padding: 14px 16px 16px; }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 22px;
      padding: 0 8px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 600;
    }
    .b-core { background: var(--core-bg); color: var(--core); }
    .b-structural { background: var(--struct-bg); color: var(--struct); }
    .b-contextual { background: var(--ctx-bg); color: var(--ctx); }
    .b-tension { background: var(--tension-bg); color: var(--tension); }
    .b-lens { background: var(--paper-soft); color: var(--ink-2); border: 1px solid var(--border); }

    .ins-top {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
    }
    .ins-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      align-items: center;
    }
    .ins-title {
      margin: 0 0 6px;
      font-size: 17px;
      font-weight: 650;
      letter-spacing: -0.015em;
      line-height: 1.3;
    }
    .ins-summary {
      margin: 0 0 12px;
      color: var(--ink-2);
      font-size: 13.5px;
    }

    .kv-block {
      border-top: 1px solid var(--border);
      padding: 10px 0;
    }
    .kv-label {
      display: flex;
      align-items: center;
      gap: 5px;
      font-size: 11.5px;
      font-weight: 650;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      margin-bottom: 5px;
    }
    .rule-text { margin: 0; font-size: 13.5px; color: var(--ink); }
    .veto-text { margin: 0; font-size: 13px; color: var(--tension); }
    .apply-text { margin: 0; font-size: 12.5px; color: var(--ink-2); }

    .poles {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 6px;
    }
    @media (max-width: 520px) { .poles { grid-template-columns: 1fr; } }
    .pole {
      background: var(--paper-soft);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 8px 10px;
      font-size: 12.5px;
    }
    .pole strong { display: block; font-size: 11.5px; color: var(--muted); margin-bottom: 2px; }

    .quotes {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .quotes li {
      font-size: 12.5px;
      color: var(--ink-2);
      padding-left: 10px;
      border-left: 2px solid var(--border-strong);
    }
    .quotes .meta {
      display: block;
      font-size: 11px;
      color: var(--muted);
      margin-top: 1px;
    }

    .gravity-slider-row {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-top: 6px;
    }
    .gravity-slider-row input[type="range"] {
      flex: 1;
      accent-color: var(--ink);
    }
    .g-readout {
      font-variant-numeric: tabular-nums;
      font-weight: 700;
      font-size: 13px;
      min-width: 52px;
      text-align: right;
    }

    .quick-list {
      border-top: 1px solid var(--border);
      padding: 10px 14px;
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      background: #faf9f5;
    }
    .qchip {
      height: 24px;
      padding: 0 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--paper);
      color: var(--ink-2);
      font-size: 11.5px;
      cursor: pointer;
    }
    .qchip.active {
      border-color: var(--ink);
      background: var(--ink);
      color: #fff;
    }

    .hidden { display: none !important; }
    .eval-top {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 14px;
      margin-bottom: 12px;
    }
    .eval-top input[type="text"] {
      height: 30px;
      padding: 0 10px;
      border: 1px solid var(--border-strong);
      border-radius: 7px;
      font: inherit;
      font-size: 13px;
      flex: 1 1 220px;
      background: #fff;
      color: var(--ink);
    }
    .score-summary {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 16px;
      margin-bottom: 12px;
    }
    .score-big {
      display: flex;
      align-items: baseline;
      gap: 10px;
    }
    .score-num {
      font-size: 28px;
      font-weight: 700;
      letter-spacing: -0.02em;
      font-variant-numeric: tabular-nums;
    }
    .verdict {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 600;
    }
    .verdict.pass { background: var(--core-bg); color: var(--core); }
    .verdict.warn { background: var(--ctx-bg); color: var(--ctx); }
    .verdict.veto { background: var(--tension-bg); color: var(--tension); }

    .eval-list {
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
    }
    .eval-row {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      padding: 11px 14px;
      border-bottom: 1px solid var(--border);
    }
    .eval-row:last-child { border-bottom: 0; }
    .eval-row.is-veto { background: #fff7f9; }
    .eval-name {
      font-weight: 600;
      font-size: 13.5px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      margin-bottom: 2px;
    }
    .eval-check {
      font-size: 12.5px;
      color: var(--ink-2);
    }
    .seg {
      display: inline-flex;
      border: 1px solid var(--border-strong);
      border-radius: 7px;
      overflow: hidden;
      background: var(--paper-soft);
    }
    .seg button {
      height: 28px;
      padding: 0 9px;
      border: 0;
      border-right: 1px solid var(--border);
      background: transparent;
      color: var(--ink-2);
      font: inherit;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
    }
    .seg button:last-child { border-right: 0; }
    .seg button.s-pass { background: var(--core); color: #fff; }
    .seg button.s-partial { background: var(--ctx); color: #fff; }
    .seg button.s-fail { background: var(--tension); color: #fff; }
    .seg button.s-na { background: #71717a; color: #fff; }
    @media (max-width: 640px) {
      .eval-row { grid-template-columns: 1fr; gap: 8px; }
    }

    .copy-box {
      margin-top: 12px;
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 14px;
    }
    .copy-box pre {
      margin: 8px 0 0;
      padding: 10px;
      background: var(--paper-soft);
      border-radius: 6px;
      font-size: 12px;
      white-space: pre-wrap;
      overflow-x: auto;
      color: var(--ink);
    }
  </style>
</head>
<body>
  <div class="shell">
    <div class="topbar">
      <div class="brand">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/><path d="M8 7h8"/><path d="M8 11h6"/></svg>
        <span>Gravitational Content Theory</span>
      </div>
      <div class="mode-tabs" role="tablist">
        <button class="mode-tab active" data-tab="map" role="tab" aria-selected="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="4"/></svg>
          Content Orbital Map
        </button>
        <button class="mode-tab" data-tab="eval" role="tab" aria-selected="false">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
          Editorial Evaluator
        </button>
      </div>
      <div class="save-bar">
        <span id="saveStatus">Ready</span>
        <button class="btn" id="resetBtn" title="Reset gravity weights to evidence defaults">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>
          Reset
        </button>
        <button class="btn btn-primary" id="saveBtn">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>
          Save to Doc
        </button>
      </div>
    </div>

    <!-- TAB 1: ORBITAL MAP -->
    <div id="view-map">
      <div class="controls">
        <div class="pill-group" id="orbitFilters">
          <button class="pill active" data-orbit="all">All (24)</button>
          <button class="pill" data-orbit="core"><span class="swatch" style="background:var(--core)"></span>Core Laws (9)</button>
          <button class="pill" data-orbit="structural"><span class="swatch" style="background:var(--struct)"></span>Structural (8)</button>
          <button class="pill" data-orbit="contextual"><span class="swatch" style="background:var(--ctx)"></span>Contextual (3)</button>
          <button class="pill" data-orbit="tension"><span class="swatch" style="background:var(--tension)"></span>Active Tensions (4)</button>
        </div>
        <div class="pill-group" id="lensFilters">
          <button class="pill active" data-lens="all">All Lenses</button>
          <button class="pill" data-lens="sourcing">Sourcing &amp; Taste</button>
          <button class="pill" data-lens="depth">Depth &amp; Archives</button>
          <button class="pill" data-lens="packaging">Packaging &amp; Explainers</button>
        </div>
        <button class="pill" id="driftBtn" title="Toggle subtle orbital drift">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
          Drift: Off
        </button>
        <div class="search-wrap">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input id="searchInput" type="search" placeholder="Filter rules or founder quotes..." />
        </div>
      </div>

      <div class="map-grid">
        <div class="stage-card">
          <div class="stage-head">
            <span>Inner rings = non-negotiable editorial laws · Outer rings = active editorial tensions</span>
            <span id="visibleCount">24 principles</span>
          </div>
          <div class="stage-wrap">
            <svg id="orbital" viewBox="0 0 680 650" aria-label="Gravitational content principle map"></svg>
          </div>
          <div class="quick-list" id="quickList"></div>
        </div>

        <div class="inspector-card">
          <div class="inspector-body" id="inspector"></div>
        </div>
      </div>
    </div>

    <!-- TAB 2: EDITORIAL EVALUATOR -->
    <div id="view-eval" class="hidden">
      <div class="eval-top">
        <input type="text" id="evalTarget" value="Daily Editorial Batch / Vertical Audit" aria-label="Content target name" />
        <div class="pill-group" id="presetPills">
          <button class="pill" data-preset="batch">Daily Editorial Batch</button>
          <button class="pill" data-preset="launch">New Domain Launch</button>
          <button class="pill" data-preset="archive">Deep Archive / Entity</button>
          <button class="pill" data-preset="explainer">SmallDocs Explainer</button>
        </div>
        <button class="btn" id="clearEvalBtn">Clear Marks</button>
      </div>

      <div class="score-summary">
        <div class="score-big">
          <span class="score-num" id="evalScore">--</span>
          <span style="font-size:12.5px;color:var(--muted)">/ 100 gravity-weighted</span>
        </div>
        <div id="evalVerdict" class="verdict warn">Mark items below to score editorial fit</div>
        <div style="font-size:12px;color:var(--muted)" id="evalBreakdown">0 graded · 0 Core vetoes</div>
      </div>

      <div class="eval-list" id="evalList"></div>

      <div class="copy-box">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <strong style="font-size:13px;">Agent-Ready Editorial Brief (paste to any researcher or site builder)</strong>
          <button class="btn" id="copyPromptBtn">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            Copy Brief
          </button>
        </div>
        <pre id="critiqueOut"></pre>
      </div>
    </div>
  </div>

  <script>
    const LENS_LABELS = {
      sourcing: "Sourcing & Taste",
      depth: "Depth & Archives",
      packaging: "Packaging & Explainers"
    };

    const PRINCIPLES = [
      // RING 1: CORE EDITORIAL LAWS (9.3 - 10.0)
      {
        id: "rare-over-commodity",
        short: "Rare > Commodity",
        name: "Rare Primary Sources Over Mainstream Gossip",
        orbit: "core",
        lens: "sourcing",
        gravity: 10.0,
        angle: -68,
        evidenceCount: 11,
        summary: "Curate what thoughtful readers cannot easily stumble across on mainstream portals: practitioner blogs, technical Substacks, official company/team engineering posts, and rare primary records.",
        rule: "Prioritise official company/team blogs, technical Substacks, thoughtful independent fan/practitioner essays, and primary filings. Reject ad-choked gossip portals and generic mainstream rewrites.",
        veto: "Tabloid clickbait, ad-stuffed mainstream sports/tech gossip sites, press-release copycats, or recycling generic Reddit top posts everyone already saw.",
        apply: "F1: team engineering blogs & technical Substacks. Politics: primary pollsters, parliamentary papers & regional reporters. Venture: founder/VC primary posts. ML: lab blogs & systems writeups.",
        check: "Do the sources surface rare primary or practitioner voices rather than ad-choked mainstream gossip or recycled news?",
        quotes: [
          { text: "They're normally filled with loads of ads, they're not that interesting, and they use gossip more than they use content.", meta: "F1 Chat · Rejecting mainstream portals" },
          { text: "The stuff that no one really sees, but I think would be very interesting, would be very technical substacks, fans writing about stuff in a thoughtful way, not major publications. Another thing that's really underused is blog posts from the racing companies.", meta: "F1 Chat · Primary source goldmine" },
          { text: "Quality is the most important thing... in general focus on freshness and nicheness.", meta: "Boss Chat · Dec 30 quality mandate" }
        ]
      },
      {
        id: "primary-depth",
        short: "Go Deeper",
        name: "Primary-Source Depth Over Surface Scratching",
        orbit: "core",
        lens: "depth",
        gravity: 9.8,
        angle: -28,
        evidenceCount: 10,
        summary: "Do not stop at thin 10-item samples or clipped excerpts. Mine historical primary archives thoroughly so every entity page feels authoritative.",
        rule: "Go back into historical primary archives (multi-year VC fund blogs, full-race driver radio dialogues, complete multi-round funding timelines) and build comprehensive datasets over time instead of shipping thin demos.",
        veto: "10-company shallow VC lists, partial 'public sample' clips presented as full archives, or stopping research after the first search result page.",
        apply: "Venture: walk VC fund blog archives back years to map every Seed/A/B/Growth round. F1: full 58-lap race transcripts per driver across seasons. Politics: multi-cycle polling series per country.",
        check: "Does this archive or dataset go genuinely deep into primary records rather than scratching the surface with a thin sample?",
        quotes: [
          { text: "Our research agents need to go DEEPER DEEPER DEEPER - we should be going back in the history of the vc fund blog posts, etc. to really map out the companies - we are just scratching the surface at the moment.", meta: "Boss Chat · Dec 24 VC portfolios" },
          { text: "Do we have ALL their messages or just the public sample? ... go deeper on race build outs.", meta: "F1 Chat · Pushing past OpenF1 samples" }
        ]
      },
      {
        id: "think-in-stories",
        short: "Whole Stories",
        name: "Whole-Story Narrative Arcs Over Jumbled Fragments",
        orbit: "core",
        lens: "packaging",
        gravity: 9.8,
        angle: 12,
        evidenceCount: 8,
        summary: "Readers remember coherent stories, not isolated clips. Organise structured data around a continuous narrative arc with context attached.",
        rule: "Bundle related events into one readable arc: one driver's entire race dialogue interleaved with pit stops and Safety Cars; one startup's Seed-to-Growth round history; one moving stock paired directly with the articles moving it.",
        veto: "Jumbled cross-driver radio streams, disconnected company lists separated from their news coverage, or raw uncontextualised quote dumps.",
        apply: "F1: full single-driver race arcs blended with race milestones. Trader: tie related articles directly onto mover records. Venture: full chronological funding timeline per company.",
        check: "Is the content organised as a coherent story arc with connected context rather than jumbled, isolated fragments?",
        quotes: [
          { text: "Remember to think about stories ... as in ... interesting is a driver's experience of the race - reading all the chat from that. Not interesting is jumbled messages from different drivers.", meta: "F1 Chat · Narrative architecture" },
          { text: "Alex Albon... all of his dialogue in a race, Hamilton ... the same, etc. Blend the race timeline with the full cockpit chat.", meta: "F1 Chat · Story-first transcripts" },
          { text: "If we added any news articles for the movers companies we could have them tied to those company records so you can easily see associated articles.", meta: "Boss Chat · Dec 30 Trader /today" }
        ]
      },
      {
        id: "verifiable-accuracy",
        short: "Zero Fake Data",
        name: "Verifiable Accuracy & Zero Misleading Artifacts",
        orbit: "core",
        lens: "depth",
        gravity: 9.7,
        angle: 52,
        evidenceCount: 9,
        summary: "One nonsensical timestamp, misassigned speaker, or broken deep link destroys editorial trust. Honest omission beats fabricated precision every time.",
        rule: "Audit extracted data with a sceptical reader's eye: verify speaker attribution, real event timestamps, round dates, and target URLs. When a field (like lap number or speaker) cannot be verified cleanly, omit it or mark it neutral instead of guessing.",
        veto: "Video-relative timestamps reading '2:00' after Lap 15, Pit Wall and Driver lines glued together under one speaker, invented round figures, or podcast search-page links pretending to be episode links.",
        apply: "F1: split caption blobs at sentence hinges, drop bogus video offsets, mark ambiguous turns as neutral 'Radio'. Venture: verify round amounts & press dates. Podcasts: verify exact Spotify/Apple episode IDs.",
        check: "Are timestamps, speaker labels, numbers, and deep links verified accurate, with uncertain fields omitted rather than faked?",
        quotes: [
          { text: "These timings don't make any sense because it looks like it's two minutes into the race, but that's past lap 15. So, I think we need to remove them.", meta: "F1 Chat · Removing misleading offsets" },
          { text: "I'm just surprised that there's so much chatter from the pit wall and so little from George... I think we are mis-assigning chats.", meta: "F1 Chat · Catching diarization skew" },
          { text: "Globally check our Spotify links - I don't think they deep link to episodes correctly - we should resolve + document.", meta: "Boss Chat · Dec 26 podcast audit" }
        ]
      },
      {
        id: "freshness-with-timeless-lane",
        short: "Freshness First",
        name: "Freshness-First With Rare Timeless Technical Exceptions",
        orbit: "core",
        lens: "sourcing",
        gravity: 9.6,
        angle: 92,
        evidenceCount: 8,
        summary: "A news homepage dies if it serves six-week-old commentary. Enforce hard publication-date gates in code, while leaving a narrow intentional lane for timeless technical deep dives.",
        rule: "Check real article publication dates in ingestion scripts (<=7d for funding deals, <=14d default news/commentary, <=21d research papers). Reject stale opinion essays unconditionally; allow timeless technical pieces only when explicitly vetted and capped.",
        veto: "6-week-old opinion posts (e.g. Nov 16 argmin.net surfaced on Dec 30), undated reposts, or backfilling empty days with stale news.",
        apply: "All verticals: enforce date parsing in daily editors; separate 'fresh news/opinions' from a strict max-2-per-batch 'timeless technical' exception.",
        check: "Do all news and opinion items pass strict recency windows, with any older piece genuinely timeless and technical?",
        quotes: [
          { text: "Some articles I'm seeing are very out of date e.g. 'Overwhelming The Old System' on ml news is from 16th Nov.", meta: "Boss Chat · Dec 30 freshness audit" },
          { text: "In general focus on freshness - and nicheness - something niche but not fresh, timeless e.g. something technical, could be good to filter through, but in general we want fresh content.", meta: "Boss Chat · Dec 30 freshness rule" }
        ]
      },
      {
        id: "zero-spam-backlinks",
        short: "Zero Spam",
        name: "Zero Spam, Zero SEO Backlink Farming",
        orbit: "core",
        lens: "sourcing",
        gravity: 9.6,
        angle: 132,
        evidenceCount: 7,
        summary: "External SEO marketers and automated probes immediately degrade a curated publication. Clean them out daily and close cheap signup doors.",
        rule: "Audit all external submissions and comments every 24 hours across every live site. Immediately remove bare-homepage AI wrapper promos, backlink-stuffed comments, and pentest probes. Use Google-only SSO via allthenews.fyi to block throwaway spam accounts.",
        veto: "Bare-homepage tool promos (finevoice.org, speechnotes.org, miso-one.com, sparc3d.art), promotional comment backlinks, or uncleaned probe posts (PWNED-TITLE-TEST).",
        apply: "Network-wide: automated daily 10:00 external-post & comment removal audit + Google-only SSO + rel='nofollow ugc' on external user links.",
        check: "Is the feed and comment stream 100% free of bare-homepage tool promos, SEO backlink farming, and probe entries?",
        quotes: [
          { text: "I notice things like this - if you read the comments I am wondering if people are using our site for backlinks or something - add removing them to our daily audit too.", meta: "Boss Chat · Dec 28 Venture spam audit" },
          { text: "I think these are spam/people testing our filters - let's check for external posts on a daily basis and clean them up if they are there.", meta: "Boss Chat · Dec 27 Trader probes" },
          { text: "Maybe drop other sign in methods too as that might reduce spam.", meta: "Boss Chat · Dec 29 Google-only SSO" }
        ]
      },
      {
        id: "elevate-unique-moat",
        short: "Lead With Moat",
        name: "Elevate the Unique Moat; Never Bury It Behind Commodity Data",
        orbit: "core",
        lens: "packaging",
        gravity: 9.5,
        angle: 172,
        evidenceCount: 7,
        summary: "If a reader can check a table anywhere on the internet, never put it ahead of the rare dataset that makes our site worth bookmarking.",
        rule: "Place the vertical's hardest-to-find structured content in the default active slot (F1: Cockpit Radio & Tyres over generic Standings; Venture: live multi-round Funding Radar; Politics: visual Global Polls; Trader: global exchange sparklines).",
        veto: "Leading a site's signature panel with generic standings or boilerplate calendars while hiding rare transcripts, polls, or round histories two clicks deep.",
        apply: "Every new vertical: ask 'What takes 20 minutes to hunt down elsewhere?' and make THAT the default primary view.",
        check: "Does the default view immediately showcase our rarest, hardest-to-find content instead of commodity data available anywhere?",
        quotes: [
          { text: "The standing - you can get that info from anywhere - it's not easy to get team radios. Don't bury them - they should be front and centre.", meta: "F1 Chat · Elevating cockpit radio" },
          { text: "Tire breakdown + pit was good too. Radio + that is a good way to stand out from common sites.", meta: "F1 Chat · Differentiated data combo" }
        ]
      },
      {
        id: "ground-up-explainers",
        short: "1-Concept Docs",
        name: "Single-Concept Ground-Up Explainers (Scrollable Docs + Mermaid)",
        orbit: "core",
        lens: "packaging",
        gravity: 9.4,
        angle: 212,
        evidenceCount: 6,
        summary: "Explainers exist to make a smart outsider genuinely understand ONE complex idea from scratch on any screen, not to condense an entire paper into unreadable mobile slides.",
        rule: "Publish every explainer as a regular scrollable SmallDocs Markdown document (450 to 700 words) with 1 to 2 simple vertical Mermaid (flowchart TD) diagrams. Pick ONE core concept from the source and teach it from the ground up in plain English. Never use slides.",
        veto: "Slide-deck explainers (terrible on mobile), jargon-heavy abstract summaries trying to cover 5 mechanisms at once, or walls of text without a clear diagram.",
        apply: "ML: explain one algorithm or mechanism per paper. F1: explain one engineering concept (active aero, brake-by-wire, energy clipping). Trader: explain one macro/market mechanism.",
        check: "Is the explainer a scrollable Markdown doc (no slides) with 1 to 2 simple vertical Mermaid diagrams teaching ONE concept from the ground up?",
        quotes: [
          { text: "Globally improve our smalldocs explainers: move away from slides to regular docs + simple mermaid diagrams, because on mobile slides are not great.", meta: "Boss Chat · Dec 30 explainer overhaul" },
          { text: "The focus should be clearly explaining one concept in the paper from the ground up so someone who doesn't know much about the area can learn something from it.", meta: "Boss Chat · Dec 30 pedagogy rule" }
        ]
      },
      {
        id: "direct-provenance",
        short: "Direct Sources",
        name: "Direct Provenance & Exact Working Deep Links",
        orbit: "core",
        lens: "packaging",
        gravity: 9.3,
        angle: 252,
        evidenceCount: 8,
        summary: "Every factual claim, funding round, transcript, and podcast mention should point straight to its original source with clean attribution.",
        rule: "Link every funding round to the actual VC blog or press release where we found it. Link every podcast directly to its verified Spotify and Apple Podcasts episode page. Keep one clean source link per transcript instead of spamming links on every single turn.",
        veto: "Unlinked funding claims, Spotify search-query URLs instead of episode URLs, hidden domains on mobile, or repetitive YouTube links cluttering every transcript line.",
        apply: "Venture: press/blog link per round. Podcasts: verified open.spotify.com/episode/... + Apple episode ID. F1: single clean source link on transcript header.",
        check: "Does every claim, round, and podcast point directly to a verified primary source or exact episode without link clutter?",
        quotes: [
          { text: "Ideally link to any blog / press releases where the round is discussed that we got our info from.", meta: "Boss Chat · Dec 24 VC rounds" },
          { text: "I think we want to always show the domain name + favicon.", meta: "Boss Chat · Dec 23 provenance" }
        ]
      },

      // RING 2: STRUCTURAL CONTENT ARCHITECTURE (7.9 - 8.9)
      {
        id: "curiosity-led-research",
        short: "Curiosity First",
        name: "Curiosity-Led Domain Research Over Mechanical Building",
        orbit: "structural",
        lens: "sourcing",
        gravity: 8.9,
        angle: -48,
        evidenceCount: 6,
        summary: "Great vertical content comes from genuinely exploring what enthusiasts obsess over before writing code or templates.",
        rule: "Before designing a vertical's content or panel, spend time exploring specialist forums, niche Substacks, team/institution blogs, and enthusiast debates to find the real curiosities of that audience.",
        veto: "Cloning a previous site's sections mechanically without studying what readers of the new domain actually care about.",
        apply: "Every new vertical launch starts with a curiosity research pass before picking tabs, source lists, or the right-hand panel.",
        check: "Was the content plan shaped by real domain research into reader curiosities rather than mechanical copy-pasting?",
        quotes: [
          { text: "Building based on research and your own curiosity has better results than building for the sake of it.", meta: "F1 Chat · Founding research principle" },
          { text: "Always say that what is currently there should not limit what can be going forward - it's important to think creatively about the needs/wants/curiosities of the user group.", meta: "Boss Chat · Dec 25 Playbook mandate" }
        ]
      },
      {
        id: "content-store-not-leaderboard",
        short: "Content Store",
        name: "Content Store First, Upvotes Optional",
        orbit: "structural",
        lens: "sourcing",
        gravity: 8.8,
        angle: -6,
        evidenceCount: 6,
        summary: "Global harvesters (HN /newest, specialist subreddits) exist to feed editorial agents raw candidate material, not to outsource taste to an upvote leaderboard.",
        rule: "Collect broadly from HN /newest and niche subreddits into a shared Content Store with vote scores as optional metadata. Editorial agents decide for themselves what is genuinely interesting, catching both standout front-page gems and overlooked low-vote posts.",
        veto: "Filtering solely by high HN/Reddit score, or ignoring great technical stories just because they hit the HN front page (or didn't).",
        apply: "All vertical daily editors query the shared HN/Reddit Content Store as ONE source alongside direct RSS, Substacks, and primary blogs.",
        check: "Are community harvesters used as a broad discovery store evaluated by editorial taste rather than a blind upvote filter?",
        quotes: [
          { text: "Posts which get upvotes are not the only guide fyi - it should be more of a content store than signal store, the signal is just another source of an idea, the agent can think about what might be interesting for itself.", meta: "Boss Chat · Dec 30 Content Store" },
          { text: "For example news.ycombinator.com/item?id=51104011 should have been on ml news even though this is on hn too.", meta: "Boss Chat · Dec 30 calibration" }
        ]
      },
      {
        id: "domain-native-taxonomy",
        short: "Native Taxonomy",
        name: "Domain-Native Feed Taxonomy",
        orbit: "structural",
        lens: "packaging",
        gravity: 8.6,
        angle: 20,
        evidenceCount: 7,
        summary: "Never force one vertical's category tabs onto another. Slice each feed along the axis that makes immediate sense for that subject.",
        rule: "Choose feed categories native to the subject: geography for Political News (UK, US, Europe, Asia, South America, Global), source/angle for F1 (Team Blogs, Substacks, Technical, Strategy, Podcasts), asset/angle for Trader (Macro, Opinions, Technical, Company, Podcasts).",
        veto: "Copying 'Opinions / Technical / Company' onto Political News when readers actually want to slice by country and region.",
        apply: "Political News: region-first tags. Sports: league or discipline tabs. Tech/Finance: beat or format tabs.",
        check: "Do the category tabs reflect how readers of THIS specific subject naturally slice the world?",
        quotes: [
          { text: "For politicalnews.fyi I think we want to have tags by country / region rather than opinion etc. - probably uk, us, europe, asia, south america, etc.", meta: "Boss Chat · Dec 31 Political News brief" },
          { text: "I'm not sure of how to breakdown sport categories - league vs sport name vs both.", meta: "Boss Chat · Dec 23 taxonomy thinking" }
        ]
      },
      {
        id: "bespoke-curiosity-panel",
        short: "Signature Panel",
        name: "Domain-Native Bespoke Data Side Panel",
        orbit: "structural",
        lens: "packaging",
        gravity: 8.5,
        angle: 74,
        evidenceCount: 7,
        summary: "Every site shares one calm news feed on the left, paired with a signature structured dataset on the right that no plain link aggregator offers.",
        rule: "Invent one high-utility, visually strong structured data module for the right panel tailored purely to that vertical: Global Markets (Trader), Funding Radar (Venture), Evals & Traffic (ML), Full-Race Cockpit Radio (F1), Global Polls (Political).",
        veto: "Launching a bare link-list site with no structured vertical data moat, or reusing an ill-fitting widget from a sister site.",
        apply: "Political News: visually strong Global Polls tracker across major democracies. Future sports/science verticals: each gets its own curiosity engine.",
        check: "Does the right-hand panel deliver a signature structured dataset tailored uniquely to this vertical's readers?",
        quotes: [
          { text: "Each area will have its own side panels focused on the wants/curiosities/needs of that subject area.", meta: "Boss Chat · Dec 25 network vision" },
          { text: "And in our right hand area we should have global polls displayed in a visually strong way.", meta: "Boss Chat · Dec 31 Political News brief" }
        ]
      },
      {
        id: "compounding-archives",
        short: "Daily Archives",
        name: "Compounding Historical Archives & Standalone Entity Pages",
        orbit: "structural",
        lens: "depth",
        gravity: 8.4,
        angle: 116,
        evidenceCount: 8,
        summary: "Do not let yesterday's work vanish. Turn daily snapshots and entity research into permanent, browsable, indexable pages that compound every day.",
        rule: "Persist daily snapshots (/daily/YYYY-MM-DD so readers can step back to yesterday) and run steady background builders (2 to 3 entities/day) to grow dedicated standalone pages (/investor/<vc>, /race/<gp>, /transcript/<year>/<race>/<driver>) that drive organic search back to the main site.",
        veto: "Overwriting today's snapshot so yesterday disappears, or trying to scrape 200 shallow entities in one rushed pass instead of steady deep daily builds.",
        apply: "Trader & Venture: permanent /daily/YYYY-MM-DD history. Venture: deep VC portfolio pages. F1: standalone race dossiers & driver transcript pages.",
        check: "Does this content persist into navigable history or standalone entity pages that compound daily for readers and SEO?",
        quotes: [
          { text: "Also do we have a history of old days re today - so a user can go back to see yesterday etc. very easily? This would allow us to build out more content too.", meta: "Boss Chat · Dec 30 /today history" },
          { text: "Create dedicated pages for them which push people back to the main site... each page could be good for seo, put a schedule on to build a few every day.", meta: "Boss Chat · Dec 24 VC archive cron" },
          { text: "Agents running in the background doing research and building out our background of tasks, e.g. race transcripts to historical races, making standalone pages.", meta: "Boss Chat · Dec 28 F1 archive cron" }
        ]
      },
      {
        id: "broad-discipline-balance",
        short: "Broad Balance",
        name: "Broad Discipline Balance Against Hype Monoculture",
        orbit: "structural",
        lens: "sourcing",
        gravity: 8.2,
        angle: 154,
        evidenceCount: 5,
        summary: "Resist letting the loudest daily hype cycle swallow the entire feed. Intentionally reserve daily slots for the wider discipline.",
        rule: "Enforce explicit breadth quotas in editorial desks: ML News publishes 2 to 3 broad-ML pieces daily (classical ML, systems, science, optimization) rather than LLM-only; Political News covers UK, US, Europe, Asia, and South America rather than US-only.",
        veto: "100% LLM wrapper news on ML News, 100% US domestic drama on Political News, or 100% top-2-driver gossip on F1 News.",
        apply: "Define explicit beat/region quotas in every vertical's daily editor prompt and audit balance weekly.",
        check: "Does the feed maintain balanced breadth across the whole discipline or global regions instead of monoculture hype?",
        quotes: [
          { text: "ML News broad-ML opinion desk: 2 to 3 broad-ML opinions/day across classical ML, systems, science, optimization (not LLM-only).", meta: "Boss Chat · Daily ML editorial mandate" },
          { text: "Probably uk, us, europe, asia, south america, etc. ... global polls displayed in a visually strong way.", meta: "Boss Chat · Dec 31 global political scope" }
        ]
      },
      {
        id: "reader-first-framing",
        short: "Reader Framing",
        name: "Reader-First Framing (Hide Internal Plumbing)",
        orbit: "structural",
        lens: "packaging",
        gravity: 8.1,
        angle: 194,
        evidenceCount: 6,
        summary: "Our users are not our internal ops team. Present every archive as a confident reader resource, never as a progress bar for our background crons.",
        rule: "Highlight what readers actually value (VC name, offices with Google Maps, portfolio companies, entry stage vs current stage, round links). Keep build queues, completion counts ('3 / 120'), and cadence ('2-3 / day') strictly inside Mission Control, never on public pages.",
        veto: "Public headers boasting '3 / 120 Deep Portfolios', 'Cadence: 2-3 VCs / day', or internal agent status copy shown to end users.",
        apply: "Public pages show the finished deep dive; Mission Control tracks internal queues, cadences, and daily counts.",
        check: "Is 100% of the framing written for end readers with zero internal cadence, queue counts, or ops plumbing leaked?",
        quotes: [
          { text: "You also don't understand that our users are not us; they don't care about cadence per day or how many deep portfolios we have done etc. We just want to present that we have done a deep dive.", meta: "Boss Chat · Dec 24 VC Portfolios" },
          { text: "The gold is vc name, maybe office addresses, portfolio, their entry point + participation in rounds.", meta: "Boss Chat · Dec 24 reader value" }
        ]
      },
      {
        id: "crisp-agent-enrichment",
        short: "Crisp Enrichment",
        name: "Structured Agent Enrichment Without Prose Bloat",
        orbit: "structural",
        lens: "depth",
        gravity: 7.9,
        angle: 216,
        evidenceCount: 7,
        summary: "Because an agent reads every item during ingestion, use that pass to extract compact, high-leverage structured fields rather than verbose summaries.",
        rule: "Extract crisp structured tags during ingestion: function-only company blurbs ('Robotics for housework'), VC entry-stage vs current-stage splits, radio topic tags (Power, Tyres, Strategy), and broadcaster headline prefixes ('Odd Lots: ...').",
        veto: "Multi-sentence AI-written paragraph summaries on cards, geography filler ('London-based startup'), or wasting the ingestion pass without extracting structured facets.",
        apply: "Venture: stage + sector + functional blurb. F1: speaker + topic tag + key-moment flag. Podcasts: broadcaster prefix + exact episode link.",
        check: "Does ingestion enrich items with crisp, scannable structured metadata while keeping visible prose minimal?",
        quotes: [
          { text: "Showing entry point vs current state would be cool too... put offices in a list to the side of description + can give google maps links.", meta: "Boss Chat · Dec 24 VC enrichment" },
          { text: "Podcast broadcaster name can be added to the front of the title: Odd Lots: Ezra Klein on Bottlenecks.", meta: "Boss Chat · Dec 22 headline enrichment" }
        ]
      },

      // RING 3: CONTEXTUAL ORBITS (5.8 - 6.5)
      {
        id: "free-creative-sourcing",
        short: "Free Sourcing",
        name: "Free Creative Sourcing Over Paid Data Walls",
        orbit: "contextual",
        lens: "sourcing",
        gravity: 6.5,
        angle: -30,
        evidenceCount: 5,
        summary: "Do not assume valuable datasets require expensive enterprise APIs. Creative free pipelines often unlock richer primary material.",
        rule: "Exhaust ingenious $0 public pipelines first: YouTube full-race captions + local Whisper + OpenF1 + Jolpica (instead of F1 TV Pro DRM); official VC blogs + SEC/press feeds (instead of PitchBook); public pollster tables & Wikipedia aggregates.",
        veto: "Blocking a compelling vertical dataset purely because a paid SaaS API costs $500/month when free primary sources exist.",
        apply: "F1: $0 transcript pipeline. Venture: public press + VC blogs. Politics: official pollsters, Wikipedia polling tables, YouGov/Politico Europe.",
        check: "Have we leveraged creative, reliable $0 primary data pipelines before considering paid APIs?",
        quotes: [
          { text: "Free $0 transcript & telemetry pipeline (Jolpica, OpenF1, youtube-transcript-api, local whisper.cpp) unlocked 49 full-race transcripts without F1 TV Pro DRM.", meta: "F1 Chat · Sourcing breakthrough" },
          { text: "I also want to not spend crazy money, but I do want to capture good domains and build real depth.", meta: "Boss Chat · Dec 23 capital discipline" }
        ]
      },
      {
        id: "viewport-content-entry",
        short: "Viewport Entry",
        name: "Viewport-Appropriate Content Entry Point",
        orbit: "contextual",
        lens: "packaging",
        gravity: 6.3,
        angle: 98,
        evidenceCount: 5,
        summary: "The richest desktop module is not always the best first-second mobile view. Match the entry slice of data to how people read on each screen.",
        rule: "Desktop can open straight into deep interactive content (e.g. full F1 Cockpit Radio), while mobile opens with a 1-second scannable glance (4-card WDC / WCC / Podium / Next Up rail, or swipeable market cards) that expands cleanly into the deep content on tap.",
        veto: "Squeezing a dense multi-turn transcript box into a tiny clipped mobile card above the fold when a crisp at-a-glance summary works far better.",
        apply: "F1: desktop opens on Radio; mobile opens on a 4-card glance rail with an expand button into full Radio & Standings.",
        check: "Does mobile present a 1-second scannable entry slice of the data while preserving 1-tap access to the full deep view?",
        quotes: [
          { text: "This is looking bad on mobile... I think radio is not the best thing for mobile data re f1... I wonder what is better at a glance?", meta: "Boss Chat · Dec 30 F1 mobile glance rail" }
        ]
      },
      {
        id: "audience-fluency-granularity",
        short: "Domain Scope",
        name: "Domain Granularity Follows Audience Fluency",
        orbit: "contextual",
        lens: "sourcing",
        gravity: 5.8,
        angle: 232,
        evidenceCount: 4,
        summary: "Choose broad intuitive domains where readers naturally identify with the whole subject, and use tabs for sub-leagues or regions until depth justifies splitting.",
        rule: "Anchor domains on clear, unmistakable subject identities (f1news.fyi, politicalnews.fyi, golfnews.fyi) rather than fracturing unfamiliar topics into tiny sub-leagues too early. Use feed tabs to test which sub-beats earn real traction.",
        veto: "Buying and maintaining 10 hyper-narrow sub-league domains before proving reader demand inside one clean parent vertical.",
        apply: "Sports & Politics: launch one authoritative anchor domain with region/league tabs; spin out sub-verticals only where depth warrants it.",
        check: "Is the vertical scoped broadly enough to stay fresh daily while focused enough to feel specialist?",
        quotes: [
          { text: "I notice the less I know about a sport - golf - the less I understand how to break it down.", meta: "Boss Chat · Dec 23 sport domain sizing" }
        ]
      },

      // RING 4: ACTIVE EDITORIAL TENSIONS (3.7 - 4.2)
      {
        id: "tension-freshness-vs-timeless",
        short: "Fresh vs Timeless",
        name: "Tension: Strict Daily Freshness vs Evergreen Timeless Gems",
        orbit: "tension",
        lens: "sourcing",
        gravity: 4.2,
        angle: -60,
        evidenceCount: 6,
        summary: "You reject stale commentary on sight, yet genuinely want rare, timeless technical writing to still surface when it teaches something lasting.",
        poleA: "Enforce hard recency: flush old stories, reject Nov 16 opinion essays showing up six weeks later.",
        poleB: "Something niche and timeless (like a deep technical writeup) should still be able to filter through.",
        synthesis: "Separate NEWS/OPINION from TIMELESS TECHNICAL: apply strict date cutoffs (<=7 to 14d) to news and commentary, and allow an explicit small lane (max 2 items/batch) only for genuinely timeless technical deep dives.",
        rule: "Enforce <=7 to 14 day date gates on all news/commentary; cap timeless technical exceptions at <=2 per batch and require genuine enduring engineering value.",
        veto: "Letting stale commentary slip through under the excuse of 'timeless', OR banning a classic technical deep dive that teaches a core mechanism.",
        apply: "Daily editor scripts enforce a hard age gate by default, plus an explicit 'timeless_technical' slot capped at 2 items.",
        check: "Are news/opinions strictly fresh while any older piece earns a capped timeless-technical exception?",
        quotes: [
          { text: "Some articles I'm seeing are very out of date e.g. Overwhelming The Old System is from 16th Nov.", meta: "Boss Chat · Pole A (Freshness)" },
          { text: "Something niche but not fresh - timeless e.g. something technical - could be good to filter through.", meta: "Boss Chat · Pole B (Timeless gem)" }
        ]
      },
      {
        id: "tension-community-vs-originality",
        short: "Reddit/HN vs Rare",
        name: "Tension: Mining Reddit & HN vs Anti-Mainstream Originality",
        orbit: "tension",
        lens: "sourcing",
        gravity: 3.9,
        angle: 22,
        evidenceCount: 6,
        summary: "In F1 Chat you warned against copying Reddit's generic taste; in Boss Chat you asked for global HN /newest and subreddit harvesters to catch standout links.",
        poleA: "Don't take Reddit as a guide: generic mainstream content is already covered there.",
        poleB: "Build global HN /newest and subreddit harvesters; catch standout links like HN #51104011.",
        synthesis: "Never copy a community's FRONT PAGE as your editorial identity. Harvest its LONG-TAIL (/newest and niche subreddits) into a raw Content Store, then apply our own Ring-1 Rare-Over-Commodity filter.",
        rule: "Use HN /newest and specialist subreddits purely as upstream discovery feeds inside a Content Store; require every promoted item to pass our independent taste and primary-source checks.",
        veto: "Mirroring r/formula1 memes or cloning the HN top 10 blindly, OR missing a genuinely important technical post just because it also appeared on HN.",
        apply: "Global HN/Reddit harvesters store raw candidates; vertical editors pick only high-signal technical, primary, or overlooked gems.",
        check: "Are HN/Reddit feeds used as raw discovery input filtered by independent taste rather than copied as a front-page mirror?",
        quotes: [
          { text: "I wouldn't take Reddit as a good guide as to the kind of content that people want to see... they already have that covered on Reddit for that kind of very generic content.", meta: "F1 Chat · Pole A (Anti-mainstream)" },
          { text: "Set up two global sub agents: one parses hackernews/new... and one developing a store of links from subreddits... the agent can think about what might be interesting for itself.", meta: "Boss Chat · Pole B (Content Store)" }
        ]
      },
      {
        id: "tension-brevity-vs-deep-archives",
        short: "Brief vs Deep",
        name: "Tension: Ruthless Surface Brevity vs Deep Historical Archives",
        orbit: "tension",
        lens: "depth",
        gravity: 4.1,
        angle: 124,
        evidenceCount: 8,
        summary: "You consistently slash prose ('I hate reading', cut company descriptions) while simultaneously pushing agents to go 'DEEPER DEEPER DEEPER' on VC histories, race dossiers, and daily archives.",
        poleA: "Cut company descriptions down; I hate reading; keep updates minimal.",
        poleB: "Go DEEPER DEEPER DEEPER on VC blog histories, full 58-lap race transcripts, and permanent daily archives.",
        synthesis: "SCANNABLE SURFACES, DEEP DRAWERS: keep feed rows, index cards, and micro-descriptions ruthlessly concise (<=44 chars), and put rich structured depth (every funding round, full race dialogue, ground-up concept docs) one click inside dedicated entity pages.",
        rule: "Keep index/feed text razor-short and scannable; channel research depth into structured records, linked rounds, complete transcripts, and standalone archive pages.",
        veto: "Wall-of-text paragraphs on feed/index cards, OR shallow thin entity pages pretending brevity excuses weak research.",
        apply: "Index/Feed: crisp titles + <=44-char functional blurbs. Show/Archive Pages: exhaustive multi-round timelines, full dialogues, primary links.",
        check: "Are surface lists ruthlessly scannable while linked entity/archive pages deliver exhaustive structured depth?",
        quotes: [
          { text: "We want to cut the amount of text down re company descriptions... I hate reading, keep updates to a minimum.", meta: "Boss Chat · Pole A (Surface brevity)" },
          { text: "Our research agents need to go DEEPER DEEPER DEEPER - we should be going back in the history of the vc fund blog posts... full race transcripts.", meta: "Boss & F1 Chats · Pole B (Deep archives)" }
        ]
      },
      {
        id: "tension-independence-vs-activity",
        short: "Quiet vs Active",
        name: "Tension: Quiet Editorial Integrity vs Organic Activity Signal",
        orbit: "tension",
        lens: "packaging",
        gravity: 3.7,
        angle: 196,
        evidenceCount: 5,
        summary: "Feeds stuck at '1' vote feel lifeless, yet synthetic badges or sudden vote jumps when you click a link immediately feel fake and weird.",
        poleA: "Make outbound clicks count (+1) and real upvotes weigh 4x so active stories rise and sites feel alive.",
        poleB: "Never show a sudden vote jump to the user who just clicked a link; upvotes should look like +1 to the voter, with no login friction.",
        synthesis: "Let real reader behaviour quietly lift winners behind the scenes: silent +1 outbound click (invisible in the clicker's DOM), honest +1 visible upvote (4x internal rank weight), no login required to vote.",
        rule: "Reward real reading and voting cleanly: record bot-filtered clicks silently (+1), display honest +1 on user upvote while ranking upvotes 4x higher, and remind readers no sign-in is needed.",
        veto: "Fake inflated vote counts, jarring DOM score pops on link click, or dead flat '1'-point feeds that ignore real readership.",
        apply: "Network-wide ranking model shipped across all 4 sites (silent click +1, upvote +1 visible / 4x rank weight, no-login Lucide triangle reminder).",
        check: "Does ranking reflect genuine reader clicks and upvotes quietly without fake badges or jarring UI jumps?",
        quotes: [
          { text: "Maybe we should make outbound link clicks a +1 upvote and an actual upvote +4 or something... it might turn into more activity feel on the site?", meta: "Boss Chat · Pole A (Activity signal)" },
          { text: "It looks weird if you click a link and suddenly the vote pops... it could be for only not that user... upvotes should just be a 1 vote bump to the user.", meta: "Boss Chat · Pole B (Quiet honesty)" }
        ]
      }
    ];

    const ORBIT_META = {
      core:       { label: "Ring 1 · Core Editorial Law",  color: "#14532d", fill: "#14532d", badgeClass: "b-core" },
      structural: { label: "Ring 2 · Structural Grammar",  color: "#1e40af", fill: "#1e40af", badgeClass: "b-structural" },
      contextual: { label: "Ring 3 · Contextual Orbit",    color: "#92400e", fill: "#b45309", badgeClass: "b-contextual" },
      tension:    { label: "Ring 4 · Active Tension",      color: "#9f1239", fill: "#be123c", badgeClass: "b-tension" }
    };

    const PRESETS = {
      batch: {
        title: "Daily Editorial Batch Audit",
        na: ["bespoke-curiosity-panel", "viewport-content-entry", "audience-fluency-granularity", "ground-up-explainers"]
      },
      launch: {
        title: "New news.fyi Domain Launch (e.g. politicalnews.fyi)",
        na: ["tension-independence-vs-activity"]
      },
      archive: {
        title: "Deep Archive / Standalone Entity Page (VC / Race / Daily)",
        na: ["content-store-not-leaderboard", "ground-up-explainers", "audience-fluency-granularity", "tension-community-vs-originality"]
      },
      explainer: {
        title: "SmallDocs Ground-Up Explainer Review",
        na: ["zero-spam-backlinks", "content-store-not-leaderboard", "domain-native-taxonomy", "bespoke-curiosity-panel", "compounding-archives", "viewport-content-entry", "audience-fluency-granularity", "tension-community-vs-originality", "tension-independence-vs-activity"]
      }
    };

    const defaultGravities = Object.fromEntries(PRINCIPLES.map(p => [p.id, p.gravity]));
    const appState = {
      tab: "map",
      orbitFilter: "all",
      lensFilter: "all",
      search: "",
      selectedId: "rare-over-commodity",
      drift: false,
      gravities: { ...defaultGravities },
      evalTarget: "Daily Editorial Batch / Vertical Audit",
      evalMarks: {}
    };

    function hydrateState() {
      try {
        if (window.SmallDocs && window.SmallDocs.state) {
          const s = window.SmallDocs.state;
          if (s.gravities && typeof s.gravities === "object") {
            appState.gravities = { ...defaultGravities, ...s.gravities };
          }
          if (s.evalMarks && typeof s.evalMarks === "object") appState.evalMarks = { ...s.evalMarks };
          if (typeof s.evalTarget === "string") appState.evalTarget = s.evalTarget;
          if (typeof s.selectedId === "string" && PRINCIPLES.some(p => p.id === s.selectedId)) {
            appState.selectedId = s.selectedId;
          }
        }
      } catch (_) {}
      document.getElementById("evalTarget").value = appState.evalTarget;
    }

    function getGravity(p) {
      const v = Number(appState.gravities[p.id]);
      return Number.isFinite(v) ? Math.max(1, Math.min(10, v)) : p.gravity;
    }

    function orbitFromGravity(g) {
      if (g >= 9.0) return "core";
      if (g >= 7.2) return "structural";
      if (g >= 4.8) return "contextual";
      return "tension";
    }

    function radiusForGravity(g) {
      const clamped = Math.max(1.5, Math.min(10, g));
      if (clamped >= 9.0) return 94 + ((10 - clamped) / 1.0) * 20;
      if (clamped >= 7.2) return 156 + ((8.9 - clamped) / 1.7) * 28;
      if (clamped >= 4.8) return 216 + ((7.1 - clamped) / 2.3) * 26;
      return 266 + ((4.7 - clamped) / 3.2) * 26;
    }

    function matchesFilter(p) {
      const effOrbit = orbitFromGravity(getGravity(p));
      if (appState.orbitFilter !== "all" && effOrbit !== appState.orbitFilter) return false;
      if (appState.lensFilter !== "all" && p.lens !== appState.lensFilter) return false;
      const q = appState.search.trim().toLowerCase();
      if (!q) return true;
      const hay = [
        p.name, p.short, p.summary, p.rule, p.veto, p.apply || "",
        p.synthesis || "", ...(p.quotes || []).map(x => x.text + " " + x.meta)
      ].join(" ").toLowerCase();
      return hay.includes(q);
    }

    const svg = document.getElementById("orbital");
    let driftPhase = 0;
    let rafId = null;

    function svgEl(tag, attrs = {}, text = "") {
      const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
      if (text) el.textContent = text;
      return el;
    }

    function renderOrbital() {
      svg.innerHTML = "";
      const cx = 340, cy = 325;

      const counts = { all: PRINCIPLES.length, core: 0, structural: 0, contextual: 0, tension: 0 };
      PRINCIPLES.forEach(p => { counts[orbitFromGravity(getGravity(p))]++; });
      const labels = { all: "All", core: "Core Laws", structural: "Structural", contextual: "Contextual", tension: "Active Tensions" };
      document.querySelectorAll("#orbitFilters .pill").forEach(btn => {
        const key = btn.dataset.orbit;
        if (!key || counts[key] == null) return;
        const sw = btn.querySelector(".swatch");
        btn.textContent = "";
        if (sw) btn.appendChild(sw);
        btn.appendChild(document.createTextNode(`${labels[key]} (${counts[key]})`));
      });

      const rings = [
        { r: 104, label: "CORE EDITORIAL LAWS (G 9.0-10)", dash: "none", stroke: "#c8dccf" },
        { r: 170, label: "STRUCTURAL GRAMMAR (G 7.2-8.9)", dash: "3 4",  stroke: "#ccd7eb" },
        { r: 229, label: "CONTEXTUAL ORBITS (G 4.8-7.1)",  dash: "4 5",  stroke: "#e5d5b7" },
        { r: 282, label: "ACTIVE TENSIONS (G < 4.8)",      dash: "6 6",  stroke: "#e9c5cf" }
      ];
      rings.forEach(ring => {
        svg.appendChild(svgEl("circle", {
          cx, cy, r: ring.r,
          fill: "none",
          stroke: ring.stroke,
          "stroke-width": ring.dash === "none" ? 1.4 : 1.1,
          "stroke-dasharray": ring.dash
        }));
        svg.appendChild(svgEl("text", {
          x: cx, y: cy - ring.r + 12,
          "text-anchor": "middle",
          class: "ring-label"
        }, ring.label));
      });

      // Central Singularity
      svg.appendChild(svgEl("circle", { cx, cy, r: 44, fill: "#171717" }));
      svg.appendChild(svgEl("circle", { cx, cy, r: 50, fill: "none", stroke: "#171717", "stroke-opacity": 0.14, "stroke-width": 5 }));
      svg.appendChild(svgEl("text", { x: cx, y: cy - 6, "text-anchor": "middle", fill: "#ffffff", "font-size": 10.5, "font-weight": 700, "letter-spacing": "0.03em" }, "RARE SIGNAL"));
      svg.appendChild(svgEl("text", { x: cx, y: cy + 8, "text-anchor": "middle", fill: "#d4d4ce", "font-size": 9 }, "Primary Sources"));
      svg.appendChild(svgEl("text", { x: cx, y: cy + 20, "text-anchor": "middle", fill: "#a3a39b", "font-size": 8.5 }, "Whole Stories"));

      let visible = 0;

      PRINCIPLES.forEach((p, idx) => {
        const g = getGravity(p);
        const effOrbit = orbitFromGravity(g);
        const meta = ORBIT_META[effOrbit];
        const r = radiusForGravity(g);
        const speed = effOrbit === "core" ? 0.15 : effOrbit === "structural" ? 0.28 : effOrbit === "contextual" ? 0.42 : 0.65;
        const wobble = effOrbit === "tension" ? Math.sin(driftPhase * 1.4 + idx) * 6 : 0;
        const deg = p.angle + (appState.drift ? driftPhase * speed * 12 : 0);
        const rad = (deg * Math.PI) / 180;
        const x = cx + Math.cos(rad) * (r + wobble);
        const y = cy + Math.sin(rad) * (r + wobble);
        const nodeR = 10 + (g / 10) * 5.2;
        const isVis = matchesFilter(p);
        if (isVis) visible++;
        const isSel = p.id === appState.selectedId;

        const grp = svgEl("g", {
          class: "node-group" + (isVis ? "" : " dimmed"),
          tabindex: "0",
          role: "button",
          "aria-label": `${p.name}, gravity ${g.toFixed(1)}`
        });

        if (isSel) {
          grp.appendChild(svgEl("line", {
            x1: cx, y1: cy, x2: x, y2: y,
            stroke: meta.color, "stroke-width": 1.4, "stroke-dasharray": "3 3", "stroke-opacity": 0.55
          }));
        }

        if (effOrbit === "tension") {
          grp.appendChild(svgEl("circle", {
            cx: x, cy: y, r: nodeR + 5,
            fill: "none", stroke: meta.color, "stroke-width": 1.1, "stroke-dasharray": "2 3", "stroke-opacity": 0.65
          }));
        }

        if (isSel) {
          grp.appendChild(svgEl("circle", {
            cx: x, cy: y, r: nodeR + 4.5,
            fill: "none", stroke: "#171717", "stroke-width": 2.2
          }));
        }

        grp.appendChild(svgEl("circle", {
          cx: x, cy: y, r: nodeR,
          fill: meta.fill,
          stroke: "#ffffff",
          "stroke-width": 1.8
        }));

        grp.appendChild(svgEl("text", {
          x: x, y: y + 3.2,
          "text-anchor": "middle",
          class: "node-score"
        }, g.toFixed(1)));

        const labelOffset = nodeR + 11;
        const lx = x;
        const ly = y > cy ? y + labelOffset : y - nodeR - 6;
        grp.appendChild(svgEl("text", {
          x: lx, y: ly,
          "text-anchor": "middle",
          class: "node-label",
          "font-weight": isSel ? 700 : 550
        }, p.short));

        grp.addEventListener("click", () => selectPrinciple(p.id));
        grp.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectPrinciple(p.id); }
        });

        svg.appendChild(grp);
      });

      document.getElementById("visibleCount").textContent = `${visible} of ${PRINCIPLES.length} principles`;
      renderQuickList();
    }

    function renderQuickList() {
      const box = document.getElementById("quickList");
      box.innerHTML = "";
      PRINCIPLES.filter(matchesFilter).forEach(p => {
        const b = document.createElement("button");
        b.className = "qchip" + (p.id === appState.selectedId ? " active" : "");
        b.textContent = `${p.short} (${getGravity(p).toFixed(1)})`;
        b.onclick = () => selectPrinciple(p.id);
        box.appendChild(b);
      });
    }

    function selectPrinciple(id) {
      appState.selectedId = id;
      renderOrbital();
      renderInspector();
    }

    function renderInspector() {
      const p = PRINCIPLES.find(x => x.id === appState.selectedId) || PRINCIPLES[0];
      const g = getGravity(p);
      const effOrbit = orbitFromGravity(g);
      const meta = ORBIT_META[effOrbit];
      const ins = document.getElementById("inspector");

      const polesHtml = p.poleA ? `
        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 3 21 3 21 8"/><line x1="4" y1="20" x2="21" y2="3"/><polyline points="21 16 21 21 16 21"/><line x1="15" y1="15" x2="21" y2="21"/><line x1="4" y1="4" x2="9" y2="9"/></svg>
            Why It Orbits High (Apparent Tension)
          </div>
          <div class="poles">
            <div class="pole"><strong>Pole A</strong>${p.poleA}</div>
            <div class="pole"><strong>Pole B</strong>${p.poleB}</div>
          </div>
          <p class="rule-text" style="margin-top:8px;"><strong>Underlying Synthesis:</strong> ${p.synthesis}</p>
        </div>
      ` : "";

      const quotesHtml = (p.quotes || []).map(q => `
        <li>"${q.text}"<span class="meta">${q.meta}</span></li>
      `).join("");

      ins.innerHTML = `
        <div class="ins-top">
          <div class="ins-badges">
            <span class="badge ${meta.badgeClass}">${meta.label}</span>
            <span class="badge b-lens">${LENS_LABELS[p.lens] || p.lens}</span>
          </div>
          <span style="font-size:12px;color:var(--muted);">${p.evidenceCount} observed cues</span>
        </div>
        <h3 class="ins-title">${p.name}</h3>
        <p class="ins-summary">${p.summary}</p>

        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            Tune Gravity Weight (Moves Orbit)
          </div>
          <div class="gravity-slider-row">
            <span style="font-size:11px;color:var(--muted)">Loose (1)</span>
            <input type="range" id="gSlider" min="1.5" max="10" step="0.1" value="${g.toFixed(1)}" />
            <span style="font-size:11px;color:var(--muted)">Law (10)</span>
            <span class="g-readout" id="gReadout">G ${g.toFixed(1)}</span>
          </div>
        </div>

        ${polesHtml}

        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            Generalisable Editorial Rule
          </div>
          <p class="rule-text">${p.rule}</p>
        </div>

        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>
            Instant Rejection / Anti-Pattern
          </div>
          <p class="veto-text">${p.veto}</p>
        </div>

        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
            How It Applies Across Verticals
          </div>
          <p class="apply-text">${p.apply}</p>
        </div>

        <div class="kv-block" style="padding-bottom:0;">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
            Historical Founder Quotes
          </div>
          <ul class="quotes">${quotesHtml}</ul>
        </div>
      `;

      const slider = document.getElementById("gSlider");
      const readout = document.getElementById("gReadout");
      slider.addEventListener("input", () => {
        const val = parseFloat(slider.value);
        appState.gravities[p.id] = val;
        readout.textContent = `G ${val.toFixed(1)}`;
        syncSmallDocsDraft();
        renderOrbital();
        renderEvaluator();
      });
    }

    function renderEvaluator() {
      const list = document.getElementById("evalList");
      list.innerHTML = "";

      const sorted = [...PRINCIPLES].sort((a, b) => getGravity(b) - getGravity(a));
      let weightedNum = 0, weightedDen = 0, graded = 0;
      const coreVetoes = [];
      const partials = [];
      const otherFails = [];

      sorted.forEach(p => {
        const g = getGravity(p);
        const effOrbit = orbitFromGravity(g);
        const meta = ORBIT_META[effOrbit];
        const mark = appState.evalMarks[p.id] || "";

        if (mark === "pass") { weightedNum += g; weightedDen += g; graded++; }
        else if (mark === "partial") { weightedNum += g * 0.5; weightedDen += g; graded++; partials.push(p); }
        else if (mark === "fail") {
          weightedDen += g; graded++;
          if (effOrbit === "core") coreVetoes.push(p);
          else otherFails.push(p);
        }

        const row = document.createElement("div");
        row.className = "eval-row" + (mark === "fail" && effOrbit === "core" ? " is-veto" : "");
        row.innerHTML = `
          <div>
            <div class="eval-name">
              <span>${p.name}</span>
              <span class="badge ${meta.badgeClass}">G ${g.toFixed(1)}</span>
            </div>
            <div class="eval-check">${p.check}</div>
          </div>
          <div class="seg" role="group" aria-label="Grade ${p.short}">
            <button data-m="pass" class="${mark === "pass" ? "s-pass" : ""}">Pass</button>
            <button data-m="partial" class="${mark === "partial" ? "s-partial" : ""}">Partial</button>
            <button data-m="fail" class="${mark === "fail" ? "s-fail" : ""}">Fail</button>
            <button data-m="na" class="${mark === "na" ? "s-na" : ""}">N/A</button>
          </div>
        `;
        row.querySelectorAll("button").forEach(btn => {
          btn.onclick = () => {
            const m = btn.dataset.m;
            appState.evalMarks[p.id] = appState.evalMarks[p.id] === m ? "" : m;
            syncSmallDocsDraft();
            renderEvaluator();
          };
        });
        list.appendChild(row);
      });

      const scoreEl = document.getElementById("evalScore");
      const verdictEl = document.getElementById("evalVerdict");
      const bdEl = document.getElementById("evalBreakdown");

      if (weightedDen === 0) {
        scoreEl.textContent = "--";
        verdictEl.className = "verdict warn";
        verdictEl.textContent = "Mark items below to score editorial fit";
        bdEl.textContent = "0 graded · 0 Core vetoes";
      } else {
        const pct = Math.round((weightedNum / weightedDen) * 100);
        scoreEl.textContent = String(pct);
        if (coreVetoes.length > 0) {
          verdictEl.className = "verdict veto";
          verdictEl.textContent = `DO NOT PUBLISH: ${coreVetoes.length} Core Editorial Law veto${coreVetoes.length > 1 ? "es" : ""}`;
        } else if (pct >= 85) {
          verdictEl.className = "verdict pass";
          verdictEl.textContent = "Ready to Publish (Strong Editorial Alignment)";
        } else {
          verdictEl.className = "verdict warn";
          verdictEl.textContent = "Needs Deeper Sourcing or Cleanup";
        }
        bdEl.textContent = `${graded} graded · ${coreVetoes.length} Core vetoes · ${partials.length} partial`;
      }

      const target = (appState.evalTarget || "this content batch").trim();
      const lines = [`Evaluate and upgrade "${target}" against our Gravitational Content Theory:`];
      if (coreVetoes.length) {
        lines.push("\nHARD EDITORIAL VETOES (Fix first: Ring 1 Core Laws):");
        coreVetoes.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.rule} (Avoid: ${p.veto})`));
      }
      if (otherFails.length) {
        lines.push("\nFAILED EDITORIAL PRINCIPLES:");
        otherFails.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.rule}`));
      }
      if (partials.length) {
        lines.push("\nPARTIAL / STRENGTHEN:");
        partials.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.check}`));
      }
      if (!coreVetoes.length && !otherFails.length && !partials.length) {
        lines.push("- Mark any Failed or Partial principles above to generate targeted instructions for a researcher or site builder.");
      }
      document.getElementById("critiqueOut").textContent = lines.join("\n");
    }

    function syncSmallDocsDraft() {
      try {
        if (window.SmallDocs && typeof window.SmallDocs.setState === "function") {
          window.SmallDocs.setState({
            gravities: appState.gravities,
            evalMarks: appState.evalMarks,
            evalTarget: appState.evalTarget,
            selectedId: appState.selectedId
          });
          document.getElementById("saveStatus").textContent = "Unsaved changes";
        }
      } catch (_) {}
    }

    document.querySelectorAll(".mode-tab").forEach(btn => {
      btn.addEventListener("click", () => {
        appState.tab = btn.dataset.tab;
        document.querySelectorAll(".mode-tab").forEach(b => {
          const on = b.dataset.tab === appState.tab;
          b.classList.toggle("active", on);
          b.setAttribute("aria-selected", on ? "true" : "false");
        });
        document.getElementById("view-map").classList.toggle("hidden", appState.tab !== "map");
        document.getElementById("view-eval").classList.toggle("hidden", appState.tab !== "eval");
      });
    });

    document.querySelectorAll("#orbitFilters .pill").forEach(btn => {
      btn.addEventListener("click", () => {
        appState.orbitFilter = btn.dataset.orbit;
        document.querySelectorAll("#orbitFilters .pill").forEach(b => b.classList.toggle("active", b === btn));
        renderOrbital();
      });
    });

    document.querySelectorAll("#lensFilters .pill").forEach(btn => {
      btn.addEventListener("click", () => {
        appState.lensFilter = btn.dataset.lens;
        document.querySelectorAll("#lensFilters .pill").forEach(b => b.classList.toggle("active", b === btn));
        renderOrbital();
      });
    });

    document.getElementById("searchInput").addEventListener("input", (e) => {
      appState.search = e.target.value;
      renderOrbital();
    });

    document.getElementById("driftBtn").addEventListener("click", () => {
      appState.drift = !appState.drift;
      const btn = document.getElementById("driftBtn");
      btn.classList.toggle("active", appState.drift);
      btn.innerHTML = appState.drift
        ? '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg> Drift: On'
        : '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg> Drift: Off';
      if (appState.drift) {
        const tick = () => {
          if (!appState.drift) return;
          driftPhase += 0.015;
          renderOrbital();
          rafId = requestAnimationFrame(tick);
        };
        rafId = requestAnimationFrame(tick);
      } else if (rafId) {
        cancelAnimationFrame(rafId);
      }
    });

    document.getElementById("evalTarget").addEventListener("input", (e) => {
      appState.evalTarget = e.target.value;
      syncSmallDocsDraft();
      renderEvaluator();
    });

    document.querySelectorAll("#presetPills .pill").forEach(btn => {
      btn.addEventListener("click", () => {
        const p = PRESETS[btn.dataset.preset];
        if (!p) return;
        appState.evalTarget = p.title;
        document.getElementById("evalTarget").value = p.title;
        appState.evalMarks = {};
        (p.na || []).forEach(id => { appState.evalMarks[id] = "na"; });
        syncSmallDocsDraft();
        renderEvaluator();
      });
    });

    document.getElementById("clearEvalBtn").addEventListener("click", () => {
      appState.evalMarks = {};
      syncSmallDocsDraft();
      renderEvaluator();
    });

    document.getElementById("copyPromptBtn").addEventListener("click", async () => {
      const txt = document.getElementById("critiqueOut").textContent;
      try {
        await navigator.clipboard.writeText(txt);
        document.getElementById("saveStatus").textContent = "Brief copied";
      } catch (_) {
        document.getElementById("saveStatus").textContent = "Select & copy text below";
      }
    });

    document.getElementById("resetBtn").addEventListener("click", () => {
      appState.gravities = { ...defaultGravities };
      syncSmallDocsDraft();
      renderOrbital();
      renderInspector();
      renderEvaluator();
      document.getElementById("saveStatus").textContent = "Reset to defaults";
    });

    document.getElementById("saveBtn").addEventListener("click", async () => {
      const status = document.getElementById("saveStatus");
      syncSmallDocsDraft();
      if (window.SmallDocs && typeof window.SmallDocs.save === "function") {
        status.textContent = "Saving...";
        try {
          await window.SmallDocs.save();
          status.textContent = "Saved to Cloud";
        } catch (err) {
          status.textContent = "Save failed: " + (err && err.message ? err.message : "error");
        }
      } else {
        status.textContent = "Local preview (saved in memory)";
      }
    });

    hydrateState();
    renderOrbital();
    renderInspector();
    renderEvaluator();
  </script>
</body>
</html>
```

---

## The Four Content Orbits at a Glance

### Ring 1 · Core Editorial Laws (`G 9.3 to 10.0` · Hard Veto)
*Zero reversals across Boss Chat and F1 News Chat. Every daily researcher, explainer author, and new vertical builder must pass all 9 Ring-1 laws before publishing.*

| Principle | Gravity | Generalisable Rule | Instant Veto |
|---|---:|---|---|
| **Rare Primary Sources Over Gossip** | `10.0` | Prioritise official team/company blogs, technical Substacks, practitioner essays, and primary records. | Ad-choked gossip portals, generic news rewrites, recycled Reddit front-page posts. |
| **Primary-Source Depth Over Surface Scratching** | `9.8` | Walk historical archives deeply (multi-year VC blogs, full 58-lap race dialogues, complete round histories). | Thin 10-item demos or clipped public samples presented as complete archives. |
| **Whole-Story Narrative Arcs** | `9.8` | Frame structured data as coherent stories (one driver's full race with milestones; startup Seed-to-Growth arc; mover paired with its news). | Jumbled cross-driver clips or disconnected company rows separated from related coverage. |
| **Verifiable Accuracy & Zero Misleading Artifacts** | `9.7` | Audit timestamps, speakers, numbers, and links sceptically; omit or mark neutral whenever uncertain. | Broken video-offset timings (`2:00` after Lap 15), merged multi-speaker blobs, fake dates, broken podcast links. |
| **Freshness-First With Rare Timeless Lane** | `9.6` | Enforce strict date gates in code (`<=7d` deals, `<=14d` default, `<=21d` papers); allow timeless technical pieces sparingly. | 6-week-old opinion pieces (`Nov 16 argmin.net`) polluting a daily feed. |
| **Zero Spam & Backlink Farming** | `9.6` | Strip bare-homepage AI wrapper promos, promotional comments, and probes daily; protect signups with Google-only SSO. | Uncleaned `finevoice.org` / `sparc3d.art` promos, backlink-stuffed comments, pentest titles. |
| **Elevate the Unique Moat** | `9.5` | Lead with what readers cannot easily find elsewhere (Cockpit Radio, Funding Radar, Global Polls) over commodity tables. | Burying rare transcripts or structured data behind generic standings anyone already has. |
| **Single-Concept Ground-Up Explainers** | `9.4` | Regular scrollable SmallDocs Markdown doc (`450-700` words) + `1-2` simple vertical Mermaid diagrams teaching ONE concept from scratch. | Slide-deck explainers (broken on mobile) or jargon-heavy summaries covering 5 ideas at once. |
| **Direct Provenance & Working Deep Links** | `9.3` | Link rounds straight to original press/VC blogs and podcasts to exact Spotify/Apple episode URLs; show favicon + domain everywhere. | Unlinked claims, Spotify search URLs, hidden mobile domains, repetitive per-line link clutter. |

### Ring 2 · Structural Content Architecture (`G 7.9 to 8.9`)
1. **Curiosity-Led Research Over Mechanical Building (`G 8.9`):** Explore real enthusiast communities, specialist blogs, and primary debates before locking a vertical's scope or side panel.
2. **Content Store First, Upvotes Optional (`G 8.8`):** Harvest HN `/newest` and specialist subreddits as raw candidate fuel where agents exercise independent taste; vote counts are one clue, never the boss.
3. **Domain-Native Feed Taxonomy (`G 8.6`):** Slice feeds along each subject's natural axis (regions like `UK / US / Europe / Asia / South America / Global` for Political News; `Team Blogs / Substacks / Technical / Strategy / Podcasts` for F1).
4. **Domain-Native Bespoke Data Side Panel (`G 8.5`):** Pair every shared article feed with one signature structured panel built around that vertical's biggest curiosity (Markets, Funding Radar, Evals & Traffic, Cockpit Radio, Global Polls).
5. **Compounding Historical Archives & Standalone Entity Pages (`G 8.4`):** Keep browsable `/daily/YYYY-MM-DD` history and build deep entity pages (`/investor/*`, `/race/*`, `/transcript/*`) steadily via daily background crons (`2-3/day`).
6. **Broad Discipline Balance (`G 8.2`):** Enforce explicit breadth quotas so hype cycles never hijack a vertical (broad ML alongside LLMs; 6 global regions on Political News).
7. **Reader-First Framing (`G 8.1`):** Present authoritative deep dives to readers; keep internal agent counts (`3/120`) and daily cadences strictly in Mission Control.
8. **Structured Agent Enrichment Without Bloat (`G 7.9`):** Extract compact structured metadata during ingestion (function-only blurbs, entry vs current stage, topic tags, broadcaster headline prefixes like `Odd Lots: ...`).

### Ring 3 · Contextual Orbits (`G 5.8 to 6.5`)
- **Free Creative Sourcing Over Paid Walls (`G 6.5`):** Exhaust clever `$0` public pipelines (Jolpica + OpenF1 + local Whisper; VC blogs + press releases; public poll tables) before paying for enterprise feeds.
- **Viewport-Appropriate Content Entry (`G 6.3`):** Desktop opens straight into deep content (Cockpit Radio); mobile opens with a 1-second scannable glance (4-card WDC/WCC/Podium/Next-Up rail) with 1-tap drill-down.
- **Domain Granularity Follows Audience Fluency (`G 5.8`):** Anchor on clear parent domains (`f1news.fyi`, `politicalnews.fyi`, `golfnews.fyi`) and use tabs for sub-beats until reader demand justifies splitting.

### Ring 4 · Active Editorial Tensions (`G 3.7 to 4.2` · Hidden Synthesis)

| High-Orbit Tension | Gravity | Pole A vs Pole B | Hidden Synthesis (How to Satisfy Both) |
|---|---:|---|---|
| **Freshness vs Timeless Gems** | `4.2` | *"Flush old stories; Nov 16 is too old"* vs *"Timeless niche technical writing can filter through"* | Hard recency gates (`<=7-14d`) on all news/commentary + an explicit capped lane (`max 2/batch`) strictly for foundational technical pieces. |
| **Reddit/HN vs Anti-Mainstream Taste** | `3.9` | *"Don't use Reddit as a guide for generic content"* vs *"Build global HN `/newest` & subreddit harvesters; catch `HN #51104011`"* | Never mirror front pages; mine long-tail `/newest` & niche threads as raw Content Store inputs filtered by independent editorial taste. |
| **Surface Brevity vs Deep Archives** | `4.1` | *"Cut descriptions; I hate reading"* vs *"Go DEEPER DEEPER DEEPER on VC blogs, full race dialogues & daily history"* | **Scannable surfaces, deep drawers**: razor-brief index/feed cards (`<=44-char` functional blurbs), exhaustive structured depth one click inside entity pages. |
| **Quiet Integrity vs Activity Signal** | `3.7` | *"No fake badges; silent click so it doesn't feel weird"* vs *"Sites feel dead at `1`; clicks `+1`, upvotes `4x`"* | Quietly lift real winners via silent bot-filtered `+1` clicks (invisible to the clicker) and honest `+1` visible / `4x` rank-weighted upvotes, with no sign-in required. |

---

## The 6-Check Editorial Gate (For Every Researcher & Site Builder)

Before any agent publishes a daily batch, ships a new vertical, builds an entity archive, or writes a SmallDocs explainer, it must pass all six checks:
1. **Rare & Primary?** Would a sharp reader struggle to find this on mainstream ad-heavy portals or a generic Reddit front page?
2. **Fresh or Truly Timeless?** Does every news/opinion item pass hard publication-date gates (`<=7-14d`), with any older piece clearly timeless and technical?
3. **Whole Story, Not Fragments?** Is structured data framed as a complete arc (full race, full funding timeline, mover + related news) rather than disconnected snippets?
4. **Verified Accurate?** Are timestamps, speaker attributions, numbers, and deep links verified real (or omitted honestly when uncertain)?
5. **Reader-First & Clean?** Zero spam/backlinks, zero internal cadence counters leaked to readers, crisp scannable surface text with depth tucked cleanly into entity pages.
6. **Explainers Built for Mobile Learning?** Scrollable Markdown (`450-700` words) + `1-2` simple vertical Mermaid diagrams teaching ONE concept from the ground up (zero slides).

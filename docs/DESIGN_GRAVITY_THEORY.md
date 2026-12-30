# Gravitational Theory of News Design

*A generalised, evidence-backed model of how you design, judge, and evolve `news.fyi` websites — distilled from 299 conversation turns and 200+ git commits across Trader News, Venture News, ML News, F1 News, AllTheNews, and Mission Control (Nov 30 – Dec 30, 2026).*

---

## The Core Singularity

Every design intervention you have made over the past month pulls toward one centre of mass:

> **Calm, high-signal editorial utility — built for sharp readers, never for agents or SaaS showcases.**

Principles sit in **four gravitational orbits** based on empirical consistency across our history:
- **Ring 1 — Core Laws (`G 9.1–10.0`):** Invariant rules. Never once reversed. Breaking one triggers an immediate veto.
- **Ring 2 — Structural Principles (`G 7.5–9.0`):** Strong recurring patterns that define the `news.fyi` product grammar.
- **Ring 3 — Contextual Orbits (`G 5.0–7.0`):** Sound instincts whose right answer depends on viewport, data type, or vertical maturity.
- **Ring 4 — Active Tensions (`G 2.0–4.5`):** High-orbit areas where your feedback has genuinely oscillated between two poles — revealing a deeper hidden synthesis once named.

---

## Interactive Orbital Map & Page Design Evaluator

Explore each principle in the gravitational field below, inspect the exact chat quotes and commits behind its gravity score, adjust any gravity weight (saved directly to this Cloud doc), or switch to the **Page Evaluator** tab to grade any new page or vertical against your field before shipping.

```sdoc-app
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gravitational Design Theory &amp; Page Evaluator</title>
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

    /* Header bar */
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

    /* Controls strip */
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

    /* Map + Inspector split */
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

    /* Inspector */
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

    .ins-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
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

    /* Quick index strip under map */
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

    /* Evaluator tab */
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
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2a10 10 0 1 0 10 10"/><path d="M12 6a6 6 0 1 0 6 6"/></svg>
        <span>Gravitational Design Theory</span>
      </div>
      <div class="mode-tabs" role="tablist">
        <button class="mode-tab active" data-tab="map" role="tab" aria-selected="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="4"/></svg>
          Orbital Map
        </button>
        <button class="mode-tab" data-tab="eval" role="tab" aria-selected="false">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
          Page Evaluator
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
          <button class="pill active" data-orbit="all">All (27)</button>
          <button class="pill" data-orbit="core"><span class="swatch" style="background:var(--core)"></span>Core Laws (11)</button>
          <button class="pill" data-orbit="structural"><span class="swatch" style="background:var(--struct)"></span>Structural (8)</button>
          <button class="pill" data-orbit="contextual"><span class="swatch" style="background:var(--ctx)"></span>Contextual (3)</button>
          <button class="pill" data-orbit="tension"><span class="swatch" style="background:var(--tension)"></span>Active Tensions (5)</button>
        </div>
        <div class="pill-group" id="dimFilters">
          <button class="pill active" data-dim="all">All Lenses</button>
          <button class="pill" data-dim="ui">Visual &amp; UX</button>
          <button class="pill" data-dim="copy">Copy &amp; Voice</button>
        </div>
        <button class="pill" id="driftBtn" title="Toggle subtle orbital drift">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
          Drift: Off
        </button>
        <div class="search-wrap">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input id="searchInput" type="search" placeholder="Filter principles or evidence..." />
        </div>
      </div>

      <div class="map-grid">
        <div class="stage-card">
          <div class="stage-head">
            <span>Inner rings = stronger gravity (invariant) · Outer rings = lower gravity (active tension)</span>
            <span id="visibleCount">27 principles</span>
          </div>
          <div class="stage-wrap">
            <svg id="orbital" viewBox="0 0 680 650" aria-label="Gravitational design principle map"></svg>
          </div>
          <div class="quick-list" id="quickList"></div>
        </div>

        <div class="inspector-card">
          <div class="inspector-body" id="inspector"></div>
        </div>
      </div>
    </div>

    <!-- TAB 2: PAGE EVALUATOR -->
    <div id="view-eval" class="hidden">
      <div class="eval-top">
        <input type="text" id="pageTarget" value="New Subpage / Vertical Review" aria-label="Page or feature name" />
        <div class="pill-group" id="presetPills">
          <button class="pill" data-preset="home">New Site Root</button>
          <button class="pill" data-preset="subpage">SEO / Today Subpage</button>
          <button class="pill" data-preset="panel">Domain Side Panel</button>
          <button class="pill" data-preset="ad">Sponsor / Ad Unit</button>
        </div>
        <button class="btn" id="clearEvalBtn">Clear Marks</button>
      </div>

      <div class="score-summary">
        <div class="score-big">
          <span class="score-num" id="evalScore">--</span>
          <span style="font-size:12.5px;color:var(--muted)">/ 100 gravity-weighted</span>
        </div>
        <div id="evalVerdict" class="verdict warn">Score items below to evaluate</div>
        <div style="font-size:12px;color:var(--muted)" id="evalBreakdown">0 graded · 0 Core vetoes</div>
      </div>

      <div class="eval-list" id="evalList"></div>

      <div class="copy-box">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <strong style="font-size:13px;">Agent-Ready Critique Prompt (paste to any builder chat)</strong>
          <button class="btn" id="copyPromptBtn">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            Copy Critique
          </button>
        </div>
        <pre id="critiqueOut"></pre>
      </div>
    </div>
  </div>

  <script>
    const PRINCIPLES = [
      // RING 1: CORE LAWS (9.1 - 10.0)
      {
        id: "root-led-ui",
        short: "Root-Led UI",
        name: "Root-Led UI Unity (Anti-Agent-First)",
        orbit: "core",
        dim: "ui",
        gravity: 10.0,
        angle: -90,
        evidenceCount: 9,
        summary: "Every subpage, archive, and experiment must inherit the human-considered UI components of its root homepage — never an autonomous SaaS template.",
        rule: "Reuse the exact 5-item compact topbar, warm #f7f6f2 canvas, native .feed-card rows, and homepage radar/panel modules. Speak to readers, never expose internal agent cadence or counts.",
        veto: "Hero marketing banners, 4-column grey KPI stat tiles, robot FAQ accordions, 12-link wrapping nav bars, or showing internal cadence ('3/120 VCs', '2-3/day') to readers.",
        check: "Does this page reuse root homepage components with zero agent-first SaaS hero/KPI/FAQ boilerplate?",
        quotes: [
          { text: "The ui elements on our main pages have been considered - but the ui elements you make independently are agent-first - they have not been parsed through a human.", meta: "Dec 29 · Venture /today redesign" },
          { text: "You also don't understand that our users are not us — they don't care about cadence per day or how many deep portfolios we have done.", meta: "Dec 24 · VC Portfolios critique" },
          { text: "Really try to stick to the themes of the original homepage, having it be different in many ways is not good.", meta: "Dec 24 · /portfolios & /funding/2026-12" }
        ]
      },
      {
        id: "get-to-the-point",
        short: "Get to the Point",
        name: "'Get to the Point' Design (Zero Pre-Value Fluff)",
        orbit: "core",
        dim: "ui",
        gravity: 9.8,
        angle: -57,
        evidenceCount: 8,
        summary: "Deliver the primary reader value immediately above the fold — never bury it beneath speculative search bars, duplicate widgets, or multi-row filter walls.",
        rule: "Put the actual content (race transcript, articles, funding rounds, movers) in the top third of the viewport. Only add controls users demonstrably need; never duplicate a widget that already has its own tab (e.g. tyres inside radio).",
        veto: "10 stacked control/filter/legend bands pushing the actual transcript off-screen, speculative search boxes nobody asked for, or duplicating another tab's data.",
        check: "Does the primary content appear immediately above the fold with zero speculative widgets or duplicated tab controls?",
        quotes: [
          { text: "We should have something called 'get to the point' design — here there is too much fluff before delivering value (the full race transcript).", meta: "Dec 30 · F1 Radio redesign" },
          { text: "Space filled by things we don't know users need/want — e.g. search bar, tyres etc. (we have a section for that).", meta: "Dec 30 · F1 Radio critique" }
        ]
      },
      {
        id: "calm-typography",
        short: "Calm Readable Type",
        name: "Calm, Generous Typography & Uniform Rhythm",
        orbit: "core",
        dim: "ui",
        gravity: 9.8,
        angle: -25,
        evidenceCount: 11,
        summary: "Titles must be casually readable from afar; secondary metadata must share uniform sizing and pill heights so the eye stays calm.",
        rule: "Desktop article titles at 18.5px / 1.32 (-0.012em), mobile at 15.25px. Match font size and exact height across sibling pills (explainers = grey topic tags). Prefer clean hierarchy over heavy bold everywhere.",
        veto: "Tiny cramped descriptions, mixed font sizes inside a metadata strip, taller explainer buttons sitting next to shorter tags, or heavy bold ad headers.",
        check: "Are titles comfortably readable (18.5px desktop / 15.25px mobile) and do sibling metadata/pills share calm uniform sizing?",
        quotes: [
          { text: "Bump font sizes - it needs to be casually readable from afar.", meta: "Dec 2 · Trader & Venture typography" },
          { text: "Make sure smalldocs explainer tags/buttons are the same height as the little grey tags - it feels calmer when things are more of the same size.", meta: "Dec 23 · Mobile sub-row polish" },
          { text: "Make sure all sizing of font is the same in this area, so it's less messy on the mind to read.", meta: "Dec 22 · Connected article stream" }
        ]
      },
      {
        id: "ruthless-subtraction",
        short: "Cut Noise & Chrome",
        name: "Signal-Only Chrome (Ruthless Subtraction)",
        orbit: "core",
        dim: "ui",
        gravity: 9.7,
        angle: 8,
        evidenceCount: 14,
        summary: "Eliminate duplicate facts, dead badges, instructional tips, and verbose copy until only decision-useful signal remains.",
        rule: "Never repeat the same info twice (e.g. domain + right-side publisher name). Replace obvious words (Save, Comments, Night) with clean icons. Cut non-clickable tags, flag/hide/unvote clutter, tips, and em-dashes.",
        veto: "Duplicate source labels, non-clickable 'Video' badges, 'How ranking works' tip text, wall-of-text descriptions, or ads trying to make 4 points instead of 1.",
        check: "Is every label, badge, button, and sentence earning its pixels with zero duplicate metadata or dead chrome?",
        quotes: [
          { text: "The names on the right hand side don't add much as often the domain carries the same information — maybe we can cut them too.", meta: "Dec 22 · Right column cleanup" },
          { text: "Getting rid of flag + hide... the video tag is not useful, you can't even click it and it's just distracting noise.", meta: "Dec 22 · Article action bar" },
          { text: "I hate reading, so they should keep updates to a minimum in terms of text.", meta: "Dec 29 · Mission Control" }
        ]
      },
      {
        id: "lucide-only",
        short: "Lucide Icons Only",
        name: "Authentic Lucide Icons Only",
        orbit: "core",
        dim: "ui",
        gravity: 9.6,
        angle: 41,
        evidenceCount: 6,
        summary: "Consistent, crisp 24x24 Lucide stroke icons everywhere — never cheap Unicode triangles, raw chevrons, or UI emojis.",
        rule: "Use authentic inline Lucide SVGs for every chevron, arrow-up-right external indicator, bookmark, message-circle, check, moon/sun, and shuffle icon.",
        veto: "Any Unicode symbol (▾, ▲, ★, ↻, ↗) or emoji used as an interface icon.",
        check: "Are 100% of UI icons authentic Lucide inline SVGs (zero Unicode symbols or emoji chrome)?",
        quotes: [
          { text: "Bad chevron — all icons come from https://lucide.dev/icons/ — make that a memory.", meta: "Dec 25 · Portfolios dropdown" },
          { text: "The arrows look a bit cheap, let's upgrade them to something more robust and nice.", meta: "Nov 30 · Upvote arrows" },
          { text: "For Spotify and Apple Podcasts also give them the arrow like SmallDocs explainers — helps show it opens something.", meta: "Dec 23 · Mobile external affordance" }
        ]
      },
      {
        id: "verified-links-and-controls",
        short: "Verified Links",
        name: "Zero Dead Links & End-to-End Verified Controls",
        orbit: "core",
        dim: "ui",
        gravity: 9.6,
        angle: 74,
        evidenceCount: 7,
        summary: "Every link inside dropdowns, popovers, buttons, and deep links must be click-tested and HTTP-verified live before shipping — never assume markup works.",
        rule: "Verify every single link in topbar dropdowns, panel controls, podcast deep links, and CTA buttons returns HTTP 200 and performs real navigation or state updates on desktop and mobile (signed-in and signed-out).",
        veto: "Dead dropdown links (404/500), preventDefault() swallowing real links, broken podcast episode URLs, unclickable badges, or untested buttons shipped to production.",
        check: "Has every link in dropdowns, popovers, and buttons been click-verified (HTTP 200 + working interaction) on desktop and mobile?",
        quotes: [
          { text: "Sure, also check links in the buttons work — links in the drop down work.", meta: "Dec 30 · F1 dual-dropdown verification" },
          { text: "Globally check our Spotify links — I don't think they deep link to episodes correctly — we should resolve + document.", meta: "Dec 26 · Podcast deep-link audit" },
          { text: "The upvote does not seem to be showing any more — check signed in and not signed in state.", meta: "Dec 23 · Mobile interaction verification" }
        ]
      },
      {
        id: "cross-site-consistency",
        short: "Cross-Site Parity",
        name: "Cross-Site Network Consistency (Shared Tokens & Brand Pills)",
        orbit: "core",
        dim: "ui",
        gravity: 9.5,
        angle: 106,
        evidenceCount: 7,
        summary: "Every shared element across the news.fyi network must look and behave identically — including canonical per-site brand colours on sister-site pills.",
        rule: "Keep shared topbar pills, card geometry, category tab SSR parity, typography, and dark-mode tokens 1:1 across all properties. Sister-site pills always wear their own canonical brand colour (Trader = green, Venture = indigo, ML = purple, F1 = red).",
        veto: "All sister-site pills accidentally inheriting one colour (e.g. all green on F1 News), or CSS/typography updates shipped to one site without syncing sister sites.",
        check: "Do shared components (sister pills, topbar, article cards, typography) match the rest of the news.fyi network 1:1?",
        quotes: [
          { text: "Another principle is cross site consistency — on trader news we have coloured sister pills, on f1 news they're all green.", meta: "Dec 30 · Sister-pill audit" },
          { text: "Deploy to all services please / bump article title font size globally.", meta: "Dec 22 & Dec 30 · Network-wide parity" }
        ]
      },
      {
        id: "jevmail-precision",
        short: "Pixel Precision",
        name: "Jevmail-Grade Alignment & Zero Clumsy Defects",
        orbit: "core",
        dim: "ui",
        gravity: 9.5,
        angle: 139,
        evidenceCount: 10,
        summary: "Attention to micro-geometry separates a refined publication from a sloppy prototype.",
        rule: "Wrapped pills align cleanly at 0px left indent. Sibling controls (search, sort, filter) match exact heights. Zero horizontal overflow on 390px mobile. SVGs clamp cleanly inside their containers. Always verify signed-in AND signed-out states.",
        veto: "Indented second lines on wrapped tags, mismatched input/button heights, multi-line broken search inputs, overflowing sparklines, or invisible voted states on mobile.",
        check: "Do all wrapped rows align at 0px, controls share exact heights, and both mobile/desktop pass signed-in & signed-out?",
        quotes: [
          { text: "Try to be really thoughtful about alignment of items, not having mess anywhere.", meta: "Dec 22 · Jevmail parity" },
          { text: "Be SUPER detail oriented — things like when a smalldoc explainer wraps it seems to have margin-left so it looks indented.", meta: "Dec 23 · Mobile redesign" },
          { text: "Can we make the filter button the same height as the search bar.", meta: "Dec 3 · Filter bar polish" }
        ]
      },
      {
        id: "copy-literal-precision",
        short: "Zero-Hype Copy",
        name: "Literal, Zero-Hype Precision (No Fluff, No Em-Dashes)",
        orbit: "core",
        dim: "copy",
        gravity: 9.4,
        angle: 172,
        evidenceCount: 10,
        summary: "Every verb and claim must match reality literally — zero marketing adjectives, zero AI-tell em-dashes, one clear point per block.",
        rule: "Use the exact honest verb ('Find opinion pieces', not 'Read opinion pieces' on an aggregator). Strip hype adjectives ('sharp', 'deep', 'live'). Never use em-dashes. Cut 25% of explanatory fluff; one sharp point beats four lukewarm claims.",
        veto: "Em-dashes in copy, hype phrases ('Deep venture intelligence', 'All deep market coverage', 'Live'), inaccurate verbs, or ads trying to explain everything at once.",
        check: "Is the copy literal and hype-free, with exact verbs, zero em-dashes, and one clear point per block?",
        quotes: [
          { text: "Read opinion pieces and listen to podcasts -> Change to: Find opinion pieces and podcasts on venture and company building.", meta: "Dec 5 · Honest verb edit" },
          { text: "Remove mdashes... if you can cut body text in the ads by 25% that is good — an ad making one single point is good enough.", meta: "Dec 23 · Hedgeye ad copy" },
          { text: "I don't think we need the word live. / From trader news remove: All deep market coverage.", meta: "Dec 5 & Dec 8 · Cutting hype words" }
        ]
      },
      {
        id: "clarity-over-convention",
        short: "Clarity > Convention",
        name: "Core Principles Override Structural Convention",
        orbit: "core",
        dim: "ui",
        gravity: 9.2,
        angle: 205,
        evidenceCount: 6,
        summary: "When a higher-gravity principle (functional clarity) conflicts with a lower-gravity structural habit (e.g. 'one dropdown in the topbar'), clarity ALWAYS wins.",
        rule: "Never cram two unrelated concepts under one vague umbrella menu just to preserve a slot count. Shipped proof on f1news.fyi: replaced one muddy 'Pit Wall' umbrella with two plain-English dropdowns ('Radio' for cockpit transcripts and 'Standings' for WDC/WCC, drivers, teams, tyres, calendar, circuits).",
        veto: "Forcing unrelated features into one ambiguous dropdown purely because sister sites only had one dropdown.",
        check: "Are navigation menus split by genuine user clarity rather than forced into an arbitrary slot-count convention?",
        quotes: [
          { text: "The principles of the design can override convention — e.g. we have pit wall drop down in top menu which is one thing... I would be happy to have two drop downs for different things if that came with greater clarity.", meta: "Dec 30 · Meta-law on gravitational hierarchy" },
          { text: "Always say that what is currently there should not limit what can be going forward.", meta: "Dec 25 · Playbook mandate" }
        ]
      },
      {
        id: "copy-functional-naming",
        short: "Plain Functional Copy",
        name: "Functional Plain-English Labels & Honest Value CTAs",
        orbit: "core",
        dim: "copy",
        gravity: 9.1,
        angle: 237,
        evidenceCount: 11,
        summary: "Name things by what they literally DO or what the user literally GAINS — never clever metaphor, geography filler, or vague buttons.",
        rule: "Company micro-descriptions describe function only ('Robotics for housework', 'Databases for agents' — never 'London-based startup'). Use plain functional nav labels ('Radio' & 'Standings' on F1, 'Markets', 'Portfolios' — never 'Pit Wall'; 'Comments' over 'Discuss'; 'hi@' over 'hello@'). Show exact click payoff ('See 90 more' deducting items already visible).",
        veto: "Metaphor nav labels ('Pit Wall'), vague labels ('Dossier', 'Track ideas & deal flow', 'Discuss', 'See all...'), geography-first blurbs, or hollow unverified numbers.",
        check: "Do labels and descriptions state plain function and exact user payoff ('See N more', everyday nouns, zero clever metaphor)?",
        quotes: [
          { text: "Focused on the functionality of the company, not where it is based: 'robotics for housework' or 'databases for agents'.", meta: "Dec 6 · Micro-descriptions" },
          { text: "Instead of 'see all...' have 'see X more' — deduct the ones that are there so people understand what they gain by clicking.", meta: "Dec 6 · Honest CTAs" },
          { text: "Confirmed 'Pit Wall' breaks functional naming — replaced with separate 'Radio' and 'Standings' dropdowns on f1news.fyi.", meta: "Dec 30 · F1 News redesign" }
        ]
      },

      // RING 2: STRUCTURAL PRINCIPLES (7.5 - 9.0)
      {
        id: "shared-skeleton-native-panel",
        short: "Shared Core + Native Panel",
        name: "Shared Feed Foundation + Domain-Native Side Panel",
        orbit: "structural",
        gravity: 8.9,
        angle: -62,
        evidenceCount: 7,
        summary: "Every news.fyi site shares one proven reading/auth/SEO engine, while its side panel invents whatever that audience actually craves.",
        rule: "Keep article cards, SSO, analytics, and topbar consistent across the network; tailor the side panel creatively to the vertical (Markets, Funding Radar, Evals/Traffic, Pit Wall Cockpit Radio) without being boxed in by earlier sites.",
        veto: "Copy-pasting an irrelevant side panel widget onto a new vertical, or inventing a totally different article card layout per site.",
        check: "Does the page preserve the network's shared reading foundation while serving a genuinely domain-native curiosity?",
        quotes: [
          { text: "All sites will share the same code foundations... but each area will have its own side panels focused on the wants/curiosities/needs of that subject area.", meta: "Dec 25 · Boss Chat mandate" },
          { text: "Always say that what is currently there should not limit what can be going forward.", meta: "Dec 25 · Playbook rule" }
        ]
      },
      {
        id: "provenance-always-visible",
        short: "Provenance Visible",
        name: "Source Provenance Always Visible (Favicon + Domain + Date)",
        orbit: "structural",
        gravity: 8.7,
        angle: -2,
        evidenceCount: 8,
        summary: "Trust comes from immediately seeing who published a link, when it happened, and where it opens.",
        rule: "Always show favicon + domain on desktop and mobile. Always show round dates on Venture lists. Fold broadcaster names into generic-host titles (e.g. 'Odd Lots: ...'). Link direct press/blog sources on VC rounds.",
        veto: "Hiding favicons/domains on mobile, omitting dates on funding lists, or leaving bare YouTube titles without the show name.",
        check: "Are favicon, domain, date, and source/broadcaster attribution unmistakably visible on both desktop and mobile?",
        quotes: [
          { text: "I think we want to always show the domain name + favicon.", meta: "Dec 23 · Mobile redesign" },
          { text: "When we have vn lists we should always show the date of the round, it helps you keep track of when something came in.", meta: "Dec 21 · Venture lists" },
          { text: "For podcast broadcaster name, maybe it can be added to the front of the title: Odd Lots: Ezra Klein...", meta: "Dec 22 · Headline prefixes" }
        ]
      },
      {
        id: "native-controls",
        short: "Native Popovers",
        name: "Native Styled Controls & Scrollable Mobile Chrome",
        orbit: "structural",
        gravity: 8.4,
        angle: 58,
        evidenceCount: 6,
        summary: "Replace clunky OS widgets and cramped mobile headers with styled div popovers and horizontally scrollable rails.",
        rule: "Zero native HTML <select> dropdowns — build styled popovers matching the site's pill language. Let mobile topbars scroll horizontally so sister-site links stay intact instead of truncating 'Trader News' to 'Tr...'.",
        veto: "OS-default <select> menus, truncated brand titles, or hiding sister-network links on mobile.",
        check: "Are filters/menus native styled popovers (zero <select>) and does the mobile topbar scroll cleanly without clipping?",
        quotes: [
          { text: "Make them more 'native' — click on sector and 'pop' you choose from styled divs.", meta: "Dec 2 · Custom filter popovers" },
          { text: "For mobile you can make the top header scrollable - you don't have to condense everything into a tight area.", meta: "Dec 23 · Mobile topbar" }
        ]
      },
      {
        id: "in-place-reversible",
        short: "In-Place & Reversible",
        name: "In-Place Context, Connected Data & Back-Button Truth",
        orbit: "structural",
        gravity: 8.3,
        angle: 118,
        evidenceCount: 7,
        summary: "Never hijack the user's reading flow into dead-end screens; connect related data in place and make every state URL-addressable.",
        rule: "Show charts in place without destroying the article list. Attach related articles directly to company mover cards. Make every view/filter a real URL so Back works. Give desktop users both full-screen expand AND slim-panel modes.",
        veto: "Dead-end modal/view transitions that lose your place, disconnected data tables with no link back to stories, or static non-URL tabs.",
        check: "Can users inspect detail in place, toggle views cleanly, and hit browser Back without losing context?",
        quotes: [
          { text: "Going from pic 1 to pic 2 when pressing see chart is bad — just show the chart instead of going to isolated stories, as then you can't get back.", meta: "Nov 30 · Chart UX" },
          { text: "If we added any news articles for the movers companies we could have them tied to those company records.", meta: "Dec 30 · Trader /today" },
          { text: "Do we want URLs so if I navigate to S&P 500 and use my back button, I go back to the main grid?", meta: "Dec 12 · Deep-link routing" }
        ]
      },
      {
        id: "editorial-depth-taste",
        short: "Editorial Taste",
        name: "Quality, Freshness & Independent Editorial Taste",
        orbit: "structural",
        gravity: 8.2,
        angle: 178,
        evidenceCount: 9,
        summary: "Content quality beats volume, freshness beats stale archives, and thoughtful curation beats mechanical upvote-chasing.",
        rule: "Enforce freshness by default with rare timeless technical exceptions. Treat HN /newest + Reddit as a Content Store where agents judge quality themselves (not just upvote leaderboards). Write explainers as ground-up scrollable docs + simple Mermaid (no cramped mobile slides).",
        veto: "Stale 6-week-old opinion posts, clickbait rewrites, slides on mobile explainers, or blindly copying only HN front-page hits.",
        check: "Does the content/data showcase fresh, primary, deeply researched material explained simply from the ground up?",
        quotes: [
          { text: "Quality is the most important thing... in general focus on freshness and nicheness.", meta: "Dec 30 · Freshness & Content Store" },
          { text: "Posts which get upvotes are not the only guide — it should be more of a content store, the agent can think for itself.", meta: "Dec 30 · HN/Reddit Content Store" },
          { text: "Move away from slides to regular docs + simple mermaid diagrams... clearly explaining one concept from the ground up.", meta: "Dec 30 · SmallDocs explainers" }
        ]
      },
      {
        id: "scannable-lists-progress",
        short: "Scannable Lists",
        name: "Functional Micro-Copy, Clear Progress & Honest 'See N More'",
        orbit: "structural",
        dim: "ui",
        gravity: 8.0,
        angle: 208,
        evidenceCount: 8,
        summary: "Dense lists stay effortless when descriptions are purely functional, progress is unmistakable, and expansion buttons tell the truth.",
        rule: "Company micro-descriptions state purely what the product DOES (fully visible, <=34-44 chars, never HQ location). Cap preview lists at 10 with a big tappable 'See N more' deducting the 10 shown. Mark visited links obviously (Lucide check saved to browser + account).",
        veto: "Truncated descriptions ('AI-powered startup based in...'), vague 'See all' links, subtle barely-visible visited colours, or unbounded vertical lists.",
        check: "Are descriptions purely functional & untruncated, long lists capped with 'See N more', and visited states obvious?",
        quotes: [
          { text: "Micro description should be fully visible, focused on functionality of the company, not where it is based.", meta: "Dec 6 · Venture list view" },
          { text: "Instead of 'see all...' have 'see X more' — deduct the ones that are there so people know how much more exists.", meta: "Dec 6 · List expansion" },
          { text: "Make visited look more obvious — add Lucide check and save against both account and browser.", meta: "Dec 7 · Visited tracking" }
        ]
      },
      {
        id: "copy-ground-up-brevity",
        short: "Ground-Up & Brief",
        name: "Ground-Up Teaching, Direct Examples & Radical Brevity",
        orbit: "structural",
        dim: "copy",
        gravity: 8.8,
        angle: 253,
        evidenceCount: 7,
        summary: "Respect time-poor readers: short paragraphs, one concrete example over abstract claims, and ground-up explanations of one core idea.",
        rule: "Lead with value proposition + one direct example + CTA (skip pricing walls and 'Why' filler). Keep paragraphs and bullets short; cap agent updates at <=12 words. For explainers, teach ONE core concept from first principles in plain English.",
        veto: "Dense multi-sentence paragraphs, jargon-heavy paper summaries, 'Why X matters' boilerplate, or pricing tables jammed into top-of-funnel copy.",
        check: "Are paragraphs/bullets crisp and scannable, anchored by a concrete example rather than abstract claims or jargon?",
        quotes: [
          { text: "Don't mention prices — focus on general value proposition + direct example, then call to action.", meta: "Dec 23 · Hedgeye ad brief" },
          { text: "Also make much smaller paragraphs and shorter bullet points in the description.", meta: "Dec 8 · Product Hunt copy" },
          { text: "Focus should be clearly explaining one concept in the paper from the ground up so someone who doesn't know much can learn.", meta: "Dec 30 · Explainers" }
        ]
      },
      {
        id: "copy-headline-provenance",
        short: "Icon-First & Prefix",
        name: "Words Only Where Icons Can't Speak + Headline Prefixes",
        orbit: "structural",
        dim: "copy",
        gravity: 8.5,
        angle: 298,
        evidenceCount: 7,
        summary: "Delete words whenever an icon or domain already carries the meaning, and move hidden provenance straight to the front of headlines.",
        rule: "Replace obvious control labels ('Save', 'Comments', 'Night/Day', 'Watchlist', 'Search' placeholder on mobile) with icons. When a URL hides the source (YouTube, Substack), prepend the show/broadcaster name to the headline ('Odd Lots: ...') instead of adding a second column.",
        veto: "Redundant text next to obvious icons, cramped multi-line 'Search stories' labels on mobile, or unattributed YouTube episode titles.",
        check: "Are obvious labels replaced by clean icons and generic-host titles prefixed with broadcaster/show names?",
        quotes: [
          { text: "We can just use the symbol, we don't need to have the word night and day. / Watchlist could just be the star.", meta: "Dec 3 & Dec 6 · Icon-over-word" },
          { text: "The search box is being forced to multi line — we probably don't need the word search in there.", meta: "Dec 23 · Mobile search bar" },
          { text: "Podcast broadcaster name can be added to the front of the title: Odd Lots: Ezra Klein on Bottlenecks.", meta: "Dec 22 · Headline prefixing" }
        ]
      },

      // RING 3: CONTEXTUAL ORBITS (5.0 - 7.0)
      {
        id: "visual-vs-list",
        short: "Charts vs Lists",
        name: "Spatial Visuals (Charts/Grids) Paired with List Toggles",
        orbit: "contextual",
        gravity: 6.4,
        angle: -40,
        evidenceCount: 6,
        summary: "Visual formats shine when shape carries meaning (market sparklines, VC logo cards), but list views win for fast parsing — so offer toggles.",
        rule: "Use sparklines/charts for numeric trajectories (Trader indexes & movers) and logo cards for directory browsing (/portfolios); use multi-column lists for dense text entities (Venture rounds). Keep motion restrained — never overly playful.",
        veto: "Playful/bouncy bubble animations that hide labels, or forcing a visual grid without a List toggle.",
        check: "Does the view pick visual vs list based on whether shape adds meaning, with a clean toggle where both help?",
        quotes: [
          { text: "Can you make the bubble animation slightly less intense? It doesn't need to be that playful for this to be cool.", meta: "Dec 1 · Venture bubbles" },
          { text: "Chart view for companies + indexes with list view toggle for both.", meta: "Dec 30 · Trader /today" }
        ]
      },
      {
        id: "mobile-desktop-split",
        short: "Mobile vs Desktop",
        name: "Responsive Parity Without Feature Amputation",
        orbit: "contextual",
        gravity: 6.1,
        angle: 95,
        evidenceCount: 6,
        summary: "Desktop gets bigger breathing room (18.5px titles, split panels), while mobile compresses strips and re-stacks — without deleting useful actions.",
        rule: "Tune desktop and mobile scales independently (e.g. desktop 18.5px bump without bloating mobile 15.25px), slim mobile preview strips, but KEEP favicons, domains, colored tags, upvotes, and podcast pills visible on mobile.",
        veto: "Applying desktop-only font/padding bumps blindly to mobile, OR hiding useful links (podcasts, domains, explainers) on mobile.",
        check: "Are desktop and mobile independently tuned while keeping core utility (domains, tags, podcasts, upvotes) intact on mobile?",
        quotes: [
          { text: "We should show the podcast links on mobile - they are useful.", meta: "Dec 22 · Mobile parity" },
          { text: "That was for desktop btw.", meta: "Dec 30 · 18.5px title bump" }
        ]
      },
      {
        id: "taxonomy-granularity",
        short: "Vertical Naming",
        name: "Broad Anchor Domains + Sub-Tab Granularity",
        orbit: "contextual",
        gravity: 5.6,
        angle: 220,
        evidenceCount: 4,
        summary: "Balancing broad unifying subjects (fightingnews, golfnews) vs league/persona splits (f1news, tradernews, foodienews) depends on domain depth.",
        rule: "Anchor each site on the clearest reader identity or broad topic, then use tabs/filters for sub-beats rather than fracturing into hyper-narrow domains prematurely.",
        veto: "Over-splitting unfamiliar domains into brittle sub-leagues before proving reader demand.",
        check: "Is the navigation/taxonomy grouped into manageable, scannable sections rather than one giant ungrouped wall?",
        quotes: [
          { text: "I notice the less I know about a sport - golf - the less I understand how to break it down.", meta: "Dec 23 · Domain taxonomy" },
          { text: "Break them up more — try to keep each area manageable for me to assess.", meta: "Dec 23 · Checklist grouping" }
        ]
      },

      // RING 4: ACTIVE TENSIONS / HIGH ORBIT (2.0 - 4.5)
      {
        id: "tension-density-breathing",
        short: "Density vs Air",
        name: "Tension: Above-the-Fold Density vs Generous Breathing Room",
        orbit: "tension",
        gravity: 3.8,
        angle: -78,
        evidenceCount: 8,
        summary: "Your most frequent apparent contradiction: asking to compress separation for more above-the-fold items, then immediately asking for bigger titles and more vertical padding.",
        poleA: "Compress height, connect article rows tightly, tighten URL-to-tag spacing to fit more in the fold.",
        poleB: "Bump titles to 18.5px, increase .feed-card padding to 16px, break pages into spacious distinct chapters.",
        synthesis: "Not actually a contradiction! You hate DEAD chrome whitespace (floating box margins, loose internal metadata gaps), while LOVING editorial breathing room (large scannable titles + clear rhythm between distinct stories/chapters).",
        rule: "Keep INSIDE each item tight (5px domain-to-tag gap, hairline dividers); put breathing room AROUND titles (18.5px) and BETWEEN major page sections.",
        veto: "Loose gaps inside metadata rows OR cramped 14px titles crammed together without chapter breaks.",
        check: "Is internal card metadata tight while headlines and section breaks have generous editorial air?",
        quotes: [
          { text: "A version where articles are less separated which might get us more info in the fold.", meta: "Dec 22 · Pole A (Compact)" },
          { text: "Larger text for the titles and a bit more vertical padding between the different links. That's it.", meta: "Dec 22 · Pole B (Breathing room)" },
          { text: "Not easy to read — fonts need to be bigger, also break the page up more.", meta: "Dec 30 · Pole B (Chapters)" }
        ]
      },
      {
        id: "tension-ads-subtlety",
        short: "Ads vs Subtlety",
        name: "Tension: Bold Native Sponsorships vs Pure Editorial Restraint",
        orbit: "tension",
        gravity: 3.2,
        angle: 12,
        evidenceCount: 7,
        summary: "Oscillated from AdSense -> bold colour-block SmallDocs ads -> removing all ads -> subtle Hedgeye editorial cards kept off production.",
        poleA: "Monetise with native sponsor blocks that look 'cool' and carry clear brand colour + value prop + CTA.",
        poleB: "Remove all ads from prod; drop bold ad headers; cut 25% of copy; keep corner pill small and dismissible.",
        synthesis: "You reject generic ad networks and banner shouting. When sponsors return, they must obey the exact same editorial typography as articles (regular headline weight, 1 crisp point, dismissible pill, zero desperation).",
        rule: "Treat sponsors as quiet editorial peers: match article header weight, max 1 clear point, brand accent tint (not loud wall-of-color), and user-dismissible corner format.",
        veto: "AdSense clutter, bold screaming ad headlines, multi-paragraph sponsor copy, or undismissible sticky overlays.",
        check: "If sponsored content is present, does it match article headline restraint, make 1 crisp point, and stay dismissible?",
        quotes: [
          { text: "Make them one bold color block blue or white with much more style.", meta: "Dec 2 · Pole A (Bold native)" },
          { text: "Let's remove ads from all sites - I will introduce again later with more subtlety.", meta: "Dec 22 · Pole B (Removal)" },
          { text: "Make the header for the ads the same style as the header for an article - bold is too much right now.", meta: "Dec 23 · Synthesis (Peer weight)" }
        ]
      },
      {
        id: "tension-anon-vs-sso",
        short: "Zero-Friction vs SSO",
        name: "Tension: Anonymous Zero-Friction vs Centralized Network Auth",
        orbit: "tension",
        gravity: 4.0,
        angle: 112,
        evidenceCount: 5,
        summary: "Started pushing anonymous browser-saved actions (upvote, pin, visited without login), then consolidated onto Google-only SSO via allthenews.fyi to curb spam and unify identity.",
        poleA: "Don't force sign-in to upvote, pin stocks, or remember visited links — save locally in the browser.",
        poleB: "Centralize auth on allthenews.fyi, merge accounts across all sites, drop password signup to block spam.",
        synthesis: "Split personal reading state from public write actions: reading conveniences (visited checks, dark mode, UI toggles) stay zero-friction in localStorage; network-wide writes/sync use 1-click Google SSO.",
        rule: "Never gate reading, filtering, dark mode, or visited tracking behind login; use unified Google-only SSO via allthenews.fyi for persistent cross-site identity and submissions.",
        veto: "Login walls blocking basic browsing/filtering, OR open password signups inviting backlink spam.",
        check: "Are reading conveniences zero-friction locally while authenticated actions use clean centralized Google SSO?",
        quotes: [
          { text: "Can we have it so that you don't have to sign in to upvote... save pinned stocks in your browser.", meta: "Nov 30 · Pole A (Anonymous)" },
          { text: "Centralised auth so you are logged in across the network... maybe drop other sign in methods to reduce spam.", meta: "Dec 29 · Pole B (Central Google SSO)" }
        ]
      },
      {
        id: "tension-alive-vs-quiet",
        short: "Alive vs Quiet",
        name: "Tension: 'Feeling Alive' vs Anti-Badge Restraint",
        orbit: "tension",
        dim: "ui",
        gravity: 4.2,
        angle: 175,
        evidenceCount: 5,
        summary: "You want live markets and fresh feeds to feel unmistakably alive, yet immediately reject blinking badges, status dots, and busy indicators.",
        poleA: "Make live markets feel alive; make it obvious at a glance which exchanges are live right now.",
        poleB: "The live badge is a little too much; less dots — people don't need status dots in the left-hand menu.",
        synthesis: "Convey aliveness through LIVING DATA (fresh timestamps, colour-coded % deltas, real sparkline movement), NOT decorative chrome (dots, pulsing pills, 'LIVE' stickers).",
        rule: "Signal freshness with real numeric movement, subtle colour state (green/red deltas, muted closed state), and crisp timestamps — never status dot farms.",
        veto: "Colored status dots on every menu item or loud pulsing 'LIVE' badges competing with headlines.",
        check: "Does the UI feel alive through real data/timestamps rather than decorative status dots or loud badges?",
        quotes: [
          { text: "The mobile market preview could have a feeling of being alive to it... hard to tell at a glance what is live.", meta: "Nov 30 & Dec 8 · Pole A (Alive)" },
          { text: "I think the live badge is a little too much... less dots - I don't think people need to know status in the left hand menu.", meta: "Dec 8 & Dec 21 · Pole B (Quiet)" }
        ]
      },
      {
        id: "tension-brevity-vs-seo",
        short: "Brevity vs SEO Text",
        name: "Tension: Radical Copy Minimalism vs SEO / Explainer Substance",
        orbit: "tension",
        dim: "copy",
        gravity: 4.1,
        angle: 248,
        evidenceCount: 5,
        summary: "You instinctively slash text everywhere ('I hate reading', cut company descriptions, cut ad copy), while checking whether removing text hurts search discoverability or comprehension.",
        poleA: "Cut text ruthlessly across descriptions, dashboards, headers, and ads — keep reading effort near zero.",
        poleB: "Ensure subpages still rank in SEO ('do we need more text there re seo?') and explainers genuinely teach concepts.",
        synthesis: "Zero tolerance for FILLER prose written for robots (SEO fluff, FAQ blocks, padded intros). High appetite for STRUCTURED FACTUAL SUBSTANCE (round histories, real transcripts, 1-concept explainers) delivered in crisp, bite-sized chunks.",
        rule: "Earn SEO through real structured data, entity tables, permanent daily archives, and tight 450-700 word concept docs — never through padded keyword paragraphs.",
        veto: "Keyword-stuffed intro paragraphs, robotic FAQ accordions, or cutting factual metadata just to look minimal.",
        check: "Does every word deliver real structured information or teaching value rather than SEO padding?",
        quotes: [
          { text: "Do we need more text there re seo or is that fine? Don't change because I said so — just making sure I didn't break anything.", meta: "Dec 29 · SEO sanity check" },
          { text: "We want to cut the amount of text down re company descriptions... I hate reading, keep updates to a minimum.", meta: "Dec 24 & Dec 29 · Brevity instinct" }
        ]
      }
    ];

    const ORBIT_META = {
      core:       { label: "Ring 1 · Core Law",        color: "#14532d", fill: "#14532d", badgeClass: "b-core",       rMin: 68,  rMax: 98  },
      structural: { label: "Ring 2 · Structural",      color: "#1e40af", fill: "#1e40af", badgeClass: "b-structural", rMin: 136, rMax: 168 },
      contextual: { label: "Ring 3 · Contextual",      color: "#92400e", fill: "#b45309", badgeClass: "b-contextual", rMin: 196, rMax: 222 },
      tension:    { label: "Ring 4 · Active Tension",  color: "#9f1239", fill: "#be123c", badgeClass: "b-tension",    rMin: 248, rMax: 274 }
    };

    const PRESETS = {
      home: { title: "New Vertical Homepage (Root)", scores: {} },
      subpage: { title: "SEO / Today / Archive Subpage", scores: {} },
      panel: { title: "Domain-Native Side Panel", scores: {} },
      ad: { title: "Direct Sponsor / Ad Unit", scores: {} }
    };

    // State (synced with SmallDocs.state when available)
    const defaultGravities = Object.fromEntries(PRINCIPLES.map(p => [p.id, p.gravity]));
    const appState = {
      tab: "map",
      orbitFilter: "all",
      dimFilter: "all",
      search: "",
      selectedId: "root-led-ui",
      drift: false,
      gravities: { ...defaultGravities },
      evalTarget: "New Subpage / Vertical Review",
      evalMarks: {} // id -> "pass" | "partial" | "fail" | "na"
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
      document.getElementById("pageTarget").value = appState.evalTarget;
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
      // Piece-wise orbital spacing so 11 Ring-1 Core Laws and 8 Ring-2 Structural nodes have crisp separation
      const clamped = Math.max(1.5, Math.min(10, g));
      if (clamped >= 9.0) return 96 + ((10 - clamped) / 1.0) * 20;     // 96px..116px (Ring 1 Core Laws)
      if (clamped >= 7.2) return 156 + ((8.9 - clamped) / 1.7) * 28;    // 156px..184px (Ring 2 Structural)
      if (clamped >= 4.8) return 216 + ((7.1 - clamped) / 2.3) * 26;    // 216px..242px (Ring 3 Contextual)
      return 264 + ((4.7 - clamped) / 3.2) * 28;                        // 264px..292px (Ring 4 Tensions)
    }

    function matchesFilter(p) {
      const effOrbit = orbitFromGravity(getGravity(p));
      if (appState.orbitFilter !== "all" && effOrbit !== appState.orbitFilter) return false;
      const pDim = p.dim || (p.id.includes("copy") || p.id === "tension-ads-subtlety" || p.id === "ruthless-subtraction" ? "copy" : "ui");
      if (appState.dimFilter !== "all" && pDim !== appState.dimFilter) return false;
      const q = appState.search.trim().toLowerCase();
      if (!q) return true;
      const hay = [p.name, p.short, p.summary, p.rule, p.veto, p.synthesis || "", ...(p.quotes || []).map(x => x.text)].join(" ").toLowerCase();
      return hay.includes(q);
    }

    // SVG Orbital Renderer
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

      // Keep top filter pill counts live when gravities change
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

      // Concentric orbit rings
      const rings = [
        { r: 106, label: "CORE LAWS (G 9.0–10)",     dash: "none", stroke: "#c8dccf" },
        { r: 170, label: "STRUCTURAL (G 7.2–8.9)",   dash: "3 4",  stroke: "#ccd7eb" },
        { r: 229, label: "CONTEXTUAL (G 4.8–7.1)",   dash: "4 5",  stroke: "#e5d5b7" },
        { r: 282, label: "ACTIVE TENSIONS (G < 4.8)", dash: "6 6", stroke: "#e9c5cf" }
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

      // Central Singularity (The Sun)
      svg.appendChild(svgEl("circle", { cx, cy, r: 42, fill: "#171717" }));
      svg.appendChild(svgEl("circle", { cx, cy, r: 48, fill: "none", stroke: "#171717", "stroke-opacity": 0.14, "stroke-width": 5 }));
      svg.appendChild(svgEl("text", { x: cx, y: cy - 5, "text-anchor": "middle", fill: "#ffffff", "font-size": 10.5, "font-weight": 700, "letter-spacing": "0.03em" }, "CALM SIGNAL"));
      svg.appendChild(svgEl("text", { x: cx, y: cy + 9, "text-anchor": "middle", fill: "#d4d4ce", "font-size": 9 }, "Reader-First"));
      svg.appendChild(svgEl("text", { x: cx, y: cy + 20, "text-anchor": "middle", fill: "#a3a39b", "font-size": 8.5 }, "Editorial Core"));

      let visible = 0;

      // Render planets
      PRINCIPLES.forEach((p, idx) => {
        const g = getGravity(p);
        const effOrbit = orbitFromGravity(g);
        const meta = ORBIT_META[effOrbit];
        const r = radiusForGravity(g);
        // Subtle drift only when toggled on; outer tensions wobble slightly to show oscillation
        const speed = effOrbit === "core" ? 0.15 : effOrbit === "structural" ? 0.28 : effOrbit === "contextual" ? 0.42 : 0.65;
        const wobble = effOrbit === "tension" ? Math.sin(driftPhase * 1.4 + idx) * 6 : 0;
        const deg = p.angle + (appState.drift ? driftPhase * speed * 12 : 0);
        const rad = (deg * Math.PI) / 180;
        const x = cx + Math.cos(rad) * (r + wobble);
        const y = cy + Math.sin(rad) * (r + wobble);
        const nodeR = 10 + (g / 10) * 5.2; // 11px to 15.2px
        const isVis = matchesFilter(p);
        if (isVis) visible++;
        const isSel = p.id === appState.selectedId;

        const grp = svgEl("g", {
          class: "node-group" + (isVis ? "" : " dimmed"),
          tabindex: "0",
          role: "button",
          "aria-label": `${p.name}, gravity ${g.toFixed(1)}`
        });

        // Gravity tether line for selected item
        if (isSel) {
          grp.appendChild(svgEl("line", {
            x1: cx, y1: cy, x2: x, y2: y,
            stroke: meta.color, "stroke-width": 1.4, "stroke-dasharray": "3 3", "stroke-opacity": 0.55
          }));
        }

        // Tension twin-pole halo
        if (effOrbit === "tension") {
          grp.appendChild(svgEl("circle", {
            cx: x, cy: y, r: nodeR + 5,
            fill: "none", stroke: meta.color, "stroke-width": 1.1, "stroke-dasharray": "2 3", "stroke-opacity": 0.65
          }));
        }

        // Selection ring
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

        // Label positioned cleanly outward from center
        const labelOffset = nodeR + 11;
        const lx = x;
        const ly = y > cy ? y + labelOffset : y - nodeR - 6;
        // Backing pill for readability over rings
        const txt = svgEl("text", {
          x: lx, y: ly,
          "text-anchor": "middle",
          class: "node-label",
          "font-weight": isSel ? 700 : 550
        }, p.short);
        grp.appendChild(txt);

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
          <span class="badge ${meta.badgeClass}">${meta.label}</span>
          <span style="font-size:12px;color:var(--muted);">${p.evidenceCount} observed interventions</span>
        </div>
        <h3 class="ins-title">${p.name}</h3>
        <p class="ins-summary">${p.summary}</p>

        <div class="kv-block">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            Tune Gravity Weight (Moves Orbit Live)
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
            Operational Design Rule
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

        <div class="kv-block" style="padding-bottom:0;">
          <div class="kv-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
            Chat &amp; Git Evidence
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

    // PAGE EVALUATOR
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
        verdictEl.textContent = "Mark items below to compute alignment";
        bdEl.textContent = "0 graded · 0 Core vetoes";
      } else {
        const pct = Math.round((weightedNum / weightedDen) * 100);
        scoreEl.textContent = String(pct);
        if (coreVetoes.length > 0) {
          verdictEl.className = "verdict veto";
          verdictEl.textContent = `DO NOT SHIP — ${coreVetoes.length} Core Law veto${coreVetoes.length > 1 ? "es" : ""}`;
        } else if (pct >= 85) {
          verdictEl.className = "verdict pass";
          verdictEl.textContent = "Ready to Ship (Strong Gravitational Alignment)";
        } else {
          verdictEl.className = "verdict warn";
          verdictEl.textContent = "Needs Polish Before Ship";
        }
        bdEl.textContent = `${graded} graded · ${coreVetoes.length} Core vetoes · ${partials.length} partial`;
      }

      // Build copyable agent critique prompt
      const target = (appState.evalTarget || "this page").trim();
      const lines = [`Evaluate and revise "${target}" against my Gravitational Design Theory:`];
      if (coreVetoes.length) {
        lines.push("\nHARD VETOES (Fix first — Ring 1 Core Laws):");
        coreVetoes.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.rule} (Avoid: ${p.veto})`));
      }
      if (otherFails.length) {
        lines.push("\nFAILED PRINCIPLES:");
        otherFails.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.rule}`));
      }
      if (partials.length) {
        lines.push("\nPARTIAL / POLISH ITEMS:");
        partials.forEach(p => lines.push(`- [G ${getGravity(p).toFixed(1)}] ${p.name}: ${p.check}`));
      }
      if (!coreVetoes.length && !otherFails.length && !partials.length) {
        lines.push("- Mark any Failed or Partial principles above to generate targeted agent instructions.");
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

    // Event wiring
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

    document.querySelectorAll("#dimFilters .pill").forEach(btn => {
      btn.addEventListener("click", () => {
        appState.dimFilter = btn.dataset.dim;
        document.querySelectorAll("#dimFilters .pill").forEach(b => b.classList.toggle("active", b === btn));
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

    document.getElementById("pageTarget").addEventListener("input", (e) => {
      appState.evalTarget = e.target.value;
      syncSmallDocsDraft();
      renderEvaluator();
    });

    document.querySelectorAll("#presetPills .pill").forEach(btn => {
      btn.addEventListener("click", () => {
        const p = PRESETS[btn.dataset.preset];
        if (!p) return;
        appState.evalTarget = p.title;
        document.getElementById("pageTarget").value = p.title;
        // Pre-mark non-applicable items for convenience
        appState.evalMarks = {};
        if (btn.dataset.preset !== "ad") appState.evalMarks["tension-ads-subtlety"] = "na";
        if (btn.dataset.preset === "ad") {
          appState.evalMarks["shared-skeleton-native-panel"] = "na";
          appState.evalMarks["taxonomy-granularity"] = "na";
          appState.evalMarks["tension-anon-vs-sso"] = "na";
        }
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
        document.getElementById("saveStatus").textContent = "Critique copied";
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

## The Four Orbits at a Glance

### Ring 1 — Core Laws (`G 9.1–10.0` · Hard Veto)
*Zero reversals across 30 days. Every agent must pass all 11 Ring-1 Core Laws before showing you a build.*

| Principle | Gravity | Operational Rule | Instant Veto |
|---|---:|---|---|
| **Root-Led UI Unity** | `10.0` | Inherit root homepage topbar, warm `#f7f6f2` canvas, `.feed-card` stream, and native side-panel modules on every subpage. | Agent-first SaaS hero cards, 4-col grey KPI boxes, FAQ blocks, internal cadence stats shown to readers. |
| **"Get to the Point" Design** | `9.8` | Deliver the primary reader value (transcript, articles, rounds) immediately above the fold; cut speculative controls and duplicate widgets already covered by other tabs. | 10-band control walls burying content off-screen, unrequested search bars, duplicating Tyres inside Radio. |
| **Calm Readable Type** | `9.8` | Desktop titles `18.5px / 1.32`, mobile `15.25px`; uniform font size & pill height across sibling metadata. | Cramped micro-text, mismatched tag/explainer heights, bold-heavy shouting headers. |
| **Signal-Only Chrome** | `9.7` | Never display the same fact twice (domain + publisher name); replace text actions with crisp icons; cut dead badges & tips. | Flag/hide/unvote clutter, unclickable `Video` tags, tips blurbs, em-dashes, verbose walls of text. |
| **Authentic Lucide Icons** | `9.6` | Every chevron, external arrow, bookmark, comment bubble, and check uses inline Lucide SVGs (`24×24`). | Any Unicode (`▾`, `▲`, `★`, `↻`) or emoji used as UI chrome. |
| **Verified Links & Controls** | `9.6` | Click-test and HTTP-verify every dropdown link, popover item, CTA button, and deep link on desktop & mobile before shipping. | Dead `404`/`500` dropdown links, `preventDefault()` blocking navigation, broken podcast deep links, untested controls. |
| **Cross-Site Network Consistency** | `9.5` | Shared components (sister-site pills, topbar, article cards, typography, dark mode) match 1:1 across all properties; sister pills always wear their canonical brand colour (Trader = green, Venture = indigo, ML = purple, F1 = red). | All sister-site pills rendered in one mismatched colour, or CSS polish shipped to only one site. |
| **Jevmail Precision** | `9.5` | `0px` left-aligned wrapped pills, matched control heights, zero 390px overflow, verified signed-in & signed-out. | Indented wrapped tags, clipped mobile headers, overflowing SVGs, broken mobile upvoted state. |
| **Literal, Zero-Hype Copy** | `9.4` | Use the exact honest verb (`Find` not `Read`), strip hype adjectives (`sharp`, `deep`, `live`), zero em-dashes, one point per block. | Em-dashes, inflated taglines (*"Deep venture intelligence"*), ads trying to explain 4 things at once. |
| **Clarity Overrides Convention** | `9.2` | Higher-gravity principles always outrank structural habits (e.g., use two plain topbar dropdowns like `Radio` + `Standings` if one umbrella bucket muddies clarity). | Cramming unrelated concepts under one vague menu just to match a sister site's slot count. |
| **Plain Functional Naming** | `9.1` | Describe what a thing literally DOES (`"Robotics for housework"`, `"Databases for agents"`), everyday nouns (`Comments` not `Discuss`, `Radio` & `Standings` not `Pit Wall`), exact click payoff (`See 90 more`). | Metaphor nav labels (`Pit Wall`), geography-first blurbs, HN/SaaS jargon (`Track ideas & deal flow`, `Discuss`), vague `See all...` buttons. |

### Ring 2 — Structural Principles (`G 7.5–9.0` · Network Grammar)
1. **Shared Skeleton + Domain-Native Side Panel (`G 8.9`):** One proven reading/SSO/analytics foundation paired with a side panel invented specifically for that audience's deepest curiosity (Markets, Funding Radar, Evals/Traffic, F1 Cockpit Radio & Standings).
2. **Ground-Up Teaching & Radical Brevity (`G 8.8` · Copy):** Short paragraphs and bullets, value prop + 1 direct example + CTA (no pricing walls or `"Why"` fluff), `<=12`-word agent updates, and explainers teaching ONE core concept from first principles.
3. **Provenance Always Visible (`G 8.7`):** Favicon + domain on desktop & mobile, round dates on Venture lists, clickable direct press links on VC rounds.
4. **Icon-First Labels & Headline Prefixes (`G 8.5` · Copy):** Cut words wherever an icon or domain already speaks (`Save`, `Night/Day`, `Watchlist`, mobile `Search`); prepend broadcaster/show names to generic-host titles (`Odd Lots: ...`).
5. **Native Popovers & Scrollable Chrome (`G 8.4`):** Zero OS `<select>` menus; horizontally scrollable mobile topbars keeping sister links intact.
6. **In-Place Context & Reversibility (`G 8.3`):** Never trap users in isolated dead-end views; attach related news to mover cards; URL-addressable tabs so browser Back works; expandable + narrowable desktop panels.
7. **Quality, Freshness & Independent Editorial Taste (`G 8.2`):** Freshness enforced in code + rare timeless niche technical exceptions; HN `/newest` & Reddit treated as a **Content Store** (votes are one optional signal, never the sole filter); ground-up scrollable concept explainers + simple Mermaid (never mobile-cramped slides).
8. **Scannable Lists & Honest Progress (`G 8.0`):** Functional untruncated micro-descriptions (`<=34–44 chars`, what the product *does*, never HQ); 10-item caps with truthful `See N more`; obvious Lucide-check visited tracking saved to browser + account.

### Ring 3 — Contextual Orbits (`G 5.0–7.0` · Situation-Led)
- **Charts/Grids vs Lists (`G 6.4`):** Use sparklines/charts/logo grids when shape carries immediate meaning, paired with a **List toggle** — and keep animation restrained.
- **Mobile vs Desktop Scale (`G 6.1`):** Tune typography and padding independently (`18.5px` desktop vs `15.25px` mobile), but **never amputate useful content** (favicons, domains, tags, podcast links) on mobile.
- **Vertical Taxonomy (`G 5.6`):** Anchor domains on broad natural reader identities; use tabs/filters for sub-beats until domain fluency justifies splitting.

### Ring 4 — Active Tensions (`G 2.0–4.5` · High Orbit & Hidden Synthesis)
*Where feedback looked inconsistent on the surface — and the unifying truth underneath:*

| High-Orbit Tension | Gravity | Pole A ↔ Pole B | Hidden Synthesis (How to Design for Both) |
|---|---:|---|---|
| **Density vs Breathing Room** | `3.8` | *"Less separated to fit more in the fold"* ↔ *"Bigger `18.5px` titles, 16px card padding, break page up more"* | You hate **dead chrome whitespace** (loose gaps inside metadata, redundant box borders), not **editorial air** (generous titles + clear chapter separation). Keep *inside* rows tight; give *headlines & chapters* air. |
| **Ads vs Editorial Subtlety** | `3.2` | *"One bold colour block with style"* ↔ *"Remove all ads; header same style as article; cut 25% copy"* | Sponsors must behave like **quiet editorial peers**: article-weight headline, 1 sharp point, subtle brand tint, user-dismissible pill. |
| **Zero-Friction vs Central SSO** | `4.0` | *"No sign-in to upvote/pin/track visited"* ↔ *"Centralised Google-only SSO via `allthenews.fyi`"* | Separate **personal reading memory** (localStorage visited checks, dark mode — zero login) from **network-wide writes & sync** (1-click Google SSO). |
| **Alive vs Anti-Badge Quiet** | `4.2` | *"Make live markets feel alive"* ↔ *"Live badge is too much; less status dots"* | Signal aliveness via **living data** (fresh timestamps, colour-coded % deltas, live sparklines) — never pulsing pills or dot farms. |
| **Brevity vs SEO Substance** | `4.1` | *"Cut descriptions; I hate reading"* ↔ *"Do we need more text there re SEO?"* | Zero tolerance for **filler text for robots** (keyword intros, FAQ walls). High appetite for **structured factual substance** (round histories, real transcripts, 1-concept explainers) in bite-sized prose. |

---

## Your Copy Voice — The 6-Word Cheat Sheet

If an agent is writing any headline, label, tagline, ad, or explainer for you, it only needs to pass six quick checks:
1. **Honest verb:** `Find` (not `Read`) on an aggregator; what the tool *outputs* (not *builds*).
2. **Function over geography:** `"Robotics for housework"`, never `"London-based AI robotics startup"`.
3. **Zero hype or AI tells:** No em-dashes, no `"sharp"`, `"deep"`, `"live"`, or `"Why X matters"`.
4. **Exact payoff:** `"See 90 more"` (not `"See all"`), `"Reach over 2,000 company builders"` (only above 2k), `"Comments"` (not `"Discuss"`), `hi@` (not `hello@`).
5. **One point + one example:** Cut 25% of copy; never cram pricing or 4 angles into one card.
6. **Icon before word, prefix before column:** Drop `"Save"`, `"Night"`, `"Search"` when an icon already speaks; prepend `"Odd Lots: "` to generic-host titles and delete the duplicate right-hand source column.

---

## How We Use This So You Stop Micromanaging

1. **Pre-Ship Gravitational Gate (Every New Page, Subpage & Vertical):** Before any agent declares a UI build ready, it runs all **11 Ring-1 Core Law checks** (`G >= 9.1`) automatically — including end-to-end link and button verification. Failing *any* Ring-1 law blocks deployment — no more showing you agent-first KPI boxes, bad chevrons, dead dropdown links, or indented mobile tags.
2. **Living Gravity Weights:** Whenever your taste shifts (for example, when you decide to bring sponsors back into production or tighten a contextual rule), drag the gravity slider in the interactive map above and click **Save to Doc**. Any agent can read your updated weights directly from Cloud (`sdoc cloud read`) and adjust its self-evaluation automatically.
3. **20-Second Page Audits:** Open the **Page Evaluator** tab, click through `Pass / Partial / Fail` on any live URL from Mission Control's *To Review* queue, and click **Copy Critique** to hand an agent an exact, gravity-prioritised fix list with zero back-and-forth.

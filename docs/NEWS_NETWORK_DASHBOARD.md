# news.fyi Network — Mission Control

> Click **Expand** on the board below for full-screen Trello view. Updated automatically by Antigravity agents (`Jan 02, 2027 · 10:14 UTC`).

```sdoc-app
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>news.fyi Network — Mission Control</title>
<style>
  :root {
    --bg: #f6f5f1;
    --surface: #ffffff;
    --ink: #141418;
    --muted: #66645e;
    --border: #e5e2da;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 14px;
    background: var(--bg);
    color: var(--ink);
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 13px;
    line-height: 1.4;
  }
  .top-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 12px;
    padding: 10px 14px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .brand h1 {
    margin: 0;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }
  .updated {
    font-size: 11.5px;
    color: var(--muted);
  }
  .rollup {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    font-size: 12px;
  }
  .rollup-item strong {
    font-weight: 700;
    color: var(--ink);
    font-size: 13.5px;
  }
  .rollup-item span {
    color: var(--muted);
    margin-left: 3px;
  }
  .global-wrap {
    margin-bottom: 14px;
  }
  .bar-lbl {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin: 0 0 6px 2px;
  }
  .global-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 8px;
  }
  .g-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 9px 11px;
  }
  .g-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  .g-name {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-weight: 650;
    font-size: 12.5px;
  }
  .g-desc {
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .g-meta {
    display: flex;
    align-items: baseline;
    gap: 8px;
    flex-wrap: wrap;
  }
  .meta-note {
    font-size: 11px;
    color: var(--muted);
    line-height: 1.35;
  }
  .board {
    display: grid;
    grid-template-columns: repeat(6, minmax(248px, 1fr));
    gap: 10px;
    overflow-x: auto;
    padding-bottom: 6px;
    align-items: start;
  }
  .col {
    background: #efede7;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .col-blockers {
    background: #fdf6ec;
    border-color: #f3d4a0;
  }
  .col-head {
    padding: 10px 11px 8px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
  }
  .col-head.is-prop {
    border-top: 3px solid var(--acc);
  }
  .col-blockers .col-head {
    border-top: 3px solid #d97706;
    background: #fffbeb;
    border-bottom-color: #f3d4a0;
  }
  .col-title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .col-title-row h2 {
    margin: 0;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }
  .prop-link {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    color: var(--ink);
    text-decoration: none;
  }
  .prop-link:hover { color: var(--acc); }
  .col-ico.is-amber { color: #b45309; display: inline-flex; }
  .cnt-badge.is-amber {
    background: #fef3c7;
    color: #92400e;
    border: 1px solid #fcd34d;
    border-radius: 999px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
    margin-left: auto;
  }
  .col-sub {
    font-size: 11px;
    color: var(--muted);
    margin-top: 3px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fresh-chip {
    font-size: 11px;
    font-weight: 600;
    padding: 1px 6px;
    border-radius: 999px;
    background: var(--acc-soft);
    color: var(--acc);
    border: 1px solid var(--acc-bdr);
    white-space: nowrap;
  }
  .col-body {
    padding: 9px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .kpi-box {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6px;
  }
  .kpi {
    background: #faf9f6;
    border-radius: 6px;
    padding: 5px 7px;
  }
  .kpi-v {
    font-size: 14px;
    font-weight: 700;
    color: var(--ink);
    line-height: 1.2;
  }
  .kpi-k {
    font-size: 10.5px;
    color: var(--muted);
  }
  .kpi-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-top: 6px;
    padding-top: 5px;
    border-top: 1px solid #f0eee8;
    font-size: 11px;
    color: var(--muted);
  }
  .kpi-foot a {
    color: var(--acc);
    font-weight: 600;
    text-decoration: none;
  }
  .sec-lbl {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin: 2px 0 -2px 2px;
  }
  .stack {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .a-card, .b-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 9px;
  }
  .b-card {
    border-left: 3px solid #d97706;
  }
  .b-card.is-high {
    border-left-color: #dc2626;
  }
  .b-card.is-low {
    border-left-color: #9ca3af;
  }
  .b-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 4px;
  }
  .site-tag {
    font-size: 10.5px;
    font-weight: 700;
    background: #fef3c7;
    color: #92400e;
    padding: 1px 6px;
    border-radius: 5px;
  }
  .b-date {
    font-size: 10.5px;
    color: var(--muted);
  }
  .b-title {
    font-weight: 700;
    font-size: 12.5px;
    margin-bottom: 3px;
  }
  .b-action {
    font-size: 11.5px;
    color: var(--muted);
  }
  .a-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-bottom: 3px;
  }
  .a-name {
    font-weight: 650;
    font-size: 12px;
  }
  .a-purpose {
    font-size: 11.5px;
    color: var(--muted);
    margin-bottom: 5px;
  }
  .a-meta {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }
  .meta-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    color: var(--muted);
    background: #f5f4ef;
    padding: 1px 6px;
    border-radius: 5px;
  }
  .pill {
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    white-space: nowrap;
  }
  .pill.is-on { background: #dcfce7; color: #166534; }
  .pill.is-off { background: #fee2e2; color: #991b1b; }
  .pill.is-warn { background: #fef3c7; color: #92400e; }
  .u-list {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 4px 8px;
  }
  .u-row {
    display: flex;
    gap: 7px;
    padding: 5px 0;
    border-bottom: 1px solid #f0eee8;
    font-size: 11.5px;
  }
  .u-row:last-child { border-bottom: none; }
  .u-date {
    font-weight: 700;
    color: var(--muted);
    font-size: 10.5px;
    flex-shrink: 0;
    padding-top: 1px;
  }
  .u-txt { color: var(--ink); }
  .empty-ok {
    display: flex;
    align-items: center;
    gap: 6px;
    background: #ecfdf5;
    color: #166534;
    border: 1px solid #bbf7d0;
    border-radius: 8px;
    padding: 10px;
    font-weight: 600;
    font-size: 12px;
  }
</style>
</head>
<body>
  <header class="top-bar">
    <div class="brand">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>
      <div>
        <h1>news.fyi Network — Mission Control</h1>
        <div class="updated">Live snapshot · Jan 02, 2027 · 10:14 UTC (click Expand above for full Trello view)</div>
      </div>
    </div>
    <div class="rollup">
      <div class="rollup-item"><strong>5/5</strong><span>sites live</span></div>
      <div class="rollup-item"><strong>3,201</strong><span>7d visits</span></div>
      <div class="rollup-item"><strong>3,995</strong><span>7d views</span></div>
      <div class="rollup-item"><strong>257</strong><span>7d clicks</span></div>
      <div class="rollup-item"><strong>101</strong><span>returning</span></div>
      <div class="rollup-item"><strong>3</strong><span>blockers</span></div>
    </div>
  </header>

  <section class="global-wrap">
    <div class="bar-lbl"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg><span>Global Agents (All Properties)</span></div>
    <div class="global-grid"><div class="g-card"><div class="g-top"><span class="g-name"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Daily Growth &amp; Anti-Spam Audit</span></span><span class="pill is-on">Active</span></div><div class="g-desc">Audits 4-site analytics &amp; researchers, removes backlink spam, ships 1 daily growth feature.</div><div class="g-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>10:00 GMT</span></span><span class="meta-note">Shipped SSR /item related stories across 5 sites; fixed F1 /2027</span></div></div><div class="g-card"><div class="g-top"><span class="g-name"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Rolling 7-Day Mac Backup</span></span><span class="pill is-on">Active</span></div><div class="g-desc">Snapshots SQLite DBs &amp; Arc auth state for all 4 sites with SHA-256 checks.</div><div class="g-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>09:15 Local</span></span><span class="meta-note">All 4 sites backed up cleanly (60 MB total)</span></div></div><div class="g-card"><div class="g-top"><span class="g-name"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Weekly Reddit Draft</span></span><span class="pill is-off">Disabled</span></div><div class="g-desc">Drafts weekly community roundups from top stories across the network.</div><div class="g-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>Mon 14:00</span></span><span class="meta-note">Disabled in Automations</span></div></div><div class="g-card"><div class="g-top"><span class="g-name"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>HN /newest Signal Tracker</span></span><span class="pill is-on">Active</span></div><div class="g-desc">Tracks all HN /newest stories + vote trajectories; flags non-frontpage gems vs frontpage hits for all sites.</div><div class="g-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>Every 15m (r5c)</span></span><span class="meta-note">Live on r5c: 2,253 HN stories tracked (877 non-frontpage gems)</span></div></div><div class="g-card"><div class="g-top"><span class="g-name"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Reddit Link Store Harvester</span></span><span class="pill is-on">Active</span></div><div class="g-desc">Browses curated old.reddit.com multireddits across all 5 verticals into shared Signal Store.</div><div class="g-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>07/13/19:00</span></span><span class="meta-note">Harvested 60 links (36 new, 14 upd) across 5 verticals</span></div></div></div>
  </section>

  <main class="board">
    <section class="col col-blockers"><div class="col-head"><div class="col-title-row"><span class="col-ico is-amber"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg></span><h2>Blockers for You</h2><span class="cnt-badge is-amber">3</span></div><div class="col-sub">Quick unblocks only you can flip</div></div><div class="col-body"><div class="b-card is-med"><div class="b-top"><span class="site-tag">Political News</span><span class="b-date">2027-01-01</span></div><div class="b-title">Enable Daily Political Editor Automation</div><div class="b-action">Click Enable on &#x27;Daily Political News Editor &amp; Explainers&#x27; in Automations.</div></div><div class="b-card is-med"><div class="b-top"><span class="site-tag">All 4 Sites</span><span class="b-date">2026-12-28</span></div><div class="b-title">Newsletter Email Sender Setup</div><div class="b-action">Create sending account (Resend / Postmark / SES) when ready to turn on daily/weekly newsletters.</div></div><div class="b-card is-low"><div class="b-top"><span class="site-tag">Global</span><span class="b-date">2026-12-29</span></div><div class="b-title">Weekly Reddit Draft Automation</div><div class="b-action">Enable &#x27;Weekly News Reddit Draft&#x27; in Automations if wanted, or tell Boss Chat to delete it.</div></div></div></section>
    <section class="col" style="--acc:#15803d;--acc-soft:#ecfdf5;--acc-bdr:#bbf7d0"><div class="col-head is-prop"><div class="col-title-row"><a class="prop-link" href="https://tradernews.fyi" target="_blank" rel="noopener"><h2>Trader News</h2><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a><span class="fresh-chip">47m ago</span></div><div class="col-sub">tradernews.fyi · 899/913 quotes</div></div><div class="col-body"><div class="kpi-box"><div class="kpi-grid"><div class="kpi"><div class="kpi-v">288</div><div class="kpi-k">7d Visits</div></div><div class="kpi"><div class="kpi-v">82%</div><div class="kpi-k">Bounce</div></div><div class="kpi"><div class="kpi-v">39s</div><div class="kpi-k">Avg Dur</div></div><div class="kpi"><div class="kpi-v">4.4%</div><div class="kpi-k">Returning</div></div></div><div class="kpi-foot"><span>Google 10 · HN 1</span><span>28 clicks · <a href="https://tradernews.fyi/analytics" target="_blank" rel="noopener">Stats</a></span></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Recurring Agents (2)</span></div><div class="stack"><div class="a-card"><div class="a-top"><span class="a-name">Daily Trader Editor</span><span class="pill is-on">Active</span></div><div class="a-purpose">Curates macro notes, central banks, company filings, quant papers &amp; podcasts.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>08:30</span></span><span class="meta-chip">Ran Jan 02 10:10</span></div></div><div class="a-card"><div class="a-top"><span class="a-name">Live Market Data Worker</span><span class="pill is-on">Active</span></div><div class="a-purpose">Streams 14 global indexes &amp; 900+ equity quotes/fundamentals into SQLite.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>24/7 r5c</span></span></div></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg><span>Recent Done</span></div><div class="u-list"><div class="u-row"><span class="u-date">01-02</span><span class="u-txt">Queued 53 stories (42 company, 11 macro/opinion/tech/pod) + 3 explainers</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Published 32 stories (25 company, 7 general) + 2 live explainers</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Root-led /this-week 5D index sparklines &amp; movers live</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Curated 51 stories (48 live, 2 drip) + 3 explainers</span></div></div></div></section><section class="col" style="--acc:#3730a3;--acc-soft:#eef2ff;--acc-bdr:#c7d2fe"><div class="col-head is-prop"><div class="col-title-row"><a class="prop-link" href="https://venturenews.fyi" target="_blank" rel="noopener"><h2>Venture News</h2><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a><span class="fresh-chip">44m ago</span></div><div class="col-sub">venturenews.fyi · 3,724 rounds · 17 deep VCs</div></div><div class="col-body"><div class="kpi-box"><div class="kpi-grid"><div class="kpi"><div class="kpi-v">1,546</div><div class="kpi-k">7d Visits</div></div><div class="kpi"><div class="kpi-v">93%</div><div class="kpi-k">Bounce</div></div><div class="kpi"><div class="kpi-v">33s</div><div class="kpi-k">Avg Dur</div></div><div class="kpi"><div class="kpi-v">1.3%</div><div class="kpi-k">Returning</div></div></div><div class="kpi-foot"><span>Google 91 · ChatGPT 8</span><span>57 clicks · <a href="https://venturenews.fyi/analytics" target="_blank" rel="noopener">Stats</a></span></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Recurring Agents (2)</span></div><div class="stack"><div class="a-card"><div class="a-top"><span class="a-name">Daily Venture Editor</span><span class="pill is-on">Active</span></div><div class="a-purpose">Logs verified global funding rounds, founder essays &amp; VC podcasts.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>08:45</span></span><span class="meta-chip">Ran Jan 02 10:05</span></div></div><div class="a-card"><div class="a-top"><span class="a-name">Deep VC Portfolio Builder</span><span class="pill is-on">Active</span></div><div class="a-purpose">Maps 1–2 VCs/day via 6 desks into multi-round /portfolios dossiers.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>13:00</span></span><span class="meta-chip">17/120 VCs</span></div></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg><span>Recent Done</span></div><div class="u-list"><div class="u-row"><span class="u-date">01-02</span><span class="u-txt">Imported 38 funding rounds; queued 14 editorial + 8 funding stories</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Wave 8 live: Thrive Capital (75 cos) &amp; Plural (50 cos)</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Added 37 global funding rounds + 14 editorial stories</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Wave 7 live: Founders Fund (69 cos) &amp; Dawn Capital (47 cos)</span></div></div></div></section><section class="col" style="--acc:#6d28d9;--acc-soft:#f5f3ff;--acc-bdr:#ddd6fe"><div class="col-head is-prop"><div class="col-title-row"><a class="prop-link" href="https://mlnews.fyi" target="_blank" rel="noopener"><h2>ML News</h2><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a><span class="fresh-chip">7m ago</span></div><div class="col-sub">mlnews.fyi · 20 evals · 365 models</div></div><div class="col-body"><div class="kpi-box"><div class="kpi-grid"><div class="kpi"><div class="kpi-v">872</div><div class="kpi-k">7d Visits</div></div><div class="kpi"><div class="kpi-v">83%</div><div class="kpi-k">Bounce</div></div><div class="kpi"><div class="kpi-v">12m 13s</div><div class="kpi-k">Avg Dur</div></div><div class="kpi"><div class="kpi-v">7.2%</div><div class="kpi-k">Returning</div></div></div><div class="kpi-foot"><span>Google 31 · ChatGPT 4 · HN 17</span><span>135 clicks · <a href="https://mlnews.fyi/analytics" target="_blank" rel="noopener">Stats</a></span></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Recurring Agents (2)</span></div><div class="stack"><div class="a-card"><div class="a-top"><span class="a-name">Daily ML Editor &amp; Explainers</span><span class="pill is-on">Active</span></div><div class="a-purpose">Curates arXiv papers (+ ground-up SmallDocs concept explainers), broad-ML opinions &amp; podcasts.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>08:35</span></span><span class="meta-chip">Ran Jan 02 10:12</span></div></div><div class="a-card"><div class="a-top"><span class="a-name">Evals &amp; OpenRouter Sync</span><span class="pill is-on">Active</span></div><div class="a-purpose">Syncs 20 Epoch AI benchmarks, OpenRouter traffic &amp; live API pricing.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>24/7 r5c</span></span></div></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg><span>Recent Done</span></div><div class="u-list"><div class="u-row"><span class="u-date">01-02</span><span class="u-txt">Published 6 stories (15 queued) + 4 SmallDocs explainers</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Published 6 stories + 4 SmallDocs explainers (10 queued for drip)</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Root-led /this-week with pastel pills &amp; Lucide explainers</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Published 17 stories (6 immediate, 11 dripped) + 4 SmallDocs explainers</span></div></div></div></section><section class="col" style="--acc:#b91c1c;--acc-soft:#fef2f2;--acc-bdr:#fecaca"><div class="col-head is-prop"><div class="col-title-row"><a class="prop-link" href="https://f1news.fyi" target="_blank" rel="noopener"><h2>F1 News</h2><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a><span class="fresh-chip">4m ago</span></div><div class="col-sub">f1news.fyi · 71 transcripts · 562 radio</div></div><div class="col-body"><div class="kpi-box"><div class="kpi-grid"><div class="kpi"><div class="kpi-v">475</div><div class="kpi-k">7d Visits</div></div><div class="kpi"><div class="kpi-v">52%</div><div class="kpi-k">Bounce</div></div><div class="kpi"><div class="kpi-v">2m 49s</div><div class="kpi-k">Avg Dur</div></div><div class="kpi"><div class="kpi-v">1.8%</div><div class="kpi-k">Returning</div></div></div><div class="kpi-foot"><span>Google 27 · HN 78</span><span>37 clicks · <a href="https://f1news.fyi/analytics" target="_blank" rel="noopener">Stats</a></span></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Recurring Agents (3)</span></div><div class="stack"><div class="a-card"><div class="a-top"><span class="a-name">Daily F1 Editor &amp; Explainers</span><span class="pill is-on">Active</span></div><div class="a-purpose">Curates team engineering blogs, technical Substacks, aero explainers &amp; podcasts.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>08:50</span></span><span class="meta-chip">Ran Jan 02 10:05</span></div></div><div class="a-card"><div class="a-top"><span class="a-name">Historical Transcripts Builder</span><span class="pill is-on">Active</span></div><div class="a-purpose">Builds 3 classic F1 cockpit radio transcripts/day into /transcripts SEO pages.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>13:30</span></span><span class="meta-chip">30/200 historical</span></div></div><div class="a-card"><div class="a-top"><span class="a-name">OpenF1 Telemetry Sync</span><span class="pill is-on">Active</span></div><div class="a-purpose">Syncs standings, tyre stints, radio clips &amp; race-control events.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>24/7 r5c</span></span></div></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg><span>Recent Done</span></div><div class="u-list"><div class="u-row"><span class="u-date">01-02</span><span class="u-txt">Published 4 stories (7 queued) + 1 chassis/PU cooling explainer</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Added 3 cockpit transcripts (2026 Qatar: NOR, HAD, BEA)</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Published 4 stories (10 queued) + 1 aeroelasticity SmallDocs explainer</span></div><div class="u-row"><span class="u-date">12-31</span><span class="u-txt">Skipped daily YouTube fetch cleanly (temporary IP rate-limit; 173 queued)</span></div></div></div></section><section class="col" style="--acc:#1d4ed8;--acc-soft:#eff6ff;--acc-bdr:#bfdbfe"><div class="col-head is-prop"><div class="col-title-row"><a class="prop-link" href="https://politicalnews.fyi" target="_blank" rel="noopener"><h2>Political News</h2><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a><span class="fresh-chip">47.0h ago</span></div><div class="col-sub">politicalnews.fyi · 0 posts / 24h</div></div><div class="col-body"><div class="kpi-box"><div class="kpi-grid"><div class="kpi"><div class="kpi-v">20</div><div class="kpi-k">7d Visits</div></div><div class="kpi"><div class="kpi-v">85%</div><div class="kpi-k">Bounce</div></div><div class="kpi"><div class="kpi-v">8s</div><div class="kpi-k">Avg Dur</div></div><div class="kpi"><div class="kpi-v">0.0%</div><div class="kpi-k">Returning</div></div></div><div class="kpi-foot"><span>Direct only</span><span>0 clicks · <a href="https://politicalnews.fyi/analytics" target="_blank" rel="noopener">Stats</a></span></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg><span>Recurring Agents (2)</span></div><div class="stack"><div class="a-card"><div class="a-top"><span class="a-name">Daily Political Editor &amp; Explainers</span><span class="pill is-off">Disabled</span></div><div class="a-purpose">Curates non-partisan global politics across 6 regions, explainers &amp; podcasts.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>08:55</span></span></div></div><div class="a-card"><div class="a-top"><span class="a-name">Global Polls &amp; Elections Sync</span><span class="pill is-on">Active</span></div><div class="a-purpose">Refreshes 26 democracies&#x27; polling averages, approvals &amp; election calendar.</div><div class="a-meta"><span class="meta-chip"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><span>Every 6h (r5c)</span></span></div></div></div><div class="sec-lbl"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg><span>Recent Done</span></div><div class="u-list"><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Live HTTPS on politicalnews.fyi + 37 Porkbun domains on r5c</span></div><div class="u-row"><span class="u-date">01-01</span><span class="u-txt">Bootstrapped on r5c (:8084/:8772), 176 stories, 26-country polls; awaiting DNS</span></div></div></div></section>
  </main>
</body>
</html>
```

---

### How Agents Update This Board (1 Command, Max 12 Words)

```bash
# Refresh live 4-site analytics + health + sidecar statuses & push to SmallDocs Cloud
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --sync

# Log a concise update (auto-capped to 14 words, max 4 per column) & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
  --log-update <trader-news|venture-news|ml-news|f1-news|global> \
  --agent "<Agent Name>" --text "<Short 1-line summary>" --sync

# Add or clear a user blocker & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
  --add-blocker "<id>" --site "<Site>" --title "<Short title>" --action "<1-line unblock>" --sync
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --resolve-blocker "<id>" --sync
```

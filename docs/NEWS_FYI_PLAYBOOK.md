# The `news.fyi` Network Playbook
### Architecture, Design Standards, Bespoke Side Panels & V1 Launch Guide for New Verticals

> **Who this document is for:** Any agent or human spinning up a new vertical in the `news.fyi` family (starting with **`f1news.fyi`** and every domain after it), coordinated by the **Boss Chat**.
>
> **Core Thesis:** Every `news.fyi` site shares the **same battle-tested code foundation, editorial feed ergonomics, cookieless analytics, SEO/AEO engine, and daily growth loop** — so we never rebuild plumbing twice. What makes each vertical *irreplaceable* is its **domain-native side panel and dedicated data/entity pages**, invented from scratch around what that specific audience actually craves, argues about, and checks every single day.

---

## 1. Network Architecture Overview

Every `news.fyi` site runs on `r5c` (`178.156.150.201`) using an identical two-process pattern behind Nginx + Let's Encrypt TLS:

```mermaid
flowchart LR
    U["Reader / Crawler"] --> N["Nginx + Let's Encrypt TLS"]
    N -->|"SEO, AEO, RSS, OG PNGs,\nEntity Hubs, IndexNow"| PY["Python Data & SEO Sidecar\n(127.0.0.1:876x)\n*_service.py + seo_pages.py\nog_cards.py + analytics_store.py"]
    N -->|"Homepage, Feed, Voting,\nComments, Auth, /p, /analytics"| ARC["Sharc / SBCL Web App\n(127.0.0.1:808x)\nnews.arc + backlog.arc\n+ domain-feed.arc"]
    ARC <-->|"Loopback JSON API"| PY
    PY --> DB[("SQLite WAL DBs\n<domain>.sqlite3\nanalytics.sqlite3")]
    DR["Daily Catch-Up Researcher\n(Sharded flash desks)"] -->|"Zero-downtime inbox drop\n(backlog.arc drip)"| ARC
    DR -->|"Structured domain data"| PY
    BK["Mac LaunchAgent 09:15\nbackup-r5c-news.sh"] -->|"Atomic SQLite + Arc\n7-day rolling snapshots"| DB
```

### Live Port & Repo Registry (Never Collide Ports!)

| Site | Domain | Local Repo | `r5c` Path | Sharc Port (SBCL) | Python Sidecar Port | Systemd Units | Status |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- |
| **AllTheNews (Hub & SSO)** | `allthenews.fyi` | `/Users/mac/code/allthenews` | `/home/deploy/apps/allthenews` | — | **`8780`** | `allthenews` | **Live** |
| **Trader News** | `tradernews.fyi` | `/Users/mac/code/sharc` *(push: `trader-news main`)* | `/home/deploy/apps/trader-news` | `8080` | `8766` | `trader-news`, `trader-news-market` | Live |
| **Venture News** | `venturenews.fyi` | `/Users/mac/code/venture-news` *(push: `origin main`)* | `/home/deploy/apps/venture-news` | `8081` | `8767` | `venture-news`, `venture-news-data` | Live |
| **ML News** | `mlnews.fyi` | `/Users/mac/code/ml-news` *(push: `origin main`)* | `/home/deploy/apps/ml-news` | `8082` | `8768` | `ml-news`, `ml-news-data` | Live |
| **F1 News** | `f1news.fyi` | `/Users/mac/code/f1-news` *(push: `origin main`)* | `/home/deploy/apps/f1-news` | `8083` | `8769` | `f1-news`, `f1-news-data` | **Live** |
| **Political News** | `politicalnews.fyi` | `/Users/mac/code/political-news` | `/home/deploy/apps/political-news` | `8084` | `8772` *(8770/8771 in use)* | `political-news`, `political-news-data` | **Building (Builder Chat)** |
| *Future Site N* | `<topic>news.fyi` | `/Users/mac/code/<topic>-news` | `/home/deploy/apps/<topic>-news` | `8085+` | `8773+` | `<topic>-news`, `<topic>-news-data` | Register w/ Boss Chat |

> **Important Protected Files (Never Overwrite or Commit):** On `r5c`, `arc/hpw`, `arc/uids`, `arc/max-uid`, `arc/admins`, `arc/hmac-key`, `arc/cooks`, `arc/news/google-oauth.json`, and `arc/news/sso-config.json` (plus `/home/deploy/apps/allthenews/data/{auth.sqlite3,google-oauth.json,sso-secret.key}`) hold live user auth & SSO state. Never push/pull or rsync over them (`ml-news/deploy/deploy-r5c.sh` shows the exact safe exclude flags).

### Centralized Google-Only SSO (`allthenews.fyi`)
All `news.fyi` sites share **one centralized Google-only account system** hosted at **`https://allthenews.fyi`** (`127.0.0.1:8780`, SQLite WAL `data/auth.sqlite3`). Open username/password registration and password login are disabled network-wide to eliminate automated spam accounts.
- **How a new vertical joins SSO (ZERO Google Cloud Console edits needed!):**
  1. Add the new site object to `/home/deploy/apps/allthenews/data/sites.json` and restart `allthenews.service`.
  2. Create `/home/deploy/apps/<new-app>/arc/news/sso-config.json` (`chmod 600`) with `{hub_url, exchange_url, bind_url, site_host, secret}` using `/home/deploy/apps/allthenews/data/sso-secret.key`.
  3. Because the new app clones `google-oauth.arc`, `app.arc`, `news.arc`, and `*-explorer.js` from an existing site, `/login`, `/oauth-google`, `/sso-callback`, `/logout`, and signed-in topbar hops via `https://allthenews.fyi/go?to=...` work automatically!

---

## 2. The Shared Foundation (Standard Across Every `news.fyi` Site)

Clone from **`/Users/mac/code/ml-news`** (or `/Users/mac/code/venture-news`) as the cleanest modern starting template. Every new vertical MUST preserve these hard-won UX, engineering, and design standards:

### 2.1 Visual & Icon Discipline (Non-Negotiable)
1. **Lucide Icons ONLY (Global Rule):** Every single UI icon (chevrons, arrows, shuffle, close, search, comments `message-circle`, bookmarks, pins, external link arrows, expand/collapse) MUST be an authentic inline **Lucide** SVG (`https://lucide.dev/icons/` — `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"`). **Never** use raw Unicode symbols (`▾`, `↻`, `▲`, `★`, `↗` as icon chrome) or emoji as UI icons.
2. **Root-Led UI Only — Never Invent "Agent-First" Subpage Layouts (Non-Negotiable):** Every experiment, daily briefing, SEO hub, archive, or dedicated page (`/today`, `/daily/<date>`, `/portfolios`, `/sources`, `/transcripts`, etc.) MUST be built directly from the **human-considered UI components of its site's root homepage** — exact same compact 5-item topbar (never a 12-link wrapping nav bar!), same warm canvas & dark-mode tokens, same `.feed-card` story rows with pastel category pills, same side-panel radar/list cards (favicons, monospace amounts/dates, colored tags, clickable domain pills), and same calm typography. **Never** invent generic "agent-first" SaaS dashboard boilerplate (giant white hero boxes, 4-column grey KPI stat cards, copy-thread button walls, robot "Quick Answers" FAQ boxes, or blue promo banners) — visitors arriving on any subpage should immediately recognize and feel at home in the main site's UI elements.
3. **No Native `<select>` Dropdowns — Use Exposed Pills + Command-Grade Overflow Popovers:** Never use clunky native HTML `<select>` dropdowns in side panels or hub toolbars. Expose the top options directly as **scannable clickable pills** (e.g., 6–10 major countries, drivers, sectors, or races) plus a **`More (N)` overflow popover** built to our **Command-Grade Popover Standard** (reference implementation: `political-news/static/political-explorer.js` `.pol-cpop` + `news.css`):
   - **Collision-free container anchoring:** Anchor the popover to the full pill-strip container (`position: relative` on the strip; `left: 0; right: 0; width: min(376px, 100%); top: calc(100% + 8px)`) — NEVER `right: 0` on a wrapped trigger pill, which slices off the left edge inside side panels.
   - **Generous elevation & breathing room:** `border-radius: 12px`, `border: 1px solid`, layered ambient shadow, `padding: 8px 10px 10px` around the scroll list (`overscroll-behavior: contain`), and `padding: 9px 12px` per row with `gap: 12px` so labels never crowd edges.
   - **Built-in instant filter + keyboard nav:** Sticky top search bar (Lucide `search` icon, borderless transparent input, clear `x` button, desktop-only `ESC` hint), `ArrowUp`/`ArrowDown`/`Enter`/`Escape` navigation, and auto-focus on desktop (`> 720px` only so touch keyboards don't jump).
   - **Zero redundant scrolling:** Group **unexposed overflow items FIRST** (`More <Items> (N)`) above `Featured (M)`, with crisp left color bars, optional multi-series badges, right-aligned tabular monospace values, a Lucide `check` on the active selection, and a sticky footer CTA (`Compare all N →`).
   - Enforce `document.querySelectorAll('select').length === 0` AND zero left/right popover clipping in both desktop and `390px` mobile Playwright QA.
4. **No Internal Meta-Stats on Public Pages:** Readers do not care about internal scraping cadence ("2–3 updates/day") or backlog completion ratios ("3 / 120"). Present finished, authoritative research and live data.
5. **No Ads in V1:** Keep all live sites completely ad-free until we intentionally roll out subtle sponsor units network-wide.

### 2.2 Article Feed Display (Desktop & Mobile Parity)
All sites render curated stories with the exact same calm, scannable hierarchy (evolved across Trader, Venture, and ML News):
- **Desktop Layout:**
  - Generous vertical breathing room between cards (`.feed-card { gap: 8px; padding: 16px 13px 16px 6px; }`) with clean left upvote stub (`.feed-stub`).
  - Crisp, readable article title first — if a story is a podcast/video where the show name adds context (e.g., YouTube links), prefix the show name onto the headline (`"Beyond The Grid: James Vowles on Williams' 2026 Chassis"`).
  - Under the title: **favicon + domain** (`motorsport.com`), icon-only **comments** (`message-circle`), icon-only **save/bookmark**, colored **category pill** (kept visible!), optional **podcast links** (`Spotify` & `Apple Podcasts` — **real episode deep links ONLY**, see Section 4.6), and optional **`SmallDocs explainer`** pill matched to the **exact same height and font size** as the tag pills.
  - **What we stripped out (do NOT bring back):** `flag`, `hide`, `unvote`, non-clickable `video` noise badges, redundant right-side publisher names that duplicate the domain, and "new stories" banner clutter.
- **1:1 Card Parity & Upvote/Click Mechanics Across SSR `All` & Client Tabs (CRITICAL):** Never render a stripped-down `.ml-board-card` template when the user switches to a category tab (`?tab=technical`, `?tab=podcasts`, etc.)! Client-rendered filtered cards MUST emit the **exact same DOM structure, attributes & classes** as SSR `news.arc`'s `display-story`:
  - `<article class="feed-card" data-id="<id>">` (`data-id` is required so `hn.js`'s `recordOutboundStoryClick()` records silent outbound click-votes on filtered tabs!) → Zone 1 `<button class="vote-btn feed-stub">` (left upvote spine calling `POST /vote?id=<id>&how=up&js=t`, reading/writing `localStorage` anon votes and syncing SSR `#up_<id>` / `#score_<id>` + `window.__newsSilentClicked`) + `<div class="feed-card-inner">` → `.feed-body > .feed-content` (`.feed-hl.titleline` + `.feed-foot.subline` containing `.feed-fav` favicon, `.feed-foot-domain`, `.feed-dot.feed-foot-domain-dot`, `a.feed-foot-link.feed-comment-btn` with Lucide `message-circle`, `.ml-sdoc-pill`, `.feed-topic-row > .feed-topic-pill`) + `.feed-meta-col` (`.feed-pill.is-<cat>` + `.age.feed-meta-age`).
  - **Upvote Button Brand-Rebrand Trap (NEVER Repeat!):** When rebranding a cloned site's accent colors in `news.css`, set all 3 CSS custom properties in `:root` and `html[data-theme="dark"]` (`--vote-accent`, `--vote-accent-hover-bg`, `--vote-accent-hover-ink`) using a dark-enough `--vote-accent` in BOTH light and dark mode so `#ffffff` has >= 4.5:1 AA contrast — and **NEVER** override `.feed-stub.is-voted` or `.feed-stub:hover` with `color: var(--brand-accent) !important;` (which paints the arrow & score the same color as the solid background!). Always enforce `.feed-card .feed-stub.is-voted` (and `:hover`) = `background: var(--vote-accent); color: #ffffff;` with white filled `.feed-stub-ico` and white `.feed-vote-count`, and **click-test an actual upvote button in Playwright (using a real non-Headless Chrome UA so `vote-bot-ua?` accepts it)** in both light and dark mode to verify `score` increments (`1 -> 2`), persists across reload, and keeps crisp white contrast!
  - Keep the filtered container inside `#hnmain` (or trigger `reader-kit.js` + `enhancePodcastCards(panel)`) so `.rk-save-btn` bookmark icons and verified `POST /podcast-links` pills attach identically on every tab, and visually compare `All` vs. a category tab at both `1280px` and `390px` in Playwright QA!
- **Mobile Layout (`<= 720px` — "Warm Editorial Sheet + Left Vote Spine"):**
  - **CRITICAL — Collapsed Mobile Side-Panel Preview Strip (`<= 1099px`):** NEVER render the full expanded side panel above the feed on mobile (it pushes the first story 2,000px+ below the fold!). Default mobile viewports to a **compact ~100–130px preview strip** showing 2–3 high-signal live chips (e.g., Top 3 WDC + next GP countdown, or swipeable market mini-cards) + a compact **`Explore <Panel Name>`** button (with Lucide `chevron-down` SVG) so the **top 2–3 articles are immediately visible above the fold**! Auto-expand the panel only when the user taps `Explore` or opens a deep link (`/?pw=strategy`, etc.).
  - Always show the **left upvote spine** (working cleanly in both signed-in and signed-out states — never blank vote counts), **favicon + domain**, **colored category pills**, and **podcast links** (`Spotify ↗`, `Apple Podcasts ↗`).
  - Keep vertical spacing tight between domain metadata and tags; ensure `SmallDocs explainer` buttons match tag pill height and align cleanly when wrapping (zero rogue left-indent!).
  - **Horizontally scrollable topbar** so cross-site links and primary nav items stay accessible without squishing or wrapping; single-line compact search box (no multi-line placeholder wrap).
  - **Hard Mobile QA Gate:** `document.documentElement.scrollWidth === window.innerWidth` at `390px` viewport (zero horizontal page overflow!) **AND visually verify in `mobile-home.png` that articles appear above the fold on first load.**

### 2.3 Split-Screen Ergonomics & URL-Synced Navigation
- **Resizable / Collapsible Side Panel:** Desktop users MUST be able to toggle a **narrower side-panel view** (giving articles maximum reading width) AND a **compact fullscreen toggle** for the side panel (never a bulky wide "Full screen" button eating toolbar space).
- **Every Interaction Is a URL Move:** Clicking tabs (`All`, `Technical`, `Opinion`, `Podcasts`, etc.), opening an entity in the side panel, filtering by team/sector/stage, or paginating MUST update the URL (`history.pushState` / query params) so the browser **Back button** cleanly returns the user to the previous grid/list.
- **Preserve Query Params Across Pagination:** Clicking Page 2 on `/?tab=podcast` MUST navigate to `/?tab=podcast&p=2`, NEVER dropping `tab` and snapping back to `All`.
- **Visited Link Sync:** LocalStorage + signed-in `/visited.json` sync so read articles display subtle visited checkmarks (stripping our own `utm_source` param before normalizing URLs).
- **Topbar vs. Footer Discipline (Strict Topbar Budget):** Keep the topbar lean — Brand Logo, Home, **at most 1 flagship dropdown menu (like VN's `Portfolios` popover) or 1–2 top-level links**, Chat, Submit, sister-site pills, Sign in. Putting 3+ custom hubs directly in the topbar crowds `1280px` desktop and `390px` mobile. Push secondary utility links (`This Week`, `RSS`, `Explainers`, `/2026`, `Topics`, `Analytics`) to the footer.
- **Data-Viz Contrast in Light Mode:** When using domain color palettes (e.g., team liveries, Pirelli `HARD` white / `MEDIUM` yellow tyre bars, benchmark series), enforce crisp light-mode contrast (slate borders + dark ink on white/yellow chips) and test both light and dark modes.

---

## 3. Domain-Native Side Panels: Concrete Examples & The Creative Mandate

> ### THE CREATIVE MANDATE (READ THIS FIRST!)
> **What is currently built on Trader News, Venture News, and ML News MUST NOT limit what you design for a new vertical.**
>
> Those three side panels exist ONLY because those specific widgets answer the daily obsessions of *traders*, *founders/VCs*, and *ML engineers*. A Formula 1 fan, a gardener, a prediction-market bettor, or a music producer has completely different habits, rhythms, and curiosities.
>
> **Never copy-paste an existing side panel and reskin its labels.** Before writing a single line of side-panel code for a new site, sit down and ask:
> 1. *What does a die-hard reader in this field check **before their first coffee**?*
> 2. *What live numbers, schedules, rankings, maps, debates, or comparisons do they constantly look up across 5 annoying ad-riddled websites?*
> 3. *What changes **weekly or daily** (live pulse) vs. what builds **compounding evergreen authority** (deep reference dossiers)?*
> 4. *What interactive view would make someone say "Wait — bookmark this, this is way cleaner than anything else in the space"?*

### Concrete Examples from Our 3 Existing Sites (For Inspiration Only)

| Vertical | What the Audience Actually Craves | Side Panel Design (`*-explorer.js` + `*_service.py`) | Companion Deep SEO/Hub Pages (`seo_pages.py`) |
| :--- | :--- | :--- | :--- |
| **Trader News** (`tradernews.fyi`) | *"How are global markets moving right now, which index/sector is leading, and what is this company?"* | **Global Markets Explorer:** 14 live global stock indexes with intraday sparklines & multi-timeframe return pills (`1D/5D/1M/YTD`), drill-down into index constituents, **Index × Sector cross-filter**, and multi-column sector lists with mini company descriptions. | `/indexes`, `/index/<slug>`, `/sectors`, `/sector/<slug>`, `/stock/<ticker>`, `/movers`, `/mega-caps`, `/dividends`, `/value`, `/2026` |
| **Venture News** (`venturenews.fyi`) | *"Who just raised, how much, at what stage, and which VCs actually lead early vs. pile in late?"* | **Live Funding Radar:** Multi-column stage/sector deal board (`Stages \| Sectors \| All`), time windows (`1D/1W/1M/3M/All`), sort (`Newest/Largest/Smallest`), round dates always visible, crisp `<=44`-char company descriptions, clickable company/investor drill-down. | **`/portfolios`** (72-fund VC logo grid + inline mini previews), **`/investor/<slug>`** (First-Check Entry vs. Current Stage bars + verified office Google Maps + native multi-round stage/sector deck), `/startup/<slug>`, `/funding/<YYYY-MM>`, `/biggest-rounds`, `/2026` |
| **ML News** (`mlnews.fyi`) | *"Which model actually holds #1 on real coding/reasoning evals right now, what are developers actually running in production, what does it cost, and can someone explain today's arXiv paper clearly from the ground up?"* | **Live ML Observatory (3 tabs):** **Evals** (20 live Epoch AI benchmarks + `#1` takeover history + plain-English Toy & Real problem explainers), **Pricing** (live OpenRouter token pricing & context windows), **Releases** + **Traffic** (52-week OpenRouter production share) + global Provider/Model filter. | `/evals`, `/eval/<slug>`, `/open-weights`, `/traffic`, `/pricing`, `/releases`, `/labs`, `/lab/<slug>`, `/model/<slug>`, `/compare/<a-vs-b>`, `/explainers` (public ground-up SmallDocs concept guides with Mermaid diagrams), `/2026` |
| **F1 News** (`f1news.fyi`) | *"What actually happened inside a driver's cockpit lap-by-lap during Sunday's GP, who's leading WDC/WCC, who's winning the teammate qualifying battle in ms, and when is FP1 in my local timezone?"* | **The Pit Wall (Story-driven default tab + ~95px collapsed mobile strip, zero `<select>`s):** **Driver Race Story** (full 22/22 driver cockpit dialogues — 1,356 turns w/ timestamp-seeking embed — woven with exact OpenF1 stationary pit stops, 1,241 FIA Race Control VSC/SC/penalty events, Pirelli tyre stints & 562 `whisper.cpp` radio transcripts), **Standings** (WDC/WCC + SVG progression), **H2H** (11 teammate pairs + median ms gap), **Calendar** (auto-localized countdown). | `/standings`, `/teammates`, `/calendar`, `/drivers`, `/driver/<slug>`, `/teams`, `/team/<slug>`, `/race/<slug>` (with race Team Radio & Race Control timeline), `/circuits`, `/circuit/<slug>`, `/explainers` (ground-up SmallDocs 2026 active-aero & PU concept guides with Mermaid diagrams), `/2026` |

> **Remember — Synthesize Raw Data Into Human Stories, Not Raw Tables!** Notice how F1 News evolved from a raw list of 562 radio clips into a **"Driver Race Story"** default view weaving full cockpit dialogues, exact pit-stop durations, FIA Race Control penalties/safety cars, and Pirelli tyre stints into one narrative timeline. Whenever a vertical has rich multi-stream data, **weave it into a story-driven experience** (audio clips, searchable transcripts, maps, interactive timelines) rather than dumping a raw table.

### Applying First-Principles Creativity to `f1news.fyi` (Idea Spark — Push Further!)

Think about the unique rhythm of Formula 1 — it has **race weeks** (intense Thursday→Sunday cadence), **off-weeks** (tech upgrades, silly season, FIA politics, paddock podcasts), and **24 distinct global circuits**:

- **Live Race-Weekend & Calendar Pulse:** Next Grand Prix countdown with **auto-localized session times** (FP1, FP2, FP3, Sprint Quali, Sprint, Qualifying, Race) so fans never do timezone math again, plus circuit layout metadata, lap record, Pirelli compound selection (C1–C5), and weather watch.
- **Championship & Head-to-Head Battle Board:** Live **Drivers' (WDC)** & **Constructors' (WCC)** standings with team color accents, points gap to P1, AND a toggleable **Teammate Head-to-Head** matrix (Qualifying score, Race finish score, average qualifying gap in milliseconds — the #1 thing F1 fans argue about!).
- **Tech Upgrades, FIA Stewards & Silly Season Tracker:** Structured log of FIA-submitted car upgrades per race weekend (floor, front wing, sidepods), **Penalty Points / Superlicence watch** (who's close to a 12-point race ban?), Power Unit component allocation tracker (who's due a grid drop?), and Driver Contract / Grid Seat map.
- **Deep Programmatic Evergreen Hubs (SEO + AEO Gold):**
  - `/standings` (WDC + WCC + season progression chart)
  - `/calendar` & `/race/<slug>` (2026/2027 Grand Prix hubs with local times, circuit traits, results, and curated weekend stories)
  - `/drivers` & `/driver/<slug>` (career stats, teammate H2H, contract status, penalty points, curated articles)
  - `/teams` & `/team/<slug>` (constructor dossier, HQ address + Google Maps link, power unit, drivers, upgrade log)
  - `/circuits` & `/circuit/<slug>` (track map specs, lap record, overtaking profile, past winners)
  - `/explainers` (regular scrollable SmallDocs concept explainers with simple Mermaid diagrams — NO slides — teaching ONE core technical concept from the ground up!)
  - `/2026` (or `/2027`) Season Hub / Year in Review

*Again — these are sparks, NOT a rigid spec. The `f1news.fyi` agent should research real F1 data APIs (e.g., Jolpica-F1 / Ergast successor, OpenF1 API, FastF1, FIA official documents) and design the cleanest, fastest, most genuinely useful F1 side panel on the internet.*

---

## 4. Shared Growth, Analytics, SEO & Editorial Engine

Every `news.fyi` site ships with these growth levers wired in from Day 1:

### 4.1 Cookieless, Bot-Filtered Cohort Analytics (`pulse.js` + `analytics_store.py`)
- **Zero cookies, zero third-party trackers.** Uses `static/pulse.js` beacon (`POST /p`) with a localStorage cohort ID (`site_cohort_v1`), automatic webdriver/bot filtering (`analytics_store.py`), and opt-out support.
- Tracks: unique visitors, pageviews, bounce rate, average duration, **outbound clicks** (top clicked articles/domains), signed-in visitors, **D1/D7/D14/D30 cohort retention**, search referrers (`google`, `bing`, `duckduckgo`, etc.), and **AI referrers** (`chatgpt.com`, `perplexity.ai`, `claude.ai`, `gemini.google.com`).
- Exposes `/stats-data` JSON API and the unified `/analytics` dashboard (including the live `/analytics#growth-log` tab fed by `static/growth-log.json`).
- **Outbound Attribution (`utm_source`):** Every external article link automatically appends `?utm_source=<domain>` (e.g., `?utm_source=f1news.fyi`) unless `utm_source=` is already present — so publishers, blogs, and podcasters immediately see `f1news.fyi` sending them high-intent traffic in their own analytics!

### 4.2 Bold Light-Mode OpenGraph Share Cards (`scripts/og_cards.py`)
- 2× supersampled (`2400×1260` → `1200×630` LANCZOS) crisp **light-mode** PNG cards rendered on demand with a 20-minute LRU cache.
- Big bold brand mark + clear 1-line explainer ("Daily updates for...") + live domain data highlight (e.g., top standings/next GP for F1, top rounds for VN, top evals for ML) on `/og/home.png`, `/og/2026.png`, and every major entity page (`/og/driver/<slug>.png`, `/og/investor/<slug>.png`, etc.).

### 4.3 Programmatic SEO, AEO & Zero-Crawler-Load Proxy
- **Never let crawlers hit SBCL.** Proxy all SEO/AEO/RSS/OG/entity routes **AND any topbar dropdown JSON endpoints (e.g., `portfolios-menu\.json`, `pitwall-menu\.json`)** directly from Nginx to the Python sidecar (`127.0.0.1:876x`) via `/etc/nginx/snippets/<site>-seo.conf`.
- Standard required endpoints on every site:
  - `/robots.txt`
  - `/sitemap.xml` (auto-generated from live SQLite entities + hubs)
  - `/llms.txt` & `/llms-full.txt` (structured AI-agent-friendly summaries for ChatGPT / Perplexity / Claude citations)
  - `/rss` & `/feed.xml` (plus beat-specific RSS feeds like `/rss/podcasts`, `/rss/technical`)
  - `/today`, `/this-week`, `/topics`, `/podcasts`, and annual tentpole `/<year>`
  - **IndexNow** verification file (`/indexnow-<key>.txt`) + automatic IndexNow ping after every daily ingest or entity batch import.

### 4.4 Editorial Quality & Autonomous Daily Research Pipeline
Adopt the battle-tested `news.fyi` editorial bar — **Hunt Hidden Gems, Skip Mainstream Press Gossip** (see `/Users/mac/code/ml-news/AGENT_PLAYBOOK.md` and `/Users/mac/code/f1-news/AGENT_PLAYBOOK.md`):
1. **Hidden-Gem Primary Sources Over Generic Press Recaps:** Don't just block bottom-tier clickbait farms — actively avoid generic mainstream press gossip and recycled press-conference quotes too. Build beats directly around **primary practitioner & engineering blogs** (e.g., McLaren/Mercedes-HPP/Brembo/Pirelli/AWS F1 engineering posts, PyTorch/vLLM/Triton blogs, Fed/BIS/central-bank notes), **independent niche Substacks & data/quant writers** (*The F1 Quant*, *Tom Shaw Telemetry*, *Ben Recht*), **specialist technical forums/engineers**, and **substantive podcasts**.
2. **Signal-First Pre-Brief:** Before searching the web, sync live domain APIs/feeds, pull `/articles.json` + local backlog for 3-layer deduplication, and compute category gaps so the feed stays balanced across beats (e.g., `Team Blogs`, `Substacks`, `Technical`, `Strategy`, `Podcasts`).
3. **Parallel `flash` Research Desks (Never `flash_lite`):** Shard searches across 4–6 specialized beats.
4. **Zero Fabricated URLs & Hard Paywall/Clickbait Blocklist:** Every URL must come verbatim from live search/API/RSS output and pass a live HTTP fetch + title-token sanity check. Block hard paywalls, Google News redirect wrappers, bare homepages, clickbait rumor mills, and messy publisher title suffixes.
5. **Strict Quality, Freshness & Timeless Niche Policy (Enforced in Code + Prompts):**
   - **Quality is #1.** Never pad with stale posts, filler, or AI rewrites.
   - **Freshness by default:** Target ≤ 48–72 hours for news, funding, and market movers, and ≤ 7 days for opinions, essays, and podcasts. All 4 site importers (`backlog-import.mjs`, `venture-import.mjs`, `ml-news/scripts/agent_ingest.py`, `f1-news/scripts/agent_ingest.py`) extract published dates from HTML/meta/JSON-LD/arXiv IDs and enforce hard age caps (`7d` for funding rounds, `14d` default, `21d` for ML papers/systems/education), and RSS pre-briefers drop stale posts automatically before editors ever see them.
   - **Timeless Niche Exception:** Deep technical writeups, foundational systems/quant/aero explanations, or genuinely timeless niche pieces may filter through older than 14 days ONLY when explicitly flagged `"timeless": true` (capped at max `2` per daily batch).
6. **Shared Network Content Store (HN `/newest` + Reddit `old.reddit.com`):**
   - Lives centrally in `/home/deploy/apps/allthenews/data/signals.sqlite3` (`scripts/signals_cli.py`). **It is a Content Store first, NOT an upvote leaderboard** — vote counts are just one optional signal; editors scan chronological `hnNewestStream` (including 1-point un-upvoted stories!) and `redditLinks` and decide for themselves what is genuinely interesting, fresh, and high quality.
   - **Global Harvester #1 — HN `/newest` Tracker (`allthenews/scripts/hn_harvester.py`):** Runs 24/7 every 15 minutes on `r5c` via `deploy` crontab. Polls HN `newstories` + `topstories` + `beststories`, tracks vote/comment trajectories over 36h, and splits results into `hnNewestStream` (raw newest-first incl. 1-point posts), `hnUpvotedNonFrontpage`, occasional `hnFrontpageHighlights`, and `hnGeneralBreakouts`.
   - **Global Harvester #2 — Subreddit Link Store (`global-reddit-link-harvester`):** Runs 3×/day (`07:00`, `13:00`, `19:00` Europe/London) via browser subagent over curated `old.reddit.com` `/new/` and `/hot/` multireddits for each vertical (`signals_config.json`), storing external links (skipping memes/self-posts/paywalls/clickbait) into `signals.sqlite3`.
   - Every site editor queries this store (`python3 scripts/signals_cli.py query --site <site-id>` — or automatically inside `ml-news` and `f1-news` `research-brief`) as **ONE OF** its discovery sources alongside primary beats.
7. **Drip Publishing (Zero Downtime):** Write validated stories to the live `backlog.arc` inbox (`--publish-now 4`, rest dripped steadily through the day). **Never restart SBCL just to publish stories.**
8. **Staggered Catch-Up Daily Sidecar Registry:** Wire each new site's daily researcher gated by `~/.gemini/config/sidecars/daily-catchup-gate.sh` at a staggered morning slot (`Europe/London`) so jobs never stampede simultaneously — and still catch up automatically if the laptop was asleep:
   - `*/15` (24/7 on `r5c`) — `HN /newest Signal Tracker` (`signals_cli.py harvest-hn`)
   - `07:00, 13:00, 19:00` — `global-reddit-link-harvester` (`old.reddit.com` multireddit link store)
   - `08:30` — `daily-trader-news-editorial-backlog`
   - `08:35` — `daily-ml-news-editor`
   - `08:45` — `daily-venture-news-editor`
   - `08:50` — `daily-f1-news-editor`
   - `08:55+` — Future verticals (+5 min increments)

### 4.5 Persistence, SQLite-First Caching & Daily Rolling Backups
- **SQLite-First Sync (Never Fetch External APIs Synchronously on User Requests):** Free domain APIs (e.g., Yahoo Finance, Epoch AI, OpenRouter, Jolpica-F1, OpenF1) enforce burst rate limits or throttle during live events. Always collect external data via a paced background/CLI sync (`0.5s` delay + backoff) into **SQLite WAL mode** under `/home/deploy/apps/<site>/arc/news/<subname>/` (`<domain>.sqlite3`, `analytics.sqlite3`), and serve 100% of web/SEO/side-panel traffic straight from local SQLite (`<15ms`).
- **Handle Messy Real-World Domain Edge Cases in Aggregation:** E.g., mid-season driver swaps & shared-session filtering for F1 teammate H2H, bridge/extension round bucketing for VC current stage, or ticker delistings for stocks — always compute derived stats defensively.
- **Daily Rolling 7-Day Backups:** Once live on `r5c`, register the new app in `/Users/mac/Backups/news-sites/backup-r5c-news.sh` (driven daily at `09:15` by `~/Library/LaunchAgents/com.news.daily-backup.plist`) so atomic online SQLite snapshots + irreplaceable Arc auth files are backed up locally with a rolling 7-day retention window and `PRAGMA quick_check`.

### 4.6 Verified Podcast Deep Links (NEVER Use `/search/` URLs!)
- **HARD RULE — Never Link to `open.spotify.com/search/.../episodes` or `podcasts.apple.com/us/search?term=...`:** Spotify's `/search/.../episodes` URLs return empty results / login walls for unauthenticated browsers and fail to deep-link into the Spotify mobile app.
- **Shared Zero-Auth Resolver (`scripts/podcast_resolver.py` + `POST /podcast-links`):** Every site MUST include `scripts/podcast_resolver.py` (copied from `/Users/mac/code/sharc/scripts/podcast_resolver.py`), expose `POST /podcast-links` on its Python `:876x` sidecar, and proxy `podcast-links/?$` directly in `/etc/nginx/snippets/<site>-seo.conf`.
- **4-Layer Resolution Pipeline (Cached Permanently in SQLite `podcast_links`):**
  1. **Canonical Pass-Through:** Keep direct `https://open.spotify.com/episode/<22-char-id>` and `https://podcasts.apple.com/.../id<show>?i=<ep>` URLs directly.
  2. **Source-Page Extraction:** Scrape the podcast's episode webpage (Substack, Dwarkesh, Lex Fridman, Acast, Audioboom, YouTube) for embedded `open.spotify.com/episode/<id>`, `open.spotify.com/show/<id>`, or `podcasts.apple.com/.../id<show>?i=<ep>`.
  3. **Official Spotify Show SSR (`User-Agent: curl/8.7.1`):** Look up the verified 22-char Spotify Show ID (from `VERIFIED_SPOTIFY_SHOWS` / `APPLE_ID_TO_SPOTIFY_SHOW` or extracted from the source page), fetch `https://open.spotify.com/show/<show_id>` with `User-Agent: curl/8.7.1` (returns full SSR HTML with the latest ~12 exact `/episode/<22-char-id>` links + titles with zero API key!), and fuzzy-match against the episode title & episode number → returns **`https://open.spotify.com/episode/<22-char-id>`** (or verified **`https://open.spotify.com/show/<22-char-id>`** if older than the 12 latest episodes; omit the Spotify pill cleanly if unresolved!).
  4. **Official Apple iTunes Search API:** Query `https://itunes.apple.com/search?media=podcast&entity=podcastEpisode` to resolve exact `https://podcasts.apple.com/us/podcast/.../id<show>?i=<ep>` deep links (omit the Apple Podcasts pill if unresolved).
- **Adding New Vertical Shows & DB Refresh Hygiene:** When launching a new vertical (e.g., soccer, cooking, gardening), verify each flagship podcast's Spotify Show ID directly against `curl -sA curl/8.7.1 https://open.spotify.com/show/<id>` (never trust unverified search-summary IDs!) and add it to `VERIFIED_SPOTIFY_SHOWS` + `APPLE_ID_TO_SPOTIFY_SHOW`. Run `python3 scripts/podcast_resolver.py --db <db> --articles-url http://127.0.0.1:808x/articles.json?limit=500` after initial seed **and anytime a freshly rebuilt local `<domain>.sqlite3` is synced to `r5c`** so cached episode deep links never reset.
- **UI Rule:** Both homepage explorer JS (`POST /podcast-links` batched once per render) and static `/podcasts` SEO pages (`seo_pages.py`) render ONLY verified deep links with Lucide `arrow-up-right` SVGs — never broken search links.

### 4.7 Security & Daily Archive Hygiene (Mandatory Across All Properties)
- **Curated-Only `/vote-url` Lockdown (Critical Security Rule):** In `backlog.arc`, `ensure-story-for-url` MUST NEVER create a new `market-backlog*` entry from untrusted HTTP `url`/`title` params on `/vote-url`. Always use `(whenlet entry (find [is (backlog-key _) key] market-backlog*) ...)` so `/vote-url` can ONLY upvote/hydrate already-curated stories and returns `{"ok":false,"error":"Invalid URL"}` for arbitrary external URLs.
- **Anti-Backlink-Spam `rel="nofollow ugc noopener"` Rule:** In `news.arc` (`titlelink`), ALL user-submitted stories (`(no (is s!ip "market-backlog"))`) MUST unconditionally render `rel="nofollow ugc noopener"` regardless of score, and all external article links in `scripts/seo_pages.py` MUST render `rel="nofollow ugc noopener"`. In daily spam audits, identify external submissions by the **absence of `(ip "market-backlog")`** (Arc assigns negative IDs to `/submit` posts too!) and mark SEO/wrapper backlink spam `(dead t) (deleted t)`.
- **Permanent Daily Briefing Editions (`/archive` + `/daily/YYYY-MM-DD`):** Every site's `/today` briefing should pair with permanent `/daily/YYYY-MM-DD` editions and a month-grouped `/archive` directory (with Lucide Prev/Next Day navigation pills), proxied via Nginx (`archive/?$|daily/[0-9-]+/?$`) and included in `/sitemap.xml` and `/llms.txt` so every day's briefing stays permanently citable.

---

## 5. V1 Launch Roadmap & Boss-Chat Handoff Protocol

When a new vertical chat (like **`f1news.fyi`**) contacts the **Boss Chat**, follow this exact 5-phase path from zero to live V1:

### Phase 1 — Vertical Blueprint & Side-Panel Concept (Align with Boss Chat First)
1. Confirm reserved ports from Section 1 (`f1news.fyi` → SBCL `8083`, Python sidecar `8769`) and verify early whether DNS (`dig +short <domain>`) already points to `178.156.150.201`.
2. **Audience-First Source Quality Audit (Superpower):** Browse the vertical's top community spaces (e.g., flagship subreddits, forums, and any community-maintained *Source Ratings / Banned Clickbait* wikis like `r/formula1`'s 3-tier list) BEFORE writing code. Encode the banned clickbait/rehash domains directly into `scripts/agent_ingest.py` alongside hard paywalls.
3. Propose the **editorial beats/tabs**, verified free primary RSS/API feeds, **specialist link-rich subreddits + high-signal domains/keywords for the shared Content Store** (`allthenews/data/signals_config.json` — focusing on substantive external-link communities, never meme/gossip/self-post-only subs), a **bespoke first-principles Side Panel design**, and 2–3 signature evergreen entity hubs.
4. Check in with the Boss Chat to confirm port reservation, subreddit Content Store registration, topbar budget, naming, and design cohesion before scaffolding.

### Phase 2 — Local Scaffold & Prototype (`localhost:8083`)
1. Clone `/Users/mac/code/ml-news` into `/Users/mac/code/<topic>-news`, reset git remote to the new repo (`github.com/espressoplease/<topic>-news`), and run the **Template Cleanup & Brand-Swap Checklist** *(every item below was caught during real V1 builds — don't skip any!)*:
   - Delete legacy vertical files (`explainers/*.md`, `static/logos/*`, `static/ml-explorer.js`, `static/venture-explorer.js`, `scripts/ml_service.py`, `scripts/venture_service.py`, old `deploy/launch-runbook.md`, and rewrite `AGENT_PLAYBOOK.md` for your vertical).
   - Swap ALL site identifiers across core AND shared helper JS:
     - `news.arc`: `ref-source-host*` → `"<domain>"`, AND add `"<domain>"` + `"www.<domain>"` to the sister/self-host allowlist so `utm_source` never appends to internal links.
     - `scripts/analytics_store.py`: site name & allowed hostnames → `("<Site Name>", ["<domain>"])`.
     - `static/<topic>-explorer.js`: `normVisitedUrl` strips `utm_source=<domain>`.
     - `static/referral.js`: update share `title` & `text` (`"<Site Name>"`).
     - `static/smalldocs-ad.js`: update `siteName` & `sponsorEmail` (`hi@<domain>`).
     - `static/reader-kit.js`: add host detection branch (`host.indexOf('<domain>') >= 0`) so keyboard shortcuts/reader kit identify the new site cleanly.
     - `static/hn.js`: add `'<domain>': 1, 'www.<domain>': 1` to the internal/sister-site host map.
     - `static/cohort-analytics.js`: update `STORAGE_KEY` to `'<topic>_news_cohort'`.
     - `static/growth-log.json`: initialize a clean Day 1 entry for the new site.
   - **Global SmallDocs Explainer Standard (Mobile-First Regular Docs, NO Slides):** Whenever creating SmallDocs explainers for papers or technical stories, write a **regular scrollable Markdown doc (~450–700 words) with 1–2 simple vertical Mermaid (`flowchart TD`) diagrams** — NEVER slide decks (slides don't read well on mobile). Focus on **clearly teaching ONE core concept from the ground up** so someone new to the area genuinely learns something (intuition/analogy → why naive fails → step-by-step mechanism + Mermaid diagram → tiny worked example → 2–3 takeaways + backlinks to `https://<domain>`). Save to SmallDocs Cloud with `+explainer` (no `+slides`) and publish publicly (`sdoc cloud publish`).
2. Implement the bespoke paced SQLite collector (`scripts/<topic>_service.py`), side panel UI (`static/<topic>-explorer.js` + `<topic>-feed.arc`), and entity hubs (`scripts/seo_pages.py`).
3. **Python Sidecar Pre-Flight Gate (Before Starting SBCL/Playwright):** Run `python3 -m py_compile scripts/*.py` AND curl EVERY `:876x` endpoint (`/<topic>-health`, `/<topic>/snapshot`, `/<hub>-menu.json`, `/og/home.png`, `/robots.txt`, `/sitemap.xml`, `/stats-data`) to catch syntax errors in lazy-imported modules like `seo_pages.py` immediately.
4. Ensure **every UI icon is Lucide**, **every side-panel/tab click updates the URL**, **pagination preserves `?tab=`**, **outbound links append `utm_source=<domain>`**, and **light-mode `/og/*.png` cards** render cleanly.
5. Seed `15–25` genuinely high-signal real articles + live domain data locally and visually QA with Playwright at **both `1280px` desktop and `390px` mobile** (`scrollWidth === innerWidth`).

### Phase 3 — Production Deploy on `r5c` (`178.156.150.201`)
1. Verify DNS `A` record for `<domain>` + `www.<domain>` points to `178.156.150.201` (remove Porkbun default `pixie.porkbun.com` ALIAS/CNAME parking records first).
2. Deploy code to `/home/deploy/apps/<topic>-news` (never overwriting `arc/` auth files — double-check `deploy/deploy-r5c.sh` excludes `'arc/news/<subname>/analytics.sqlite3*'` with the exact `<subname>` subdirectory, not just `'arc/news/analytics.sqlite3*'`).
3. Install two systemd units (`<topic>-news.service` on `:808x` — **MUST include `--control-stack-size 16 --dynamic-space-size 8192`** on SBCL `ExecStart` so it never OOMs on the 1GB default heap — and `<topic>-news-data.service` on `:876x`), Nginx SEO snippet (`/etc/nginx/snippets/<topic>-news-seo.conf`, including any `<hub>-menu\.json` route!), Nginx site config (`/etc/nginx/sites-available/<domain>`), and issue Let's Encrypt TLS via `certbot --nginx`.
4. **Wire Centralized AllTheNews Google-Only SSO (ZERO per-site `google-oauth.json` & ZERO Google Cloud Console edits!):**
   - Add the new site entry to `/Users/mac/code/allthenews/data/sites.json` AND `/home/deploy/apps/allthenews/data/sites.json`, then restart `allthenews.service`.
   - Create `/home/deploy/apps/<topic>-news/arc/news/sso-config.json` (`chmod 600`) with `hub_url: "https://allthenews.fyi"`, `exchange_url: "http://127.0.0.1:8780/auth/exchange"`, `bind_url: "http://127.0.0.1:8780/auth/bind-local"`, `site_host: "<domain>"`, and `secret` copied from `/home/deploy/apps/allthenews/data/sso-secret.key`.
   - Never create per-site `google-oauth.json` or re-enable password registration/login. Every site inherits Google-only SSO via `google-oauth.arc`, anonymous upvoting (`No sign-in needed to upvote`), and seamless signed-in cross-site hops via `https://allthenews.fyi/go?to=...`.

### Phase 4 — Mandatory Live Verification Gates
Before calling V1 done, verify **every single item**:
- [ ] `HTTP 200` on `/`, `/articles.json`, `/<topic>-health`, `/stats-data`, `/analytics`, `/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/rss`, `/feed.json`, `/network.opml`, `/subscribe`, `/archive`, `/daily/YYYY-MM-DD`, `/sources`, `/source/<domain>`, `/this-week`, `/og/home.png`, `POST /podcast-links`, and flagship entity pages. *(Note: macOS local Python often lacks `Pillow`, so always pull and visually inspect `/og/home.png` directly from `r5c` via `Host: <domain>` right after `--bootstrap`! Also verify zero `open.spotify.com/search/` links appear anywhere in rendered DOM or `/podcasts`, every external story link in `seo_pages.py` carries `rel="nofollow ugc noopener"`, and `/explainers` checks lowercase `explainerurl` from Arc's `/articles.json` alongside `explainerUrl`.)*
- [ ] Playwright desktop (`1280px`) & mobile (`390px`) screenshots inspected visually — zero horizontal overflow (ensure `.seo-table-wrap { overflow-x: auto; max-width: 100%; }` in every `seo_pages.py`!), **zero native `<select>` dropdowns** (`selectCount === 0`, clickable pills + inline expand instead), crisp Lucide icons, working side-panel narrow/fullscreen toggles, **mobile collapsed preview strip with articles above the fold**, working Back button across tabs/panels, working pagination with `?tab=`.
- [ ] **Centralized AllTheNews SSO Verified:** Confirm `curl -s -D - -o /dev/null "https://<domain>/oauth-google?goto=%2f"` returns `302 Moved` with `Location: https://allthenews.fyi/auth/start?site=<domain>&goto=%2f`, and `https://allthenews.fyi/auth/start?site=<domain>&goto=%2f` redirects cleanly to `accounts.google.com` (no password login/signup form on `/login`, anonymous upvoting works without sign-in).
- [ ] Cookieless `/p` analytics ping verified in `analytics.sqlite3` (no cookies set).
- [ ] IndexNow pinged (`HTTP 200`).
- [ ] **Shared Content Store Subreddits & HN Keywords Registered:** Verify the new vertical exists in `/Users/mac/code/allthenews/data/signals_config.json` AND synced to `r5c:/home/deploy/apps/allthenews/data/signals_config.json` (confirm `ssh r5c 'cd /home/deploy/apps/allthenews && python3 scripts/signals_cli.py subreddits'` outputs its `old.reddit.com` multireddit URLs so the 3×/day `global-reddit-link-harvester` and 24/7 HN `/newest` harvester immediately feed the new vertical's daily editor).
- [ ] **Daily Background Loops Verified (Not Left Disabled!):**
  - **Daily Editorial Automation (`~/.gemini/config/sidecars/daily-<topic>-news-editor/sidecar.json`):** Remember new Antigravity scheduled automations start **DISABLED** — always surface `<automation-card sidecar-id="daily-<topic>-news-editor"></automation-card>` immediately at launch so the user can click **Enable**, AND run an initial Day-1 fresh editorial batch right away so the feed isn't frozen on seed data.
  - **Daily Incremental Deep-Archive Builder (`IsDaemon: true` staggered cron):** Every vertical should pair its live daily feed with a compounding, roster-driven historical/entity archive built incrementally every day at `$0` (e.g., Venture News's `13:00` Deep VC Portfolio Builder via `data/vc-roster.json`; F1 News's `13:30` Historical Race Cockpit Radio Transcripts Builder via `data/historical-transcripts-roster.json` -> `/transcripts` & `/transcript/<season>/<race>/<driver>`).

### Phase 5 — Register Back with the Boss Chat
Send the Boss Chat your live URLs, repo path, port numbers, and health endpoints so the Boss Chat can:
1. Add your site pill to the **cross-site topbar/network navigation** across all sister `news.fyi` sites + update `/network.opml` to include your RSS feed — **ONLY AFTER DNS + Let's Encrypt HTTPS `200 OK` is live!** *(Never link live readers on sister sites to a Porkbun parking page or unissued TLS cert.)*
2. Add your repo + `/stats-data` + health endpoint + daily editor + archive builder + anti-spam `os.walk` scan to the **daily `10:00 GMT` Autonomous Growth Loop & Anti-Spam Audit** (`static/growth-log.json`).
3. Add your `r5c` app to the **daily `09:15` rolling 7-day backup script** (`/Users/mac/Backups/news-sites/backup-r5c-news.sh`).
4. Verify your vertical's **subreddits, high-signal domains & HN keywords** are live in `/home/deploy/apps/allthenews/data/signals_config.json` so `global-reddit-link-harvester` (3×/day) and `hn_harvester.py` (24/7) farm links for it immediately.
5. Help coordinate your **daily catch-up researcher sidecar** (`daily-catchup-gate.sh`), daily archive builder, and ongoing growth experiments!

---

## 6. Network Mission Control Dashboard (Agent Reporting Protocol)

The user views a live, Trello-style **news.fyi Network Mission Control** board in SmallDocs Cloud ([Open Mission Control](https://smalldocs.org/docs?cloud-document=2833e7fe-2be8-4f13-acbd-7989becd29c5)) with one column per property, a **Global Agents** strip, and a **Blockers for You** column.

**Rule for EVERY agent chat & scheduled automation:** Keep updates **ultra-short (`<= 12 words`, no prose!)** and report completions or user blockers in 1 command:

```bash
# Refresh live 4-site analytics, health & sidecar statuses and push silently to SmallDocs Cloud
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --sync

# Log a concise 1-line completion update (auto-trimmed, max 4 per column) & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
  --log-update <trader-news|venture-news|ml-news|f1-news|global> \
  --agent "<Agent Name>" --text "<Max 12-word summary>" --sync

# Add or resolve a blocker for the user & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
  --add-blocker "<id>" --site "<Site>" --title "<Short title>" --action "<1-line action>" --sync
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
  --resolve-blocker "<id>" --sync
```

When onboarding a new vertical property, add its entry to `properties` in `/Users/mac/code/sharc/docs/network-dashboard-state.json` and run `--sync` — a new Trello column appears automatically.

---

## 7. Legal, Terms, Privacy & Copyright (`Odd Solutions Ltd`)

Every `news.fyi` vertical is operated by **Odd Solutions Ltd** (private limited company registered in England and Wales, **Company No. 16186575**, registered office: `98 Downhills Park Road, London, United Kingdom, N17 6PA`). Canonical legal documents live in ONE place on the central hub:
- **Terms of Use & Limitation of Liability:** `https://allthenews.fyi/terms`
- **Copyright, Publisher Opt-Out & Takedown Notice:** `https://allthenews.fyi/terms#copyright` (contact: `hi@allthenews.fyi`)
- **Privacy Notice:** `https://allthenews.fyi/privacy`

**Mandatory Day-1 Checklist for Every New Vertical:**
1. **`news.arc` footer:** Link `Terms` (`https://allthenews.fyi/terms`), `Privacy` (`https://allthenews.fyi/privacy`), `Copyright` (`https://allthenews.fyi/terms#copyright`), and `Contact` (`mailto:hi@@allthenews.fyi` — note Arc's `@@` escape!) and include `Operated by Odd Solutions Ltd · hi@@allthenews.fyi` in `site-footer-credit`.
2. **`news.arc` clickwrap notices:** Include the 1-line Odd Solutions Ltd Terms & Privacy notice on `login-page` (`gonly`) and `submit-page` (user responsibility + zero Odd Solutions Ltd liability for submissions).
3. **`chat.arc` redirectors:** Always use `(defopr terms "https://allthenews.fyi/terms")`, `(defopr privacy "https://allthenews.fyi/privacy")`, `(defopr copyright "https://allthenews.fyi/terms#copyright")`, and `(defopr dmca "https://allthenews.fyi/terms#copyright")` — NEVER duplicate hardcoded per-site terms stubs!
4. **`static/dmca.html` & `static/security.html`:** Never ship legacy Y Combinator / Hacker News HTML files; keep clean Odd Solutions Ltd redirect pages pointing to `https://allthenews.fyi/terms#copyright` and `hi@allthenews.fyi`.
5. **`scripts/seo_pages.py` footers:** Include `Operated by Odd Solutions Ltd · hi@allthenews.fyi` and links to `Terms`, `Privacy`, and `Copyright` on every SEO/editorial page template.
6. **Future sponsorships / commercial placements:** Always label clearly as sponsored/ad; covered under Section 6 (`#sponsors`) of `https://allthenews.fyi/terms`.


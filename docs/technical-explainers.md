# Trader News (`tradernews.fyi`) — Visual SmallDocs Technical Paper Explainers

Every serious finance technical paper (`tag: "technical"` — arXiv `q-fin`, central-bank working papers, BIS/NY Fed/BoE research, quant & microstructure writeups) published to `tradernews.fyi` gets a **simple, visual, friendly 5-slide SmallDocs explainer** — built for market practitioners and investors who know some finance, not PhD specialists. If a reader leaves with **one core quant/market-structure concept** and **one clear picture of what the researchers found**, that is a great outcome.

This format mirrors sister site `mlnews.fyi` (`AGENT_PLAYBOOK.md`) so readers get a consistent cross-site visual explainer experience.

---

## 5-Slide Blueprint (Plain-English & Visual-First)

1. **Top line of `.md` (plain italic, no blockquote — ALWAYS link back to `https://tradernews.fyi`):**
   ```markdown
   *From [Trader News](https://tradernews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*
   ```
2. **Slide 1 (`@extends cover`):**
   - `#eyebrow: TRADER NEWS · TECHNICAL EXPLAINER`
   - `#title:` Plain-English hook for a trader or allocator
   - `#subtitle:` 1-line summary of the practical market/pricing insight
   - `#meta:` Authors · arXiv ID / Institution · 5-slide visual guide
3. **Slide 2 (`grid 16 9` diagram — The Finance / Quant Concept):**
   - Crisp 1-line header (`In quant finance, **<Concept>** ...` or `In markets, **<Concept>** ...`)
   - 1-line plain-English subtitle + minimal-text visual flow diagram showing how the mechanism works and where desks/investors encounter it.
4. **Slide 3 (`grid 16 9` diagram — The Catch):**
   - Crisp 1-line header (`The catch: ...`)
   - Visual contrast showing why standard pricing models, backtests, or heuristics break down in real markets.
5. **Slide 4 (`grid 16 9` diagram — What This Paper Did):**
   - Crisp 1-line header (`This paper's twist: ...`)
   - 3-step visual flow with one highlighted focal step (vary accent `#2563eb` / `#15803d` / `#7c3aed` across decks) + one plain-English empirical result strip (`**Result:** ...`).
6. **Slide 5 (`@extends closing`) + clickable footer backlink:**
   - `#lead:` One memorable takeaway a trader or PM can actually remember.
   - `#contact: Read the paper: <URL> · More on https://tradernews.fyi`
   - Right below the closing slide fence:
     ```markdown
     [← Back to Trader News (tradernews.fyi)](https://tradernews.fyi) · [Read the original paper (<ID/Source>)](<URL>)
     ```
7. **Plain-English Jargon Rule (Mandatory Quality Check):**
   - Spell out or replace heavy math/quant jargon on every slide (`IV surface` → "options implied-volatility grid", `SSM` → "sequence model", `LOB` → "limit order book", `HANK` → "heterogeneous-household macro model", `DSGE` → "central-bank macro model", `PDE` → "pricing equation") so a smart market reader grasps all 5 slides in 30 seconds.

---

## Verify, Save & Publish Publicly

Save locally under `/Users/mac/code/sharc/explainers/<slug>.md`, then run:

```bash
# 1. Headless slide geometry & text-fit check (must pass ok: true)
/Users/mac/.sdocs/bin/sdoc slides verify explainers/<slug>.md --json

# 2. Save to SmallDocs Cloud (Acme Corp library) with reusable tags
/Users/mac/.sdocs/bin/sdoc explainers/<slug>.md --cloud \
  --account 70a5fafa-0737-4666-9939-77533f73ab78 --no-open --json \
  +trader-news +slides +quantitative-finance +research

# 3. Publish publicly (zero login required for tradernews.fyi readers)
/Users/mac/.sdocs/bin/sdoc cloud publish <DOCUMENT_ID> --json
```

Attach the returned `publication.url` (`https://smalldocs.org/p/...`) as `"explainer_url"` on that paper's JSON entry when submitting via `scripts/backlog-import.mjs`. Both server-rendered feeds and client-side Technical / filter views automatically render the royal-blue **`SmallDocs explainer ↗`** pill.

# Trader News (`tradernews.fyi`) — Ground-Up SmallDocs Concept Explainers

Every serious finance technical paper (`tag: "technical"` — arXiv `q-fin`, central-bank working papers, BIS/NY Fed/BoE research, quant & microstructure writeups) published to `tradernews.fyi` gets a **regular, scrollable SmallDocs explainer document with 1–2 simple Mermaid diagrams** — NEVER slides (slides are cramped on mobile).

**Core Teaching Goal:** Do NOT try to summarize every table or section of the paper. Pick **ONE core quant, market-microstructure, or macro concept** from the paper and explain it **from the ground up** so an intelligent reader who does not know that subfield walks away genuinely understanding something new.

---

## Ground-Up Concept Doc Blueprint (Mobile-First, No Slides)

Write a crisp, clean ~450–700 word Markdown document (NO `slides` fenced blocks):

1. **Top line of `.md` (plain italic, no blockquote — ALWAYS link back to `https://tradernews.fyi`):**
   ```markdown
   *From [Trader News](https://tradernews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs.*
   ```
2. **Title & Context:**
   - `# <Plain-English Concept Title>`
   - 1-line subtitle naming the paper, authors/institution, and a direct link to the source paper.
3. **`## Start with the intuition`:**
   - Explain the concept from zero assumed background using a crisp real-world analogy or concrete market picture.
   - **Plain-English Jargon Rule:** Spell out or translate every acronym and specialist term on first use (`IV surface` → "options implied-volatility grid", `LOB` → "limit order book", `HANK` → "heterogeneous-household macro model", `DSGE` → "central-bank macro model", `PDE` → "pricing equation").
4. **`## Why the obvious approach breaks`:**
   - Short, clear explanation of why the standard textbook model or naive rule of thumb fails in real markets.
5. **`## How the mechanism works` + 1–2 Simple Mermaid Diagrams:**
   - Step-by-step plain-English walkthrough of the paper's key idea.
   - Include **1–2 simple, mobile-friendly Mermaid diagrams** (`flowchart TD` preferred so it reads vertically on phones; keep to `<= 7` nodes, short quoted labels like `A["Order arrives"]`, no HTML tags).
6. **`## A tiny worked example`:**
   - Walk through one concrete mini example with small, easy numbers (or a real empirical finding from the paper — never invent numbers!).
7. **`## What to remember` + Clickable Footer Backlink:**
   - 2–3 crisp bullet takeaways a reader will actually remember tomorrow.
   - Closing backlink line:
     ```markdown
     ---
     [← Back to Trader News (tradernews.fyi)](https://tradernews.fyi) · [Read the original paper (<ID/Source>)](<URL>)
     ```

---

## Save & Publish Publicly

Save locally under `/Users/mac/code/sharc/explainers/<slug>.md`, then upload to SmallDocs Cloud and publish publicly (zero login required for readers):

```bash
# 1. Save regular Markdown + Mermaid doc to SmallDocs Cloud (Acme Corp library)
/Users/mac/.sdocs/bin/sdoc explainers/<slug>.md --cloud \
  --account 70a5fafa-0737-4666-9939-77533f73ab78 --no-open --json \
  +trader-news +explainer +quantitative-finance +research

# 2. Publish publicly (zero login required for tradernews.fyi readers)
/Users/mac/.sdocs/bin/sdoc cloud publish <DOCUMENT_ID> --json
```

Attach the returned `publication.url` (`https://smalldocs.org/p/...`) as `"explainer_url"` on that paper's JSON entry when submitting via `scripts/backlog-import.mjs`. Both server-rendered feeds and client-side Technical / filter views automatically render the **`SmallDocs explainer`** pill.

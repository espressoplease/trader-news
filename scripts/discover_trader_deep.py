#!/usr/bin/env python3
"""5-Agent Parallel Morning QUALITY Discovery Pipeline for Trader News.

Runs 5 specialized editorial agents concurrently each morning, spending tokens
to read FULL article / show-note text and enforce an HN-caliber quality bar
(QUALITY, NOT VOLUME — targeting ~15-18 genuinely exceptional pieces/day):

  Agent 1 — Macro & Policy Desk (BIS, ECB, Fed Liberty Street, Apricitas)
  Agent 2 — Market Opinions & Letters Desk (The Diff, Net Interest, Noahpinion, Overshoot, Kyla, Krugman)
  Agent 3 — Technical, Quant & Valuation Desk (Alpha Architect, Quantpedia, Flirting with Models, Damodaran)
  Agent 4 — Finance Podcasts Desk (Odd Lots, Invest Like the Best, Acquired, Macro Voices)
  Agent 5 — Under-the-Radar Gems Desk (HN /newest strictly excluding HN front page)

Every candidate is checked against already-submitted URLs & titles (live site +
local backlog + inbox) and passes an Editor-in-Chief final quality cut.
"""
import argparse
import json
import os
from pathlib import Path

from deep_research_lib import (
    discover_hn_newest_gems,
    run_parallel_quality_agents,
)
from source_registry import (
    get_active_feeds,
    record_discovery_run,
)

MACRO_FEEDS = [
    ("BIS Bulletin", "macro", "https://www.bis.org/doclist/bis_fsi_publs.rss"),
    ("ECB Blog", "macro", "https://www.ecb.europa.eu/rss/blog.html"),
    ("Liberty Street Economics", "macro", "https://libertystreeteconomics.newyorkfed.org/feed/"),
    ("Apricitas Economics", "macro", "https://www.apricitas.io/feed"),
]

OPINION_FEEDS = [
    ("The Diff", "opinion", "https://www.thediff.co/feed/"),
    ("Net Interest", "opinion", "https://www.netinterest.co/feed"),
    ("Noahpinion", "opinion", "https://www.noahpinion.blog/feed"),
    ("The Overshoot", "opinion", "https://theovershoot.co/feed"),
    ("Kyla Scanlon", "opinion", "https://kyla.substack.com/feed"),
    ("Paul Krugman", "opinion", "https://paulkrugman.substack.com/feed"),
]

TECHNICAL_FEEDS = [
    ("Alpha Architect", "technical", "https://alphaarchitect.com/feed/"),
    ("Quantpedia", "technical", "https://quantpedia.com/feed/"),
    ("Flirting with Models", "technical", "https://blog.thinknewfound.com/feed/"),
    ("Aswath Damodaran", "technical", "https://aswathdamodaran.blogspot.com/feeds/posts/default"),
]

PODCAST_FEEDS = [
    ("Odd Lots", "podcast", "https://www.omnycontent.com/d/playlist/e73c998e-6e60-432f-8610-ae210140c5b1/8a94442e-5a74-4fa2-8b8d-ae27003a8d6b/982f5071-765c-403d-969d-ae27003a8d83/podcast.rss"),
    ("Invest Like the Best", "podcast", "https://feeds.megaphone.fm/investlikethebest"),
    ("Acquired", "podcast", "https://feeds.transistor.fm/acquired"),
    ("Macro Voices", "podcast", "https://feeds.feedburner.com/MacroVoices"),
]

TRADER_TOPIC_KEYWORDS = {
    "fed": ["federal reserve", "fomc", "powell", "fed ", "discount window", "fed funds"],
    "ecb": ["ecb", "euro area", "eurozone", "lagarde"],
    "rates": ["yield", "treasury", "inflation", "interest rate", "monetary policy", "bond market", "cpi"],
    "oil-energy": ["oil", "lng", "power", "grid", "electricity", "opec", "energy", "nuclear"],
    "tariffs-trade": ["tariff", "sanction", "usmca", "export", "us-china", "trade war", "supply chain"],
    "quant": ["factor", "volatility", "options", "backtest", "momentum", "arbitrage", "microstructure", "noise trader", "insider trading"],
    "valuation": ["valuation", "dcf", "multiple", "earnings", "margin", "capital allocation", "roic", "buffett"],
    "credit-banks": ["credit", "default", "spread", "private credit", "leverage", "banking", "banker"],
    "ai-capex": ["hyperscaler", "data center", "semiconductor", "capex", "gpu", "compute", "anthropic", "nvidia"],
    "uk-europe": ["uk ", "britain", "bank of england", "ons", "eurostat", "european"],
    "geopolitics": ["geopolitic", "hormuz", "china", "russia", "defense", "industrial policy"],
}

HN_TRADER_KEYWORDS = [
    "central bank", "treasury", "inflation", "yield curve", "tariff", "semiconductor",
    "quant", "market microstructure", "options pricing", "volatility", "earnings",
    "sec filing", "10-k", "bond market", "credit spread", "oil market", "electricity market",
    "macro", "hedge fund", "monetary policy", "valuation", "capital allocation",
]


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="5-agent parallel QUALITY discovery for Trader News.")
    ap.add_argument("--days", type=int, default=14, help="Max age in days for feed items")
    ap.add_argument("--per-feed", type=int, default=3, help="Max items per feed before deep scoring")
    ap.add_argument("--limit", type=int, default=18, help="Max total high-quality editorial picks (never padded)")
    ap.add_argument("--hn-newest", action="store_true", help="Enable Agent 5: HN /newest non-front-page hidden gems")
    ap.add_argument("--llm", action="store_true", help="Run full-text multi-agent deep LLM quality evaluation")
    ap.add_argument("--min-quality", "--min-depth", dest="min_quality", type=int, default=8, help="Minimum quality score (1-10) when --llm is enabled (default: 8)")
    ap.add_argument("--site-url", type=str, default=os.environ.get("SITE_URL", "http://127.0.0.1:8080"), help="Live site URL for already-submitted dedup check")
    ap.add_argument("--out", type=str, default="", help="Write JSON output to file instead of stdout")
    args = ap.parse_args()

    seed_desks = {
        "macro": MACRO_FEEDS,
        "opinion": OPINION_FEEDS,
        "technical": TECHNICAL_FEEDS,
        "podcast": PODCAST_FEEDS,
    }

    desks = [
        {
            "name": "Macro & Policy Desk",
            "feeds": get_active_feeds(repo_root, "trader", seed_desks, "macro"),
            "max_picks": 5,
            "rubric": (
                "Keep ONLY primary central-bank research, structural macro/geopolitical pieces, or original data analysis "
                "with real charts/numbers. Reject routine press releases and surface news recaps."
            ),
        },
        {
            "name": "Market Opinions & Letters Desk",
            "feeds": get_active_feeds(repo_root, "trader", seed_desks, "opinion"),
            "max_picks": 5,
            "rubric": (
                "Ask ruthlessly: Is this opinion piece ACTUALLY GOOD? Keep ONLY sharp, original essays or investor letters "
                "with a genuine thesis, concrete financial reasoning, and memorable writing. Reject lukewarm takes, link roundups, and filler."
            ),
        },
        {
            "name": "Technical & Quant Desk",
            "feeds": get_active_feeds(repo_root, "trader", seed_desks, "technical"),
            "max_picks": 5,
            "rubric": (
                "Keep ONLY rigorous quant research, valuation frameworks, microstructure deep dives, or empirical studies "
                "with real methodology and numbers. Tag public stock tickers when directly analyzed."
            ),
        },
        {
            "name": "Finance Podcasts Desk",
            "feeds": get_active_feeds(repo_root, "trader", seed_desks, "podcast"),
            "max_picks": 4,
            "rubric": (
                "Keep ONLY genuinely standout podcast episodes featuring heavyweight guests or deep structural market mechanics. "
                "Reject generic weekly market recaps, promotional fluff, and routine Q&A filler."
            ),
        },
    ]

    if args.hn_newest:
        desks.append({
            "name": "HN Newest Gems Desk",
            "fetcher": lambda: discover_hn_newest_gems(
                relevance_keywords=HN_TRADER_KEYWORDS,
                default_category="opinion",
                scan_count=180,
                max_hn_score=22,
                max_results=14,
            ),
            "max_picks": 4,
            "rubric": (
                "These are under-the-radar links from Hacker News /newest (strictly excluding HN front page). "
                "Be EXTRA skeptical: reject self-promo, thin blogs, and weak takes. Elevate ONLY genuine hidden gems."
            ),
        })

    curated = run_parallel_quality_agents(
        desks=desks,
        site_name="Trader News",
        allowed_categories=["macro", "opinion", "technical", "company", "podcast"],
        topic_keywords=TRADER_TOPIC_KEYWORDS,
        category_order=["macro", "opinion", "technical", "podcast", "company"],
        max_age_days=args.days,
        per_feed_limit=args.per_feed,
        limit=args.limit,
        use_llm=args.llm,
        min_quality=args.min_quality,
        site_url=args.site_url,
        repo_root=repo_root,
    )

    record_discovery_run(repo_root, "trader", curated)

    payload = json.dumps(curated, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(f"Wrote {len(curated)} high-quality Trader News picks to {args.out}")
    else:
        print(payload)


if __name__ == "__main__":
    main()

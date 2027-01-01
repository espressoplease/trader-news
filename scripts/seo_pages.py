#!/usr/bin/env python3
"""Server-rendered programmatic SEO pages, sitemaps, robots.txt, RSS feeds, and IndexNow
for Trader News (https://tradernews.fyi).

Dependency-free Python stdlib. Reads live quotes, fundamentals, and historical
bars directly from market.sqlite3, metadata from static/market-data.js &
static/company-profiles.js, and curated news from local Arc (127.0.0.1:8080/articles.json).
"""

from __future__ import annotations

from collections import Counter
import datetime
import email.utils
import html
import json
import logging
import math
import os
import re
import sqlite3
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlparse, urlsplit, urlunsplit

try:
    import og_cards
except Exception:
    og_cards = None  # type: ignore

log = logging.getLogger("trader-seo")

# Exclude non-public placeholders & secondary share classes from global cap leaderboards
SCREENER_EXCLUDE_SYMS = {"SPCX", "ANT", "GOOG", "FOX", "NWS"}

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = os.environ.get("SITE_URL", "https://tradernews.fyi").rstrip("/")
SITE_NAME = "Trader News"
SITE_EMAIL = "hi@tradernews.fyi"
REF_SOURCE = "tradernews.fyi"
SISTER_HOSTS = {
    "venturenews.fyi", "www.venturenews.fyi",
    "tradernews.fyi", "www.tradernews.fyi",
    "mlnews.fyi", "www.mlnews.fyi",
    "f1news.fyi", "www.f1news.fyi",
}
SIGNED_PARAMS = {"x-amz-signature", "signature", "googleaccessid", "sig", "token"}


def with_ref(url: str) -> str:
    """Append ?utm_source=<site> to outbound external HTTP(S) URLs safely."""
    if not url or not isinstance(url, str):
        return url or ""
    raw = url.strip()
    if not raw.startswith(("http://", "https://")):
        return raw
    try:
        parts = urlsplit(raw)
        host = (parts.hostname or "").lower()
        if not host or host in SISTER_HOSTS:
            return raw
        if host in ("x.com", "twitter.com") and parts.path.startswith("/intent/"):
            return raw
        qsl = parse_qsl(parts.query, keep_blank_values=True)
        low_keys = {k.lower() for k, _ in qsl}
        if "utm_source" in low_keys or (low_keys & SIGNED_PARAMS):
            return raw
        qsl.append(("utm_source", REF_SOURCE))
        path = parts.path or "/"
        return urlunsplit((parts.scheme, parts.netloc, path, urlencode(qsl, doseq=True), parts.fragment))
    except Exception:
        return raw
ARC_PORT = int(os.environ.get("TRADER_ARC_PORT", "8080"))
INDEXNOW_KEY = "tn83f4b1d92c6a5e0b7f3d1c9a8e4b2f6d"
INDEXNOW_PATH = f"/indexnow-{INDEXNOW_KEY}.txt"

_ARTICLES_LOCK = threading.Lock()
_ARTICLES_CACHE: dict[str, Any] = {"ts": 0.0, "items": []}



_TOPIC_ACRONYMS = {
    "ai": "AI", "ml": "ML", "llm": "LLM", "llms": "LLMs", "gpu": "GPU", "gpus": "GPUs",
    "cpu": "CPU", "tpu": "TPU", "npu": "NPU", "ev": "EV", "evs": "EVs", "etf": "ETF",
    "etfs": "ETFs", "ipo": "IPO", "vc": "VC", "pe": "PE", "fx": "FX", "fed": "Fed",
    "ecb": "ECB", "boe": "BoE", "boj": "BoJ", "bis": "BIS", "sec": "SEC", "fda": "FDA",
    "us": "US", "uk": "UK", "eu": "EU", "gdp": "GDP", "cpi": "CPI", "pce": "PCE",
    "saas": "SaaS", "b2b": "B2B", "b2c": "B2C", "api": "API", "sdk": "SDK", "rag": "RAG",
    "rl": "RL", "rlhf": "RLHF", "nlp": "NLP", "cv": "CV", "3d": "3D", "vlm": "VLM",
    "vlms": "VLMs", "moe": "MoE", "kv": "KV", "cuda": "CUDA", "fp8": "FP8", "fp4": "FP4",
    "lng": "LNG", "esg": "ESG", "defi": "DeFi", "web3": "Web3", "bci": "BCI", "dna": "DNA",
    "rna": "RNA", "m-and-a": "M&A", "r-and-d": "R&D", "glp-1": "GLP-1", "s-and-p": "S&P",
}

def format_topic_label(slug: str) -> str:
    s = (slug or "").strip().lower()
    if s in _TOPIC_ACRONYMS:
        return _TOPIC_ACRONYMS[s]
    parts = [p for p in re.split(r"[-_]+", s) if p]
    out = []
    for p in parts:
        out.append(_TOPIC_ACRONYMS.get(p, p.capitalize()))
    return " ".join(out) or s.title()

def slugify(text: str) -> str:
    s = (text or "").lower().replace("s&p ", "sp")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "item"


def fmt_pe(fund: dict[str, Any]) -> str:
    v = fund.get("trailingPE")
    return f"{v:.1f}x" if isinstance(v, (int, float)) and math.isfinite(v) else "—"


def fmt_div(fund: dict[str, Any]) -> str:
    v = fund.get("dividendYieldPct")
    return f"{v:.2f}%" if isinstance(v, (int, float)) and math.isfinite(v) and v > 0 else "—"


FX_TO_USD = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "GBp": 0.0127,
    "JPY": 0.0066,
    "HKD": 0.128,
    "INR": 0.0118,
    "AUD": 0.65,
    "KRW": 0.00072,
    "CHF": 1.13,
    "CAD": 0.72,
}


def mcap_to_usd(val: Optional[float], currency: str = "USD") -> float:
    if not val or not math.isfinite(val) or val <= 0:
        return 0.0
    rate = FX_TO_USD.get(currency or "USD", 1.0)
    return float(val) * rate


MARKET_REGIONS = [
    ("us", "United States", ("US",), "US equity benchmarks (S&P 500, Nasdaq-100, Dow 30, S&P MidCap 400, Russell 2000), top movers, and mega-cap leaders."),
    ("europe", "Europe", ("Europe",), "European equity benchmarks (FTSE 100, DAX 40, CAC 40, EURO STOXX 50), top movers, and leading European stocks."),
    ("asia", "Asia-Pacific", ("Asia", "Asia-Pacific"), "Asia-Pacific equity benchmarks (Nikkei 225, Hang Seng, Nifty 50, ASX 200, KOSPI), daily movers, and regional leaders."),
]
MARKET_REGION_MAP = {s: (lbl, regs, desc) for s, lbl, regs, desc in MARKET_REGIONS}


def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def domain_of(url: str) -> str:
    if not url:
        return ""
    try:
        host = (urlparse(url).netloc or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _parse_js_assignment(path: Path, var_name: str, fallback: Any) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
        marker = f"window.{var_name}"
        idx = text.find(marker)
        if idx < 0:
            return fallback
        eq = text.find("=", idx)
        if eq < 0:
            return fallback
        rest = text[eq + 1 :].lstrip()
        dec = json.JSONDecoder()
        val, _ = dec.raw_decode(rest)
        return val
    except Exception as exc:
        log.warning("Failed parsing %s (%s): %s", path.name, var_name, exc)
        return fallback


def fmt_price(val: Optional[float], currency: str = "") -> str:
    if val is None or not math.isfinite(val):
        return "—"
    sym = {"USD": "$", "EUR": "€", "GBP": "£", "GBp": "p ", "JPY": "¥", "HKD": "HK$", "INR": "₹", "AUD": "A$", "KRW": "₩", "CHF": "CHF "}.get(currency or "", "")
    if abs(val) >= 1000:
        num = f"{val:,.2f}"
    elif abs(val) >= 10:
        num = f"{val:,.2f}"
    else:
        num = f"{val:,.3f}".rstrip("0").rstrip(".")
    if sym == "p ":
        return f"{num}p"
    return f"{sym}{num}" if sym else num


def fmt_pct(val: Optional[float]) -> str:
    if val is None or not math.isfinite(val):
        return "—"
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.2f}%"


def fmt_mcap(val: Optional[float], currency: str = "USD") -> str:
    if not val or not math.isfinite(val) or val <= 0:
        return "—"
    sym = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "HKD": "HK$", "INR": "₹", "AUD": "A$", "KRW": "₩", "CHF": "CHF "}.get(currency or "USD", "$")
    if val >= 1e12:
        return f"{sym}{val / 1e12:.2f}T"
    if val >= 1e9:
        return f"{sym}{val / 1e9:.1f}B"
    if val >= 1e6:
        return f"{sym}{val / 1e6:.0f}M"
    return f"{sym}{val:,.0f}"


def pct_class(val: Optional[float]) -> str:
    if val is None or not math.isfinite(val):
        return ""
    if val > 0.005:
        return "is-up"
    if val < -0.005:
        return "is-down"
    return ""


def render_sparkline_svg(points: list[float], width: int = 340, height: int = 84) -> str:
    clean = [float(p) for p in points if p is not None and math.isfinite(p)]
    if len(clean) < 2:
        return ""
    lo = min(clean)
    hi = max(clean)
    span = (hi - lo) or 1.0
    pad_x = 4
    pad_y = 6
    w = width - pad_x * 2
    h = height - pad_y * 2
    coords = []
    n = len(clean)
    for i, v in enumerate(clean):
        x = pad_x + (w * i / (n - 1))
        y = pad_y + h - ((v - lo) / span) * h
        coords.append((x, y))
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    area = f"{coords[0][0]:.1f},{height - pad_y:.1f} " + poly + f" {coords[-1][0]:.1f},{height - pad_y:.1f}"
    up = clean[-1] >= clean[0]
    stroke = "#15803d" if up else "#b91c1c"
    fill = "rgba(21,128,61,0.12)" if up else "rgba(185,28,28,0.11)"
    lx, ly = coords[-1]
    return (
        f'<svg class="seo-spark" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Price trend chart">'
        f'<polygon points="{area}" fill="{fill}" />'
        f'<polyline points="{poly}" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.2" fill="{stroke}" />'
        f"</svg>"
    )


def fetch_arc_articles(symbol: Optional[str] = None, force: bool = False) -> list[dict[str, Any]]:
    if symbol:
        url = f"http://127.0.0.1:{ARC_PORT}/articles.json?symbol={quote(symbol)}&limit=40"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TraderNews-SEO/1.0"})
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                items = data.get("articles") or []
                if isinstance(items, list):
                    return items
        except Exception:
            pass
    now_t = time.time()
    with _ARTICLES_LOCK:
        if not force and (now_t - _ARTICLES_CACHE["ts"]) < 60 and _ARTICLES_CACHE["items"]:
            all_items = _ARTICLES_CACHE["items"]
        else:
            all_items = None
    if all_items is None:
        url = f"http://127.0.0.1:{ARC_PORT}/articles.json?limit=600"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TraderNews-SEO/1.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                items = data.get("articles") or []
                if isinstance(items, list):
                    with _ARTICLES_LOCK:
                        _ARTICLES_CACHE["ts"] = now_t
                        _ARTICLES_CACHE["items"] = items
                    all_items = items
        except Exception as exc:
            log.debug("articles.json loopback fetch skipped: %s", exc)
    if all_items is None:
        with _ARTICLES_LOCK:
            all_items = list(_ARTICLES_CACHE["items"])
    if symbol:
        su = symbol.upper()
        base = su.split(".")[0]
        return [a for a in all_items if su in [str(s).upper() for s in (a.get("symbols") or [])] or base in [str(s).upper() for s in (a.get("symbols") or [])]]
    return all_items


def submit_indexnow(urls: list[str]) -> bool:
    clean = []
    seen = set()
    for u in urls:
        if not u:
            continue
        full = u if u.startswith("http") else f"{SITE_URL}/{u.lstrip('/')}"
        if full not in seen:
            seen.add(full)
            clean.append(full)
    if not clean:
        return False
    host = urlparse(SITE_URL).netloc
    if not host or "localhost" in host or "127.0.0.1" in host:
        return False
    payload = json.dumps({
        "host": host,
        "key": INDEXNOW_KEY,
        "keyLocation": f"{SITE_URL}{INDEXNOW_PATH}",
        "urlList": clean[:500],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "TraderNews-IndexNow/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            log.info("IndexNow submitted %d URLs (HTTP %s)", len(clean), resp.status)
            return 200 <= resp.status < 300
    except Exception as exc:
        log.warning("IndexNow submission skipped/failed: %s", exc)
        return False


def render_faq_card_and_ld(qa_pairs: list[tuple[str, str]]) -> tuple[str, dict[str, Any]]:
    clean = [(q.strip(), a.strip()) for q, a in qa_pairs if q and a]
    if not clean:
        return "", {}
    rows = "".join(
        f'<div class="seo-faq-item"><dt class="seo-faq-q">{esc(q)}</dt><dd class="seo-faq-a">{esc(a)}</dd></div>'
        for q, a in clean
    )
    card = f'<div class="seo-card"><h2>Quick Answers</h2><dl class="seo-faq">{rows}</dl></div>'
    ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in clean
        ],
    }
    return card, ld


def _seo_css() -> str:
    return """
:root {
  --seo-bg: #f6f6ef;
  --seo-card: #ffffff;
  --seo-border: #e4e1d6;
  --seo-ink: #1a1a18;
  --seo-muted: #5d5b52;
  --seo-accent: #1d5c38;
  --seo-accent-bg: #eaf5ee;
  --seo-up: #15803d;
  --seo-up-bg: #ecfdf5;
  --seo-down: #b91c1c;
  --seo-down-bg: #fef2f2;
  --seo-pill-bg: #f0eee5;
}
html[data-theme="dark"] {
  --seo-bg: #111318;
  --seo-card: #181c24;
  --seo-border: #282e3b;
  --seo-ink: #eceff4;
  --seo-muted: #98a2b3;
  --seo-accent: #4ade80;
  --seo-accent-bg: #12291f;
  --seo-up: #4ade80;
  --seo-up-bg: #102a1d;
  --seo-down: #f87171;
  --seo-down-bg: #2f1417;
  --seo-pill-bg: #202532;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--seo-bg);
  color: var(--seo-ink);
  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
a { color: var(--seo-accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.seo-nav {
  background: var(--seo-card);
  border-bottom: 1px solid var(--seo-border);
  position: sticky;
  top: 0;
  z-index: 20;
}
.seo-nav-in {
  max-width: 1100px;
  margin: 0 auto;
  padding: 11px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.seo-brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font-weight: 700;
  font-size: 16px;
  color: var(--seo-ink);
  text-decoration: none !important;
}
.seo-brand img { width: 24px; height: 24px; border-radius: 6px; }
.seo-nav-links {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 13.5px;
  font-weight: 500;
}
.seo-nav-links a { color: var(--seo-muted); }
.seo-nav-links a:hover, .seo-nav-links a.is-cur { color: var(--seo-ink); }
.seo-cta-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  background: var(--seo-accent);
  color: #fff !important;
  font-weight: 600;
  font-size: 13px;
  text-decoration: none !important;
}
html[data-theme="dark"] .seo-cta-btn { color: #0a1810 !important; }
.seo-cta-btn:hover { opacity: 0.92; }
.seo-wrap { max-width: 1100px; margin: 0 auto; padding: 22px 18px 48px; }
.seo-crumb { font-size: 12.5px; color: var(--seo-muted); margin-bottom: 14px; display: flex; gap: 6px; flex-wrap: wrap; }
.seo-crumb a { color: var(--seo-muted); }
.seo-hero {
  background: var(--seo-card);
  border: 1px solid var(--seo-border);
  border-radius: 14px;
  padding: 22px 24px;
  margin-bottom: 18px;
}
.seo-hero-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  flex-wrap: wrap;
}
.seo-h1 { margin: 0; font-size: 26px; line-height: 1.2; letter-spacing: -0.02em; }
.seo-ticker-tag {
  display: inline-block;
  margin-left: 8px;
  padding: 3px 9px;
  border-radius: 7px;
  font-size: 14px;
  font-weight: 700;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  background: var(--seo-pill-bg);
  color: var(--seo-ink);
  vertical-align: middle;
}
.seo-price-row { display: flex; align-items: baseline; gap: 10px; margin-top: 10px; flex-wrap: wrap; }
.seo-price { font-size: 28px; font-weight: 700; font-variant-numeric: tabular-nums; }
.seo-pct {
  display: inline-flex;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: var(--seo-pill-bg);
  color: var(--seo-muted);
}
.seo-pct.is-up { background: var(--seo-up-bg); color: var(--seo-up); }
.seo-pct.is-down { background: var(--seo-down-bg); color: var(--seo-down); }
.seo-sub { margin: 10px 0 0; font-size: 14.5px; color: var(--seo-muted); max-width: 760px; }
.seo-spark { display: block; max-width: 100%; height: auto; }
.seo-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; align-items: center; }
.seo-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  background: var(--seo-pill-bg);
  color: var(--seo-ink);
}
.seo-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
  margin-top: 16px;
}
.seo-stat {
  background: var(--seo-bg);
  border: 1px solid var(--seo-border);
  border-radius: 10px;
  padding: 10px 13px;
}
.seo-stat-k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--seo-muted); font-weight: 600; }
.seo-stat-v { font-size: 18px; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums; }
.seo-stat-v.is-up { color: var(--seo-up); }
.seo-stat-v.is-down { color: var(--seo-down); }
.seo-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 18px; align-items: start; }
@media (max-width: 840px) { .seo-grid { grid-template-columns: 1fr; } }
.seo-card {
  background: var(--seo-card);
  border: 1px solid var(--seo-border);
  border-radius: 13px;
  padding: 18px 20px;
  margin-bottom: 16px;
}
.seo-card h2 { margin: 0 0 12px; font-size: 16px; letter-spacing: -0.01em; }
.seo-table-wrap { overflow-x: auto; }
.seo-table { width: 100%; border-collapse: collapse; font-size: 13.5px; font-variant-numeric: tabular-nums; }
.seo-table th {
  text-align: left;
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--seo-muted);
  padding: 8px 10px;
  border-bottom: 1px solid var(--seo-border);
  white-space: nowrap;
}
.seo-table td { padding: 9px 10px; border-bottom: 1px solid var(--seo-border); vertical-align: middle; }
.seo-table tr:last-child td { border-bottom: none; }
.seo-num { text-align: right; white-space: nowrap; }
.seo-up { color: var(--seo-up); font-weight: 600; }
.seo-down { color: var(--seo-down); font-weight: 600; }
.seo-list { display: flex; flex-direction: column; gap: 10px; }
.seo-row-card {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  border: 1px solid var(--seo-border);
  border-radius: 10px;
  background: var(--seo-bg);
}
.seo-row-title { font-weight: 600; font-size: 14.5px; color: var(--seo-ink); }
.seo-row-meta { font-size: 12px; color: var(--seo-muted); margin-top: 4px; display: flex; gap: 8px; flex-wrap: wrap; }
.seo-hub-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(245px, 1fr));
  gap: 12px;
}
.seo-hub-card {
  display: block;
  padding: 14px 16px;
  border: 1px solid var(--seo-border);
  border-radius: 11px;
  background: var(--seo-card);
  color: var(--seo-ink);
  text-decoration: none !important;
}
.seo-hub-card:hover { border-color: var(--seo-accent); }
.seo-hub-name { font-weight: 700; font-size: 15px; display: flex; justify-content: space-between; gap: 8px; }
.seo-hub-meta { font-size: 12.5px; color: var(--seo-muted); margin-top: 5px; display: flex; justify-content: space-between; }
.seo-chip-list { display: flex; flex-wrap: wrap; gap: 7px; }
.seo-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid var(--seo-border);
  background: var(--seo-bg);
  font-size: 13px;
  color: var(--seo-ink);
  font-weight: 500;
}
.seo-chip:hover { border-color: var(--seo-accent); text-decoration: none; }
.seo-foot {
  margin-top: 32px;
  padding-top: 18px;
  border-top: 1px solid var(--seo-border);
  font-size: 12.5px;
  color: var(--seo-muted);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.seo-foot-links { display: flex; gap: 12px; flex-wrap: wrap; }
.seo-foot-links a { color: var(--seo-muted); }
.seo-faq { margin: 0; display: flex; flex-direction: column; gap: 11px; }
.seo-faq-item { padding-bottom: 10px; border-bottom: 1px solid var(--seo-border); }
.seo-faq-item:last-child { padding-bottom: 0; border-bottom: none; }
.seo-faq-q { font-weight: 600; font-size: 14px; color: var(--seo-ink); }
.seo-faq-a { margin: 3px 0 0; font-size: 13.5px; color: var(--seo-muted); }
.seo-share-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--seo-border);
}
.seo-share-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid var(--seo-border);
  background: var(--seo-bg);
  color: var(--seo-ink);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none !important;
  font-family: inherit;
}
.seo-share-btn:hover { border-color: var(--seo-accent); color: var(--seo-accent); }
.seo-share-btn.is-done { border-color: #16a34a; color: #16a34a; }
"""


def render_share_bar(share_url: str, tweet_text: str, markdown_summary: str) -> str:
    x_href = f"https://x.com/intent/tweet?text={quote(tweet_text)}&url={quote(share_url)}"
    return (
        '<div class="seo-share-bar">'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(markdown_summary)}">Copy brief (Markdown)</button>'
        f'<button type="button" class="seo-share-btn" data-copy-text="{esc(share_url)}">Copy link</button>'
        f'<a class="seo-share-btn" href="{esc(x_href)}" target="_blank" rel="noopener" data-no-ref="1">Share on X ↗</a>'
        '</div>'
    )


def render_layout(
    *,
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    json_ld: Optional[list[dict[str, Any]]] = None,
    noindex: bool = False,
    active_nav: str = "",
    rss_href: str = "/rss",
    og_image: Optional[str] = None,
) -> str:
    canonical = f"{SITE_URL}{canonical_path}"
    og_img_url = og_image if (og_image and og_image.startswith("http")) else f"{SITE_URL}{og_image or '/og/default.png'}"
    robots_meta = "noindex,follow" if noindex else "index,follow"
    ld_scripts = ""
    for obj in (json_ld or []):
        raw_ld = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
        ld_scripts += f'<script type="application/ld+json">{raw_ld}</script>'
    nav_items = [
        ("/", "Live Markets", "home"),
        ("/today", "Today", "today"),
        ("/this-week", "This Week", "this-week"),
        ("/indexes", "Indexes", "indexes"),
        ("/sectors", "Sectors", "sectors"),
        ("/movers", "Movers", "movers"),
        ("/mega-caps", "Mega-Caps", "megacaps"),
        ("/dividends", "Dividends", "dividends"),
        ("/value", "Value", "value"),
        ("/regions", "Regions", "regions"),
        ("/rss", "RSS", "rss"),
    ]
    nav_html = "".join(
        f'<a href="{href}" class="{"is-cur" if key == active_nav else ""}">{label}</a>'
        for href, label, key in nav_items
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="referrer" content="origin">
  <meta name="robots" content="{robots_meta}">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="alternate" type="application/rss+xml" title="Trader News RSS" href="{esc(rss_href)}">
  <link rel="shortcut icon" href="/trader-chart.svg">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(og_img_url)}?v=2">
  <meta property="og:image:type" content="image/png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{esc(title)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(og_img_url)}?v=2">
  <meta name="twitter:image:alt" content="{esc(title)}">
  <script>try{{if(localStorage.getItem('trader-news.theme.v1')==='dark')document.documentElement.setAttribute('data-theme','dark');}}catch(_){{}}</script>
  <style>{_seo_css()}</style>
  {ld_scripts}
  <script defer src="/pulse.js"></script>
</head>
<body>
  <header class="seo-nav">
    <div class="seo-nav-in">
      <a class="seo-brand" href="/"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect width="24" height="24" rx="6" fill="#1d5c38"/><path d="M5 16l4.5-4.5 3 3L19 8" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="19" cy="8" r="2" fill="#4ade80"/></svg>{SITE_NAME}</a>
      <nav class="seo-nav-links" aria-label="Primary">{nav_html}<a class="seo-cta-btn" href="/submit">+ Submit Link</a></nav>
    </div>
  </header>
  <main class="seo-wrap">
    {body_html}
    <footer class="seo-foot">
      <div><strong>{SITE_NAME}</strong> — Live global market indexes, company stock news, macro &amp; podcasts.</div>
      <div class="seo-foot-links">
        <a href="/">Home</a>
        <a href="/today">Today</a>
        <a href="/archive">Archive</a>
        <a href="/2027">2027 Hub</a>
        <a href="/2026">2026 in Review</a>
        <a href="/this-week">This Week</a>
        <a href="/indexes">Indexes</a>
        <a href="/sectors">Sectors</a>
        <a href="/movers">Movers</a>
        <a href="/mega-caps">Mega-Caps</a>
        <a href="/dividends">Dividends</a>
        <a href="/value">Value</a>
        <a href="/regions">Regions</a>
        <a href="/stocks">Stocks</a>
        <a href="/sources">Sources</a>
        <a href="/rss">RSS</a>
        <a href="/subscribe">Subscribe</a>
        <a href="/submit">Submit</a>
        <a href="/advertise">Advertise</a>
        <a href="https://venturenews.fyi">Venture News</a>
        <a href="https://mlnews.fyi">ML News</a>
        <a href="https://f1news.fyi">F1 News</a>
        <a href="https://allthenews.fyi/terms">Terms</a>
        <a href="https://allthenews.fyi/privacy">Privacy</a>
        <a href="https://allthenews.fyi/terms#copyright">Copyright</a>
        <a href="mailto:hi@allthenews.fyi">hi@allthenews.fyi</a>
      </div>
    </footer>
  </main>
  <script>document.addEventListener('click',function(e){{var b=e.target&&e.target.closest?e.target.closest('[data-copy-text]'):null;if(!b)return;var txt=b.getAttribute('data-copy-text')||'';var orig=b.textContent;var done=function(){{b.classList.add('is-done');b.textContent='Copied ✓';setTimeout(function(){{b.classList.remove('is-done');b.textContent=orig;}},1800);}};if(navigator.clipboard&&navigator.clipboard.writeText){{navigator.clipboard.writeText(txt).then(done).catch(function(){{}});}}}});</script>
</body>
</html>"""


TN_NATIVE_CSS = """
  *, *::before, *::after { box-sizing: border-box; }
  html, body { max-width: 100%; overflow-x: clip; }
  .tn-native-body { background: #f7f6f2; color: #14161a; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; -webkit-font-smoothing: antialiased; }
  .tn-topbar { position: sticky; top: 0; z-index: 60; width: 100%; background: #ffffff; border-bottom: 1px solid #e5e2d8; box-shadow: 0 1px 2px rgba(20,24,20,0.03); }
  .tn-topbar-in { max-width: 1380px; width: 100%; margin: 0 auto; padding: 9px 22px; display: flex; align-items: center; justify-content: space-between; gap: 14px; }
  .tn-topbar-left { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .tn-brand { display: inline-flex; align-items: center; gap: 8px; text-decoration: none; color: #14161a; font-weight: 800; font-size: 17.5px; letter-spacing: -0.025em; white-space: nowrap; margin-right: 4px; }
  .tn-brand img { width: 25px; height: 25px; border-radius: 6px; border: 1px solid #dcd9ce; background: #fff; }
  .tn-theme-btn { width: 32px; height: 32px; border-radius: 8px; border: 1px solid #e2dfd5; background: #ffffff; color: #3f434a; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex-shrink: 0; }
  .tn-theme-btn:hover { background: #f3f1ea; color: #14161a; }
  .tn-nav { display: inline-flex; align-items: center; gap: 4px; }
  .tn-nav a { display: inline-flex; align-items: center; gap: 6px; height: 32px; padding: 0 11px; border-radius: 8px; border: 1px solid transparent; font-weight: 600; font-size: 13px; color: #545963; text-decoration: none; white-space: nowrap; transition: background-color 120ms ease, color 120ms ease; }
  .tn-nav a:hover { background: #f2f0e8; color: #14161a; text-decoration: none; }
  .tn-nav a.is-active { background: #f2f0e8; border-color: #dfdcd0; color: #14161a; }
  .tn-nav a.is-submit { margin-left: 2px; border-color: #dbd7cb; background: #ffffff; color: #14161a; }
  .tn-nav a.is-submit:hover { border-color: #15803d; background: #eef8f1; color: #14532d; }
  .tn-topbar-right { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; }
  .tn-sister { display: inline-flex; align-items: center; gap: 4px; height: 32px; padding: 0 11px; border-radius: 8px; font-weight: 600; font-size: 12.5px; line-height: 1; text-decoration: none; white-space: nowrap; }
  .tn-sister.is-vn { background: #eef2ff; border: 1px solid #c7d2fe; color: #3730a3; }
  .tn-sister.is-ml { background: #f3eefa; border: 1px solid #d8cbf6; color: #6d28d9; }
  .tn-sister.is-f1 { background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; }
  .tn-login-btn { display: inline-flex; align-items: center; height: 32px; padding: 0 13px; border-radius: 8px; background: #1e2026; color: #ffffff; font-weight: 600; font-size: 13px; text-decoration: none; white-space: nowrap; }
  .tn-login-btn:hover { background: #303440; text-decoration: none; }

  .tn-wrap { max-width: 1280px; margin: 0 auto; padding: 22px 24px 60px; }
  .tn-crumb { display: flex; align-items: center; gap: 6px; font-size: 13px; color: #696d76; margin: 0 0 12px; }
  .tn-crumb a { color: #696d76; text-decoration: none; }
  .tn-crumb a:hover { color: #15803d; text-decoration: underline; }

  .tn-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin: 0 0 26px; padding-bottom: 18px; border-bottom: 1px solid #e5e2d8; }
  .tn-title { margin: 0; font-size: 26px; font-weight: 800; letter-spacing: -0.025em; color: #14161a; line-height: 1.2; }
  .tn-sub { margin: 6px 0 0; font-size: 15px; color: #545963; line-height: 1.5; }
  .tn-sub strong { color: #14161a; font-weight: 700; }
  .tn-head-nav { display: inline-flex; align-items: center; gap: 7px; flex-wrap: wrap; }
  .tn-pill-link { display: inline-flex; align-items: center; gap: 5px; height: 34px; padding: 0 12px; border-radius: 8px; border: 1px solid #dfdcd0; background: #ffffff; color: #363a42; font-size: 13.5px; font-weight: 600; text-decoration: none; white-space: nowrap; }
  .tn-pill-link:hover { border-color: #15803d; color: #14532d; background: #eef8f1; text-decoration: none; }
  .tn-pill-link.is-active { background: #14161a; border-color: #14161a; color: #ffffff; }

  /* Clear standalone page sections with generous vertical separation */
  .tn-section { margin: 0 0 38px; }
  .tn-section:last-of-type { margin-bottom: 0; }
  .tn-sec-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin: 0 0 12px; }
  .tn-sec-h2 { margin: 0; font-size: 19px; font-weight: 800; letter-spacing: -0.02em; color: #14161a; display: inline-flex; align-items: center; gap: 8px; }
  .tn-sec-controls { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; }

  .tn-split { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1.15fr); gap: 20px; align-items: start; margin-bottom: 24px; }
  .tn-panel { background: #ffffff; border: 1px solid #e5e2d8; border-radius: 13px; box-shadow: 0 1px 2px rgba(20,24,20,0.025); overflow: hidden; min-width: 0; }
  .tn-panel-head { padding: 12px 16px; background: #faf9f5; border-bottom: 1px solid #ece9df; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .tn-panel-title { display: inline-flex; align-items: center; gap: 7px; font-size: 15.5px; font-weight: 750; color: #14161a; margin: 0; letter-spacing: -0.01em; }
  .tn-cnt { font: 600 13px ui-monospace, SFMono-Regular, Menlo, monospace; color: #757982; }

  .tn-seg { display: inline-flex; align-items: center; gap: 2px; padding: 3px; background: #f2f0e8; border: 1px solid #e5e2d8; border-radius: 9px; max-width: 100%; overflow-x: auto; scrollbar-width: none; }
  .tn-seg::-webkit-scrollbar { display: none; }
  .tn-seg-btn { appearance: none; border: 0; background: transparent; color: #545963; font-family: inherit; font-weight: 600; font-size: 13px; line-height: 1; padding: 7px 12px; border-radius: 6px; cursor: pointer; white-space: nowrap; display: inline-flex; align-items: center; gap: 5px; }
  .tn-seg-btn:hover { color: #14161a; }
  .tn-seg-btn.is-active { background: #ffffff; color: #14161a; box-shadow: 0 1px 2px rgba(20,24,20,0.08); }
  .tn-view-toggle { display: inline-flex; align-items: center; gap: 2px; padding: 3px; background: #f2f0e8; border: 1px solid #e5e2d8; border-radius: 9px; }
  .tn-vbtn { appearance: none; border: 0; background: transparent; color: #545963; font-family: inherit; font-weight: 600; font-size: 13px; height: 28px; padding: 0 10px; border-radius: 6px; cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
  .tn-vbtn.is-active { background: #14161a; color: #ffffff; }

  /* Root-Homepage Feed List (larger readable titles & generous breathing room) */
  .tn-feed-row { padding: 16px 18px; border-bottom: 1px solid #f0ede4; display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; transition: background-color 110ms ease; }
  .tn-feed-row:last-child { border-bottom: 0; }
  .tn-feed-row:hover { background: #fcfbf8; }
  .tn-feed-main { min-width: 0; flex: 1; }
  .tn-feed-title { display: block; font-size: 18.5px; font-weight: 500; line-height: 1.32; letter-spacing: -0.012em; color: #14161a; text-decoration: none; }
  .tn-feed-title:hover { color: #15803d; text-decoration: none; }
  .tn-feed-meta { margin-top: 8px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; color: #696d76; }
  .tn-feed-dom { display: inline-flex; align-items: center; gap: 6px; color: #696d76; text-decoration: none; }
  .tn-feed-dom:hover { color: #14161a; text-decoration: underline; }
  .tn-feed-dom img { width: 15px; height: 15px; border-radius: 3px; object-fit: contain; }
  .tn-feed-cmt { display: inline-flex; align-items: center; gap: 4px; color: #7b808a; text-decoration: none; }
  .tn-feed-cmt:hover { color: #14161a; }
  .tn-tag-pill { display: inline-flex; align-items: center; height: 23px; padding: 0 8px; border-radius: 5px; background: #f4f2ec; border: 1px solid #e7e4da; color: #545963; font-size: 12px; font-weight: 500; }
  .tn-feed-right { display: inline-flex; align-items: center; gap: 9px; flex-shrink: 0; margin-top: 2px; }
  .tn-cat-badge { display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 5px; font-size: 11px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap; }
  .tn-cat-badge.is-macro { background: #fef6e0; color: #92590a; border: 1px solid #f4dea2; }
  .tn-cat-badge.is-opinion { background: #eef1fc; color: #273287; border: 1px solid #cfd6f2; }
  .tn-cat-badge.is-technical { background: #e6f7f2; color: #0f766e; border: 1px solid #bceee0; }
  .tn-cat-badge.is-company { background: #ecfdf5; color: #166534; border: 1px solid #c6f0d6; }
  .tn-cat-badge.is-podcast { background: #f3eefa; color: #6d28d9; border: 1px solid #ddd6fe; }
  .tn-feed-age { font-size: 12.5px; color: #7b808a; white-space: nowrap; }

  /* Root-Homepage Global Indexes Chart Grid + List View */
  .tn-idx-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; padding: 14px; }
  .tn-idx-card { display: flex; flex-direction: column; justify-content: space-between; padding: 13px 14px; border-radius: 11px; border: 1px solid #e6e3da; background: #faf9f5; text-decoration: none; color: inherit; transition: border-color 120ms ease, transform 120ms ease; min-width: 0; }
  .tn-idx-card.is-up { background: #f3faf5; border-color: #d3ead8; }
  .tn-idx-card.is-down { background: #fdf5f4; border-color: #f1dad7; }
  .tn-idx-card:hover { border-color: #9aa0aa; transform: translateY(-1px); text-decoration: none; }
  .tn-idx-top { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; }
  .tn-idx-name { font-weight: 700; font-size: 15px; color: #14161a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tn-idx-reg { font-size: 12px; color: #757982; flex-shrink: 0; }
  .tn-idx-meta { font-size: 12.5px; color: #757982; margin-top: 2px; }
  .tn-idx-spark { margin: 8px 0 8px; width: 100%; height: 48px; display: block; overflow: hidden; }
  .tn-idx-spark svg { width: 100%; height: 100%; display: block; }
  .tn-idx-foot { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; margin-top: 2px; }
  .tn-idx-px { font: 700 14.5px ui-monospace, SFMono-Regular, Menlo, monospace; color: #14161a; }
  .tn-pct { font: 700 14.5px ui-monospace, SFMono-Regular, Menlo, monospace; white-space: nowrap; }
  .tn-pct.is-up { color: #15803d; }
  .tn-pct.is-down { color: #b91c1c; }

  .tn-list-rows { display: flex; flex-direction: column; }
  .tn-idx-list-row { display: grid; grid-template-columns: minmax(0, 1.4fr) 110px minmax(100px, auto) minmax(80px, auto); align-items: center; gap: 14px; padding: 12px 18px; border-bottom: 1px solid #f0ede4; text-decoration: none; color: inherit; }
  .tn-idx-list-row:last-child { border-bottom: 0; }
  .tn-idx-list-row:hover { background: #faf9f5; text-decoration: none; }

  /* Sector Chip Strip */
  .tn-sec-strip { padding: 12px 16px; border-top: 1px solid #ece9df; background: #faf9f5; display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
  .tn-sec-strip-lbl { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #696d76; margin-right: 4px; }
  .tn-sec-chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px; border-radius: 7px; border: 1px solid #e5e2d8; background: #ffffff; font-size: 13px; font-weight: 600; color: #24272e; text-decoration: none; }
  .tn-sec-chip:hover { border-color: #15803d; background: #eef8f1; text-decoration: none; }
  .tn-sec-chip .tn-pct { font-size: 13px; }

  /* Top Movers Company Chart Cards (roomy 2-column grid + larger readable typography) */
  .tn-movers-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; padding: 16px; align-items: start; }
  .tn-co-card { display: flex; flex-direction: column; border-radius: 12px; border: 1px solid #e5e2d8; background: #ffffff; overflow: hidden; transition: border-color 120ms ease, box-shadow 120ms ease; min-width: 0; }
  .tn-co-card:hover { border-color: #c9c5b8; box-shadow: 0 4px 16px rgba(20,24,20,0.05); }
  .tn-co-top { padding: 15px 16px 10px; display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
  .tn-co-head { min-width: 0; flex: 1; }
  .tn-co-title-row { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .tn-ticker { display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 6px; background: #f2f0e8; border: 1px solid #e2dfd5; font: 700 13px ui-monospace, SFMono-Regular, Menlo, monospace; color: #14161a; flex-shrink: 0; text-decoration: none; }
  .tn-co-name { font-weight: 700; font-size: 16.5px; color: #14161a; text-decoration: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tn-co-name:hover { color: #15803d; text-decoration: none; }
  .tn-co-badges { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; margin-top: 6px; font-size: 12.5px; color: #696d76; }
  .tn-sec-badge { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 5px; font-size: 12px; font-weight: 600; text-decoration: none; }
  .tn-co-price-col { text-align: right; flex-shrink: 0; }
  .tn-co-px { font: 700 15.5px ui-monospace, SFMono-Regular, Menlo, monospace; color: #14161a; }
  .tn-co-chart-box { margin: 0 16px; padding: 8px 10px; border-radius: 9px; background: #faf9f5; border: 1px solid #eeebe1; }
  .tn-co-chart-box.is-up { background: #f3faf5; border-color: #d8edd9; }
  .tn-co-chart-box.is-down { background: #fdf5f4; border-color: #f3dedb; }
  .tn-co-chart-box svg { display: block; width: 100%; height: 58px; }
  .tn-co-desc { margin: 11px 16px 14px; font-size: 14.5px; color: #363a42; line-height: 1.5; }
  .tn-co-news { border-top: 1px solid #eeebe1; background: #faf9f5; padding: 11px 16px 13px; display: flex; flex-direction: column; gap: 9px; }
  .tn-co-news-lbl { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #696d76; }
  .tn-co-news-link { font-size: 14px; font-weight: 500; color: #14161a; text-decoration: none; line-height: 1.4; display: block; }
  .tn-co-news-link:hover { color: #15803d; text-decoration: underline; }
  .tn-co-news-meta { font-size: 12px; color: #757982; margin-top: 2px; display: block; }

  /* Movers List View */
  .tn-co-list-row { padding: 15px 18px; border-bottom: 1px solid #f0ede4; display: flex; flex-direction: column; gap: 8px; }
  .tn-co-list-row:last-child { border-bottom: 0; }
  .tn-co-list-row:hover { background: #fcfbf8; }
  .tn-co-list-main { display: grid; grid-template-columns: minmax(0, 1.8fr) 120px minmax(100px, auto) minmax(82px, auto); align-items: center; gap: 14px; }
  .tn-co-list-desc { font-size: 13.5px; color: #474c56; margin-top: 4px; line-height: 1.45; }
  .tn-co-list-news { display: flex; flex-wrap: wrap; gap: 7px; padding-top: 2px; }
  .tn-co-news-pill { display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px; border-radius: 7px; background: #f4f2ec; border: 1px solid #e5e2d8; font-size: 13px; color: #24272e; text-decoration: none; max-width: 100%; }
  .tn-co-news-pill:hover { border-color: #15803d; color: #14532d; background: #eef8f1; text-decoration: none; }
  .tn-co-news-pill span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 440px; }

  .tn-foot { max-width: 1280px; margin: 28px auto 0; padding: 18px 24px 36px; border-top: 1px solid #e5e2d8; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px; font-size: 13px; color: #696d76; }
  .tn-foot a { color: #545963; text-decoration: none; }
  .tn-foot a:hover { color: #15803d; text-decoration: underline; }

  /* Dark mode */
  html[data-theme="dark"] .tn-native-body { background: #101214; color: #f0f1f4; }
  html[data-theme="dark"] .tn-topbar { background: #16181c; border-bottom-color: #262930; }
  html[data-theme="dark"] .tn-brand, html[data-theme="dark"] .tn-title, html[data-theme="dark"] .tn-sec-h2, html[data-theme="dark"] .tn-panel-title, html[data-theme="dark"] .tn-feed-title, html[data-theme="dark"] .tn-idx-name, html[data-theme="dark"] .tn-idx-px, html[data-theme="dark"] .tn-co-name, html[data-theme="dark"] .tn-co-px, html[data-theme="dark"] .tn-co-news-link, html[data-theme="dark"] .tn-sub strong { color: #f0f1f4; }
  html[data-theme="dark"] .tn-panel, html[data-theme="dark"] .tn-co-card { background: #16181c; border-color: #262930; }
  html[data-theme="dark"] .tn-panel-head, html[data-theme="dark"] .tn-sec-strip, html[data-theme="dark"] .tn-co-news, html[data-theme="dark"] .tn-seg, html[data-theme="dark"] .tn-view-toggle { background: #1c1f25; border-color: #262930; }
  html[data-theme="dark"] .tn-head { border-bottom-color: #262930; }
  html[data-theme="dark"] .tn-theme-btn, html[data-theme="dark"] .tn-pill-link, html[data-theme="dark"] .tn-nav a.is-submit, html[data-theme="dark"] .tn-sec-chip, html[data-theme="dark"] .tn-ticker, html[data-theme="dark"] .tn-tag-pill, html[data-theme="dark"] .tn-co-news-pill { background: #1e2128; border-color: #2c303a; color: #d5d8e0; }
  html[data-theme="dark"] .tn-seg-btn.is-active { background: #292d36; color: #f0f1f4; }
  html[data-theme="dark"] .tn-feed-row, html[data-theme="dark"] .tn-idx-list-row, html[data-theme="dark"] .tn-co-list-row, html[data-theme="dark"] .tn-foot { border-color: #24272f; }
  html[data-theme="dark"] .tn-feed-row:hover, html[data-theme="dark"] .tn-idx-list-row:hover, html[data-theme="dark"] .tn-co-list-row:hover { background: #1b1e24; }
  html[data-theme="dark"] .tn-idx-card.is-up, html[data-theme="dark"] .tn-co-chart-box.is-up { background: rgba(21,128,61,0.12); border-color: rgba(34,197,94,0.28); }
  html[data-theme="dark"] .tn-idx-card.is-down, html[data-theme="dark"] .tn-co-chart-box.is-down { background: rgba(185,28,28,0.12); border-color: rgba(239,68,68,0.28); }
  html[data-theme="dark"] .tn-co-desc, html[data-theme="dark"] .tn-co-list-desc { color: #c4c9d4; }

  @media (max-width: 1120px) {
    .tn-split { grid-template-columns: minmax(0, 1fr); }
    .tn-idx-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  }
  @media (max-width: 820px) {
    .tn-movers-grid { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 720px) {
    .tn-topbar-in { padding: 7px 12px; gap: 8px; justify-content: flex-start; overflow-x: auto; scrollbar-width: none; }
    .tn-topbar-in::-webkit-scrollbar { display: none; }
    .tn-topbar-left { flex-shrink: 0; }
    .tn-brand { font-size: 15px; }
    .tn-brand img { width: 22px; height: 22px; }
    .tn-nav a, .tn-sister, .tn-login-btn { height: 28px; padding: 0 9px; font-size: 12px; }
    .tn-wrap { padding: 14px 12px 40px; }
    .tn-title { font-size: 21px; }
    .tn-sec-h2 { font-size: 17px; }
    .tn-idx-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 10px; gap: 8px; }
    .tn-movers-grid { padding: 10px; gap: 12px; }
    .tn-co-list-main { grid-template-columns: minmax(0, 1fr) auto; }
    .tn-co-list-spark, .tn-co-list-px { display: none; }
    .tn-idx-list-row { grid-template-columns: minmax(0, 1fr) auto auto; }
    .tn-idx-list-spark { display: none; }
  }
"""


def render_tn_native_layout(
    *,
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    json_ld: Optional[list[dict[str, Any]]] = None,
    noindex: bool = False,
    og_image: Optional[str] = None,
    active_nav: str = "",
) -> str:
    canonical = f"{SITE_URL}{canonical_path}"
    og_img_url = og_image if (og_image and og_image.startswith("http")) else f"{SITE_URL}{og_image or '/og/default.png'}"
    robots_meta = "noindex,follow" if noindex else "index,follow"
    ld_scripts = "".join(
        f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")}</script>'
        for obj in (json_ld or [])
    )
    home_cls = ' class="is-active" aria-current="page"' if active_nav == "home" else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="referrer" content="origin">
  <meta name="robots" content="{robots_meta}">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="alternate" type="application/rss+xml" title="Trader News RSS" href="/rss">
  <link rel="shortcut icon" href="/trader-chart.svg">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(og_img_url)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(og_img_url)}">
  <script>try{{if(localStorage.getItem('trader-news.theme.v1')==='dark')document.documentElement.setAttribute('data-theme','dark');}}catch(_){{}}</script>
  {ld_scripts}
  <style>{TN_NATIVE_CSS}</style>
  <script defer src="/pulse.js"></script>
</head>
<body class="tn-native-body">
  <header class="tn-topbar">
    <div class="tn-topbar-in">
      <div class="tn-topbar-left">
        <a class="tn-brand" href="/"><img src="/trader-chart.svg" alt=""><span>Trader News</span></a>
        <button id="tn-theme-toggle" class="tn-theme-btn" type="button" aria-label="Toggle dark mode"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg></button>
        <nav class="tn-nav" aria-label="Primary navigation">
          <a href="/"{home_cls}><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg><span>Home</span></a>
          <a href="/chat"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg><span>Chat</span></a>
          <a href="/submit" class="is-submit"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="M12 5v14"/></svg><span>Submit</span></a>
        </nav>
      </div>
      <div class="tn-topbar-right">
        <a class="tn-sister is-vn" href="https://venturenews.fyi" target="_blank" rel="noopener"><span>Venture News</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a>
        <a class="tn-sister is-ml" href="https://mlnews.fyi" target="_blank" rel="noopener"><span>ML News</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a>
        <a class="tn-sister is-f1" href="https://f1news.fyi" target="_blank" rel="noopener"><span>F1 News</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg></a>
        <a class="tn-login-btn" href="/login">Sign in</a>
      </div>
    </div>
  </header>
  <main class="tn-wrap">
    {body_html}
  </main>
  <footer class="tn-foot">
    <div><a href="/">Trader News</a> · Operated by Odd Solutions Ltd · <a href="mailto:hi@allthenews.fyi">hi@allthenews.fyi</a></div>
    <div style="display:flex;gap:14px;flex-wrap:wrap">
      <a href="/">Home</a>
      <a href="/today">Today</a>
      <a href="/archive">Archive</a>
      <a href="/this-week">This Week</a>
      <a href="/indexes">Indexes</a>
      <a href="/sectors">Sectors</a>
      <a href="/movers">Movers</a>
      <a href="/sources">Sources</a>
      <a href="/rss">RSS</a>
      <a href="https://allthenews.fyi/terms">Terms</a>
      <a href="https://allthenews.fyi/privacy">Privacy</a>
      <a href="https://allthenews.fyi/terms#copyright">Copyright</a>
    </div>
  </footer>
  <script>(function(){{var b=document.getElementById('tn-theme-toggle');if(!b)return;var sun='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>';var moon='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>';var sync=function(){{b.innerHTML=document.documentElement.getAttribute('data-theme')==='dark'?sun:moon;}};sync();b.addEventListener('click',function(){{var d=document.documentElement.getAttribute('data-theme')==='dark';if(d){{document.documentElement.removeAttribute('data-theme');try{{localStorage.setItem('trader-news.theme.v1','light');}}catch(_){{}}}}else{{document.documentElement.setAttribute('data-theme','dark');try{{localStorage.setItem('trader-news.theme.v1','dark');}}catch(_){{}}}}sync();}});}})();</script>
</body>
</html>"""


class TraderSEO:
    def __init__(self, connect_fn: Callable[[], sqlite3.Connection]):
        self.connect = connect_fn
        self.markets: list[dict[str, Any]] = _parse_js_assignment(ROOT / "static/market-data.js", "FINANCE_MARKETS", [])
        self.profiles: dict[str, dict[str, Any]] = _parse_js_assignment(ROOT / "static/company-profiles.js", "FINANCE_COMPANY_PROFILES", {})
        self.sectors: list[dict[str, Any]] = _parse_js_assignment(ROOT / "static/company-sectors.js", "FINANCE_SECTORS", [])
        self.company_sectors: dict[str, dict[str, Any]] = _parse_js_assignment(ROOT / "static/company-sectors.js", "FINANCE_COMPANY_SECTORS", {})
        self.sector_by_key: dict[str, dict[str, Any]] = {
            str(s.get("key") or "").strip().lower(): s for s in self.sectors if s.get("key")
        }
        self.index_by_slug: dict[str, dict[str, Any]] = {}
        self.stock_by_sym: dict[str, dict[str, Any]] = {}

        for m in self.markets:
            slug = slugify(m.get("name") or m.get("key") or "")
            m_copy = dict(m)
            m_copy["slug"] = slug
            self.index_by_slug[slug] = m_copy
            # Also alias key (e.g. spx, ftse100, nikkei225)
            key_s = slugify(m.get("key") or "")
            if key_s and key_s not in self.index_by_slug:
                self.index_by_slug[key_s] = m_copy
            for pair in (m.get("constituents") or []):
                if not isinstance(pair, list) or len(pair) < 2:
                    continue
                sym = str(pair[0]).strip().upper()
                name = str(pair[1]).strip()
                if not sym:
                    continue
                if sym not in self.stock_by_sym:
                    self.stock_by_sym[sym] = {
                        "symbol": sym,
                        "name": name,
                        "markets": [],
                    }
                if m_copy["slug"] not in [x["slug"] for x in self.stock_by_sym[sym]["markets"]]:
                    self.stock_by_sym[sym]["markets"].append({
                        "slug": m_copy["slug"],
                        "name": m_copy["name"],
                        "region": m_copy.get("region", ""),
                        "symbol": m_copy.get("symbol", ""),
                    })

    def _canonical_markets(self) -> list[dict[str, Any]]:
        seen = set()
        out = []
        for m in self.markets:
            s = slugify(m.get("name") or m.get("key") or "")
            if s not in seen:
                seen.add(s)
                out.append(self.index_by_slug[s])
        return out

    def _load_quotes_and_funds(self, symbols: Optional[list[str]] = None) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        quotes: dict[str, dict[str, Any]] = {}
        funds: dict[str, dict[str, Any]] = {}
        with self.connect() as conn:
            if symbols:
                placeholders = ",".join("?" for _ in symbols)
                q_rows = conn.execute(f"SELECT * FROM latest_quotes WHERE symbol IN ({placeholders})", symbols).fetchall()
                f_rows = conn.execute(f"SELECT symbol, payload FROM fundamentals WHERE symbol IN ({placeholders})", symbols).fetchall()
            else:
                q_rows = conn.execute("SELECT * FROM latest_quotes").fetchall()
                f_rows = conn.execute("SELECT symbol, payload FROM fundamentals WHERE payload IS NOT NULL AND payload != ''").fetchall()
        for r in q_rows:
            d = dict(r)
            p = d.get("price")
            prev = d.get("previous_close")
            d["day_pct"] = ((p - prev) / prev * 100.0) if (p is not None and prev not in (None, 0)) else None
            quotes[d["symbol"]] = d
        for r in f_rows:
            try:
                funds[r["symbol"]] = json.loads(r["payload"]) if r["payload"] else {}
            except Exception:
                funds[r["symbol"]] = {}
        return quotes, funds

    def _load_daily_closes(self, symbol: str, limit: int = 260) -> list[tuple[int, float]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT ts, close FROM bars WHERE symbol = ? AND interval = '1d' AND close IS NOT NULL ORDER BY ts DESC LIMIT ?",
                (symbol, limit),
            ).fetchall()
        return [(int(r["ts"]), float(r["close"])) for r in reversed(rows)]

    def _load_sparklines_batch(self, symbols: list[str], interval: str = "1d", limit: int = 30) -> dict[str, list[float]]:
        """Batch-load recent close series for many symbols in one SQLite query."""
        uniq = list(dict.fromkeys(s for s in symbols if s))
        if not uniq:
            return {}
        out: dict[str, list[float]] = {s: [] for s in uniq}
        placeholders = ",".join("?" for _ in uniq)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT symbol, close FROM (
                  SELECT symbol, ts, close,
                         ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY ts DESC) AS rn
                  FROM bars
                  WHERE symbol IN ({placeholders}) AND interval = ? AND close IS NOT NULL
                ) WHERE rn <= ?
                ORDER BY symbol, ts ASC
                """,
                uniq + [interval, limit],
            ).fetchall()
        for r in rows:
            out[r["symbol"]].append(float(r["close"]))
        return out

    @staticmethod
    def _compact_spark_svg(points: list[float], up: Optional[bool] = None, width: int = 160, height: int = 44) -> str:
        clean = [float(p) for p in (points or []) if p is not None and math.isfinite(p)]
        if len(clean) < 2:
            return ""
        lo = min(clean)
        hi = max(clean)
        span = (hi - lo) or 1.0
        px, py = 3, 4
        w = width - px * 2
        h = height - py * 2
        coords = []
        n = len(clean)
        for i, v in enumerate(clean):
            x = px + (w * i / (n - 1))
            y = py + h - ((v - lo) / span) * h
            coords.append((x, y))
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        area = f"{coords[0][0]:.1f},{height - py:.1f} " + poly + f" {coords[-1][0]:.1f},{height - py:.1f}"
        is_up = (clean[-1] >= clean[0]) if up is None else bool(up)
        stroke = "#15803d" if is_up else "#b91c1c"
        fill = "rgba(21,128,61,0.13)" if is_up else "rgba(185,28,28,0.12)"
        lx, ly = coords[-1]
        return (
            f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polygon points="{area}" fill="{fill}" />'
            f'<polyline points="{poly}" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="2.6" fill="{stroke}" />'
            f'</svg>'
        )

    def _company_mini_desc(self, sym: str) -> str:
        cs = self.company_sectors.get(sym) or {}
        d = str(cs.get("d") or "").strip()
        if d:
            d = re.sub(r"^(?:and|or)\s+", "", d, flags=re.I).strip()
            return (d[0].upper() + d[1:]) if d else ""
        prof = self.profiles.get(sym) or {}
        full = str(prof.get("description") or "").strip()
        if not full:
            return ""
        first = re.split(r"(?<=[.!?])\s+", full, maxsplit=1)[0]
        return (first[:135].rstrip(" ,;:-") + "...") if len(first) > 138 else first

    @staticmethod
    def _fmt_rel_age(ts: int) -> str:
        if not ts:
            return ""
        diff = max(0, int(time.time()) - int(ts))
        if diff < 3600:
            return f"{max(1, diff // 60)}m"
        if diff < 86400:
            return f"{diff // 3600}h"
        return f"{diff // 86400}d"

    @staticmethod
    def _match_company_articles(sym: str, company_name: str, all_arts: list[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
        """Match curated Trader News articles directly to a company by ticker symbol or clean company name."""
        u_sym = (sym or "").strip().upper()
        base_sym = u_sym.split(".", 1)[0]
        stop_words = {"inc", "inc.", "corp", "corp.", "corporation", "ltd", "ltd.", "limited", "plc", "group", "holdings", "holding", "co", "co.", "company", "sa", "se", "ag", "nv", "ab", "asa", "the", "class", "common"}
        name_clean = re.sub(r"\([^)]*\)", "", company_name or "").strip()
        tokens = [t for t in re.split(r"[\s,/-]+", name_clean) if t and t.lower() not in stop_words]
        phrase = " ".join(tokens[:2]).strip()
        name_pat = re.compile(r"\b" + re.escape(phrase) + r"\b", re.I) if len(phrase) >= 4 else None
        first_tok = tokens[0] if tokens else ""
        first_pat = re.compile(r"\b" + re.escape(first_tok) + r"\b", re.I) if (len(first_tok) >= 6 and first_tok.lower() not in {"energy", "global", "united", "american", "national", "general", "capital", "financial", "systems", "digital", "network", "networks", "technologies", "technology", "international", "industries", "industrial", "health", "healthcare", "medical", "services", "markets", "partners", "pacific", "atlantic", "northern", "southern", "western", "eastern", "standard", "premier", "advanced", "first"}) else None

        hits = []
        seen_urls: set[str] = set()
        for a in all_arts:
            u = str(a.get("url") or "")
            if not u or u in seen_urls:
                continue
            a_syms = {str(x).strip().upper() for x in (a.get("symbols") or []) if x}
            matched = (u_sym in a_syms) or (base_sym and len(base_sym) >= 2 and base_sym in a_syms)
            if not matched:
                title = str(a.get("title") or "")
                if name_pat and name_pat.search(title):
                    matched = True
                elif first_pat and first_pat.search(title):
                    matched = True
            if matched:
                seen_urls.add(u)
                hits.append(a)
                if len(hits) >= limit:
                    break
        return hits

    def _tn_native_feed_row(self, a: dict[str, Any]) -> str:
        url = str(a.get("url") or "/")
        title = str(a.get("title") or "").strip()
        raw_cat = (a.get("category") or "macro").strip().lower()
        tags = [str(t).strip() for t in (a.get("tags") or []) if str(t).strip()]
        low_url = url.lower()
        if raw_cat == "podcast" or "podcast" in [t.lower() for t in tags] or "podcasts.apple.com" in low_url or "open.spotify.com/" in low_url:
            cat_cls = "podcast"
        elif raw_cat in ("macro", "opinion", "technical", "company"):
            cat_cls = raw_cat
        else:
            cat_cls = "macro"
        cat_lbl = cat_cls.upper()
        dom = self._norm_source_domain(url) or domain_of(url)
        age = self._fmt_rel_age(int(a.get("time") or 0))
        cmt_svg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>'
        fav_img = f'<img src="https://www.google.com/s2/favicons?domain={esc(quote(dom))}&sz=32" alt="" loading="lazy" onerror="this.style.display=\'none\'">' if dom else ""
        dom_html = f'<a class="tn-feed-dom" href="/source/{esc(quote(dom))}">{fav_img}<span>{esc(dom)}</span></a>' if dom else ""
        cmt_cnt = int(a.get("comments") or a.get("descendants") or 0)
        disc_html = (
            f'<a class="tn-feed-cmt" href="/item?id={a["id"]}" aria-label="Comments">{cmt_svg}'
            + (f'<span>{cmt_cnt}</span>' if cmt_cnt > 0 else '')
            + '</a>'
            if a.get("id") else ""
        )
        tag_pills = "".join(f'<span class="tn-tag-pill">{esc(t)}</span>' for t in tags[:3])
        age_html = f'<span class="tn-feed-age">{esc(age)}</span>' if age else ""
        return (
            f'<div class="tn-feed-row" data-feed-cat="{cat_cls}">'
            f'<div class="tn-feed-main">'
            f'<a class="tn-feed-title" href="{esc(with_ref(url))}" target="_blank" rel="nofollow ugc noopener">{esc(title)}</a>'
            f'<div class="tn-feed-meta">{dom_html}{disc_html}{tag_pills}</div>'
            f'</div>'
            f'<div class="tn-feed-right">'
            f'<span class="tn-cat-badge is-{cat_cls}">{esc(cat_lbl)}</span>'
            f'{age_html}'
            f'</div>'
            f'</div>'
        )

    def _period_return(self, closes: list[tuple[int, float]], current_price: Optional[float], days: int) -> Optional[float]:
        if current_price is None or not closes:
            return None
        cutoff = int(time.time()) - days * 86400
        base = None
        for ts, cl in closes:
            if ts >= cutoff:
                base = cl
                break
        if base is None:
            base = closes[0][1]
        return ((current_price - base) / base * 100.0) if base else None

    def handle(self, path: str, query: dict[str, list[str]]) -> Optional[tuple[int, str, str]]:
        clean_path = "/" + path.strip("/") if path != "/" else "/"

        if clean_path == "/robots.txt":
            return 200, "text/plain; charset=utf-8", self.render_robots()
        if clean_path == "/llms.txt":
            return 200, "text/plain; charset=utf-8", self.render_llms_txt(full=False)
        if clean_path == "/llms-full.txt":
            return 200, "text/plain; charset=utf-8", self.render_llms_txt(full=True)
        if clean_path == INDEXNOW_PATH:
            return 200, "text/plain; charset=utf-8", INDEXNOW_KEY
        if clean_path == "/sitemap.xml":
            return 200, "application/xml; charset=utf-8", self.render_sitemap()
        if clean_path in ("/rss", "/feed", "/feed.xml"):
            return 200, "application/rss+xml; charset=utf-8", self.render_rss(None, None)
        if clean_path.startswith("/rss/stock/"):
            sym = unquote(clean_path.split("/", 3)[3]).upper()
            if sym in self.stock_by_sym:
                return 200, "application/rss+xml; charset=utf-8", self.render_rss(None, sym)
            return 404, "text/plain; charset=utf-8", "Unknown stock RSS feed"
        if clean_path.startswith("/rss/topic/"):
            tslug = unquote(clean_path.split("/", 3)[3]).strip().lower()
            if tslug.endswith(".xml"):
                tslug = tslug[:-4]
            return self.render_topic_rss(tslug)
        if clean_path.startswith("/rss/source/"):
            sdom = unquote(clean_path.split("/", 3)[3]).strip().lower()
            if sdom.endswith(".xml"):
                sdom = sdom[:-4]
            return self.render_source_rss(sdom)
        if clean_path.startswith("/rss/"):
            cat = clean_path.split("/", 2)[2].lower()
            if cat in ("macro", "company", "technical", "podcasts"):
                return 200, "application/rss+xml; charset=utf-8", self.render_rss(cat, None)
            return 404, "text/plain; charset=utf-8", "Unknown RSS feed"
        if clean_path == "/topics":
            return 200, "text/html; charset=utf-8", self.render_topics_page()
        if clean_path == "/sources":
            return 200, "text/html; charset=utf-8", self.render_sources_page()
        if clean_path.startswith("/source/"):
            sdom = unquote(clean_path.split("/", 2)[2]).strip().lower()
            return self.render_source_page(sdom)
        if clean_path == "/podcasts":
            return 200, "text/html; charset=utf-8", self.render_podcasts_page()
        if clean_path.startswith("/topic/"):
            tslug = unquote(clean_path.split("/", 2)[2]).strip().lower()
            return self.render_topic_page(tslug)
        if clean_path == "/indexes":
            return 200, "text/html; charset=utf-8", self.render_indexes_page()
        if clean_path.startswith("/index/"):
            slug = clean_path.split("/", 2)[2].lower()
            return self.render_index_page(slug)
        if clean_path == "/movers":
            return 200, "text/html; charset=utf-8", self.render_movers_page()
        if clean_path == "/mega-caps":
            return 200, "text/html; charset=utf-8", self.render_screener_page("mega-caps")
        if clean_path == "/dividends":
            return 200, "text/html; charset=utf-8", self.render_screener_page("dividends")
        if clean_path == "/value":
            return 200, "text/html; charset=utf-8", self.render_screener_page("value")
        if clean_path == "/feed.json":
            return 200, "application/feed+json; charset=utf-8", self.render_json_feed()
        if clean_path == "/network.opml":
            return 200, "text/x-opml; charset=utf-8", self.render_network_opml()
        if clean_path == "/subscribe":
            return 200, "text/html; charset=utf-8", self.render_subscribe_page()
        if clean_path == "/today":
            return 200, "text/html; charset=utf-8", self.render_today_page()
        if clean_path == "/archive":
            return 200, "text/html; charset=utf-8", self.render_archive_page()
        if clean_path.startswith("/daily/"):
            iso_d = clean_path.split("/", 2)[2].strip()
            return self.render_daily_edition_page(iso_d)
        if clean_path == "/2026":
            return 200, "text/html; charset=utf-8", self.render_year_review_2026()
        if clean_path == "/2027":
            return 200, "text/html; charset=utf-8", self.render_year_hub_2027()
        if clean_path == "/this-week":
            return 200, "text/html; charset=utf-8", self.render_this_week_page()
        if clean_path.startswith("/og/") and clean_path.endswith(".png"):
            return self.render_og_image(clean_path[4:-4])
        if clean_path == "/regions":
            return 200, "text/html; charset=utf-8", self.render_regions_page()
        if clean_path.startswith("/region/"):
            slug = clean_path.split("/", 2)[2].lower()
            return self.render_region_page(slug)
        if clean_path == "/sectors":
            return 200, "text/html; charset=utf-8", self.render_sectors_page()
        if clean_path.startswith("/sector/"):
            slug = clean_path.split("/", 2)[2].lower()
            return self.render_sector_page(slug)
        if clean_path == "/stocks":
            return 200, "text/html; charset=utf-8", self.render_stocks_directory()
        if clean_path.startswith("/stock/"):
            raw_sym = unquote(clean_path.split("/", 2)[2]).upper()
            return self.render_stock_page(raw_sym)
        return None

    def render_robots(self) -> str:
        return "\n".join([
            "User-agent: *",
            "Allow: /",
            "Disallow: /vote",
            "Disallow: /vote-url",
            "Disallow: /hide",
            "Disallow: /login",
            "Disallow: /oauth-",
            "Disallow: /p",
            "Disallow: /stats-data",
            "Disallow: /cohort-visit",
            "Disallow: /visited.json",
            "Disallow: /saved.json",
            "Disallow: /market-click",
            "",
            f"Sitemap: {SITE_URL}/sitemap.xml",
            f"# LLMs / AI Answer Engines: {SITE_URL}/llms.txt",
            "",
        ])

    def render_llms_txt(self, full: bool = False) -> str:
        mkts = self._canonical_markets()
        quotes, funds = self._load_quotes_and_funds()
        today = datetime.date.today().isoformat()
        lines = [
            f"# {SITE_NAME}",
            "",
            "> Free, fast daily markets hub covering 14 global equity indexes, ~900 constituent stock pages with fundamentals & business profiles, daily global movers, and curated macro, company, technical, and podcast links.",
            "",
            f"- Site: {SITE_URL}/",
            f"- Full live market snapshot for AI agents: {SITE_URL}/llms-full.txt",
            f"- Sitemap: {SITE_URL}/sitemap.xml",
            f"- RSS Feeds: {SITE_URL}/rss | {SITE_URL}/rss/macro | {SITE_URL}/rss/company | {SITE_URL}/rss/technical | {SITE_URL}/rss/podcasts | {SITE_URL}/rss/stock/<TICKER>",
            f"- Snapshot Date: {today} ({len(mkts)} global indexes, {len(self.stock_by_sym)} tracked equities)",
            "",
            "## Core Pages",
            f"- [2026 Global Markets Year in Review]({SITE_URL}/2026): Full 2026 YTD performance across all 14 global equity indexes, all 11 GICS sectors, top 20 best & worst global stocks of 2026, and top curated macro & technical reads.",
            f"- [Follow & Feeds Hub (RSS, JSON Feed & Network OPML)]({SITE_URL}/subscribe): Subscribe to Trader News via RSS, JSON Feed (`/feed.json`), or the 1-click news.fyi Network OPML bundle (`/network.opml`).",
            f"- [Global Markets Today — Live Daily Briefing]({SITE_URL}/today): Live 14-index global market tape, top 1D gainers & losers, 11-sector scorecard, and today's curated macro & company reads.",
            f"- [Daily Briefing Archive]({SITE_URL}/archive): Permanent date-stamped daily editions (`/daily/YYYY-MM-DD`) pairing historical 14-index market closes with each day's curated macro, technical & company stories.",
            f"- [Global Markets This Week]({SITE_URL}/this-week): Live 5-day global index scorecard and top weekly gainers & losers across 14 markets.",
            f"- [Global Market Indexes]({SITE_URL}/indexes): Live benchmarks across US, Europe, and Asia-Pacific.",
            f"- [Global Market Movers Today]({SITE_URL}/movers): Top gainers and losers across all 14 indexes.",
            f"- [Largest Global Companies (Mega-Caps)]({SITE_URL}/mega-caps): Top 100 public companies ranked by USD market cap.",
            f"- [Highest Dividend Yield Stocks]({SITE_URL}/dividends): Top dividend-paying companies across US, Europe, and Asia-Pacific.",
            f"- [Lowest P/E Global Value Stocks]({SITE_URL}/value): Profitable large-cap equities trading at the lowest trailing P/E multiples.",
            f"- [Regional Markets]({SITE_URL}/regions): Dedicated hubs for US (/region/us), Europe (/region/europe), and Asia-Pacific (/region/asia).",
            f"- [Global Stocks by Sector]({SITE_URL}/sectors): All 11 GICS sectors (Technology, Financials, Healthcare, Industrials, Energy, Consumer, Utilities, Materials, Comms, Staples, Real Estate) across {len(self.stock_by_sym)} tracked equities.",
            f"- [Global Stocks Directory]({SITE_URL}/stocks): Dedicated stock news & fundamentals pages (`/stock/<TICKER>`).",
            f"- [Curated Trading & Macro Podcasts]({SITE_URL}/podcasts): Daily curated finance & macro podcast directory with direct Spotify & Apple Podcasts links and dedicated RSS (`/rss/podcasts`).",
            f"- [Curated Market Topics]({SITE_URL}/topics): Dedicated topic hubs and per-topic RSS feeds (`/topic/<slug>`, `/rss/topic/<slug>`) across semiconductors, AI infrastructure, earnings, valuation, energy, credit, and more.",
            f"- [Curated Publications & Sources Directory]({SITE_URL}/sources): Every central bank, institutional research desk, macro newsletter, and financial publication tracked on Trader News, with per-source archive pages (`/source/<domain>`) and RSS feeds (`/rss/source/<domain>`).",
            "",
            "## Live Global Indexes",
        ]
        for m in mkts:
            q = quotes.get(m.get("symbol", "")) or {}
            lines.append(
                f"- [{m['name']}]({SITE_URL}/index/{m['slug']}) ({m.get('symbol', '')}, {m.get('region', '')}): "
                f"{fmt_price(q.get('price'))} ({fmt_pct(q.get('day_pct'))} 1D) — {len(m.get('constituents') or [])} constituents"
            )
        movers = []
        for sym, info in self.stock_by_sym.items():
            q = quotes.get(sym)
            if q and q.get("price") is not None and q.get("day_pct") is not None and abs(q["day_pct"]) < 80:
                movers.append((q["day_pct"], sym, info["name"], q, funds.get(sym) or {}))
        top_g = sorted(movers, key=lambda x: x[0], reverse=True)[:10]
        top_l = sorted(movers, key=lambda x: x[0])[:10]
        lines.extend(["", "## Top Global Gainers (1D)"])
        for pct, sym, nm, q, f in top_g:
            lines.append(f"- **{nm} ({sym})**: {fmt_price(q.get('price'), q.get('currency') or '')} ({fmt_pct(pct)}) | Mkt Cap: {fmt_mcap(f.get('marketCap'), f.get('marketCapCurrency') or q.get('currency') or 'USD')} — {SITE_URL}/stock/{quote(sym)}")
        lines.extend(["", "## Top Global Losers (1D)"])
        for pct, sym, nm, q, f in top_l:
            lines.append(f"- **{nm} ({sym})**: {fmt_price(q.get('price'), q.get('currency') or '')} ({fmt_pct(pct)}) | Mkt Cap: {fmt_mcap(f.get('marketCap'), f.get('marketCapCurrency') or q.get('currency') or 'USD')} — {SITE_URL}/stock/{quote(sym)}")
        if full:
            arts = fetch_arc_articles()[:35]
            if arts:
                lines.extend(["", "## Latest Curated Macro, Company, Technical & Podcast Links"])
                for a in arts:
                    lines.append(f"- [{a.get('title', '')}]({a.get('url', '')}) ({a.get('category', '')}, {a.get('source', '')})")
        lines.append("")
        return "\n".join(lines)

    def render_sitemap(self) -> str:
        today = datetime.date.today().isoformat()
        quotes, funds = self._load_quotes_and_funds()
        urls: list[tuple[str, str, str, str]] = [
            ("/", today, "hourly", "1.0"),
            ("/2027", today, "hourly", "0.95"),
            ("/2026", today, "daily", "0.95"),
            ("/today", today, "hourly", "0.95"),
            ("/subscribe", today, "weekly", "0.85"),
            ("/archive", today, "daily", "0.85"),
            ("/this-week", today, "hourly", "0.95"),
            ("/indexes", today, "hourly", "0.9"),
            ("/movers", today, "hourly", "0.9"),
            ("/mega-caps", today, "daily", "0.85"),
            ("/dividends", today, "daily", "0.85"),
            ("/value", today, "daily", "0.85"),
            ("/regions", today, "daily", "0.85"),
            ("/sectors", today, "daily", "0.9"),
            ("/stocks", today, "daily", "0.85"),
            ("/topics", today, "daily", "0.85"),
            ("/sources", today, "daily", "0.85"),
            ("/podcasts", today, "daily", "0.85"),
        ]
        for tslug, tinfo in self._top_topics(min_count=2, limit=80):
            urls.append((f"/topic/{quote(tslug)}", tinfo["latest_date"] or today, "daily", "0.75"))
        for sdom, sinfo in self._top_sources(min_count=2, limit=100):
            urls.append((f"/source/{quote(sdom)}", sinfo["latest_date"] or today, "daily", "0.75"))
        for d_iso in self._daily_edition_dates()[:30]:
            urls.append((f"/daily/{d_iso}", d_iso, "weekly", "0.75"))
        for r_slug, _, _, _ in MARKET_REGIONS:
            urls.append((f"/region/{r_slug}", today, "daily", "0.8"))
        for sec in self.sectors:
            sk = str(sec.get("key") or "").strip().lower()
            if sk:
                urls.append((f"/sector/{sk}", today, "daily", "0.85"))
        for m in self._canonical_markets():
            urls.append((f"/index/{m['slug']}", today, "hourly", "0.85"))
        # Only index stock pages with genuine data (live price AND either verified profile or fundamentals)
        for sym, info in sorted(self.stock_by_sym.items()):
            q = quotes.get(sym)
            has_price = bool(q and q.get("price") is not None)
            has_profile = bool((self.profiles.get(sym) or {}).get("description"))
            has_fund = bool((funds.get(sym) or {}).get("marketCap"))
            if has_price and (has_profile or has_fund):
                urls.append((f"/stock/{quote(sym)}", today, "daily", "0.7"))

        lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for loc, lastmod, freq, prio in urls:
            lines.append(
                f"  <url><loc>{esc(SITE_URL + loc)}</loc><lastmod>{esc(lastmod)}</lastmod>"
                f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
            )
        lines.append("</urlset>")
        return "\n".join(lines)

    def render_rss(self, category: Optional[str], symbol: Optional[str]) -> str:
        articles = fetch_arc_articles(symbol=symbol)
        if symbol:
            info = self.stock_by_sym.get(symbol, {"name": symbol})
            feed_title = f"{info['name']} ({symbol}) Market News | Trader News"
            self_url = f"{SITE_URL}/rss/stock/{quote(symbol)}"
            filtered = articles
        elif category:
            cat_map = {
                "macro": ("macro", "Trader News — Macro & Markets"),
                "company": ("company", "Trader News — Company & Stock News"),
                "technical": ("technical", "Trader News — Technical & Quant"),
                "podcasts": ("podcast", "Trader News — Investing & Markets Podcasts"),
            }
            want_cat, feed_title = cat_map[category]
            filtered = [a for a in articles if (a.get("category") or "").lower() == want_cat or (want_cat == "podcast" and ("podcast" in [str(t).lower() for t in (a.get("tags") or [])] or "podcasts.apple.com" in str(a.get("url") or "").lower() or "open.spotify.com/" in str(a.get("url") or "").lower()))]
            self_url = f"{SITE_URL}/rss/{category}"
        else:
            feed_title = "Trader News — Global Markets, Company News & Podcasts"
            filtered = articles
            self_url = f"{SITE_URL}/rss"

        items_xml = []
        for a in filtered[:60]:
            title = a.get("title") or "Untitled"
            link = a.get("url") or f"{SITE_URL}/"
            comments = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL
            ts = int(a.get("time") or time.time())
            pub_date = email.utils.formatdate(ts, usegmt=True)
            src = a.get("source") or domain_of(link)
            tags = (a.get("tags") or []) + (a.get("symbols") or [])
            cat_tags = "".join(f"<category>{esc(t)}</category>" for t in tags[:6])
            desc = f"{src} — Read and discuss on Trader News." if src else "Read and discuss on Trader News."
            items_xml.append(
                f"    <item>\n"
                f"      <title>{esc(title)}</title>\n"
                f"      <link>{esc(link)}</link>\n"
                f"      <guid isPermaLink=\"false\">{esc(link)}</guid>\n"
                f"      <pubDate>{esc(pub_date)}</pubDate>\n"
                f"      <comments>{esc(comments)}</comments>\n"
                f"      <description>{esc(desc)}</description>\n"
                f"      {cat_tags}\n"
                f"    </item>"
            )
        now_rfc = email.utils.formatdate(usegmt=True)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "  <channel>\n"
            f"    <title>{esc(feed_title)}</title>\n"
            f"    <link>{esc(SITE_URL)}/</link>\n"
            f"    <atom:link href=\"{esc(self_url)}\" rel=\"self\" type=\"application/rss+xml\" />\n"
            "    <description>Live global market indexes, constituent stock news, macro commentary, and podcasts.</description>\n"
            "    <language>en-us</language>\n"
            f"    <lastBuildDate>{esc(now_rfc)}</lastBuildDate>\n"
            + "\n".join(items_xml)
            + "\n  </channel>\n</rss>\n"
        )

    def _article_row_html(self, a: dict[str, Any]) -> str:
        t = a.get("title") or "Untitled"
        u = a.get("url") or "/"
        src = a.get("source") or domain_of(u)
        cat = (a.get("category") or "").title()
        ts = a.get("time")
        when = ""
        if ts:
            try:
                when = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime("%b %d, %Y").replace(" 0", " ")
            except Exception:
                pass
        dom = self._norm_source_domain(u)
        src_html = (
            f'<a href="/source/{esc(quote(dom))}" style="color:inherit;text-decoration:none;font-weight:600">{esc(src)}</a>'
            if dom else f"<span>{esc(src)}</span>"
        )
        discuss = f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else ""
        return (
            '<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(t)}</a></div>'
            f'<div class="seo-row-meta">{src_html}'
            + (f"<span>{esc(cat)}</span>" if cat else "")
            + (f"<span>{esc(when)}</span>" if when else "")
            + f"{discuss}</div></div></div>"
        )

    def render_stock_page(self, symbol: str) -> tuple[int, str, str]:
        info = self.stock_by_sym.get(symbol)
        if not info:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Stock Not Found | {SITE_NAME}",
                description="This stock page was not found on Trader News.",
                canonical_path=f"/stock/{quote(symbol)}",
                body_html='<div class="seo-hero"><h1 class="seo-h1">Stock not found</h1><p class="seo-sub">Browse all 14 global indexes and constituents on <a href="/indexes">Trader News</a>.</p></div>',
                noindex=True,
            )

        primary_mkt = info["markets"][0] if info["markets"] else None
        peer_syms: list[str] = []
        if primary_mkt:
            mkt_obj = self.index_by_slug.get(primary_mkt["slug"])
            if mkt_obj:
                peer_syms = [str(p[0]).upper() for p in (mkt_obj.get("constituents") or []) if str(p[0]).upper() != symbol]

        fetch_syms = [symbol] + peer_syms[:40]
        quotes, funds = self._load_quotes_and_funds(fetch_syms)
        q = quotes.get(symbol) or {}
        f = funds.get(symbol) or {}
        profile = self.profiles.get(symbol) or {}

        closes = self._load_daily_closes(symbol, limit=260)
        price = q.get("price")
        currency = q.get("currency") or f.get("marketCapCurrency") or "USD"
        day_pct = q.get("day_pct")
        ret_1m = self._period_return(closes, price, 30)
        ret_3m = self._period_return(closes, price, 90)
        ret_1y = self._period_return(closes, price, 365)
        spark_svg = render_sparkline_svg([cl for _, cl in closes[-65:]], width=320, height=78)

        # Curated articles for this ticker
        company_articles = fetch_arc_articles(symbol=symbol)
        # Also match by company name in broader recent articles
        name_l = info["name"].lower()
        seen_u = {a.get("url") for a in company_articles if a.get("url")}
        if len(name_l) >= 4:
            for a in fetch_arc_articles():
                u = a.get("url")
                if u and u not in seen_u and name_l in (a.get("title") or "").lower():
                    seen_u.add(u)
                    company_articles.append(a)

        fallback_articles = []
        if len(company_articles) < 3:
            for a in fetch_arc_articles():
                u = a.get("url")
                if u and u not in seen_u:
                    seen_u.add(u)
                    fallback_articles.append(a)
                if len(fallback_articles) >= 5:
                    break

        # Rank peers by market cap
        peer_rows = []
        for ps in peer_syms:
            pq = quotes.get(ps) or {}
            pf = funds.get(ps) or {}
            pinfo = self.stock_by_sym.get(ps)
            if pinfo and pq.get("price") is not None:
                peer_rows.append((float(pf.get("marketCap") or 0), ps, pinfo["name"], pq, pf))
        peer_rows.sort(key=lambda x: x[0], reverse=True)

        mcap_str = fmt_mcap(f.get("marketCap"), f.get("marketCapCurrency") or currency)
        pe_val = f.get("trailingPE")
        pe_str = f"{pe_val:.1f}x" if isinstance(pe_val, (int, float)) and math.isfinite(pe_val) else "—"
        div_val = f.get("dividendYieldPct")
        div_str = f"{div_val:.2f}%" if isinstance(div_val, (int, float)) and math.isfinite(div_val) else "—"

        desc_text = profile.get("description") or f"{info['name']} ({symbol}) live stock quote, fundamentals, and curated market news on Trader News."
        mkt_names = ", ".join(m["name"] for m in info["markets"])
        meta_desc = f"{info['name']} ({symbol}) stock news, price ({fmt_price(price, currency)}), market cap ({mcap_str}), and analysis"
        if mkt_names:
            meta_desc += f" — {mkt_names} constituent"
        meta_desc += " on Trader News."
        if len(meta_desc) > 160:
            meta_desc = meta_desc[:157].rstrip() + "…"

        mkt_pills = "".join(
            f'<a class="seo-pill" href="/index/{esc(m["slug"])}">{esc(m["name"])}</a>'
            for m in info["markets"]
        )
        sec_meta = self.company_sectors.get(symbol) or {}
        sec_key = str(sec_meta.get("s") or "").strip().lower()
        sec_obj = self.sector_by_key.get(sec_key)
        sec_pill = (
            f'<a class="seo-pill" href="/sector/{esc(sec_key)}">{esc(sec_obj["label"])}</a>'
            if sec_obj else ""
        )
        site_btn = ""
        if profile.get("website"):
            site_btn = f'<a class="seo-pill" href="{esc(with_ref(profile["website"]))}" target="_blank" rel="noopener">{esc(domain_of(profile["website"]) or "Official site")} ↗</a>'
        exch_pill = f'<span class="seo-pill">{esc(q["exchange"])}</span>' if q.get("exchange") else ""

        news_block = ""
        if company_articles:
            news_block = (
                f'<div class="seo-card"><h2>Latest {esc(info["name"])} ({esc(symbol)}) Market News</h2>'
                f'<div class="seo-list">{"".join(self._article_row_html(a) for a in company_articles[:12])}</div></div>'
            )
        else:
            news_block = (
                f'<div class="seo-card"><h2>Latest {esc(info["name"])} ({esc(symbol)}) News</h2>'
                f'<p class="seo-sub" style="margin-top:0">No company-specific articles archived yet for {esc(symbol)}. '
                f'<a href="/submit">Submit an article or analysis about {esc(info["name"])} →</a></p></div>'
            )

        broader_block = ""
        if fallback_articles:
            broader_block = (
                '<div class="seo-card"><h2>Latest Market &amp; Macro Reads</h2>'
                f'<div class="seo-list">{"".join(self._article_row_html(a) for a in fallback_articles)}</div></div>'
            )

        peers_html = "".join(
            f'<tr><td><a href="/stock/{esc(quote(ps))}"><strong>{esc(ps)}</strong></a> <span style="color:var(--seo-muted)">{esc(pname)}</span></td>'
            f'<td class="seo-num">{esc(fmt_price(pq.get("price"), pq.get("currency") or currency))}</td>'
            f'<td class="seo-num {("seo-up" if (pq.get("day_pct") or 0) > 0 else "seo-down" if (pq.get("day_pct") or 0) < 0 else "")}">{esc(fmt_pct(pq.get("day_pct")))}</td></tr>'
            for _, ps, pname, pq, _ in peer_rows[:10]
        )

        stock_faq_pairs = [
            (
                f"What is {info['name']} ({symbol}) stock price and market cap?",
                f"{info['name']} ({symbol}) trades around {fmt_price(price, currency)} ({fmt_pct(day_pct)} 1D) with a market cap of {mcap_str}.",
            ),
            (
                f"What does {info['name']} do?",
                desc_text,
            ),
            (
                f"Which stock market indexes include {info['name']} ({symbol})?",
                f"{info['name']} ({symbol}) is a tracked constituent of {mkt_names}." if mkt_names else f"{info['name']} ({symbol}) is tracked on Trader News.",
            ),
            (
                f"What is {info['name']}'s P/E ratio and dividend yield?",
                f"{info['name']} ({symbol}) has a trailing P/E ratio of {pe_str} and a dividend yield of {div_str} (1Y return: {fmt_pct(ret_1y)}).",
            ),
        ]
        stock_faq_html, stock_faq_ld = render_faq_card_and_ld(stock_faq_pairs)

        body = f"""
<nav class="seo-crumb" aria-label="Breadcrumb">
  <a href="/">Trader News</a><span>/</span>
  <a href="/indexes">Indexes</a><span>/</span>
  {f'<a href="/index/{esc(primary_mkt["slug"])}">{esc(primary_mkt["name"])}</a><span>/</span>' if primary_mkt else ''}
  <span>{esc(symbol)}</span>
</nav>
<section class="seo-hero">
  <div class="seo-hero-top">
    <div>
      <h1 class="seo-h1">{esc(info['name'])}<span class="seo-ticker-tag">{esc(symbol)}</span></h1>
      <div class="seo-price-row">
        <span class="seo-price">{esc(fmt_price(price, currency))}</span>
        <span class="seo-pct {pct_class(day_pct)}">{esc(fmt_pct(day_pct))} (1D)</span>
      </div>
      <p class="seo-sub">{esc(desc_text)}</p>
      <div class="seo-pills">{mkt_pills}{sec_pill}{exch_pill}{site_btn}<a class="seo-pill" href="/rss/stock/{esc(quote(symbol))}">RSS Feed</a></div>
    </div>
    <div>{spark_svg}</div>
  </div>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Market Cap</div><div class="seo-stat-v">{esc(mcap_str)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Trailing P/E</div><div class="seo-stat-v">{esc(pe_str)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Dividend Yield</div><div class="seo-stat-v">{esc(div_str)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">1M Return</div><div class="seo-stat-v {pct_class(ret_1m)}">{esc(fmt_pct(ret_1m))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">3M Return</div><div class="seo-stat-v {pct_class(ret_3m)}">{esc(fmt_pct(ret_3m))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">1Y Return</div><div class="seo-stat-v {pct_class(ret_1y)}">{esc(fmt_pct(ret_1y))}</div></div>
  </div>
  {render_share_bar(
      f"{SITE_URL}/stock/{quote(symbol)}",
      f"{info['name']} ({symbol}): {fmt_price(price, currency)} ({fmt_pct(day_pct)} 1D) · Mkt Cap {mcap_str} · P/E {pe_str}",
      f"**{info['name']} ({symbol})** — {fmt_price(price, currency)} ({fmt_pct(day_pct)} 1D) | Mkt Cap: {mcap_str} | P/E: {pe_str}\nLive chart & curated news: {SITE_URL}/stock/{quote(symbol)}",
  )}
</section>
<div class="seo-grid">
  <div>
    {news_block}
    {stock_faq_html}
    {broader_block}
  </div>
  <aside>
    <div class="seo-card">
      <h2>Interactive Chart &amp; Markets</h2>
      <p class="seo-sub" style="margin:0 0 12px">Explore intraday charts, global index movers, and live community discussion on Trader News.</p>
      <a class="seo-cta-btn" href="/?stock={esc(quote(symbol))}">Open Interactive Chart →</a>
    </div>
    {f'<div class="seo-card"><h2>Peers in {esc(primary_mkt["name"])}</h2><div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Stock</th><th class="seo-num">Price</th><th class="seo-num">1D</th></tr></thead><tbody>{peers_html}</tbody></table></div></div>' if peers_html and primary_mkt else ''}
  </aside>
</div>"""

        corp_ld: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": "Corporation",
            "name": info["name"],
            "tickerSymbol": symbol,
            "description": desc_text,
        }
        if profile.get("website"):
            corp_ld["url"] = profile["website"]
        crumb_items = [
            {"@type": "ListItem", "position": 1, "name": "Trader News", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Indexes", "item": f"{SITE_URL}/indexes"},
        ]
        if primary_mkt:
            crumb_items.append({"@type": "ListItem", "position": 3, "name": primary_mkt["name"], "item": f"{SITE_URL}/index/{primary_mkt['slug']}"})
        crumb_items.append({"@type": "ListItem", "position": len(crumb_items) + 1, "name": f"{info['name']} ({symbol})", "item": f"{SITE_URL}/stock/{quote(symbol)}"})
        crumb_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": crumb_items}

        thin = (price is None) and (not profile.get("description")) and (not company_articles)
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"{info['name']} ({symbol}) Stock News, Price & Market Cap | {SITE_NAME}",
            description=meta_desc,
            canonical_path=f"/stock/{quote(symbol)}",
            body_html=body,
            json_ld=[corp_ld, crumb_ld] + ([stock_faq_ld] if stock_faq_ld else []),
            noindex=thin,
            active_nav="stocks",
            rss_href=f"/rss/stock/{quote(symbol)}",
            og_image=f"/og/stock/{quote(symbol)}.png",
        )

    def render_indexes_page(self) -> str:
        mkts = self._canonical_markets()
        syms = [m["symbol"] for m in mkts if m.get("symbol")]
        quotes, _ = self._load_quotes_and_funds(syms)
        cards = []
        for m in mkts:
            q = quotes.get(m.get("symbol", "")) or {}
            dp = q.get("day_pct")
            cls = "seo-up" if (dp or 0) > 0 else ("seo-down" if (dp or 0) < 0 else "")
            cards.append(
                f'<a class="seo-hub-card" href="/index/{esc(m["slug"])}">'
                f'<div class="seo-hub-name"><span>{esc(m["name"])}</span><span class="{cls}">{esc(fmt_pct(dp))}</span></div>'
                f'<div class="seo-hub-meta"><span>{esc(m.get("region", ""))} · {len(m.get("constituents") or [])} stocks</span>'
                f'<span>{esc(fmt_price(q.get("price")))}</span></div>'
                f'</a>'
            )
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Indexes</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global Stock Market Indexes</h1>
  <p class="seo-sub">Live prices, daily movers, constituents, and curated news across 14 major US, European, and Asia-Pacific equity benchmarks.</p>
</section>
<div class="seo-hub-grid">{"".join(cards)}</div>"""
        return render_layout(
            title=f"Global Stock Market Indexes — Live Constituents & Movers | {SITE_NAME}",
            description="Track 14 global stock indexes including S&P 500, Nasdaq 100, FTSE 100, DAX, Nikkei 225, Nifty 50, ASX 200, and KOSPI with constituent stock news.",
            canonical_path="/indexes",
            body_html=body,
            active_nav="indexes",
        )

    def render_index_page(self, slug: str) -> tuple[int, str, str]:
        m = self.index_by_slug.get(slug)
        if not m:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Index Not Found | {SITE_NAME}",
                description="This market index page was not found.",
                canonical_path=f"/index/{slug}",
                body_html='<div class="seo-hero"><h1 class="seo-h1">Index not found</h1><p class="seo-sub"><a href="/indexes">View all 14 global indexes →</a></p></div>',
                noindex=True,
            )
        idx_sym = m.get("symbol", "")
        cons = [(str(p[0]).upper(), str(p[1])) for p in (m.get("constituents") or []) if isinstance(p, list) and len(p) >= 2]
        all_syms = ([idx_sym] if idx_sym else []) + [s for s, _ in cons]
        quotes, funds = self._load_quotes_and_funds(all_syms)
        iq = quotes.get(idx_sym) or {}
        closes = self._load_daily_closes(idx_sym, limit=260) if idx_sym else []
        iprice = iq.get("price")
        iday = iq.get("day_pct")
        spark = render_sparkline_svg([cl for _, cl in closes[-65:]], width=320, height=78)

        # Build constituent rows sorted by market cap desc
        rows_data = []
        for sym, name in cons:
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            rows_data.append((float(f.get("marketCap") or 0), sym, name, q, f))
        rows_data.sort(key=lambda x: (x[0], 1 if x[3].get("price") is not None else 0), reverse=True)

        movers = [r for r in rows_data if r[3].get("day_pct") is not None]
        gainers = sorted(movers, key=lambda x: x[3]["day_pct"], reverse=True)[:5]
        losers = sorted(movers, key=lambda x: x[3]["day_pct"])[:5]

        def mini_list(items):
            return "".join(
                f'<a class="seo-chip" href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong> '
                f'<span class="{("seo-up" if q["day_pct"] > 0 else "seo-down")}">{esc(fmt_pct(q["day_pct"]))}</span></a>'
                for _, sym, _, q, _ in items
            )

        table_rows = "".join(
            f'<tr>'
            f'<td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a></td>'
            f'<td><a href="/stock/{esc(quote(sym))}" style="color:var(--seo-ink)">{esc(name)}</a></td>'
            f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
            f'<td class="seo-num {("seo-up" if (q.get("day_pct") or 0) > 0 else "seo-down" if (q.get("day_pct") or 0) < 0 else "")}">{esc(fmt_pct(q.get("day_pct")))}</td>'
            f'<td class="seo-num">{esc(fmt_mcap(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD"))}</td>'
            f'<td class="seo-num">{esc(fmt_pe(f))}</td>'
            f'</tr>'
            for _, sym, name, q, f in rows_data
        )

        # Match articles mentioning any constituent in this index
        sym_set = {s for s, _ in cons} | {s.split(".")[0] for s, _ in cons}
        matched_arts = [
            a for a in fetch_arc_articles()
            if any(str(x).upper() in sym_set for x in (a.get("symbols") or []))
        ][:8]
        news_html = ""
        if matched_arts:
            news_html = (
                f'<div class="seo-card"><h2>Latest {esc(m["name"])} Company News</h2>'
                f'<div class="seo-list">{"".join(self._article_row_html(a) for a in matched_arts)}</div></div>'
            )

        top_gainers_txt = ", ".join(f"{sym} ({fmt_pct(q.get('day_pct'))})" for _, sym, _, q, _ in gainers[:3])
        idx_faq_pairs = [
            (
                f"What is the {m['name']} level today?",
                f"{m['name']} ({idx_sym}) is at {fmt_price(iprice)} ({fmt_pct(iday)} 1D, {fmt_pct(self._period_return(closes, iprice, 365))} 1Y).",
            ),
            (
                f"Which stocks are leading {m['name']} today?",
                f"Top gainers in {m['name']} include {top_gainers_txt}."
                if gainers else f"Trader News tracks {len(cons)} major constituents in {m['name']}.",
            ),
        ]
        idx_faq_html, idx_faq_ld = render_faq_card_and_ld(idx_faq_pairs)
        idx_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": f"{m['name']} Constituents",
            "numberOfItems": len(cons),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": f"{name} ({sym})", "url": f"{SITE_URL}/stock/{quote(sym)}"}
                for i, (_, sym, name, _, _) in enumerate(rows_data[:20])
            ],
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><a href="/indexes">Indexes</a><span>/</span><span>{esc(m['name'])}</span></nav>
<section class="seo-hero">
  <div class="seo-hero-top">
    <div>
      <h1 class="seo-h1">{esc(m['name'])} Constituents, Movers &amp; News</h1>
      <div class="seo-price-row">
        <span class="seo-price">{esc(fmt_price(iprice))}</span>
        <span class="seo-pct {pct_class(iday)}">{esc(fmt_pct(iday))} (1D)</span>
      </div>
      <p class="seo-sub">Live {esc(m['name'])} ({esc(idx_sym)}) market snapshot, {len(cons)} tracked constituents, daily gainers &amp; losers, and curated company news.</p>
      <div class="seo-pills">
        <span class="seo-pill">{esc(m.get('region', 'Global'))}</span>
        <span class="seo-pill">{len(cons)} constituents</span>
        <a class="seo-cta-btn" href="/?index={esc(m.get('key', ''))}">Open Interactive Chart →</a>
      </div>
    </div>
    <div>{spark}</div>
  </div>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">1M Return</div><div class="seo-stat-v {pct_class(self._period_return(closes, iprice, 30))}">{esc(fmt_pct(self._period_return(closes, iprice, 30)))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">3M Return</div><div class="seo-stat-v {pct_class(self._period_return(closes, iprice, 90))}">{esc(fmt_pct(self._period_return(closes, iprice, 90)))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">1Y Return</div><div class="seo-stat-v {pct_class(self._period_return(closes, iprice, 365))}">{esc(fmt_pct(self._period_return(closes, iprice, 365)))}</div></div>
  </div>
</section>
<div class="seo-grid">
  <div>
    <div class="seo-card">
      <h2>{esc(m['name'])} Constituents ({len(cons)})</h2>
      <div class="seo-table-wrap">
        <table class="seo-table">
          <thead><tr><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">1D</th><th class="seo-num">Mkt Cap</th><th class="seo-num">P/E</th></tr></thead>
          <tbody>{table_rows}</tbody>
        </table>
      </div>
    </div>
    {idx_faq_html}
  </div>
  <aside>
    {f'<div class="seo-card"><h2>Top Gainers</h2><div class="seo-chip-list">{mini_list(gainers)}</div></div>' if gainers else ''}
    {f'<div class="seo-card"><h2>Top Losers</h2><div class="seo-chip-list">{mini_list(losers)}</div></div>' if losers else ''}
    {news_html}
  </aside>
</div>"""
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"{m['name']} Live Constituents, Movers & Market News | {SITE_NAME}",
            description=f"Track {m['name']} ({idx_sym}) live level ({fmt_price(iprice)}, {fmt_pct(iday)}), {len(cons)} constituent stocks, top gainers & losers, and curated news.",
            canonical_path=f"/index/{m['slug']}",
            body_html=body,
            json_ld=[idx_list_ld] + ([idx_faq_ld] if idx_faq_ld else []),
            active_nav="indexes",
            og_image=f"/og/index/{m['slug']}.png",
        )

    def render_movers_page(self) -> str:
        quotes, funds = self._load_quotes_and_funds()
        movers = []
        for sym, info in self.stock_by_sym.items():
            q = quotes.get(sym)
            if q and q.get("price") is not None and q.get("day_pct") is not None and abs(q["day_pct"]) < 80:
                movers.append((q["day_pct"], sym, info["name"], info["markets"][0]["name"] if info["markets"] else "", q, funds.get(sym) or {}))
        gainers = sorted(movers, key=lambda x: x[0], reverse=True)[:15]
        losers = sorted(movers, key=lambda x: x[0])[:15]

        def rows_html(items):
            return "".join(
                f'<tr><td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a></td>'
                f'<td>{esc(name)} <span style="color:var(--seo-muted);font-size:12px">· {esc(mname)}</span></td>'
                f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
                f'<td class="seo-num {("seo-up" if pct > 0 else "seo-down")}">{esc(fmt_pct(pct))}</td></tr>'
                for pct, sym, name, mname, q, _ in items
            )

        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Movers</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global Stock Market Movers Today</h1>
  <p class="seo-sub">Biggest daily gainers and losers across all 14 tracked US, European, and Asia-Pacific equity indexes.</p>
</section>
<div class="seo-grid">
  <div class="seo-card">
    <h2>Top Global Gainers</h2>
    <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">1D</th></tr></thead><tbody>{rows_html(gainers)}</tbody></table></div>
  </div>
  <div class="seo-card">
    <h2>Top Global Losers</h2>
    <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">1D</th></tr></thead><tbody>{rows_html(losers)}</tbody></table></div>
  </div>
</div>"""
        return render_layout(
            title=f"Global Stock Market Movers Today — Top Gainers & Losers | {SITE_NAME}",
            description="See today's biggest stock market gainers and losers across S&P 500, FTSE 100, DAX, Nikkei 225, Nifty 50, ASX 200, and KOSPI.",
            canonical_path="/movers",
            body_html=body,
            active_nav="movers",
        )

    def render_stocks_directory(self) -> str:
        sections = []
        for m in self._canonical_markets():
            cons = m.get("constituents") or []
            chips = "".join(
                f'<a class="seo-chip" href="/stock/{esc(quote(str(p[0]).upper()))}"><strong>{esc(p[0])}</strong> <span style="color:var(--seo-muted);font-weight:400">{esc(p[1])}</span></a>'
                for p in cons if isinstance(p, list) and len(p) >= 2
            )
            sections.append(
                f'<div class="seo-card"><h2><a href="/index/{esc(m["slug"])}" style="color:var(--seo-ink)">{esc(m["name"])}</a> ({len(cons)})</h2>'
                f'<div class="seo-chip-list">{chips}</div></div>'
            )
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Stocks Directory</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global Stocks Directory</h1>
  <p class="seo-sub">Browse all {len(self.stock_by_sym):,} tracked public companies across 14 US, European, and Asia-Pacific market indexes.</p>
</section>
{"".join(sections)}"""
        return render_layout(
            title=f"Global Stocks Directory ({len(self.stock_by_sym)} Companies) | {SITE_NAME}",
            description=f"Directory of {len(self.stock_by_sym)} global stocks with live quotes, fundamentals, and curated market news across 14 major world indexes.",
            canonical_path="/stocks",
            body_html=body,
            active_nav="stocks",
        )

    def render_screener_page(self, mode: str) -> str:
        quotes, funds = self._load_quotes_and_funds()
        items = []
        for sym, info in self.stock_by_sym.items():
            if sym in SCREENER_EXCLUDE_SYMS:
                continue
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            price = q.get("price")
            if price is None:
                continue
            mcap_raw = f.get("marketCap")
            mcap_curr = f.get("marketCapCurrency") or q.get("currency") or "USD"
            mcap_usd = mcap_to_usd(mcap_raw, mcap_curr)
            pe = f.get("trailingPE")
            div = f.get("dividendYieldPct")
            mname = info["markets"][0]["name"] if info["markets"] else ""
            mslug = info["markets"][0]["slug"] if info["markets"] else ""
            if mode == "mega-caps":
                if mcap_usd < 1e9:
                    continue
                score = mcap_usd
            elif mode == "dividends":
                if not isinstance(div, (int, float)) or not math.isfinite(div) or div < 0.5 or div > 15.0 or mcap_usd < 1e9:
                    continue
                score = div
            else:  # value
                if not isinstance(pe, (int, float)) or not math.isfinite(pe) or pe < 3.0 or pe > 25.0 or mcap_usd < 1e9:
                    continue
                score = -pe
            items.append((score, sym, info["name"], mname, mslug, q, f, mcap_usd))
        items.sort(key=lambda x: x[0], reverse=True)
        top = items[:80]

        cfg = {
            "mega-caps": (
                "Largest Global Public Companies by Market Cap",
                f"Largest Public Companies by Market Cap Worldwide | {SITE_NAME}",
                "Live global leaderboard of the largest public companies by USD-normalized market capitalization across US, European, and Asia-Pacific equity indexes.",
                "/mega-caps",
                "megacaps",
                "What are the largest public companies by market cap worldwide?",
            ),
            "dividends": (
                "Highest Dividend Yield Global Stocks",
                f"Highest Dividend Yield Global Stocks (US, Europe & Asia) | {SITE_NAME}",
                "Top dividend-paying large-cap stocks across S&P 500, FTSE 100, DAX, Nikkei 225, Hang Seng, Nifty 50, and ASX 200 — updated daily.",
                "/dividends",
                "dividends",
                "Which global large-cap stocks currently have the highest dividend yields?",
            ),
            "value": (
                "Lowest P/E Global Value Stocks",
                f"Lowest P/E Value Stocks Across Global Markets | {SITE_NAME}",
                "Profitable large-cap equities trading at the lowest trailing P/E ratios across 14 global stock indexes, with live prices, market cap, and dividend yields.",
                "/value",
                "value",
                "Which large-cap global stocks trade at the lowest P/E ratios?",
            ),
        }[mode]
        h1, page_title, desc, canon, nav_key, faq_q = cfg

        rows = []
        for idx, (_, sym, name, mname, mslug, q, f, mcap_usd) in enumerate(top, 1):
            dp = q.get("day_pct")
            dp_cls = "seo-up" if (dp or 0) > 0 else ("seo-down" if (dp or 0) < 0 else "")
            idx_link = f'<a href="/index/{esc(mslug)}" style="color:var(--seo-muted);font-size:12px">{esc(mname)}</a>' if mslug else ""
            rows.append(
                f'<tr>'
                f'<td><strong>#{idx}</strong></td>'
                f'<td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a></td>'
                f'<td><a href="/stock/{esc(quote(sym))}" style="color:var(--seo-ink)">{esc(name)}</a><div>{idx_link}</div></td>'
                f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
                f'<td class="seo-num {dp_cls}">{esc(fmt_pct(dp))}</td>'
                f'<td class="seo-num"><strong>{esc(fmt_mcap(mcap_usd, "USD"))}</strong></td>'
                f'<td class="seo-num">{esc(fmt_pe(f))}</td>'
                f'<td class="seo-num">{esc(fmt_div(f))}</td>'
                f'</tr>'
            )

        top5_txt = ", ".join(
            f"{name} ({sym})" + (f" at {fmt_div(f)}" if mode == "dividends" else f" at {fmt_pe(f)} P/E" if mode == "value" else f" ({fmt_mcap(mcap_usd, 'USD')})")
            for _, sym, name, _, _, _, f, mcap_usd in top[:5]
        )
        faq_html, faq_ld = render_faq_card_and_ld([
            (faq_q, f"Current leaders tracked on Trader News include {top5_txt}."),
            ("Which markets are included in this screen?", "This screen spans all 14 global indexes tracked on Trader News across the US, Europe, and Asia-Pacific, filtering for large-cap companies (≥ $1B USD market cap)."),
        ])
        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": h1,
            "numberOfItems": len(top),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": f"{name} ({sym})", "url": f"{SITE_URL}/stock/{quote(sym)}"}
                for i, (_, sym, name, _, _, _, _, _) in enumerate(top[:20])
            ],
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>{esc(h1)}</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">{esc(h1)}</h1>
  <p class="seo-sub">{esc(desc)}</p>
  <div class="seo-pills">
    <a class="seo-pill" href="/mega-caps">Mega-Caps</a>
    <a class="seo-pill" href="/dividends">Highest Dividends</a>
    <a class="seo-pill" href="/value">Lowest P/E Value</a>
    <a class="seo-pill" href="/movers">Today's Movers</a>
    <a class="seo-pill" href="/regions">By Region</a>
  </div>
</section>
<div class="seo-card">
  <h2>Top {len(top)} Global Equities (USD-Normalized Market Cap)</h2>
  <div class="seo-table-wrap">
    <table class="seo-table">
      <thead><tr><th>#</th><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">1D</th><th class="seo-num">Mkt Cap (~USD)</th><th class="seo-num">P/E</th><th class="seo-num">Div Yield</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
</div>
{faq_html}"""
        return render_layout(
            title=page_title,
            description=desc,
            canonical_path=canon,
            body_html=body,
            json_ld=[item_list_ld] + ([faq_ld] if faq_ld else []),
            active_nav=nav_key,
            og_image=f"/og/{mode}.png",
        )

    def render_regions_page(self) -> str:
        mkts = self._canonical_markets()
        quotes, _ = self._load_quotes_and_funds([m["symbol"] for m in mkts if m.get("symbol")])
        cards = []
        for slug, label, reg_names, desc in MARKET_REGIONS:
            rm = [m for m in mkts if m.get("region") in reg_names]
            stock_cnt = sum(len(m.get("constituents") or []) for m in rm)
            cards.append(
                f'<a class="seo-hub-card" href="/region/{slug}">'
                f'<div class="seo-hub-name"><span>{esc(label)} Markets</span><span>{len(rm)} indexes</span></div>'
                f'<div class="seo-hub-meta"><span>{stock_cnt} tracked stocks</span></div>'
                f'<p class="seo-sub" style="margin:6px 0 0;font-size:12.5px">{esc(desc)}</p>'
                f'</a>'
            )
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Regional Markets</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global Equity Markets by Region</h1>
  <p class="seo-sub">Live index performance, daily movers, and top public companies grouped by United States, Europe, and Asia-Pacific.</p>
</section>
<div class="seo-hub-grid">{"".join(cards)}</div>"""
        return render_layout(
            title=f"Global Stock Markets by Region (US, Europe & Asia-Pacific) | {SITE_NAME}",
            description="Explore live stock market benchmarks, top gainers & losers, and leading public companies across US, European, and Asia-Pacific equity markets.",
            canonical_path="/regions",
            body_html=body,
            active_nav="regions",
        )

    def render_region_page(self, slug: str) -> tuple[int, str, str]:
        if slug not in MARKET_REGION_MAP:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Region Not Found | {SITE_NAME}",
                description="This regional market page was not found.",
                canonical_path=f"/region/{slug}",
                body_html='<div class="seo-hero"><h1 class="seo-h1">Region not found</h1><p class="seo-sub"><a href="/regions">View all regional markets →</a></p></div>',
                noindex=True,
            )
        label, reg_names, desc = MARKET_REGION_MAP[slug]
        rm = [m for m in self._canonical_markets() if m.get("region") in reg_names]
        idx_syms = [m["symbol"] for m in rm if m.get("symbol")]
        reg_stocks = []
        seen_s = set()
        for m in rm:
            for p in (m.get("constituents") or []):
                if isinstance(p, list) and len(p) >= 2:
                    s = str(p[0]).upper()
                    if s not in seen_s:
                        seen_s.add(s)
                        reg_stocks.append((s, str(p[1]), m["name"], m["slug"]))
        quotes, funds = self._load_quotes_and_funds(idx_syms + [s for s, _, _, _ in reg_stocks])

        idx_cards = []
        for m in rm:
            q = quotes.get(m.get("symbol", "")) or {}
            dp = q.get("day_pct")
            cls = "seo-up" if (dp or 0) > 0 else ("seo-down" if (dp or 0) < 0 else "")
            idx_cards.append(
                f'<a class="seo-hub-card" href="/index/{esc(m["slug"])}">'
                f'<div class="seo-hub-name"><span>{esc(m["name"])}</span><span class="{cls}">{esc(fmt_pct(dp))}</span></div>'
                f'<div class="seo-hub-meta"><span>{len(m.get("constituents") or [])} constituents</span><span>{esc(fmt_price(q.get("price")))}</span></div>'
                f'</a>'
            )

        ranked = []
        for sym, name, mname, mslug in reg_stocks:
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            if q.get("price") is not None:
                mcap_u = mcap_to_usd(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD")
                ranked.append((mcap_u, sym, name, mname, mslug, q, f))
        ranked.sort(key=lambda x: x[0], reverse=True)
        top_table = "".join(
            f'<tr><td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a></td>'
            f'<td><a href="/stock/{esc(quote(sym))}" style="color:var(--seo-ink)">{esc(name)}</a></td>'
            f'<td><a href="/index/{esc(mslug)}" style="color:var(--seo-muted)">{esc(mname)}</a></td>'
            f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
            f'<td class="seo-num {("seo-up" if (q.get("day_pct") or 0) > 0 else "seo-down" if (q.get("day_pct") or 0) < 0 else "")}">{esc(fmt_pct(q.get("day_pct")))}</td>'
            f'<td class="seo-num">{esc(fmt_mcap(mcap_u, "USD"))}</td></tr>'
            for mcap_u, sym, name, mname, mslug, q, _ in ranked[:30]
        )

        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><a href="/regions">Regions</a><span>/</span><span>{esc(label)}</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">{esc(label)} Stock Markets — Indexes &amp; Leading Equities</h1>
  <p class="seo-sub">{esc(desc)}</p>
</section>
<div class="seo-hub-grid" style="margin-bottom:18px">{"".join(idx_cards)}</div>
<div class="seo-card">
  <h2>Largest {esc(label)} Public Companies (by ~USD Market Cap)</h2>
  <div class="seo-table-wrap">
    <table class="seo-table">
      <thead><tr><th>Ticker</th><th>Company</th><th>Index</th><th class="seo-num">Price</th><th class="seo-num">1D</th><th class="seo-num">Mkt Cap (~USD)</th></tr></thead>
      <tbody>{top_table}</tbody>
    </table>
  </div>
</div>"""
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"{label} Stock Markets — Live Indexes & Top Stocks | {SITE_NAME}",
            description=desc,
            canonical_path=f"/region/{slug}",
            body_html=body,
            active_nav="regions",
        )

    def render_sectors_page(self) -> str:
        quotes, funds = self._load_quotes_and_funds()
        grouped: dict[str, list[tuple[float, str, str, dict[str, Any], dict[str, Any], str]]] = {}
        for sym, info in self.stock_by_sym.items():
            if sym in SCREENER_EXCLUDE_SYMS:
                continue
            meta = self.company_sectors.get(sym) or {}
            sk = str(meta.get("s") or "").strip().lower()
            if sk not in self.sector_by_key:
                continue
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            mcap_u = mcap_to_usd(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD")
            grouped.setdefault(sk, []).append((mcap_u, sym, info["name"], q, f, str(meta.get("d") or "")))

        cards = []
        ld_items = []
        sector_summaries = []
        for idx, sec in enumerate(self.sectors, 1):
            sk = str(sec.get("key") or "").strip().lower()
            lbl = sec.get("label") or sk.title()
            items = sorted(grouped.get(sk) or [], key=lambda x: x[0], reverse=True)
            tot_mcap = sum(x[0] for x in items)
            day_moves = [x[3]["day_pct"] for x in items if x[3].get("day_pct") is not None and abs(x[3]["day_pct"]) < 60]
            avg_1d = (sum(day_moves) / len(day_moves)) if day_moves else None
            cls = "seo-up" if (avg_1d or 0) > 0 else ("seo-down" if (avg_1d or 0) < 0 else "")
            leaders = ", ".join(f"{x[1]}" for x in items[:4])
            dot = f'<span style="display:inline-block;width:9px;height:9px;border-radius:99px;background:{esc(sec.get("color") or "#1d5c38")};margin-right:7px"></span>'
            cards.append(
                f'<a class="seo-hub-card" href="/sector/{esc(sk)}">'
                f'<div class="seo-hub-name"><span>{dot}{esc(lbl)}</span><span class="{cls}">{esc(fmt_pct(avg_1d))}</span></div>'
                f'<div class="seo-hub-meta"><span>{len(items)} stocks · ~{esc(fmt_mcap(tot_mcap, "USD"))} cap</span></div>'
                f'<p class="seo-sub" style="margin:6px 0 0;font-size:12.5px">Leaders: {esc(leaders or "—")}</p>'
                f'</a>'
            )
            ld_items.append({"@type": "ListItem", "position": idx, "name": f"{lbl} Stocks", "url": f"{SITE_URL}/sector/{sk}"})
            sector_summaries.append(f"{lbl} ({len(items)} stocks, avg {fmt_pct(avg_1d)} 1D)")

        faq_html, faq_ld = render_faq_card_and_ld([
            (
                "Which global equity sectors does Trader News track?",
                f"Trader News classifies {len(self.stock_by_sym)} public companies across all {len(self.sectors)} GICS sectors: " + ", ".join(s.get("label", "") for s in self.sectors) + ".",
            ),
            (
                "How are sector stock tables ranked on Trader News?",
                "Every sector hub converts market capitalizations across USD, EUR, GBP, JPY, HKD, INR, AUD, KRW, and CHF into approximate USD so US, European, and Asia-Pacific sector leaders can be compared side by side.",
            ),
        ])
        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "Global Equity Sectors",
            "numberOfItems": len(ld_items),
            "itemListElement": ld_items,
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Sectors</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global Stock Market Sectors (All {len(self.sectors)} GICS Sectors)</h1>
  <p class="seo-sub">Live equal-weighted 1D sector moves, USD-normalized market cap totals, and plain-English company profiles across {len(self.stock_by_sym):,} global equities in the US, Europe, and Asia-Pacific.</p>
  <div class="seo-pills">
    <a class="seo-cta-btn" href="/?sectors=1">Open Interactive Sector Explorer →</a>
    <a class="seo-pill" href="/mega-caps">Mega-Caps</a>
    <a class="seo-pill" href="/dividends">Dividends</a>
    <a class="seo-pill" href="/value">Value</a>
  </div>
</section>
<div class="seo-hub-grid" style="margin-bottom:18px">{"".join(cards)}</div>
{faq_html}"""
        return render_layout(
            title=f"Global Stock Market Sectors — Live 11-Sector Scorecard | {SITE_NAME}",
            description="Track all 11 global stock market sectors (Technology, Financials, Healthcare, Industrials, Energy, Consumer, Utilities, Materials, Comms, Staples, Real Estate) with live prices and company profiles.",
            canonical_path="/sectors",
            body_html=body,
            json_ld=[item_list_ld] + ([faq_ld] if faq_ld else []),
            active_nav="sectors",
        )

    def render_sector_page(self, slug: str) -> tuple[int, str, str]:
        sec = self.sector_by_key.get(slug)
        if not sec:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Sector Not Found | {SITE_NAME}",
                description="This equity sector page was not found.",
                canonical_path=f"/sector/{slug}",
                body_html='<div class="seo-hero"><h1 class="seo-h1">Sector not found</h1><p class="seo-sub"><a href="/sectors">Browse all 11 global stock sectors →</a></p></div>',
                noindex=True,
            )
        lbl = sec.get("label") or slug.title()
        sec_syms = [
            sym for sym in self.stock_by_sym
            if sym not in SCREENER_EXCLUDE_SYMS and str((self.company_sectors.get(sym) or {}).get("s") or "").strip().lower() == slug
        ]
        quotes, funds = self._load_quotes_and_funds(sec_syms)
        rows_data = []
        reg_counts: dict[str, int] = {}
        for sym in sec_syms:
            info = self.stock_by_sym[sym]
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            mcap_u = mcap_to_usd(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD")
            mname = info["markets"][0]["name"] if info["markets"] else ""
            mslug = info["markets"][0]["slug"] if info["markets"] else ""
            reg = info["markets"][0].get("region", "") if info["markets"] else ""
            if reg:
                reg_counts[reg] = reg_counts.get(reg, 0) + 1
            mini = str((self.company_sectors.get(sym) or {}).get("d") or "")
            rows_data.append((mcap_u, sym, info["name"], mname, mslug, q, f, mini))
        rows_data.sort(key=lambda x: (x[0], 1 if x[5].get("price") is not None else 0), reverse=True)

        tot_mcap = sum(x[0] for x in rows_data)
        day_moves = [(x[5]["day_pct"], x[1], x[2]) for x in rows_data if x[5].get("day_pct") is not None and abs(x[5]["day_pct"]) < 60]
        avg_1d = (sum(x[0] for x in day_moves) / len(day_moves)) if day_moves else None
        top_gainer = max(day_moves, key=lambda x: x[0]) if day_moves else None
        top_gainer_lbl = f"{top_gainer[1]} ({fmt_pct(top_gainer[0])})" if top_gainer else "—"

        table_rows = []
        for idx, (mcap_u, sym, name, mname, mslug, q, f, mini) in enumerate(rows_data[:120], 1):
            dp = q.get("day_pct")
            dp_cls = "seo-up" if (dp or 0) > 0 else ("seo-down" if (dp or 0) < 0 else "")
            idx_html = f'<a href="/index/{esc(mslug)}" style="color:var(--seo-muted);font-size:12px">{esc(mname)}</a>' if mslug else ""
            mini_html = f'<div style="color:var(--seo-muted);font-size:12px;margin-top:2px">{esc(mini)}</div>' if mini else ""
            table_rows.append(
                f'<tr>'
                f'<td><strong>#{idx}</strong></td>'
                f'<td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a><div>{idx_html}</div></td>'
                f'<td><a href="/stock/{esc(quote(sym))}" style="color:var(--seo-ink);font-weight:600">{esc(name)}</a>{mini_html}</td>'
                f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
                f'<td class="seo-num {dp_cls}">{esc(fmt_pct(dp))}</td>'
                f'<td class="seo-num"><strong>{esc(fmt_mcap(mcap_u, "USD"))}</strong></td>'
                f'<td class="seo-num">{esc(fmt_pe(f))}</td>'
                f'<td class="seo-num">{esc(fmt_div(f))}</td>'
                f'</tr>'
            )

        top5_txt = ", ".join(f"{nm} ({sym}, {fmt_mcap(mu, 'USD')})" for mu, sym, nm, _, _, _, _, _ in rows_data[:5])
        md_brief = (
            f"Global {lbl} Stocks ({datetime.date.today().isoformat()}) — {len(rows_data)} companies · Avg 1D {fmt_pct(avg_1d)} · ~{fmt_mcap(tot_mcap, 'USD')} combined market cap:\n"
            + "\n".join(
                f"- **{nm} ({sym})**: {fmt_price(q.get('price'), q.get('currency') or '')} ({fmt_pct(q.get('day_pct'))}) — {mini}"
                for _, sym, nm, _, _, q, _, mini in rows_data[:6]
            )
            + f"\nFull sector hub: {SITE_URL}/sector/{slug}"
        )
        tweet_txt = f"Global {lbl} Stocks today: avg {fmt_pct(avg_1d)} across {len(rows_data)} companies (top mover: {top_gainer_lbl})."

        faq_html, faq_ld = render_faq_card_and_ld([
            (
                f"What are the largest {lbl} stocks worldwide?",
                f"The largest global {lbl} public companies tracked on Trader News by USD-normalized market cap include {top5_txt}.",
            ),
            (
                f"How is the global {lbl} sector performing today?",
                f"Across {len(day_moves)} actively quoted {lbl} stocks spanning the US, Europe, and Asia-Pacific, the equal-weighted 1D move is {fmt_pct(avg_1d)}, led by {top_gainer_lbl}.",
            ),
        ])
        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": f"Global {lbl} Stocks",
            "numberOfItems": len(rows_data),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": f"{nm} ({sym})", "url": f"{SITE_URL}/stock/{quote(sym)}"}
                for i, (_, sym, nm, _, _, _, _, _) in enumerate(rows_data[:20])
            ],
        }
        other_pills = "".join(
            f'<a class="seo-pill" href="/sector/{esc(s["key"])}">{esc(s["label"])}</a>'
            for s in self.sectors if s.get("key") != slug
        )
        reg_str = " · ".join(f"{k}: {v}" for k, v in sorted(reg_counts.items(), key=lambda kv: -kv[1]))
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><a href="/sectors">Sectors</a><span>/</span><span>{esc(lbl)}</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Global {esc(lbl)} Stocks — Live Prices, Market Cap &amp; Profiles</h1>
  <p class="seo-sub">Track {len(rows_data)} public {esc(lbl)} companies across US, European, and Asia-Pacific stock indexes with live quotes, plain-English business summaries, P/E ratios, and dividend yields.</p>
  <div class="seo-pills">
    <a class="seo-cta-btn" href="/?sectors=1&amp;sector={esc(slug)}">Explore {esc(lbl)} Live →</a>
    {f'<span class="seo-pill">{esc(reg_str)}</span>' if reg_str else ''}
  </div>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Tracked Stocks</div><div class="seo-stat-v">{len(rows_data)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Avg 1D Move</div><div class="seo-stat-v {pct_class(avg_1d)}">{esc(fmt_pct(avg_1d))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Combined Cap (~USD)</div><div class="seo-stat-v">{esc(fmt_mcap(tot_mcap, "USD"))}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Top Gainer (1D)</div><div class="seo-stat-v" style="font-size:15px">{esc(top_gainer_lbl)}</div></div>
  </div>
  {render_share_bar(f"{SITE_URL}/sector/{slug}", tweet_txt, md_brief)}
</section>
<div class="seo-card">
  <h2>Top {min(len(rows_data), 120)} Global {esc(lbl)} Stocks (Ranked by ~USD Market Cap)</h2>
  <div class="seo-table-wrap">
    <table class="seo-table">
      <thead><tr><th>#</th><th>Ticker</th><th>Company &amp; Business</th><th class="seo-num">Price</th><th class="seo-num">1D</th><th class="seo-num">Mkt Cap (~USD)</th><th class="seo-num">P/E</th><th class="seo-num">Div</th></tr></thead>
      <tbody>{"".join(table_rows)}</tbody>
    </table>
  </div>
</div>
<div class="seo-card">
  <h2>Other Global Equity Sectors</h2>
  <div class="seo-pills" style="margin-top:0">{other_pills}</div>
</div>
{faq_html}"""
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"Global {lbl} Stocks — Live Quotes, Market Cap & Profiles | {SITE_NAME}",
            description=f"Live list of {len(rows_data)} global {lbl} stocks (~{fmt_mcap(tot_mcap, 'USD')} combined market cap, avg {fmt_pct(avg_1d)} 1D) across US, Europe & Asia-Pacific.",
            canonical_path=f"/sector/{slug}",
            body_html=body,
            json_ld=[item_list_ld] + ([faq_ld] if faq_ld else []),
            active_nav="sectors",
        )

    def _load_5d_returns_map(self, quotes: dict[str, dict[str, Any]]) -> dict[str, float]:
        now = int(time.time())
        cutoff_1d = now - 9 * 86400
        cutoff_5d = now - 7 * 86400
        idx_syms = [m["symbol"] for m in self._canonical_markets() if m.get("symbol")]
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT symbol, ts, close FROM bars WHERE interval = '1d' AND ts >= ? AND close IS NOT NULL ORDER BY symbol, ts ASC",
                (cutoff_1d,),
            ).fetchall()
            idx_base: dict[str, float] = {}
            for sym in idx_syms:
                r = conn.execute(
                    "SELECT close FROM bars WHERE symbol = ? AND interval IN ('2m', '30m', '1d') AND ts >= ? AND close IS NOT NULL ORDER BY ts ASC LIMIT 1",
                    (sym, cutoff_5d),
                ).fetchone()
                if r and r["close"]:
                    idx_base[sym] = float(r["close"])
        first_by_sym: dict[str, list[float]] = {}
        for r in rows:
            first_by_sym.setdefault(r["symbol"], []).append(float(r["close"]))
        out: dict[str, float] = {}
        for sym, vals in first_by_sym.items():
            q = quotes.get(sym) or {}
            cur = q.get("price")
            if cur is None and vals:
                cur = vals[-1]
            base = vals[max(0, len(vals) - 6)] if len(vals) >= 2 else None
            if cur is not None and base and base > 0:
                pct = (float(cur) - base) / base * 100.0
                if math.isfinite(pct) and abs(pct) < 85.0:
                    out[sym] = pct
        for sym, base in idx_base.items():
            if sym in out:
                continue
            q = quotes.get(sym) or {}
            cur = q.get("price")
            if cur is not None and base > 0:
                pct = (float(cur) - base) / base * 100.0
                if math.isfinite(pct) and abs(pct) < 85.0:
                    out[sym] = pct
        return out

    def _build_topic_index(self) -> dict[str, dict[str, Any]]:
        skip = {"macro", "opinion", "technical", "company", "podcast", "funding", "news", "trendfocus"}
        arts = fetch_arc_articles()
        topics: dict[str, dict[str, Any]] = {}
        for a in arts:
            tags = [str(t).strip().lower() for t in (a.get("tags") or []) if str(t).strip()]
            clean = [t for t in tags if t not in skip and not t.startswith("geo:") and re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", t)]
            ts = int(a.get("time") or 0)
            dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d") if ts else ""
            for t in set(clean):
                entry = topics.setdefault(t, {"slug": t, "label": format_topic_label(t), "articles": [], "related": Counter(), "latest_ts": 0, "latest_date": ""})
                entry["articles"].append(a)
                if ts > entry["latest_ts"]:
                    entry["latest_ts"] = ts
                    entry["latest_date"] = dt
                for other in set(clean):
                    if other != t:
                        entry["related"][other] += 1
        for entry in topics.values():
            entry["articles"].sort(key=lambda x: int(x.get("time") or 0), reverse=True)
        return topics

    def _top_topics(self, min_count: int = 2, limit: int = 100) -> list[tuple[str, dict[str, Any]]]:
        tmap = self._build_topic_index()
        ranked = [(k, v) for k, v in tmap.items() if len(v["articles"]) >= min_count]
        ranked.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
        return ranked[:limit]

    @staticmethod
    def _norm_source_domain(url_or_dom: str) -> str:
        raw = (url_or_dom or "").strip().lower()
        if not raw:
            return ""
        host = domain_of(raw) if "://" in raw else raw.split("/")[0].split(":")[0]
        for pref in ("www.", "m.", "amp."):
            if host.startswith(pref):
                host = host[len(pref):]
        if host in SISTER_HOSTS or not re.match(r"^[a-z0-9][a-z0-9.-]{2,100}\.[a-z]{2,16}$", host):
            return ""
        return host

    def _build_source_index(self) -> dict[str, dict[str, Any]]:
        skip_tags = {"macro", "opinion", "technical", "company", "podcast", "funding", "news", "trendfocus"}
        arts = fetch_arc_articles()
        sources: dict[str, dict[str, Any]] = {}
        for a in arts:
            dom = self._norm_source_domain(a.get("url") or "")
            if not dom:
                continue
            ts = int(a.get("time") or 0)
            dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d") if ts else ""
            cat = str(a.get("category") or "markets").strip().lower()
            src_name = str(a.get("source") or "").strip()
            entry = sources.setdefault(dom, {
                "domain": dom,
                "names": Counter(),
                "articles": [],
                "categories": Counter(),
                "topics": Counter(),
                "latest_ts": 0,
                "latest_date": "",
            })
            if src_name and src_name.lower() != dom:
                entry["names"][src_name] += 1
            entry["articles"].append(a)
            entry["categories"][cat] += 1
            for t in (a.get("tags") or []):
                tl = str(t).strip().lower()
                if tl and tl not in skip_tags and not tl.startswith("geo:") and re.match(r"^[a-z0-9][a-z0-9-]{1,48}$", tl):
                    entry["topics"][tl] += 1
            if ts > entry["latest_ts"]:
                entry["latest_ts"] = ts
                entry["latest_date"] = dt
        for dom, entry in sources.items():
            entry["articles"].sort(key=lambda x: int(x.get("time") or 0), reverse=True)
            entry["label"] = entry["names"].most_common(1)[0][0] if entry["names"] else dom
            entry["primary_cat"] = entry["categories"].most_common(1)[0][0] if entry["categories"] else "markets"
        return sources

    def _top_sources(self, min_count: int = 2, limit: int = 120) -> list[tuple[str, dict[str, Any]]]:
        smap = self._build_source_index()
        ranked = [(k, v) for k, v in smap.items() if len(v["articles"]) >= min_count]
        ranked.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
        return ranked[:limit]

    def render_source_rss(self, raw_domain: str) -> tuple[int, str, str]:
        dom = self._norm_source_domain(raw_domain)
        smap = self._build_source_index()
        info = smap.get(dom)
        if not info:
            return 404, "text/plain; charset=utf-8", "Unknown source RSS feed"
        label = info["label"]
        items_xml = []
        for a in info["articles"][:50]:
            title = a.get("title") or "Untitled"
            link = a.get("url") or f"{SITE_URL}/"
            comments = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL
            ts = int(a.get("time") or time.time())
            pub_date = email.utils.formatdate(ts, usegmt=True)
            cat = (a.get("category") or "markets").title()
            desc = f"{label} ({dom}) — {cat} coverage curated on {SITE_NAME}."
            items_xml.append("\n".join([
                "    <item>",
                f"      <title>{esc(title)}</title>",
                f"      <link>{esc(link)}</link>",
                f'      <guid isPermaLink="false">{esc(link)}</guid>',
                f"      <pubDate>{esc(pub_date)}</pubDate>",
                f"      <comments>{esc(comments)}</comments>",
                f"      <description>{esc(desc)}</description>",
                "    </item>",
            ]))
        xml = "\n".join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
            "  <channel>",
            f"    <title>{esc(label)} ({esc(dom)}) — Curated on {SITE_NAME}</title>",
            f"    <link>{SITE_URL}/source/{esc(quote(dom))}</link>",
            f'    <atom:link href="{SITE_URL}/rss/source/{esc(quote(dom))}" rel="self" type="application/rss+xml" />',
            f"    <description>Curated market &amp; macro stories from {esc(label)} ({esc(dom)}) tracked on {SITE_NAME}.</description>",
            *items_xml,
            "  </channel>",
            "</rss>",
        ])
        return 200, "application/rss+xml; charset=utf-8", xml

    def render_sources_page(self) -> str:
        ranked = self._top_sources(min_count=2, limit=150)
        total_stories = sum(len(info["articles"]) for _, info in ranked)
        cat_counts: Counter = Counter(info["primary_cat"] for _, info in ranked)
        lucide_rss = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
        lucide_search = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>'
        cat_btns = [
            f'<button type="button" class="seo-chip is-src-filter is-active" data-cat="all" style="cursor:pointer;background:var(--seo-accent);color:#fff;border-color:var(--seo-accent)"><strong>All Sources</strong> ({len(ranked)})</button>'
        ]
        for cname, ccnt in cat_counts.most_common(8):
            cat_btns.append(
                f'<button type="button" class="seo-chip is-src-filter" data-cat="{esc(cname)}" style="cursor:pointer">'
                f'<strong>{esc(cname.title())}</strong> <span style="opacity:.7;font-size:12px">({ccnt})</span></button>'
            )
        rows = []
        for dom, info in ranked:
            fav = f"https://www.google.com/s2/favicons?domain={quote(dom)}&sz=32"
            lbl = info["label"]
            pcat = info["primary_cat"]
            sub_dom = f' <span style="color:var(--seo-muted);font-size:12px;font-weight:400">{esc(dom)}</span>' if lbl.lower() != dom else ""
            rows.append(
                f'<tr class="src-hub-row" data-cat="{esc(pcat)}" data-q="{esc((lbl + " " + dom + " " + pcat).lower())}">'
                f'<td><a href="/source/{esc(quote(dom))}" style="display:inline-flex;align-items:center;gap:8px;text-decoration:none;color:var(--seo-ink)">'
                f'<img src="{esc(fav)}" alt="" width="16" height="16" loading="lazy" style="border-radius:3px;flex-shrink:0">'
                f'<strong>{esc(lbl)}</strong>{sub_dom}</a></td>'
                f'<td><span class="seo-chip" style="padding:2px 8px;font-size:11.5px">{esc(pcat.title())}</span></td>'
                f'<td class="seo-num">{len(info["articles"])}</td>'
                f'<td>{esc(info["latest_date"] or "—")}</td>'
                f'<td><a href="/rss/source/{esc(quote(dom))}" style="display:inline-flex;align-items:center;gap:4px">{lucide_rss}<span>RSS</span></a></td>'
                f'</tr>'
            )
        faq_html, faq_ld = render_faq_card_and_ld([
            ("Which finance, macro, and quant sources does Trader News curate?", f"Trader News tracks {len(ranked)} recurring primary publications, central banks, research institutes, and independent market writers—including " + ", ".join(info["label"] for _, info in ranked[:6]) + "."),
            ("Can I subscribe to a single publication via RSS?", f"Yes. Every publication page at {SITE_URL}/source/<domain> includes a dedicated RSS 2.0 feed at {SITE_URL}/rss/source/<domain>, or you can import all 4 news.fyi sites in one click via {SITE_URL}/network.opml."),
        ])
        col_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"Curated Finance, Macro & Quant Sources Directory | {SITE_NAME}",
            "url": f"{SITE_URL}/sources",
            "description": f"Directory of {len(ranked)} primary central banks, institutional research desks, financial publications, and independent macro writers tracked on {SITE_NAME}.",
        }
        filter_js = """<script>(function(){
var activeCat='all',q='';
var inp=document.getElementById('src-search-input');
var btns=document.querySelectorAll('.is-src-filter');
var rows=document.querySelectorAll('.src-hub-row');
function apply(){
  var shown=0;
  rows.forEach(function(r){
    var ok=(activeCat==='all'||r.getAttribute('data-cat')===activeCat)&&(!q||(r.getAttribute('data-q')||'').indexOf(q)!==-1);
    r.style.display=ok?'':'none';
    if(ok)shown++;
  });
  var cnt=document.getElementById('src-shown-count');
  if(cnt)cnt.textContent=shown+' publications';
}
btns.forEach(function(b){b.addEventListener('click',function(){
  activeCat=b.getAttribute('data-cat')||'all';
  btns.forEach(function(x){var on=x===b;x.style.background=on?'var(--seo-accent)':'';x.style.color=on?'#fff':'';x.style.borderColor=on?'var(--seo-accent)':'';});
  apply();
});});
if(inp)inp.addEventListener('input',function(){q=(inp.value||'').trim().toLowerCase();apply();});
})();</script>"""
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Sources</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Curated Finance, Macro &amp; Quant Sources</h1>
  <p class="seo-sub">Every central bank, institutional research desk, earnings feed, and independent markets publication tracked on Trader News—with full archives and per-source RSS feeds.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Publications</div><div class="seo-stat-v">{len(ranked)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Curated Stories</div><div class="seo-stat-v">{total_stories:,}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Per-Source RSS</div><div class="seo-stat-v">100%</div></div>
  </div>
</section>
<div class="seo-card" style="margin-bottom:18px">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px">
    <div class="seo-chip-list" style="margin:0">{"".join(cat_btns)}</div>
    <label style="display:inline-flex;align-items:center;gap:6px;border:1px solid var(--seo-border);border-radius:8px;padding:6px 10px;background:var(--seo-surface)">
      {lucide_search}
      <input id="src-search-input" type="search" placeholder="Filter publications..." style="border:0;outline:0;background:transparent;color:var(--seo-ink);font-size:13px;width:180px">
    </label>
  </div>
  <div style="font-size:12.5px;color:var(--seo-muted);margin-bottom:10px" id="src-shown-count">{len(ranked)} publications</div>
  <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Publication</th><th>Primary Beat</th><th class="seo-num">Stories</th><th>Latest</th><th>Feed</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
</div>
{self._follow_strip_html()}
{faq_html}
{filter_js}"""
        return render_layout(
            title=f"Best Finance, Macro & Quant Sources ({len(ranked)} Publications) | {SITE_NAME}",
            description=f"Browse {len(ranked)} curated central banks, macro research desks, quantitative finance journals, and investing publications tracked on Trader News with dedicated RSS feeds.",
            canonical_path="/sources",
            body_html=body,
            json_ld=[col_ld] + ([faq_ld] if faq_ld else []),
            active_nav="sources",
        )

    def render_source_page(self, raw_domain: str) -> tuple[int, str, str]:
        dom = self._norm_source_domain(raw_domain)
        smap = self._build_source_index()
        info = smap.get(dom)
        if not info:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Source Not Found | {SITE_NAME}",
                description="Publication source not found on Trader News.",
                canonical_path=f"/source/{raw_domain}",
                body_html='<section class="seo-hero"><h1 class="seo-h1">Publication not found</h1><p class="seo-sub">Browse all curated publications in the <a href="/sources">Sources Directory</a>.</p></section>',
                noindex=True,
            )
        label = info["label"]
        arts = info["articles"]
        pcat = info["primary_cat"]
        fav = f"https://www.google.com/s2/favicons?domain={quote(dom)}&sz=64"
        lucide_rss = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
        lucide_copy = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
        lucide_ext = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'
        top_topics = info["topics"].most_common(10)
        topic_chips = "".join(
            f'<a class="seo-chip" href="/topic/{esc(quote(t))}">#{esc(t)} <span style="color:var(--seo-muted);font-size:12px">({c})</span></a>'
            for t, c in top_topics
        )
        rel_sources = [
            (od, oi) for od, oi in smap.items()
            if od != dom and oi["primary_cat"] == pcat and len(oi["articles"]) >= 2
        ]
        rel_sources.sort(key=lambda kv: (len(kv[1]["articles"]), kv[1]["latest_ts"]), reverse=True)
        rel_chips = "".join(
            f'<a class="seo-chip" href="/source/{esc(quote(od))}">{esc(oi["label"])} <span style="color:var(--seo-muted);font-size:12px">({len(oi["articles"])})</span></a>'
            for od, oi in rel_sources[:12]
        )
        rss_url = f"{SITE_URL}/rss/source/{quote(dom)}"
        md_brief = "\n".join(
            [f"## {label} ({dom}) — Curated on {SITE_NAME}", ""]
            + [f"- [{a.get('title', '')}]({a.get('url', '')})" for a in arts[:8]]
            + [f"\nArchive: {SITE_URL}/source/{dom} | RSS: {rss_url}"]
        )
        faq_html, faq_ld = render_faq_card_and_ld([
            (f"What stories from {label} ({dom}) does Trader News cover?", f"Trader News has curated {len(arts)} {pcat} stories from {label} ({dom}), including: " + "; ".join(str(a.get("title") or "") for a in arts[:3]) + "."),
            (f"How do I follow {label} via RSS on Trader News?", f"Add {rss_url} to Feedly, Inoreader, or NetNewsWire for curated updates from {label}, or browse all tracked publications at {SITE_URL}/sources."),
        ])
        col_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{label} ({dom}) — Curated Archive on {SITE_NAME}",
            "url": f"{SITE_URL}/source/{dom}",
            "dateModified": info["latest_date"] or datetime.date.today().isoformat(),
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(arts),
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "name": a.get("title") or "", "url": a.get("url") or f"{SITE_URL}/source/{dom}"}
                    for i, a in enumerate(arts[:15], 1)
                ],
            },
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><a href="/sources">Sources</a><span>/</span><span>{esc(dom)}</span></nav>
<section class="seo-hero">
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px">
    <img src="{esc(fav)}" alt="" width="32" height="32" style="border-radius:7px;border:1px solid var(--seo-border)">
    <div>
      <h1 class="seo-h1" style="margin:0">{esc(label)}</h1>
      <div style="font-size:13px;color:var(--seo-muted)">{esc(dom)} · Primary beat: {esc(pcat.title())}</div>
    </div>
  </div>
  <p class="seo-sub">Every curated article, research note, and market link from {esc(label)} ({esc(dom)}) archived on Trader News.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Curated Stories</div><div class="seo-stat-v">{len(arts)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Latest Curated</div><div class="seo-stat-v" style="font-size:15px">{esc(info["latest_date"] or "—")}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Primary Beat</div><div class="seo-stat-v" style="font-size:15px">{esc(pcat.title())}</div></div>
  </div>
  <div class="seo-share-bar">
    <button type="button" class="seo-cta-btn" data-copy-text="{esc(rss_url)}">{lucide_copy}<span>Copy Source RSS</span></button>
    <a class="seo-share-btn" href="/rss/source/{esc(quote(dom))}">{lucide_rss}<span>RSS XML</span></a>
    <a class="seo-share-btn" href="{esc(with_ref('https://' + dom))}" target="_blank" rel="nofollow ugc noopener"><span>Visit {esc(dom)}</span>{lucide_ext}</a>
    <button type="button" class="seo-share-btn" data-copy-text="{esc(md_brief)}">{lucide_copy}<span>Copy Markdown</span></button>
  </div>
</section>
{f'<div class="seo-card" style="margin-bottom:18px"><h2>Topics Covered by {esc(label)}</h2><div class="seo-chip-list">{topic_chips}</div></div>' if topic_chips else ''}
<div class="seo-card" style="margin-bottom:18px">
  <h2>Curated Archive ({len(arts)} Stories)</h2>
  <div class="seo-list">{"".join(self._article_row_html(a) for a in arts[:80])}</div>
</div>
{f'<div class="seo-card" style="margin-bottom:18px"><h2>Related {esc(pcat.title())} Publications</h2><div class="seo-chip-list">{rel_chips}</div></div>' if rel_chips else ''}
{self._follow_strip_html()}
{faq_html}"""
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"{label} ({dom}) — {len(arts)} Curated Market Articles & RSS | {SITE_NAME}",
            description=f"Browse {len(arts)} curated {pcat} stories and research notes from {label} ({dom}) on Trader News, with a dedicated RSS feed.",
            canonical_path=f"/source/{dom}",
            body_html=body,
            json_ld=[col_ld] + ([faq_ld] if faq_ld else []),
            active_nav="sources",
            noindex=(len(arts) < 2),
        )

    def render_topic_rss(self, slug: str) -> tuple[int, str, str]:
        tmap = self._build_topic_index()
        info = tmap.get(slug)
        if not info:
            return 404, "text/plain; charset=utf-8", "Unknown topic RSS feed"
        items_xml = []
        for a in info["articles"][:50]:
            title = a.get("title") or "Untitled"
            link = a.get("url") or f"{SITE_URL}/"
            comments = f"{SITE_URL}/item?id={a['id']}" if a.get("id") else SITE_URL
            ts = int(a.get("time") or time.time())
            pub_date = email.utils.formatdate(ts, usegmt=True)
            src = a.get("source") or domain_of(link)
            desc = f"{src} — {info['label']} coverage on Trader News." if src else f"{info['label']} coverage on Trader News."
            items_xml.append("\n".join([
                "    <item>",
                f"      <title>{esc(title)}</title>",
                f"      <link>{esc(link)}</link>",
                f'      <guid isPermaLink="false">{esc(link)}</guid>',
                f"      <pubDate>{esc(pub_date)}</pubDate>",
                f"      <comments>{esc(comments)}</comments>",
                f"      <description>{esc(desc)}</description>",
                "    </item>",
            ]))
        xml = "\n".join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
            "  <channel>",
            f"    <title>{esc(info['label'])} Market News | {SITE_NAME}</title>",
            f"    <link>{SITE_URL}/topic/{esc(quote(slug))}</link>",
            f'    <atom:link href="{SITE_URL}/rss/topic/{esc(quote(slug))}" rel="self" type="application/rss+xml" />',
            f"    <description>Curated {esc(info['label'])} articles, research, and podcasts on {SITE_NAME}.</description>",
            *items_xml,
            "  </channel>",
            "</rss>",
        ])
        return 200, "application/rss+xml; charset=utf-8", xml

    def _collect_podcasts(self) -> list[dict[str, Any]]:
        articles = fetch_arc_articles()
        out: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for a in articles:
            cat = str(a.get("category") or "").strip().lower()
            tags = [str(t).strip().lower() for t in (a.get("tags") or [])]
            url = str(a.get("url") or "").strip()
            ul = url.lower()
            is_pod = (
                cat == "podcast"
                or "podcast" in tags
                or "podcasts.apple.com" in ul
                or "open.spotify.com/episode/" in ul
                or "open.spotify.com/show/" in ul
            )
            if not is_pod:
                continue
            key = url or str(a.get("id") or a.get("title") or "")
            if key in seen_urls:
                continue
            seen_urls.add(key)
            title = str(a.get("title") or "Untitled Episode").strip()
            src = str(a.get("source") or "").strip()
            # Clean show name extraction
            show = ""
            if title.upper().startswith("AI:AM"):
                show = "AI:AM"
            elif ":" in title:
                prefix = title.split(":", 1)[0].strip()
                if 3 <= len(prefix) <= 32 and len(prefix.split()) <= 5 and not prefix.lower().startswith(("a ", "the ", "how ", "why ", "what ", "ep ")):
                    show = prefix
            if not show and src:
                cleaned_src = re.sub(r"\s*\((?:Apple Podcasts|Spotify|YouTube|Podcast)\)\s*$", "", src, flags=re.I).strip()
                if cleaned_src and cleaned_src.lower() not in ("youtube", "youtube.com", "apple podcasts", "spotify"):
                    show = cleaned_src
            if not show:
                show = domain_of(url) or "Podcast"
            ts = int(a.get("time") or 0)
            date_str = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%b %d, %Y").replace(" 0", " ") if ts else ""
            out.append({
                "id": a.get("id"),
                "title": title,
                "url": url,
                "show": show,
                "show_slug": slugify(show) if "slugify" in globals() else re.sub(r"[^a-z0-9]+", "-", show.lower()).strip("-"),
                "source": src or domain_of(url),
                "tags": [t for t in tags if t not in ("podcast", "macro", "opinion", "technical", "company", "funding") and not t.startswith("geo:")][:3],
                "time": ts,
                "date_str": date_str,
                "spotify_url": url if "open.spotify.com/episode/" in ul else "",
                "spotify_match": "episode" if "open.spotify.com/episode/" in ul else "none",
                "apple_url": url if "podcasts.apple.com/" in ul else "",
            })
        out.sort(key=lambda x: x["time"], reverse=True)
        try:
            import podcast_resolver as _pr
            with self.connect() as conn:
                resolved = _pr.resolve_batch_cached(
                    conn,
                    [{"url": p["url"], "title": p["title"], "source": p["show"]} for p in out[:80]],
                    max_live_resolves=4,
                )
            for p in out[:80]:
                r = resolved.get(p["url"])
                if r:
                    if r.get("spotifyUrl"):
                        p["spotify_url"] = r["spotifyUrl"]
                        p["spotify_match"] = r.get("spotifyMatch") or "episode"
                    if r.get("appleUrl"):
                        p["apple_url"] = r["appleUrl"]
        except Exception:
            pass
        return out

    def render_podcasts_page(self) -> str:
        pods = self._collect_podcasts()
        show_counts: Counter = Counter(p["show"] for p in pods)
        top_shows = show_counts.most_common(24)
        now_ts = time.time()
        fresh_7d = sum(1 for p in pods if p["time"] >= now_ts - 7 * 86400)
        is_vn = "venture" in SITE_URL.lower()
        site_noun = "Venture Capital, Startup & Founder" if is_vn else "Trading, Macro & Markets"
        utm_src = "venturenews.fyi" if is_vn else "tradernews.fyi"
        sub_copy = (
            f"Daily curated founder interviews, VC deep dives, and startup operator podcasts — every episode paired with one-tap Spotify and Apple Podcasts links plus a dedicated RSS feed."
            if is_vn else
            f"Daily curated macroeconomics, markets, quant finance, and investing podcasts — every episode paired with one-tap Spotify and Apple Podcasts links plus a dedicated RSS feed."
        )
        show_chips = [
            f'<button type="button" class="seo-chip is-pod-filter is-active" data-show="all" style="cursor:pointer;background:var(--seo-accent);color:#fff;border-color:var(--seo-accent)"><strong>All Shows</strong> ({len(pods)})</button>'
        ]
        for sname, scnt in top_shows:
            sslug = re.sub(r"[^a-z0-9]+", "-", sname.lower()).strip("-")
            show_chips.append(
                f'<button type="button" class="seo-chip is-pod-filter" data-show="{esc(sslug)}" style="cursor:pointer">'
                f'<strong>{esc(sname)}</strong> <span style="opacity:.7;font-size:12px">({scnt})</span></button>'
            )
        ep_cards = []
        md_lines = [f"# {SITE_NAME} — Curated {site_noun} Podcasts", f"Live hub: {SITE_URL}/podcasts | RSS: {SITE_URL}/rss/podcasts", ""]
        for p in pods[:80]:
            out_url = p["url"]
            if out_url and out_url.startswith("http") and "utm_source=" not in out_url:
                sep = "&" if "?" in out_url else "?"
                out_url = f"{out_url}{sep}utm_source={utm_src}&utm_medium=podcasts"
            tag_html = "".join(
                f'<a class="seo-chip" style="padding:2px 7px;font-size:11.5px" href="/topic/{esc(quote(t))}">#{esc(t)}</a>'
                for t in p["tags"]
            )
            disc_html = f'<a class="seo-share-btn" style="padding:4px 9px;font-size:12px" href="/item?id={esc(str(p["id"]))}">Discuss</a>' if p.get("id") else ""
            ext_ico = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="margin-left:3px;vertical-align:-1px"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>'
            sp_btn = (
                f'<a class="seo-share-btn" style="padding:4px 10px;font-size:12px;background:#edfbf2;border-color:#c6f0d6;color:#15803d;display:inline-flex;align-items:center" href="{esc(p["spotify_url"])}" target="_blank" rel="noopener">Spotify{ext_ico}</a>'
                if p.get("spotify_url") else ""
            )
            ap_btn = (
                f'<a class="seo-share-btn" style="padding:4px 10px;font-size:12px;background:#f5f0ff;border-color:#e2d4ff;color:#6d28d9;display:inline-flex;align-items:center" href="{esc(p["apple_url"])}" target="_blank" rel="noopener">Apple Podcasts{ext_ico}</a>'
                if p.get("apple_url") else ""
            )
            ep_cards.append(
                f'<article class="seo-card pod-hub-item" data-show="{esc(p["show_slug"])}" data-q="{esc((p["show"] + " " + p["title"] + " " + " ".join(p["tags"])).lower())}" style="margin-bottom:12px;padding:14px 16px">'
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:6px">'
                f'<span style="display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;color:var(--seo-accent)">{esc(p["show"])}</span>'
                f'<span style="font-size:12px;color:var(--seo-muted)">{esc(p["date_str"] or "Recent")}</span>'
                f'</div>'
                f'<h3 style="margin:0 0 10px;font-size:16px;line-height:1.35"><a href="{esc(out_url or (SITE_URL + "/"))}" target="_blank" rel="noopener" style="color:var(--seo-ink);text-decoration:none">{esc(p["title"])}</a></h3>'
                f'<div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px">'
                f'{sp_btn}{ap_btn}'
                f'{disc_html}{tag_html}'
                f'</div></article>'
            )
            if len(md_lines) < 13:
                bits = [x for x in ([f"[Spotify]({p['spotify_url']})" if p.get("spotify_url") else "", f"[Apple]({p['apple_url']})" if p.get("apple_url") else ""]) if x]
                suffix = (" — " + " · ".join(bits)) if bits else ""
                md_lines.append(f"- **{p['show']}**: [{p['title']}]({p['url']}){suffix}")
        md_blob = "\n".join(md_lines)
        tweet_text = f"Curated {site_noun} Podcasts ({len(pods)} episodes across {len(show_counts)} shows) with 1-tap Spotify & Apple links on {SITE_NAME}"
        x_href = f"https://x.com/intent/tweet?text={quote(tweet_text)}&url={quote(SITE_URL + '/podcasts')}"
        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"Best {site_noun} Podcasts | {SITE_NAME}",
            "url": f"{SITE_URL}/podcasts",
            "description": sub_copy,
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(pods[:30]),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": idx + 1,
                        "item": {
                            "@type": "PodcastEpisode",
                            "name": p["title"],
                            "url": p["url"] or f"{SITE_URL}/podcasts",
                            "partOfSeries": {"@type": "PodcastSeries", "name": p["show"]},
                        },
                    }
                    for idx, p in enumerate(pods[:30])
                ],
            },
        }
        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"What are the best {site_noun.lower()} podcasts tracked on {SITE_NAME}?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"{SITE_NAME} currently tracks {len(pods)} curated episodes across {len(show_counts)} shows including " + (", ".join(s for s, _ in top_shows[:6]) or "leading industry podcasts") + ".",
                    },
                },
                {
                    "@type": "Question",
                    "name": "Can I open episodes directly on Spotify or Apple Podcasts?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "Yes. Every podcast card on the live feed and on /podcasts includes one-tap Spotify and Apple Podcasts links alongside the original episode URL and discussion thread.",
                    },
                },
                {
                    "@type": "Question",
                    "name": f"Is there an RSS feed just for {SITE_NAME} podcasts?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"Yes — subscribe directly to {SITE_URL}/rss/podcasts in Feedly, Inoreader, NetNewsWire, or any RSS client.",
                    },
                },
            ],
        }
        filter_script = """<script>
(function(){
  var chips=document.querySelectorAll(".is-pod-filter");
  var items=document.querySelectorAll(".pod-hub-item");
  var inp=document.getElementById("pod-hub-search");
  var curShow="all";
  function apply(){
    var q=(inp&&inp.value||"").trim().toLowerCase();
    items.forEach(function(el){
      var okShow=(curShow==="all")||(el.getAttribute("data-show")===curShow);
      var okQ=(!q)||(el.getAttribute("data-q")||"").indexOf(q)!==-1;
      el.style.display=(okShow&&okQ)?"":"none";
    });
  }
  chips.forEach(function(c){
    c.addEventListener("click",function(){
      curShow=c.getAttribute("data-show")||"all";
      chips.forEach(function(x){
        var on=(x===c);
        x.classList.toggle("is-active",on);
        x.style.background=on?"var(--seo-accent)":"";
        x.style.color=on?"#fff":"";
        x.style.borderColor=on?"var(--seo-accent)":"";
      });
      apply();
    });
  });
  if(inp) inp.addEventListener("input",apply);
  var copyBtn=document.getElementById("pod-copy-md");
  if(copyBtn){
    copyBtn.addEventListener("click",function(){
      var txt=copyBtn.getAttribute("data-md")||"";
      if(navigator.clipboard&&txt){navigator.clipboard.writeText(txt).then(function(){copyBtn.textContent="Copied Markdown ✓";setTimeout(function(){copyBtn.textContent="Copy Roundup (Markdown)";},1800);});}
    });
  }
})();
</script>"""
        body = f"""
<nav class="seo-crumb"><a href="/">{esc(SITE_NAME)}</a><span>/</span><span>Podcasts</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Curated {esc(site_noun)} Podcasts</h1>
  <p class="seo-sub">{esc(sub_copy)}</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Curated Episodes</div><div class="seo-stat-v">{len(pods)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Tracked Shows</div><div class="seo-stat-v">{len(show_counts)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Added (7D)</div><div class="seo-stat-v">{fresh_7d}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Podcasts RSS</div><div class="seo-stat-v"><a href="/rss/podcasts" style="color:inherit;text-decoration:none">/rss/podcasts</a></div></div>
  </div>
  <div class="seo-share-bar">
    <a class="seo-share-btn" href="/?tab=podcast">Live Podcasts Tab →</a>
    <a class="seo-share-btn" href="/rss/podcasts">Podcasts RSS Feed</a>
    <a class="seo-share-btn" href="{esc(x_href)}" target="_blank" rel="noopener">Share on X ↗</a>
    <button type="button" id="pod-copy-md" class="seo-share-btn" data-md="{esc(md_blob)}">Copy Roundup (Markdown)</button>
  </div>
</section>
<div class="seo-card" style="margin-bottom:18px">
  <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
    <h2 style="margin:0">Filter by Show ({len(top_shows)})</h2>
    <input id="pod-hub-search" type="search" placeholder="Filter episodes, guests, or shows…" aria-label="Filter podcast episodes" style="padding:7px 11px;border:1px solid var(--seo-border);border-radius:8px;font:inherit;font-size:13px;min-width:0;width:100%;max-width:260px;background:var(--seo-bg);color:var(--seo-ink)">
  </div>
  <div class="seo-chip-list">{"".join(show_chips)}</div>
</div>
<section aria-label="Curated podcast episodes">
  {"".join(ep_cards) or '<div class="seo-card"><p>Fresh podcast episodes are curated daily — check back shortly.</p></div>'}
</section>
{filter_script}"""
        return render_layout(
            title=f"Best {site_noun} Podcasts ({len(pods)} Curated Episodes) | {SITE_NAME}",
            description=sub_copy,
            canonical_path="/podcasts",
            body_html=body,
            json_ld=[item_list_ld, faq_ld],
            active_nav="podcasts",
            og_image=f"{SITE_URL}/og/podcasts.png",
        )


    def render_topics_page(self) -> str:
        ranked = self._top_topics(min_count=2, limit=120)
        chips = "".join(
            f'<a class="seo-chip" href="/topic/{esc(quote(slug))}"><strong>{esc(info["label"])}</strong> '
            f'<span style="color:var(--seo-muted);font-size:12px">({len(info["articles"])})</span></a>'
            for slug, info in ranked
        )
        rows = "".join(
            f'<tr><td><a href="/topic/{esc(quote(slug))}"><strong>{esc(info["label"])}</strong></a></td>'
            f'<td class="seo-num">{len(info["articles"])}</td>'
            f'<td>{esc(info["latest_date"] or "—")}</td>'
            f'<td><a href="/rss/topic/{esc(quote(slug))}">RSS ↗</a></td></tr>'
            for slug, info in ranked[:40]
        )
        ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"Curated Market Topics | {SITE_NAME}",
            "url": f"{SITE_URL}/topics",
            "description": f"Browse {len(ranked)} curated market, macro, and sector research topics with dedicated RSS feeds on {SITE_NAME}.",
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Topics</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Curated Market &amp; Finance Topics</h1>
  <p class="seo-sub">Browse {len(ranked)} active research themes across macroeconomics, equities, semiconductors, energy, credit, and quantitative finance—each with its own archive and RSS feed.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Active Topics</div><div class="seo-stat-v">{len(ranked)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Top Theme</div><div class="seo-stat-v" style="font-size:15px">{esc(ranked[0][1]["label"]) if ranked else "—"}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Per-Topic RSS</div><div class="seo-stat-v">100%</div></div>
  </div>
</section>
<div class="seo-card" style="margin-bottom:18px">
  <h2>All Topics ({len(ranked)})</h2>
  <div class="seo-chip-list">{chips}</div>
</div>
<div class="seo-card">
  <h2>Most Active Research Beats</h2>
  <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Topic</th><th class="seo-num">Stories</th><th>Latest</th><th>Feed</th></tr></thead><tbody>{rows}</tbody></table></div>
</div>"""
        return render_layout(
            title=f"Market & Finance Topics Directory ({len(ranked)} Themes) | {SITE_NAME}",
            description=f"Explore {len(ranked)} curated market and investing topics on Trader News including semiconductors, AI infrastructure, earnings, valuation, energy, and macro research.",
            canonical_path="/topics",
            body_html=body,
            json_ld=[ld],
            active_nav="topics",
        )

    def render_topic_page(self, slug: str) -> tuple[int, str, str]:
        tmap = self._build_topic_index()
        info = tmap.get(slug)
        if not info:
            return 404, "text/html; charset=utf-8", render_layout(
                title=f"Topic Not Found | {SITE_NAME}",
                description="Topic not found on Trader News.",
                canonical_path=f"/topic/{slug}",
                body_html=f'<section class="seo-hero"><h1 class="seo-h1">Topic not found</h1><p class="seo-sub">Browse all active market themes in the <a href="/topics">Topics Directory</a>.</p></section>',
            )
        label = info["label"]
        arts = info["articles"]
        cats = Counter((a.get("category") or "markets").lower() for a in arts)
        rel = [(rslug, cnt) for rslug, cnt in info["related"].most_common(12) if rslug in tmap and len(tmap[rslug]["articles"]) >= 2]
        rel_chips = "".join(
            f'<a class="seo-chip" href="/topic/{esc(quote(rs))}">{esc(tmap[rs]["label"])} <span style="color:var(--seo-muted);font-size:12px">({len(tmap[rs]["articles"])})</span></a>'
            for rs, _ in rel
        )
        md_brief = "\n".join(
            [f"## {label} — Trader News", ""]
            + [f"- [{a.get('title', '')}]({a.get('url', '')}) ({a.get('source') or domain_of(a.get('url') or '')})" for a in arts[:8]]
            + [f"\nFull archive: {SITE_URL}/topic/{slug}"]
        )
        faq_html, faq_ld = render_faq_card_and_ld([
            (f"What is the latest {label} market news?", f"Trader News tracks {len(arts)} curated {label} stories, including: " + "; ".join(str(a.get("title") or "") for a in arts[:3]) + "."),
            (f"How can I follow {label} updates automatically?", f"Subscribe to the dedicated {label} RSS feed at {SITE_URL}/rss/topic/{slug} or filter live on {SITE_URL}/?q={slug}."),
        ])
        col_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{label} — Market News & Analysis",
            "url": f"{SITE_URL}/topic/{slug}",
            "dateModified": info["latest_date"] or datetime.date.today().isoformat(),
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(arts),
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "name": a.get("title") or "", "url": a.get("url") or f"{SITE_URL}/topic/{slug}"}
                    for i, a in enumerate(arts[:15], 1)
                ],
            },
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><a href="/topics">Topics</a><span>/</span><span>{esc(label)}</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">{esc(label)} — Market News &amp; Analysis</h1>
  <p class="seo-sub">Curated {esc(label)} research, company coverage, macro commentary, and podcasts tracked on Trader News.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Curated Stories</div><div class="seo-stat-v">{len(arts)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Latest Update</div><div class="seo-stat-v" style="font-size:15px">{esc(info["latest_date"] or "—")}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Top Beat</div><div class="seo-stat-v" style="font-size:15px">{esc(cats.most_common(1)[0][0].title()) if cats else "Markets"}</div></div>
  </div>
  <div class="seo-share-bar">
    <a class="seo-share-btn" href="/rss/topic/{esc(quote(slug))}">Topic RSS Feed</a>
    <a class="seo-share-btn" href="/?q={esc(quote(slug))}">Filter on Live Feed →</a>
    <button type="button" class="seo-share-btn" data-copy-text="{esc(md_brief)}">Copy Markdown Brief</button>
  </div>
</section>
<div class="seo-card" style="margin-bottom:18px">
  <h2>Curated {esc(label)} Stories ({len(arts)})</h2>
  <div class="seo-list">{"".join(self._article_row_html(a) for a in arts[:60])}</div>
</div>
{f'<div class="seo-card" style="margin-bottom:18px"><h2>Related Market Topics</h2><div class="seo-chip-list">{rel_chips}</div></div>' if rel_chips else ''}
{faq_html}"""
        return 200, "text/html; charset=utf-8", render_layout(
            title=f"{label} Market News, Research & Analysis ({len(arts)} Stories) | {SITE_NAME}",
            description=f"Follow {len(arts)} curated {label} market articles, institutional commentary, and podcasts on Trader News—plus a dedicated RSS feed.",
            canonical_path=f"/topic/{slug}",
            body_html=body,
            json_ld=[col_ld] + ([faq_ld] if faq_ld else []),
            active_nav="topics",
        )

    def render_today_page(self) -> str:
        mkts = self._canonical_markets()
        quotes, _funds = self._load_quotes_and_funds()
        today_dt = datetime.date.today()
        today_iso = today_dt.isoformat()
        today_label = today_dt.strftime("%b %d, %Y").replace(" 0", " ")

        # Collect movers & sector equal-weighted 1D moves
        movers = []
        sector_moves: dict[str, list[float]] = {}
        for sym, info in self.stock_by_sym.items():
            if sym in SCREENER_EXCLUDE_SYMS:
                continue
            q = quotes.get(sym) or {}
            dp = q.get("day_pct")
            if q.get("price") is not None and dp is not None and abs(dp) < 60:
                mname = info["markets"][0]["name"] if info["markets"] else ""
                movers.append((dp, sym, info["name"], mname, q))
                sk = str((self.company_sectors.get(sym) or {}).get("s") or "").strip().lower()
                if sk in self.sector_by_key:
                    sector_moves.setdefault(sk, []).append(dp)
        gainers = sorted(movers, key=lambda x: x[0], reverse=True)[:10]
        losers = sorted(movers, key=lambda x: x[0])[:10]
        mover_all = gainers + losers

        # Batch-load sparklines for 14 indexes (prefer 5m intraday, fallback 1d) + 20 movers (1d 30-day)
        idx_syms = [m.get("symbol", "") for m in mkts if m.get("symbol")]
        mover_syms = [sym for _, sym, _, _, _ in mover_all]
        idx_sparks_5m = self._load_sparklines_batch(idx_syms, interval="5m", limit=60)
        idx_sparks_1d = self._load_sparklines_batch(idx_syms, interval="1d", limit=30)
        mover_sparks_1d = self._load_sparklines_batch(mover_syms, interval="1d", limit=30)

        # Load curated articles once for both feed list & tying onto mover company records
        all_arts = fetch_arc_articles()
        cutoff_36h = time.time() - 36 * 3600
        today_arts = [a for a in all_arts if int(a.get("time") or 0) >= cutoff_36h][:18] or all_arts[:14]

        # Build 14 Global Indexes (Chart View + List View)
        up_idx = 0
        best_idx = None
        best_dp = -999.0
        idx_chart_cards = []
        idx_list_rows = []
        for m in mkts:
            sym = m.get("symbol", "")
            q = quotes.get(sym) or {}
            p = q.get("price")
            dp = q.get("day_pct")
            if dp is not None:
                if dp >= 0:
                    up_idx += 1
                if dp > best_dp:
                    best_dp = dp
                    best_idx = (m["name"], dp)
            is_up = (dp is not None and dp >= 0)
            tone_cls = "is-up" if (dp is not None and dp > 0) else ("is-down" if (dp is not None and dp < 0) else "")
            reg = str(m.get("region") or "").strip()
            reg_key = "us" if "us" in reg.lower() else ("europe" if "eu" in reg.lower() else "asia")
            cnt_stocks = len(m.get("constituents") or [])
            pts = idx_sparks_5m.get(sym) if len(idx_sparks_5m.get(sym) or []) >= 6 else (idx_sparks_1d.get(sym) or [])
            spark_card = self._compact_spark_svg(pts, up=is_up, width=160, height=42)
            spark_mini = self._compact_spark_svg(pts, up=is_up, width=92, height=24)
            idx_chart_cards.append(
                f'<a class="tn-idx-card {tone_cls}" href="/index/{esc(m["slug"])}" data-idx-reg="{reg_key}">'
                f'<div><div class="tn-idx-top"><span class="tn-idx-name">{esc(m["name"])}</span><span class="tn-idx-reg">{esc(reg)}</span></div>'
                f'<div class="tn-idx-meta">{cnt_stocks} stocks</div></div>'
                f'<div class="tn-idx-spark">{spark_card}</div>'
                f'<div class="tn-idx-foot"><span class="tn-idx-px">{esc(fmt_price(p))}</span><span class="tn-pct {tone_cls}">{esc(fmt_pct(dp))}</span></div>'
                f'</a>'
            )
            idx_list_rows.append(
                f'<a class="tn-idx-list-row" href="/index/{esc(m["slug"])}" data-idx-reg="{reg_key}">'
                f'<div style="min-width:0"><div class="tn-idx-name">{esc(m["name"])}</div><div class="tn-idx-meta">{esc(reg)} · {cnt_stocks} stocks</div></div>'
                f'<div class="tn-idx-list-spark" style="height:24px">{spark_mini}</div>'
                f'<div class="tn-idx-px" style="text-align:right">{esc(fmt_price(p))}</div>'
                f'<div class="tn-pct {tone_cls}" style="text-align:right">{esc(fmt_pct(dp))}</div>'
                f'</a>'
            )

        # Build Sectors strip
        sec_ranked = []
        for sec in self.sectors:
            sk = str(sec.get("key") or "").strip().lower()
            vals = sector_moves.get(sk) or []
            if vals:
                sec_ranked.append((sum(vals) / len(vals), sk, sec.get("label") or sk.title()))
        sec_ranked.sort(key=lambda x: x[0], reverse=True)
        top_sec_lbl = f"{sec_ranked[0][2]} ({fmt_pct(sec_ranked[0][0])})" if sec_ranked else ""
        sec_chips = "".join(
            f'<a class="tn-sec-chip" href="/sector/{esc(sk)}"><span>{esc(lbl)}</span>'
            f'<span class="tn-pct {"is-up" if avg >= 0 else "is-down"}">{esc(fmt_pct(avg))}</span></a>'
            for avg, sk, lbl in sec_ranked
        )

        # Build Movers (Chart Cards + List Rows) with descriptions & tied Trader News articles
        news_ico = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/></svg>'
        mover_chart_cards = []
        mover_list_rows = []
        movers_with_news = 0

        for direction, group in (("gainer", gainers), ("loser", losers)):
            for pct, sym, name, mname, q in group:
                is_up = pct >= 0
                tone = "is-up" if is_up else "is-down"
                pts = mover_sparks_1d.get(sym) or []
                spark_lg = self._compact_spark_svg(pts, up=is_up, width=280, height=48)
                spark_sm = self._compact_spark_svg(pts, up=is_up, width=106, height=26)
                desc = self._company_mini_desc(sym)
                sk = str((self.company_sectors.get(sym) or {}).get("s") or "").strip().lower()
                sec_obj = self.sector_by_key.get(sk) or {}
                sec_badge = (
                    f'<a class="tn-sec-badge" href="/sector/{esc(sk)}" style="background:{sec_obj.get("bg", "#f1f5f9")};color:{sec_obj.get("ink", "#334155")}">{esc(sec_obj.get("short") or sec_obj.get("label") or sk)}</a>'
                    if sk and sec_obj else ""
                )
                px_str = fmt_price(q.get("price"), q.get("currency") or "")
                rel_arts = self._match_company_articles(sym, name, all_arts, limit=2)
                has_news = "1" if rel_arts else "0"
                if rel_arts:
                    movers_with_news += 1

                # Tied news block for Chart Card
                if rel_arts:
                    rel_items = []
                    for ra in rel_arts:
                        rdom = self._norm_source_domain(ra.get("url") or "") or domain_of(ra.get("url") or "")
                        rage = self._fmt_rel_age(int(ra.get("time") or 0))
                        rel_items.append(
                            f'<div><a class="tn-co-news-link" href="{esc(with_ref(ra.get("url") or "/"))}" target="_blank" rel="nofollow ugc noopener">{esc(ra.get("title") or "")}</a>'
                            f'<span class="tn-co-news-meta">{esc(rdom)}{f" · {esc(rage)}" if rage else ""}</span></div>'
                        )
                    card_news_html = f'<div class="tn-co-news"><span class="tn-co-news-lbl">{news_ico}<span>Related on Trader News</span></span>{"".join(rel_items)}</div>'
                    list_news_pills = "".join(
                        f'<a class="tn-co-news-pill" href="{esc(with_ref(ra.get("url") or "/"))}" target="_blank" rel="nofollow ugc noopener">{news_ico}<span>{esc(ra.get("title") or "")}</span></a>'
                        for ra in rel_arts
                    )
                    list_news_html = f'<div class="tn-co-list-news">{list_news_pills}</div>'
                else:
                    card_news_html = ""
                    list_news_html = ""

                desc_card = f'<p class="tn-co-desc">{esc(desc)}</p>' if desc else '<div style="height:12px"></div>'
                desc_list = f'<div class="tn-co-list-desc">{esc(desc)}</div>' if desc else ""
                chart_box = f'<div class="tn-co-chart-box {tone}">{spark_lg}</div>' if spark_lg else ""

                mover_chart_cards.append(
                    f'<article class="tn-co-card" data-mv-dir="{direction}" data-mv-news="{has_news}">'
                    f'<div class="tn-co-top">'
                    f'<div class="tn-co-head">'
                    f'<div class="tn-co-title-row"><a class="tn-ticker" href="/stock/{esc(quote(sym))}">{esc(sym)}</a>'
                    f'<a class="tn-co-name" href="/stock/{esc(quote(sym))}">{esc(name)}</a></div>'
                    f'<div class="tn-co-badges">{sec_badge}{f"<span>{esc(mname)}</span>" if mname else ""}</div>'
                    f'</div>'
                    f'<div class="tn-co-price-col"><div class="tn-co-px">{esc(px_str)}</div><div class="tn-pct {tone}">{esc(fmt_pct(pct))}</div></div>'
                    f'</div>'
                    f'{chart_box}{desc_card}{card_news_html}'
                    f'</article>'
                )
                mover_list_rows.append(
                    f'<div class="tn-co-list-row" data-mv-dir="{direction}" data-mv-news="{has_news}">'
                    f'<div class="tn-co-list-main">'
                    f'<div style="min-width:0">'
                    f'<div class="tn-co-title-row"><a class="tn-ticker" href="/stock/{esc(quote(sym))}">{esc(sym)}</a>'
                    f'<a class="tn-co-name" href="/stock/{esc(quote(sym))}">{esc(name)}</a>{sec_badge}</div>'
                    f'{desc_list}'
                    f'</div>'
                    f'<div class="tn-co-list-spark" style="height:26px">{spark_sm}</div>'
                    f'<div class="tn-co-px tn-co-list-px" style="text-align:right">{esc(px_str)}</div>'
                    f'<div class="tn-pct {tone}" style="text-align:right">{esc(fmt_pct(pct))}</div>'
                    f'</div>'
                    f'{list_news_html}'
                    f'</div>'
                )

        # Icons (100% authentic Lucide inline SVGs)
        ico_grid = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>'
        ico_list = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>'
        ico_prev = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>'

        ed_dates = self._daily_edition_dates()
        prev_ed = next((d for d in ed_dates if d < today_iso), None)
        try:
            prev_lbl = datetime.date.fromisoformat(prev_ed).strftime("%b %d").replace(" 0", " ") if prev_ed else ""
        except Exception:
            prev_lbl = prev_ed or ""

        best_idx_lbl = f"{best_idx[0]} ({fmt_pct(best_idx[1])})" if best_idx else ""
        sub_bits = [f"<strong>{up_idx}/{len(mkts)} indexes green</strong>"]
        if best_idx_lbl:
            sub_bits.append(f"Strongest: {esc(best_idx_lbl)}")
        if top_sec_lbl:
            sub_bits.append(f"Top sector: {esc(top_sec_lbl)}")
        sub_bits.append(f"{len(today_arts)} stories")
        sub_line = " &middot; ".join(sub_bits)

        head_nav = (
            '<div class="tn-head-nav">'
            + (f'<a class="tn-pill-link" href="/daily/{esc(prev_ed)}">{ico_prev}<span>{esc(prev_lbl)}</span></a>' if prev_ed else "")
            + '<a class="tn-pill-link is-active" href="/today">Today</a>'
            + '<a class="tn-pill-link" href="/this-week">7-Day</a>'
            + '<a class="tn-pill-link" href="/archive">Archive</a>'
            + '</div>'
        )

        feed_rows_html = "".join(self._tn_native_feed_row(a) for a in today_arts)
        news_ld = {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": f"Global Markets Today — {today_label}",
            "datePublished": f"{today_iso}T08:30:00Z",
            "dateModified": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mainEntityOfPage": f"{SITE_URL}/today",
            "image": [f"{SITE_URL}/og/today.png"],
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        }

        today_js = """
<script>(function(){
  // 1. News category filter
  var feedBox = document.getElementById('tn-today-feed');
  if (feedBox) {
    feedBox.querySelectorAll('[data-cat-filter]').forEach(function(btn){
      btn.addEventListener('click', function(){
        var cat = btn.getAttribute('data-cat-filter') || 'all';
        feedBox.querySelectorAll('[data-cat-filter]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
        feedBox.querySelectorAll('.tn-feed-row').forEach(function(row){
          row.style.display = (cat === 'all' || row.getAttribute('data-feed-cat') === cat) ? '' : 'none';
        });
      });
    });
  }
  // 2. Global Indexes region filter + Chart/List toggle
  var idxBox = document.getElementById('tn-today-indexes');
  if (idxBox) {
    var idxReg = 'all', idxMode = 'chart';
    function syncIdx() {
      var g = document.getElementById('tn-idx-chart');
      var l = document.getElementById('tn-idx-list');
      if (g) g.style.display = idxMode === 'chart' ? '' : 'none';
      if (l) l.style.display = idxMode === 'list' ? '' : 'none';
      idxBox.querySelectorAll('[data-idx-reg]').forEach(function(el){
        el.style.display = (idxReg === 'all' || el.getAttribute('data-idx-reg') === idxReg) ? '' : 'none';
      });
    }
    idxBox.querySelectorAll('[data-reg-btn]').forEach(function(btn){
      btn.addEventListener('click', function(){
        idxReg = btn.getAttribute('data-reg-btn') || 'all';
        idxBox.querySelectorAll('[data-reg-btn]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
        syncIdx();
      });
    });
    idxBox.querySelectorAll('[data-idx-view]').forEach(function(btn){
      btn.addEventListener('click', function(){
        idxMode = btn.getAttribute('data-idx-view') || 'chart';
        idxBox.querySelectorAll('[data-idx-view]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
        syncIdx();
      });
    });
  }
  // 3. Movers filter (Gainers | Losers | All | With News) + Chart/List toggle
  var mvBox = document.getElementById('tn-today-movers');
  if (mvBox) {
    var mvTab = 'all', mvMode = 'chart';
    function syncMv() {
      var g = document.getElementById('tn-mv-chart');
      var l = document.getElementById('tn-mv-list');
      if (g) g.style.display = mvMode === 'chart' ? '' : 'none';
      if (l) l.style.display = mvMode === 'list' ? '' : 'none';
      mvBox.querySelectorAll('[data-mv-dir]').forEach(function(el){
        var dir = el.getAttribute('data-mv-dir');
        var hasN = el.getAttribute('data-mv-news') === '1';
        var ok = mvTab === 'all' || (mvTab === 'news' ? hasN : dir === mvTab);
        el.style.display = ok ? '' : 'none';
      });
    }
    mvBox.querySelectorAll('[data-mv-tab]').forEach(function(btn){
      btn.addEventListener('click', function(){
        mvTab = btn.getAttribute('data-mv-tab') || 'all';
        mvBox.querySelectorAll('[data-mv-tab]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
        syncMv();
      });
    });
    mvBox.querySelectorAll('[data-mv-view]').forEach(function(btn){
      btn.addEventListener('click', function(){
        mvMode = btn.getAttribute('data-mv-view') || 'chart';
        mvBox.querySelectorAll('[data-mv-view]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
        syncMv();
      });
    });
  }
})();</script>"""

        news_tab_btn = f'<button type="button" class="tn-seg-btn" data-mv-tab="news">With News ({movers_with_news})</button>' if movers_with_news > 0 else ""
        body = f"""
<nav class="tn-crumb"><a href="/">Trader News</a><span>/</span><span>Today</span></nav>
<div class="tn-head">
  <div>
    <h1 class="tn-title">Global Markets Today — {esc(today_label)}</h1>
    <p class="tn-sub">{sub_line}</p>
  </div>
  {head_nav}
</div>

<section class="tn-section" id="tn-today-indexes">
  <div class="tn-sec-bar">
    <h2 class="tn-sec-h2">Index Changes <span class="tn-cnt">{len(mkts)}</span></h2>
    <div class="tn-sec-controls">
      <div class="tn-seg" role="tablist" aria-label="Filter indexes by region">
        <button type="button" class="tn-seg-btn is-active" data-reg-btn="all">All</button>
        <button type="button" class="tn-seg-btn" data-reg-btn="us">US</button>
        <button type="button" class="tn-seg-btn" data-reg-btn="europe">Europe</button>
        <button type="button" class="tn-seg-btn" data-reg-btn="asia">Asia</button>
      </div>
      <div class="tn-view-toggle" aria-label="Index view mode">
        <button type="button" class="tn-vbtn is-active" data-idx-view="chart">{ico_grid}<span>Chart</span></button>
        <button type="button" class="tn-vbtn" data-idx-view="list">{ico_list}<span>List</span></button>
      </div>
    </div>
  </div>
  <div class="tn-panel">
    <div class="tn-idx-grid" id="tn-idx-chart">{"".join(idx_chart_cards)}</div>
    <div class="tn-list-rows" id="tn-idx-list" style="display:none">{"".join(idx_list_rows)}</div>
    <div class="tn-sec-strip"><span class="tn-sec-strip-lbl">Sectors 1D</span>{sec_chips}</div>
  </div>
</section>

<section class="tn-section" id="tn-today-movers">
  <div class="tn-sec-bar">
    <h2 class="tn-sec-h2">Company Changes <span class="tn-cnt">{len(mover_all)}</span></h2>
    <div class="tn-sec-controls">
      <div class="tn-seg" role="tablist" aria-label="Filter movers">
        <button type="button" class="tn-seg-btn is-active" data-mv-tab="all">All ({len(mover_all)})</button>
        <button type="button" class="tn-seg-btn" data-mv-tab="gainer">Gainers ({len(gainers)})</button>
        <button type="button" class="tn-seg-btn" data-mv-tab="loser">Losers ({len(losers)})</button>
        {news_tab_btn}
      </div>
      <div class="tn-view-toggle" aria-label="Movers view mode">
        <button type="button" class="tn-vbtn is-active" data-mv-view="chart">{ico_grid}<span>Chart</span></button>
        <button type="button" class="tn-vbtn" data-mv-view="list">{ico_list}<span>List</span></button>
      </div>
    </div>
  </div>
  <div class="tn-panel">
    <div class="tn-movers-grid" id="tn-mv-chart">{"".join(mover_chart_cards)}</div>
    <div class="tn-list-rows" id="tn-mv-list" style="display:none">{"".join(mover_list_rows)}</div>
  </div>
</section>

<section class="tn-section" id="tn-today-feed">
  <div class="tn-sec-bar">
    <h2 class="tn-sec-h2">Articles <span class="tn-cnt">{len(today_arts)}</span></h2>
    <div class="tn-seg" role="tablist" aria-label="Filter news by category">
      <button type="button" class="tn-seg-btn is-active" data-cat-filter="all">All</button>
      <button type="button" class="tn-seg-btn" data-cat-filter="macro">Macro</button>
      <button type="button" class="tn-seg-btn" data-cat-filter="opinion">Opinions</button>
      <button type="button" class="tn-seg-btn" data-cat-filter="technical">Technical</button>
      <button type="button" class="tn-seg-btn" data-cat-filter="company">Company</button>
      <button type="button" class="tn-seg-btn" data-cat-filter="podcast">Podcasts</button>
    </div>
  </div>
  <div class="tn-panel">{feed_rows_html}</div>
</section>
{today_js}"""

        return render_tn_native_layout(
            title=f"Global Markets Today ({today_label}) — Live Indexes, Sectors & Movers | {SITE_NAME}",
            description=f"Daily global stock market briefing for {today_label}: {up_idx}/{len(mkts)} indexes green, leading sector {top_sec_lbl}, top 1D gainers & losers, and curated macro reads.",
            canonical_path="/today",
            body_html=body,
            json_ld=[news_ld],
            og_image="/og/today.png",
        )

    def _articles_by_utc_date(self) -> dict[str, list[dict[str, Any]]]:
        by_day: dict[str, list[dict[str, Any]]] = {}
        today_iso = datetime.date.today().isoformat()
        for a in fetch_arc_articles():
            ts = int(a.get("time") or 0)
            if ts <= 0:
                continue
            d_iso = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat()
            if d_iso > today_iso:
                continue
            by_day.setdefault(d_iso, []).append(a)
        for items in by_day.values():
            items.sort(key=lambda x: int(x.get("time") or 0), reverse=True)
        return by_day

    def _daily_edition_dates(self) -> list[str]:
        return sorted(self._articles_by_utc_date().keys(), reverse=True)

    def _index_snapshot_for_date(self, iso_date: str) -> list[dict[str, Any]]:
        mkts = self._canonical_markets()
        try:
            dt = datetime.date.fromisoformat(iso_date)
            end_ts = int(datetime.datetime(dt.year, dt.month, dt.day, 23, 59, 59, tzinfo=datetime.timezone.utc).timestamp())
        except Exception:
            return []
        out: list[dict[str, Any]] = []
        with self.connect() as conn:
            for m in mkts:
                sym = m.get("symbol", "")
                rows = conn.execute(
                    "SELECT ts, close FROM bars WHERE symbol = ? AND interval = '1d' AND ts <= ? AND close IS NOT NULL ORDER BY ts DESC LIMIT 2",
                    (sym, end_ts),
                ).fetchall()
                if not rows:
                    continue
                close_v = float(rows[0]["close"])
                prev_v = float(rows[1]["close"]) if len(rows) > 1 and rows[1]["close"] else None
                dp = ((close_v - prev_v) / prev_v * 100.0) if (prev_v and prev_v > 0) else None
                bar_dt = datetime.datetime.fromtimestamp(int(rows[0]["ts"]), datetime.timezone.utc).date().isoformat()
                out.append({
                    "name": m["name"],
                    "slug": m["slug"],
                    "region": m.get("region", ""),
                    "close": close_v,
                    "day_pct": dp,
                    "bar_date": bar_dt,
                })
        return out

    def render_archive_page(self) -> str:
        by_day = self._articles_by_utc_date()
        dates = sorted(by_day.keys(), reverse=True)
        lucide_cal = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>'
        lucide_arrow = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>'
        months: dict[str, list[str]] = {}
        for d in dates:
            months.setdefault(d[:7], []).append(d)

        sections = []
        for ym, dlist in months.items():
            try:
                ym_lbl = datetime.date.fromisoformat(ym + "-01").strftime("%B %Y")
            except Exception:
                ym_lbl = ym
            cards = []
            for d in dlist:
                arts = by_day[d]
                try:
                    dt_obj = datetime.date.fromisoformat(d)
                    d_lbl = dt_obj.strftime("%a, %b %d, %Y").replace(" 0", " ")
                except Exception:
                    d_lbl = d
                cats = Counter((a.get("category") or "market").lower() for a in arts)
                cat_txt = " · ".join(f"{cnt} {k}" for k, cnt in cats.most_common(3))
                lead_title = str(arts[0].get("title") or "") if arts else ""
                cards.append(
                    f'<a class="seo-row" href="/daily/{esc(d)}" style="display:flex;justify-content:space-between;align-items:center;gap:12px;text-decoration:none">'
                    f'<div style="min-width:0">'
                    f'<div style="display:flex;align-items:center;gap:7px;font-weight:700;color:var(--seo-ink)">{lucide_cal}<span>{esc(d_lbl)}</span>'
                    f'<span class="seo-chip" style="padding:1px 8px;font-size:12px">{len(arts)} stories</span></div>'
                    f'<div style="font-size:13px;color:var(--seo-muted);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{esc(lead_title)}</div>'
                    f'<div style="font-size:12px;color:var(--seo-muted);margin-top:2px">{esc(cat_txt)}</div>'
                    f'</div>'
                    f'<span style="color:var(--seo-accent);flex-shrink:0">{lucide_arrow}</span>'
                    f'</a>'
                )
            sections.append(f'<div class="seo-card" style="margin-bottom:16px"><h2>{esc(ym_lbl)} ({len(dlist)} editions)</h2><div class="seo-list">{"".join(cards)}</div></div>')

        col_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"Daily Briefing Archive — {SITE_NAME}",
            "url": f"{SITE_URL}/archive",
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(dates),
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "name": f"Global Markets Briefing — {d}", "url": f"{SITE_URL}/daily/{d}"}
                    for i, d in enumerate(dates[:30], 1)
                ],
            },
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Archive</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Daily Market Briefing Archive</h1>
  <p class="seo-sub">Browse every date-stamped Trader News edition — pairing historical 14-index global market closes with each day's curated macro, company, technical &amp; podcast stories.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Daily Editions</div><div class="seo-stat-v">{len(dates)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Curated Stories</div><div class="seo-stat-v">{sum(len(v) for v in by_day.values())}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Latest Edition</div><div class="seo-stat-v" style="font-size:16px">{esc(dates[0] if dates else '—')}</div></div>
  </div>
  <div class="seo-share-bar">
    <a class="seo-share-btn" href="/today">Open Live Today Briefing</a>
    <a class="seo-share-btn" href="/this-week">7-Day Report</a>
    <a class="seo-share-btn" href="/2026">2026 Year in Review</a>
  </div>
</section>
{"".join(sections) or '<div class="seo-card"><p>No archived editions yet.</p></div>'}"""
        return render_layout(
            title=f"Daily Market Briefing Archive ({len(dates)} Editions) | {SITE_NAME}",
            description=f"Browse {len(dates)} permanent daily Trader News editions with 14-index global market closes and curated macro, technical, and company stories.",
            canonical_path="/archive",
            body_html=body,
            json_ld=[col_ld],
            active_nav="today",
            og_image="/og/today.png",
        )

    def render_daily_edition_page(self, iso_date: str) -> tuple[int, str, str]:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", iso_date or ""):
            return 404, "text/html; charset=utf-8", render_layout("Edition Not Found | Trader News", "Daily edition not found.", "/archive", '<div class="seo-card"><h1>Edition Not Found</h1><p><a href="/archive">Browse all daily editions</a></p></div>', noindex=True)
        try:
            dt_obj = datetime.date.fromisoformat(iso_date)
        except ValueError:
            return 404, "text/html; charset=utf-8", render_layout("Edition Not Found | Trader News", "Daily edition not found.", "/archive", '<div class="seo-card"><h1>Edition Not Found</h1><p><a href="/archive">Browse all daily editions</a></p></div>', noindex=True)

        by_day = self._articles_by_utc_date()
        dates = sorted(by_day.keys(), reverse=True)
        arts = by_day.get(iso_date) or []
        idx_snap = self._index_snapshot_for_date(iso_date)
        if not arts and not idx_snap:
            return 404, "text/html; charset=utf-8", render_layout("Edition Not Found | Trader News", "No data logged for that date.", "/archive", '<div class="seo-card"><h1>No Edition for This Date</h1><p><a href="/archive">Browse all daily editions</a></p></div>', noindex=True)

        date_label = dt_obj.strftime("%b %d, %Y").replace(" 0", " ")
        prev_d = next((d for d in dates if d < iso_date), None)
        next_d = next((d for d in reversed(dates) if d > iso_date), None)
        ico_prev = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>'
        ico_next = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>'
        ico_grid = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>'
        ico_list = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>'
        def _short_md(d: Optional[str]) -> str:
            try:
                return datetime.date.fromisoformat(d or "").strftime("%b %d").replace(" 0", " ")
            except Exception:
                return d or ""
        head_nav = (
            '<div class="tn-head-nav">'
            + (f'<a class="tn-pill-link" href="/daily/{esc(prev_d)}">{ico_prev}<span>{esc(_short_md(prev_d))}</span></a>' if prev_d else '')
            + (f'<a class="tn-pill-link" href="/daily/{esc(next_d)}"><span>{esc(_short_md(next_d))}</span>{ico_next}</a>' if next_d else '')
            + '<a class="tn-pill-link" href="/today">Today</a>'
            + '<a class="tn-pill-link" href="/archive">Archive</a>'
            + '</div>'
        )

        up_idx = sum(1 for x in idx_snap if (x.get("day_pct") or 0) >= 0)
        idx_syms = [self.index_by_slug.get(x["slug"], {}).get("symbol", "") for x in idx_snap]
        idx_sparks = self._load_sparklines_batch([s for s in idx_syms if s], interval="1d", limit=30)
        idx_chart_cards = []
        idx_list_rows = []
        for x in idx_snap:
            dp = x.get("day_pct")
            is_up = (dp is not None and dp >= 0)
            tone = "is-up" if (dp is not None and dp > 0) else ("is-down" if (dp is not None and dp < 0) else "")
            m_obj = self.index_by_slug.get(x["slug"]) or {}
            pts = idx_sparks.get(m_obj.get("symbol", "")) or []
            sp_lg = self._compact_spark_svg(pts, up=is_up, width=160, height=42)
            sp_sm = self._compact_spark_svg(pts, up=is_up, width=92, height=24)
            idx_chart_cards.append(
                f'<a class="tn-idx-card {tone}" href="/index/{esc(x["slug"])}">'
                f'<div><div class="tn-idx-top"><span class="tn-idx-name">{esc(x["name"])}</span><span class="tn-idx-reg">{esc(x["region"])}</span></div></div>'
                f'<div class="tn-idx-spark">{sp_lg}</div>'
                f'<div class="tn-idx-foot"><span class="tn-idx-px">{esc(fmt_price(x["close"]))}</span><span class="tn-pct {tone}">{esc(fmt_pct(dp))}</span></div>'
                f'</a>'
            )
            idx_list_rows.append(
                f'<a class="tn-idx-list-row" href="/index/{esc(x["slug"])}">'
                f'<div style="min-width:0"><div class="tn-idx-name">{esc(x["name"])}</div><div class="tn-idx-meta">{esc(x["region"])}</div></div>'
                f'<div class="tn-idx-list-spark" style="height:24px">{sp_sm}</div>'
                f'<div class="tn-idx-px" style="text-align:right">{esc(fmt_price(x["close"]))}</div>'
                f'<div class="tn-pct {tone}" style="text-align:right">{esc(fmt_pct(dp))}</div>'
                f'</a>'
            )

        feed_html = "".join(self._tn_native_feed_row(a) for a in arts) or '<div style="padding:18px;color:#696d76;font-size:13.5px">No stories logged on this date.</div>'
        news_ld = {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": f"Global Markets Daily Briefing — {date_label}",
            "datePublished": f"{iso_date}T08:30:00Z",
            "mainEntityOfPage": f"{SITE_URL}/daily/{iso_date}",
            "image": [f"{SITE_URL}/og/today.png"],
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        }
        toggle_js = """
<script>(function(){
  var box = document.getElementById('tn-daily-indexes');
  if (!box) return;
  box.querySelectorAll('[data-idx-view]').forEach(function(btn){
    btn.addEventListener('click', function(){
      var m = btn.getAttribute('data-idx-view') || 'chart';
      box.querySelectorAll('[data-idx-view]').forEach(function(b){ b.classList.toggle('is-active', b === btn); });
      document.getElementById('tn-didx-chart').style.display = m === 'chart' ? '' : 'none';
      document.getElementById('tn-didx-list').style.display = m === 'list' ? '' : 'none';
    });
  });
})();</script>"""
        body = f"""
<nav class="tn-crumb"><a href="/">Trader News</a><span>/</span><a href="/archive">Archive</a><span>/</span><span>{esc(date_label)}</span></nav>
<div class="tn-head">
  <div>
    <h1 class="tn-title">Global Markets — {esc(date_label)}</h1>
    <p class="tn-sub"><strong>{up_idx}/{len(idx_snap)} indexes green</strong> &middot; {len(arts)} curated market stories</p>
  </div>
  {head_nav}
</div>
<div class="tn-split">
  <section class="tn-panel">
    <div class="tn-panel-head"><h2 class="tn-panel-title">Curated Stories <span class="tn-cnt">{len(arts)}</span></h2></div>
    <div>{feed_html}</div>
  </section>
  <section class="tn-panel" id="tn-daily-indexes">
    <div class="tn-panel-head">
      <h2 class="tn-panel-title">Global Indexes Close <span class="tn-cnt">{len(idx_snap)}</span></h2>
      <div class="tn-view-toggle">
        <button type="button" class="tn-vbtn is-active" data-idx-view="chart">{ico_grid}<span>Chart</span></button>
        <button type="button" class="tn-vbtn" data-idx-view="list">{ico_list}<span>List</span></button>
      </div>
    </div>
    <div class="tn-idx-grid" id="tn-didx-chart">{"".join(idx_chart_cards)}</div>
    <div class="tn-list-rows" id="tn-didx-list" style="display:none">{"".join(idx_list_rows)}</div>
  </section>
</div>
{toggle_js}"""
        return 200, "text/html; charset=utf-8", render_tn_native_layout(
            title=f"Global Markets Briefing ({date_label}) — {len(arts)} Stories & 14 Indexes | {SITE_NAME}",
            description=f"Permanent daily edition for {date_label}: {up_idx}/{len(idx_snap)} global indexes green and {len(arts)} curated macro, company & technical reads on Trader News.",
            canonical_path=f"/daily/{iso_date}",
            body_html=body,
            json_ld=[news_ld],
            og_image="/og/today.png",
        )

    def _follow_strip_html(self) -> str:
        lucide_rss = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
        lucide_layers = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>'
        lucide_code = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>'
        return (
            '<div class="seo-card" style="margin-top:18px;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">'
            '<div><h2 style="margin:0 0 4px;display:flex;align-items:center;gap:7px">' + lucide_rss + '<span>Follow Trader News Daily</span></h2>'
            '<p style="margin:0;font-size:13.5px;color:var(--seo-muted)">Get tomorrow\'s 14-index market briefing, macro reads &amp; podcasts in Feedly, Inoreader, NetNewsWire, or JSON Feed.</p></div>'
            '<div class="seo-share-bar" style="margin:0">'
            f'<a class="seo-cta-btn" href="/subscribe">{lucide_rss}<span>Follow &amp; Feeds</span></a>'
            f'<a class="seo-share-btn" href="/network.opml">{lucide_layers}<span>4-Site OPML</span></a>'
            f'<a class="seo-share-btn" href="/feed.json">{lucide_code}<span>JSON Feed</span></a>'
            '</div></div>'
        )

    def render_json_feed(self) -> str:
        arts = fetch_arc_articles()[:40]
        items = []
        for a in arts:
            u = str(a.get("url") or "").strip()
            aid = str(a.get("id") or u)
            ts = int(a.get("time") or 0)
            pub = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None
            entry: dict[str, Any] = {
                "id": f"{SITE_URL}/item?id={aid}" if a.get("id") else u,
                "url": f"{SITE_URL}/item?id={a['id']}" if a.get("id") else u,
                "external_url": with_ref(u) if u else None,
                "title": str(a.get("title") or "").strip(),
                "summary": f"{str(a.get('category') or 'Market').title()} · {str(a.get('source') or domain_of(u))}",
                "tags": [str(t) for t in (a.get("tags") or []) if t],
            }
            if pub:
                entry["date_published"] = pub
            if not entry["external_url"]:
                entry.pop("external_url", None)
            items.append(entry)
        payload = {
            "version": "https://jsonfeed.org/version/1.1",
            "title": f"{SITE_NAME} — Live Global Markets & Curated Research",
            "home_page_url": f"{SITE_URL}/",
            "feed_url": f"{SITE_URL}/feed.json",
            "description": "Curated global macro, company, technical & podcast links paired with 14 live equity benchmarks.",
            "icon": f"{SITE_URL}/og/default.png",
            "language": "en",
            "items": items,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    def render_network_opml(self) -> str:
        now_rfc = email.utils.formatdate(usegmt=True)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<opml version="2.0">
  <head>
    <title>news.fyi Network — Trader News, Venture News, ML News &amp; F1 News</title>
    <dateCreated>{esc(now_rfc)}</dateCreated>
  </head>
  <body>
    <outline text="news.fyi Network" title="news.fyi Network">
      <outline type="rss" text="Trader News — All Stories" title="Trader News — All Stories" xmlUrl="https://tradernews.fyi/rss" htmlUrl="https://tradernews.fyi/"/>
      <outline type="rss" text="Trader News — Macro" title="Trader News — Macro" xmlUrl="https://tradernews.fyi/rss/macro" htmlUrl="https://tradernews.fyi/?tab=macro"/>
      <outline type="rss" text="Trader News — Podcasts" title="Trader News — Podcasts" xmlUrl="https://tradernews.fyi/rss/podcasts" htmlUrl="https://tradernews.fyi/podcasts"/>
      <outline type="rss" text="Venture News — All Stories" title="Venture News — All Stories" xmlUrl="https://venturenews.fyi/rss" htmlUrl="https://venturenews.fyi/"/>
      <outline type="rss" text="Venture News — Funding Rounds" title="Venture News — Funding Rounds" xmlUrl="https://venturenews.fyi/rss/funding" htmlUrl="https://venturenews.fyi/today"/>
      <outline type="rss" text="Venture News — Podcasts" title="Venture News — Podcasts" xmlUrl="https://venturenews.fyi/rss/podcasts" htmlUrl="https://venturenews.fyi/podcasts"/>
      <outline type="rss" text="ML News — All Stories &amp; Paper Explainers" title="ML News — All Stories &amp; Paper Explainers" xmlUrl="https://mlnews.fyi/rss" htmlUrl="https://mlnews.fyi/"/>
      <outline type="rss" text="ML News — Research Papers" title="ML News — Research Papers" xmlUrl="https://mlnews.fyi/rss/paper" htmlUrl="https://mlnews.fyi/?tab=paper"/>
      <outline type="rss" text="ML News — Podcasts" title="ML News — Podcasts" xmlUrl="https://mlnews.fyi/rss/podcasts" htmlUrl="https://mlnews.fyi/podcasts"/>
      <outline type="rss" text="F1 News — All Stories &amp; Pit Wall" title="F1 News — All Stories &amp; Pit Wall" xmlUrl="https://f1news.fyi/rss" htmlUrl="https://f1news.fyi/"/>
    </outline>
  </body>
</opml>
"""

    def render_subscribe_page(self) -> str:
        rss_all = f"{SITE_URL}/rss"
        lucide_rss = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>'
        lucide_copy = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
        lucide_layers = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>'
        lucide_code = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>'
        feeds = [
            ("All Curated Stories", "/rss", "Every macro note, company filing, quant paper, opinion & podcast."),
            ("Macro & Central Banks", "/rss/macro", "Fed, ECB, BoE, BIS, IMF, rates, FX, energy & sovereign risk."),
            ("Company News & Filings", "/rss/company", "Earnings, M&A, dividends, buybacks & primary IR releases."),
            ("Technical & Quant", "/rss/technical", "arXiv q-fin papers, market microstructure & quantitative research."),
            ("Finance & Macro Podcasts", "/rss/podcasts", "Curated episodes with verified Spotify & Apple Podcasts deep links."),
        ]
        feed_rows = "".join(
            f'<div class="seo-row" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">'
            f'<div><div style="font-weight:700">{esc(lbl)}</div><div style="font-size:13px;color:var(--seo-muted)">{esc(desc)}</div></div>'
            f'<div class="seo-share-bar" style="margin:0">'
            f'<button type="button" class="seo-share-btn" data-copy-text="{esc(SITE_URL + path)}">{lucide_copy}<span>Copy URL</span></button>'
            f'<a class="seo-share-btn" href="{esc(path)}">{lucide_rss}<span>XML</span></a>'
            f'</div></div>'
            for lbl, path, desc in feeds
        )
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>Subscribe &amp; Feeds</span></nav>
<section class="seo-hero">
  <h1 class="seo-h1">Follow Trader News — RSS, JSON Feed &amp; Network OPML</h1>
  <p class="seo-sub">Zero spam, zero tracking pixels. Follow daily global market briefings in Feedly, Inoreader, NetNewsWire, Slack/Discord bots, or import our entire 4-site OPML bundle in one click.</p>
  <div class="seo-share-bar">
    <button type="button" class="seo-cta-btn" data-copy-text="{esc(rss_all)}">{lucide_copy}<span>Copy Main RSS URL</span></button>
    <a class="seo-share-btn" href="https://feedly.com/i/subscription/feed/{quote(rss_all, safe='')}" target="_blank" rel="noopener" data-no-ref="1">Open in Feedly</a>
    <a class="seo-share-btn" href="https://www.inoreader.com/?add_feed={quote(rss_all, safe='')}" target="_blank" rel="noopener" data-no-ref="1">Open in Inoreader</a>
    <a class="seo-share-btn" href="/feed.json">{lucide_code}<span>JSON Feed 1.1</span></a>
    <a class="seo-share-btn" href="/network.opml" download="news-fyi-network.opml">{lucide_layers}<span>Download 4-Site OPML</span></a>
  </div>
</section>
<div class="seo-card" style="margin-bottom:18px">
  <h2>Dedicated Desk Feeds</h2>
  <div class="seo-list">{feed_rows}</div>
</div>
<div class="seo-card" style="margin-bottom:18px">
  <h2>Machine-Readable &amp; AI Agent Endpoints</h2>
  <div class="seo-list">
    <div class="seo-row" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
      <div><div style="font-weight:700">JSON Feed 1.1 (<code>/feed.json</code>)</div><div style="font-size:13px;color:var(--seo-muted)">Structured JSON feed of the latest 40 curated stories with categories, tags &amp; timestamps.</div></div>
      <a class="seo-share-btn" href="/feed.json">{lucide_code}<span>Open /feed.json</span></a>
    </div>
    <div class="seo-row" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
      <div><div style="font-weight:700">LLMs &amp; AI Context Index (<code>/llms.txt</code> &amp; <code>/llms-full.txt</code>)</div><div style="font-size:13px;color:var(--seo-muted)">Markdown market snapshot with 14 live global indexes, top 1D gainers/losers &amp; curated reads.</div></div>
      <a class="seo-share-btn" href="/llms.txt">Open /llms.txt</a>
    </div>
    <div class="seo-row" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
      <div><div style="font-weight:700">4-Site Network OPML Bundle (<code>/network.opml</code>)</div><div style="font-size:13px;color:var(--seo-muted)">Import Trader News, Venture News, ML News, and F1 News together into any RSS client in one step.</div></div>
      <a class="seo-share-btn" href="/network.opml" download="news-fyi-network.opml">{lucide_layers}<span>Download OPML</span></a>
    </div>
  </div>
</div>
<div class="seo-card">
  <h2>Per-Stock &amp; Per-Topic Feeds</h2>
  <p style="margin:0 0 10px;font-size:14px;color:var(--seo-muted)">Every stock page (<code>/rss/stock/NVDA</code>), topic hub (<code>/rss/topic/semiconductors</code>), and publication (<code>/rss/source/federalreserve.gov</code>) has its own dedicated RSS 2.0 feed.</p>
  <div class="seo-chip-list">
    <a class="seo-chip" href="/today">Today's Briefing</a>
    <a class="seo-chip" href="/archive">Daily Archive</a>
    <a class="seo-chip" href="/sources">All Sources</a>
    <a class="seo-chip" href="/topics">All Topics</a>
    <a class="seo-chip" href="/stocks">All Stocks</a>
    <a class="seo-chip" href="https://venturenews.fyi/subscribe">Venture News Feeds</a>
    <a class="seo-chip" href="https://mlnews.fyi/subscribe">ML News Feeds</a>
    <a class="seo-chip" href="https://f1news.fyi/rss">F1 News RSS</a>
  </div>
</div>"""
        return render_layout(
            title=f"Subscribe & Feeds (RSS, JSON Feed & OPML) | {SITE_NAME}",
            description="Follow Trader News daily global market briefings via RSS 2.0, JSON Feed 1.1, per-stock & per-topic feeds, or the 4-site news.fyi OPML bundle.",
            canonical_path="/subscribe",
            body_html=body,
            active_nav="rss",
            og_image="/og/default.png",
        )

    def _load_ytd_2026_returns_map(self, quotes: dict[str, dict[str, Any]]) -> dict[str, float]:
        # 2026-01-01 00:00:00 UTC = 1767225600
        start_2026 = 1767225600
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT b.symbol, b.close
                FROM bars b
                INNER JOIN (
                    SELECT symbol, MIN(ts) AS min_ts
                    FROM bars
                    WHERE interval = '1d' AND ts >= ? AND close IS NOT NULL AND close > 0
                    GROUP BY symbol
                ) f ON b.symbol = f.symbol AND b.ts = f.min_ts AND b.interval = '1d'
                """,
                (start_2026,),
            ).fetchall()
        out: dict[str, float] = {}
        for r in rows:
            sym = r["symbol"]
            first_close = float(r["close"] or 0)
            q = quotes.get(sym) or {}
            cur = q.get("price")
            if first_close > 0 and isinstance(cur, (int, float)) and cur > 0:
                pct = ((float(cur) - first_close) / first_close) * 100.0
                if -98.0 <= pct <= 1500.0:
                    out[sym] = round(pct, 2)
        return out

    def render_year_review_2026(self) -> str:
        mkts = self._canonical_markets()
        quotes, funds = self._load_quotes_and_funds()
        ytd_map = self._load_ytd_2026_returns_map(quotes)

        ranked_mkts = sorted(mkts, key=lambda m: ytd_map.get(m.get("symbol", ""), -999.0), reverse=True)
        up_idx = sum(1 for m in mkts if (ytd_map.get(m.get("symbol", "")) or 0) >= 0)
        down_idx = sum(1 for m in mkts if ytd_map.get(m.get("symbol", "")) is not None and ytd_map[m.get("symbol", "")] < 0)
        best_idx = ranked_mkts[0] if ranked_mkts else None
        worst_idx = ranked_mkts[-1] if ranked_mkts else None
        best_lbl = f"{best_idx['name']} ({fmt_pct(ytd_map.get(best_idx.get('symbol', '')))})" if best_idx else "—"
        worst_lbl = f"{worst_idx['name']} ({fmt_pct(ytd_map.get(worst_idx.get('symbol', '')))})" if worst_idx else "—"

        max_abs_idx = max((abs(ytd_map.get(m.get("symbol", ""), 0.0) or 0.0) for m in mkts), default=10.0) or 10.0
        idx_rows = []
        scorecard_lines = []
        for rank_i, m in enumerate(ranked_mkts, 1):
            sym = m.get("symbol", "")
            q = quotes.get(sym) or {}
            p = q.get("price")
            dp = q.get("day_pct")
            yp = ytd_map.get(sym)
            scorecard_lines.append(f"- #{rank_i} {m['name']} ({m.get('region', '')}): {fmt_pct(yp)} YTD ({fmt_price(p)})")
            y_cls = "seo-up" if (yp or 0) > 0 else ("seo-down" if (yp or 0) < 0 else "")
            d_cls = "seo-up" if (dp or 0) > 0 else ("seo-down" if (dp or 0) < 0 else "")
            bw = min(100, max(5, int(abs(yp or 0) / max_abs_idx * 100)))
            bcol = "#15803d" if (yp or 0) >= 0 else "#dc2626"
            idx_rows.append(
                f'<tr>'
                f'<td style="color:var(--seo-muted);font-weight:600">{rank_i}</td>'
                f'<td><a href="/index/{esc(m["slug"])}"><strong>{esc(m["name"])}</strong></a>'
                f' <span style="color:var(--seo-muted);font-size:12px">· {esc(m.get("region", ""))}</span></td>'
                f'<td class="seo-num">{esc(fmt_price(p))}</td>'
                f'<td class="seo-num {d_cls}">{esc(fmt_pct(dp))}</td>'
                f'<td class="seo-num {y_cls}"><strong>{esc(fmt_pct(yp))}</strong></td>'
                f'<td style="width:120px"><div style="height:7px;background:var(--seo-pill-bg);border-radius:999px;overflow:hidden"><div style="width:{bw}%;height:100%;background:{bcol};border-radius:999px"></div></div></td>'
                f'</tr>'
            )

        # Equal-weighted 2026 YTD by GICS sector
        sec_vals: dict[str, list[float]] = {}
        stock_moves = []
        for sym, info in self.stock_by_sym.items():
            if sym in SCREENER_EXCLUDE_SYMS:
                continue
            yp = ytd_map.get(sym)
            q = quotes.get(sym) or {}
            if yp is not None and q.get("price") is not None:
                mname = info["markets"][0]["name"] if info["markets"] else ""
                stock_moves.append((yp, sym, info["name"], mname, q))
                sk = str((self.company_sectors.get(sym) or {}).get("s") or "").strip().lower()
                if sk in self.sector_by_key:
                    sec_vals.setdefault(sk, []).append(yp)

        sec_perf = []
        for sec in self.sectors:
            sk = str(sec.get("key") or "").strip().lower()
            vals = sec_vals.get(sk) or []
            if vals:
                avg_y = round(sum(vals) / len(vals), 2)
                sec_perf.append((avg_y, sk, sec.get("label") or sk.title(), len(vals)))
        sec_perf.sort(key=lambda x: x[0], reverse=True)
        max_sec_abs = max((abs(x[0]) for x in sec_perf), default=10.0) or 10.0
        sec_bars = "".join(
            f'<div style="margin-bottom:10px">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:4px;font-size:13px">'
            f'<a href="/sector/{esc(sk)}" style="font-weight:600;color:var(--seo-ink)">{esc(lbl)}</a>'
            f'<span class="{("seo-up" if avg_y >= 0 else "seo-down")}" style="font-size:12.5px;font-weight:700;white-space:nowrap">{esc(fmt_pct(avg_y))} <span style="color:var(--seo-muted);font-weight:400">({cnt})</span></span></div>'
            f'<div style="height:7px;background:var(--seo-pill-bg);border-radius:999px;overflow:hidden"><div style="height:100%;border-radius:999px;width:{min(100, max(6, int(abs(avg_y) / max_sec_abs * 100)))}%;background:{("#15803d" if avg_y >= 0 else "#dc2626")}"></div></div>'
            f'</div>'
            for avg_y, sk, lbl, cnt in sec_perf
        )

        winners = sorted(stock_moves, key=lambda x: x[0], reverse=True)[:20]
        laggards = sorted(stock_moves, key=lambda x: x[0])[:20]

        def _srows(items):
            return "".join(
                f'<tr><td><a href="/stock/{esc(quote(sym))}"><strong>{esc(sym)}</strong></a></td>'
                f'<td><a href="/stock/{esc(quote(sym))}" style="color:var(--seo-ink)">{esc(name)}</a>'
                f' <span style="color:var(--seo-muted);font-size:12px">· {esc(mname)}</span></td>'
                f'<td class="seo-num">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</td>'
                f'<td class="seo-num {("seo-up" if pct >= 0 else "seo-down")}"><strong>{esc(fmt_pct(pct))}</strong></td></tr>'
                for pct, sym, name, mname, q in items
            )

        arts = [a for a in fetch_arc_articles() if (a.get("category") or "").lower() in ("macro", "opinion", "technical", "podcast")]
        arts.sort(key=lambda x: (int(x.get("score") or 0), int(x.get("time") or 0)), reverse=True)
        ed_rows = "".join(
            f'<div class="seo-row-card"><div>'
            f'<div class="seo-row-title"><a href="{esc(with_ref(a.get("url") or "/"))}" target="_blank" rel="nofollow ugc noopener">{esc(a.get("title") or "")}</a></div>'
            f'<div class="seo-row-meta"><span class="seo-pill">{esc((a.get("category") or "macro").title())}</span><span>{esc(domain_of(a.get("url") or ""))}</span>'
            + (f'<a href="/item?id={a["id"]}">Discuss</a>' if a.get("id") else "")
            + f'</div></div></div>'
            for a in arts[:8]
        )

        top_w_txt = ", ".join(f"{nm} ({sym}, {fmt_pct(pct)})" for pct, sym, nm, _, _ in winners[:5])
        top_sec_lbl = f"{sec_perf[0][2]} ({fmt_pct(sec_perf[0][0])})" if sec_perf else "—"
        md_brief = (
            f"# 2026 Global Markets Year in Review — {SITE_NAME}\n"
            f"- {up_idx}/{len(mkts)} major global indexes positive in 2026\n"
            f"- Best Index: {best_lbl} | Lagging: {worst_lbl}\n"
            f"- Leading Global Sector (Equal-Weighted): {top_sec_lbl}\n\n"
            + "\n".join(scorecard_lines[:10])
            + f"\n\nFull live 2026 report: {SITE_URL}/2026"
        )
        tweet_txt = f"2026 Global Markets Year in Review: {up_idx}/{len(mkts)} major indexes finished green YTD. Best: {best_lbl} · Top sector: {top_sec_lbl}."
        faq_html, faq_ld = render_faq_card_and_ld([
            (
                "How did global stock market indexes perform in 2026?",
                f"Across all {len(mkts)} global equity benchmarks tracked by Trader News, {up_idx} are positive and {down_idx} are negative year-to-date in 2026. Strongest benchmark: {best_lbl}; lagging: {worst_lbl}.",
            ),
            (
                "Which global stocks were the best performers of 2026?",
                f"Top 2026 YTD global equity performers include {top_w_txt}.",
            ),
            (
                "Which stock market sector led global markets in 2026?",
                f"On an equal-weighted basis across {len(stock_moves)} tracked global stocks, {top_sec_lbl} led 2026 sector performance.",
            ),
        ])
        news_ld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": f"2026 Global Markets Year in Review: {up_idx}/{len(mkts)} Major Indexes Positive YTD",
            "datePublished": "2026-12-25T10:00:00Z",
            "dateModified": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mainEntityOfPage": f"{SITE_URL}/2026",
            "image": [f"{SITE_URL}/og/2026.png"],
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        }
        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "2026 Global Stock Indexes Ranked by YTD Return",
            "numberOfItems": len(ranked_mkts),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": m["name"], "url": f"{SITE_URL}/index/{m['slug']}"}
                for i, m in enumerate(ranked_mkts)
            ],
        }
        body = f"""
<nav class="seo-crumb"><a href="/">Trader News</a><span>/</span><span>2026 Year in Review</span></nav>
<section class="seo-hero">
  <div class="seo-pills" style="margin:0 0 10px"><span class="seo-pill is-accent">2026 Year in Review</span><span class="seo-pill">Live YTD Returns</span></div>
  <h1 class="seo-h1">2026 Global Stock Markets — Year in Review</h1>
  <p class="seo-sub">Complete 2026 year-to-date scorecard across 14 US, European, and Asia-Pacific equity benchmarks, all 11 equal-weighted global GICS sectors, and the biggest stock winners &amp; laggards of 2026.</p>
  <div class="seo-stats">
    <div class="seo-stat"><div class="seo-stat-k">Indexes Positive (2026)</div><div class="seo-stat-v seo-up">{up_idx} / {len(mkts)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Best Global Index</div><div class="seo-stat-v" style="font-size:15px">{esc(best_lbl)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Top Sector (EW)</div><div class="seo-stat-v" style="font-size:15px">{esc(top_sec_lbl)}</div></div>
    <div class="seo-stat"><div class="seo-stat-k">Stocks Analyzed</div><div class="seo-stat-v">{len(stock_moves)}</div></div>
  </div>
  {render_share_bar(f"{SITE_URL}/2026", tweet_txt, md_brief)}
</section>
<div class="seo-grid">
  <div>
    <div class="seo-card">
      <h2>14 Global Equity Indexes — 2026 YTD Leaderboard</h2>
      <div class="seo-table-wrap">
        <table class="seo-table">
          <thead><tr><th>#</th><th>Index</th><th class="seo-num">Level</th><th class="seo-num">1D</th><th class="seo-num">2026 YTD</th><th>Return</th></tr></thead>
          <tbody>{"".join(idx_rows)}</tbody>
        </table>
      </div>
    </div>
    <div class="seo-card">
      <h2>Top 20 Best-Performing Global Stocks of 2026</h2>
      <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">2026 YTD</th></tr></thead><tbody>{"".join(_srows(winners))}</tbody></table></div>
    </div>
    <div class="seo-card">
      <h2>20 Worst-Performing Global Stocks of 2026</h2>
      <div class="seo-table-wrap"><table class="seo-table"><thead><tr><th>Ticker</th><th>Company</th><th class="seo-num">Price</th><th class="seo-num">2026 YTD</th></tr></thead><tbody>{"".join(_srows(laggards))}</tbody></table></div>
    </div>
    {faq_html}
  </div>
  <aside>
    <div class="seo-card">
      <h2>11 Global Sectors — 2026 YTD (Equal-Weighted)</h2>
      {sec_bars}
      <div style="margin-top:12px"><a class="seo-cta-btn" href="/sectors" style="width:100%;justify-content:center">Explore All Sectors →</a></div>
    </div>
    <div class="seo-card">
      <h2>Top Curated Macro &amp; Quant Reads of 2026</h2>
      <div class="seo-list">{ed_rows or '<span class="seo-row-desc">Browse all reads on <a href="/">Trader News</a>.</span>'}</div>
    </div>
  </aside>
</div>"""
        return render_layout(
            title=f"2026 Global Markets Year in Review — 14 Indexes, Sectors & Top Stocks | {SITE_NAME}",
            description=f"2026 global stock market year in review: {up_idx}/{len(mkts)} major indexes positive YTD. Best: {best_lbl}. Top sector: {top_sec_lbl}. Best & worst global stocks across US, Europe & Asia.",
            canonical_path="/2026",
            body_html=body,
            json_ld=[news_ld, item_list_ld] + ([faq_ld] if faq_ld else []),
            active_nav="2026",
            og_image="/og/2026.png",
        )

    def render_this_week_page(self) -> str:
        mkts = self._canonical_markets()
        quotes, _funds = self._load_quotes_and_funds()
        ret5_map = self._load_5d_returns_map(quotes)
        today_dt = datetime.date.today()
        week_start = today_dt - datetime.timedelta(days=6)
        week_label = (
            f"{week_start.strftime('%b %d').replace(' 0', ' ')} - "
            f"{today_dt.strftime('%b %d, %Y').replace(' 0', ' ')}"
        )

        idx_syms = [m.get("symbol", "") for m in mkts if m.get("symbol")]
        idx_sparks_1d = self._load_sparklines_batch(idx_syms, interval="1d", limit=10)

        up_idx = 0
        best_idx = None
        worst_idx = None
        best_w5 = -999.0
        worst_w5 = 999.0
        idx_chart_cards = []
        idx_list_rows = []
        for m in mkts:
            sym = m.get("symbol", "")
            q = quotes.get(sym) or {}
            p = q.get("price")
            dp = q.get("day_pct")
            w5 = ret5_map.get(sym)
            if w5 is not None:
                if w5 >= 0:
                    up_idx += 1
                if w5 > best_w5:
                    best_w5 = w5
                    best_idx = (m["name"], w5)
                if w5 < worst_w5:
                    worst_w5 = w5
                    worst_idx = (m["name"], w5)
            is_up = (w5 is not None and w5 >= 0)
            tone_cls = "is-up" if (w5 is not None and w5 > 0) else ("is-down" if (w5 is not None and w5 < 0) else "")
            reg = str(m.get("region") or "").strip()
            reg_key = "us" if "us" in reg.lower() else ("europe" if "eu" in reg.lower() else "asia")
            cnt_stocks = len(m.get("constituents") or [])
            pts = (idx_sparks_1d.get(sym) or [])[-7:]
            spark_card = self._compact_spark_svg(pts, up=is_up, width=160, height=42)
            spark_mini = self._compact_spark_svg(pts, up=is_up, width=92, height=24)
            idx_chart_cards.append(
                f'<a class="tn-idx-card {tone_cls}" href="/index/{esc(m["slug"])}" data-idx-reg="{reg_key}">'
                f'<div><div class="tn-idx-top"><span class="tn-idx-name">{esc(m["name"])}</span><span class="tn-idx-reg">{esc(reg)}</span></div>'
                f'<div class="tn-idx-meta">1D {esc(fmt_pct(dp))} · {cnt_stocks} stocks</div></div>'
                f'<div class="tn-idx-spark">{spark_card}</div>'
                f'<div class="tn-idx-foot"><span class="tn-idx-px">{esc(fmt_price(p))}</span><span class="tn-pct {tone_cls}">{esc(fmt_pct(w5))} 5D</span></div>'
                f'</a>'
            )
            idx_list_rows.append(
                f'<a class="tn-idx-list-row" href="/index/{esc(m["slug"])}" data-idx-reg="{reg_key}">'
                f'<div style="min-width:0"><div class="tn-idx-name">{esc(m["name"])}</div><div class="tn-idx-meta">{esc(reg)} · 1D {esc(fmt_pct(dp))}</div></div>'
                f'<div class="tn-idx-list-spark" style="height:24px">{spark_mini}</div>'
                f'<div class="tn-idx-px" style="text-align:right">{esc(fmt_price(p))}</div>'
                f'<div class="tn-pct {tone_cls}" style="text-align:right">{esc(fmt_pct(w5))}</div>'
                f'</a>'
            )

        stock_moves = []
        for sym, info in self.stock_by_sym.items():
            if sym in SCREENER_EXCLUDE_SYMS:
                continue
            w5 = ret5_map.get(sym)
            q = quotes.get(sym) or {}
            if w5 is not None and q.get("price") is not None and abs(w5) < 85:
                mname = info["markets"][0]["name"] if info["markets"] else ""
                stock_moves.append((w5, sym, info["name"], mname, q))
        gainers = sorted(stock_moves, key=lambda x: x[0], reverse=True)[:12]
        losers = sorted(stock_moves, key=lambda x: x[0])[:12]
        mover_all = gainers + losers

        mover_rows = []
        for pct, sym, name, mname, q in mover_all:
            side = "gainer" if pct >= 0 else "loser"
            tone_cls = "is-up" if pct > 0 else "is-down"
            mover_rows.append(
                f'<a class="tn-idx-list-row" href="/stock/{esc(quote(sym))}" data-mover-side="{side}">'
                f'<div style="min-width:0"><div class="tn-idx-name"><span style="font-family:var(--mono);margin-right:7px">{esc(sym)}</span>{esc(name)}</div>'
                f'<div class="tn-idx-meta">{esc(mname)}</div></div>'
                f'<div class="tn-idx-meta" style="text-align:right">5D move</div>'
                f'<div class="tn-idx-px" style="text-align:right">{esc(fmt_price(q.get("price"), q.get("currency") or ""))}</div>'
                f'<div class="tn-pct {tone_cls}" style="text-align:right">{esc(fmt_pct(pct))}</div>'
                f'</a>'
            )

        all_arts = fetch_arc_articles()
        cutoff_7d = time.time() - 7 * 86400
        week_arts = [a for a in all_arts if int(a.get("time") or 0) >= cutoff_7d][:22] or all_arts[:16]
        feed_rows_html = "".join(self._tn_native_feed_row(a) for a in week_arts)

        best_lbl = f"{best_idx[0]} ({fmt_pct(best_idx[1])})" if best_idx else ""
        worst_lbl = f"{worst_idx[0]} ({fmt_pct(worst_idx[1])})" if worst_idx else ""
        sub_bits = [f"<strong>{up_idx}/{len(mkts)} indexes green (5D)</strong>"]
        if best_lbl:
            sub_bits.append(f"Strongest: {esc(best_lbl)}")
        if worst_lbl:
            sub_bits.append(f"Lagging: {esc(worst_lbl)}")
        sub_bits.append(f"{len(week_arts)} stories")
        sub_line = " &middot; ".join(sub_bits)

        ico_grid = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>'
        ico_list = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>'

        item_list_ld = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "Global Stock Indexes Weekly Performance",
            "numberOfItems": len(mkts),
            "itemListElement": [
                {"@type": "ListItem", "position": idx + 1, "name": m["name"], "url": f"{SITE_URL}/index/{m['slug']}"}
                for idx, m in enumerate(mkts)
            ],
        }
        body = f"""
<nav class="tn-crumb"><a href="/">Trader News</a><span>/</span><span>This Week</span></nav>
<header class="tn-page-head">
  <div>
    <h1>This Week in Global Markets ({esc(week_label)})</h1>
    <div class="tn-page-sub">{sub_line}</div>
  </div>
  <div class="tn-head-nav">
    <a class="tn-pill-link" href="/today">Today</a>
    <a class="tn-pill-link is-active" href="/this-week">7-Day</a>
    <a class="tn-pill-link" href="/archive">Archive</a>
  </div>
</header>

<section class="tn-panel" id="tn-week-indexes" style="margin-bottom:20px">
  <div class="tn-panel-head">
    <div class="tn-panel-title">14 Global Equity Indexes (5D)</div>
    <div class="tn-panel-controls">
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-idx-reg-btn="all">All</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="us">US</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="europe">Europe</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="asia">Asia</button>
      </div>
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-idx-view="chart">{ico_grid}<span>Chart</span></button>
        <button type="button" class="tn-seg-btn" data-idx-view="list">{ico_list}<span>List</span></button>
      </div>
    </div>
  </div>
  <div class="tn-idx-grid" id="tn-week-idx-chart">{"".join(idx_chart_cards)}</div>
  <div class="tn-idx-list" id="tn-week-idx-list" style="display:none">{"".join(idx_list_rows)}</div>
</section>

<section class="tn-panel" id="tn-week-movers" style="margin-bottom:20px">
  <div class="tn-panel-head">
    <div class="tn-panel-title">Top Global Movers (5D)</div>
    <div class="tn-panel-controls">
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-mover-filter="all">All ({len(mover_all)})</button>
        <button type="button" class="tn-seg-btn" data-mover-filter="gainer">Gainers ({len(gainers)})</button>
        <button type="button" class="tn-seg-btn" data-mover-filter="loser">Losers ({len(losers)})</button>
      </div>
    </div>
  </div>
  <div class="tn-idx-list">{"".join(mover_rows)}</div>
</section>

<section class="tn-panel" id="tn-week-feed">
  <div class="tn-panel-head">
    <div class="tn-panel-title">Top Market Stories This Week ({len(week_arts)})</div>
    <div class="tn-panel-controls">
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-cat-filter="all">All</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="macro">Macro</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="opinion">Opinions</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="technical">Technical</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="podcast">Podcasts</button>
      </div>
    </div>
  </div>
  <div class="tn-feed-list">{feed_rows_html}</div>
</section>

<script>(function(){{
  var idxBox=document.getElementById('tn-week-indexes');
  if(idxBox){{
    var reg='all', view='chart';
    function sync(){{
      var g=document.getElementById('tn-week-idx-chart'), l=document.getElementById('tn-week-idx-list');
      if(g) g.style.display = view==='chart'?'':'none';
      if(l) l.style.display = view==='list'?'':'none';
      idxBox.querySelectorAll('[data-idx-reg]').forEach(function(el){{ el.style.display=(reg==='all'||el.getAttribute('data-idx-reg')===reg)?'':'none'; }});
    }}
    idxBox.querySelectorAll('[data-idx-reg-btn]').forEach(function(b){{ b.addEventListener('click',function(){{ reg=b.getAttribute('data-idx-reg-btn')||'all'; idxBox.querySelectorAll('[data-idx-reg-btn]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); sync(); }}); }});
    idxBox.querySelectorAll('[data-idx-view]').forEach(function(b){{ b.addEventListener('click',function(){{ view=b.getAttribute('data-idx-view')||'chart'; idxBox.querySelectorAll('[data-idx-view]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); sync(); }}); }});
  }}
  var mvBox=document.getElementById('tn-week-movers');
  if(mvBox){{
    mvBox.querySelectorAll('[data-mover-filter]').forEach(function(b){{ b.addEventListener('click',function(){{ var f=b.getAttribute('data-mover-filter')||'all'; mvBox.querySelectorAll('[data-mover-filter]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); mvBox.querySelectorAll('[data-mover-side]').forEach(function(el){{ el.style.display=(f==='all'||el.getAttribute('data-mover-side')===f)?'':'none'; }}); }}); }});
  }}
  var fBox=document.getElementById('tn-week-feed');
  if(fBox){{
    fBox.querySelectorAll('[data-cat-filter]').forEach(function(b){{ b.addEventListener('click',function(){{ var c=b.getAttribute('data-cat-filter')||'all'; fBox.querySelectorAll('[data-cat-filter]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); fBox.querySelectorAll('.tn-feed-row').forEach(function(el){{ el.style.display=(c==='all'||el.getAttribute('data-feed-cat')===c)?'':'none'; }}); }}); }});
  }}
}})();</script>"""
        return render_tn_native_layout(
            title=f"This Week in Global Markets ({week_label}) | {SITE_NAME}",
            description=f"5-day global market scorecard ({week_label}): {up_idx}/{len(mkts)} major indexes up. Strongest: {best_lbl}. Top 5D gainers, losers, and market stories.",
            canonical_path="/this-week",
            body_html=body,
            json_ld=[item_list_ld],
            og_image="/og/this-week.png",
        )

    def render_year_hub_2027(self) -> str:
        mkts = self._canonical_markets()
        quotes, _funds = self._load_quotes_and_funds()
        ret5_map = self._load_5d_returns_map(quotes)
        idx_syms = [m.get("symbol", "") for m in mkts if m.get("symbol")]
        idx_sparks = self._load_sparklines_batch(idx_syms, interval="1d", limit=14)
        idx_cards = []
        idx_rows = []
        up_idx = 0
        for m in mkts:
            sym = m.get("symbol", "")
            q = quotes.get(sym) or {}
            p = q.get("price")
            dp = q.get("day_pct")
            w5 = ret5_map.get(sym)
            if (w5 if w5 is not None else (dp or 0)) >= 0:
                up_idx += 1
            reg_key = "us" if m.get("region") in ("US", "Americas") else ("europe" if m.get("region") == "Europe" else "asia")
            name = m.get("display") or m["name"]
            slug = m.get("slug") or slugify(name)
            pts = idx_sparks.get(sym) or []
            spark = render_sparkline_svg(pts, width=260, height=58) if pts else ""
            pct_val = w5 if w5 is not None else dp
            cls = "is-up" if (pct_val or 0) >= 0 else "is-down"
            idx_cards.append(
                f'<a class="tn-idx-card" href="/index/{esc(slug)}" data-idx-reg="{reg_key}">'
                f'<div class="tn-idx-top"><strong>{esc(name)}</strong><span class="tn-pct {cls}">{esc(fmt_pct(pct_val))}</span></div>'
                f'<div class="tn-idx-sub" style="display:flex;justify-content:space-between;gap:8px;font-size:12.5px;color:var(--muted);margin-bottom:6px"><span>{esc(fmt_price(p))}</span><span>{esc(m.get("region") or "")}</span></div>'
                f'<div class="tn-idx-spark">{spark}</div>'
                f'</a>'
            )
            idx_rows.append(
                f'<a class="tn-list-row" href="/index/{esc(slug)}" data-idx-reg="{reg_key}">'
                f'<span class="tn-list-name"><strong>{esc(name)}</strong> <span class="tn-list-muted">{esc(m.get("region") or "")}</span></span>'
                f'<span class="tn-list-right"><span class="tn-mono">{esc(fmt_price(p))}</span> <span class="tn-pct {cls}">{esc(fmt_pct(pct_val))}</span></span>'
                f'</a>'
            )

        arts = fetch_arc_articles()
        arts_2027 = [a for a in arts if datetime.datetime.fromtimestamp(int(a.get("time") or 0), tz=datetime.timezone.utc).year >= 2027] or arts[:24]
        arts_2027 = arts_2027[:28]
        ico_ext = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>'
        feed_rows = []
        for a in arts_2027:
            u = str(a.get("url") or "").strip()
            dom = (urllib.parse.urlsplit(u).hostname or "").lower().removeprefix("www.")
            cat = str(a.get("category") or "macro").lower()
            fav = f'<img src="https://www.google.com/s2/favicons?domain={urllib.parse.quote(dom)}&sz=32" width="13" height="13" alt="" style="border-radius:3px" loading="lazy">' if dom else ""
            comm = f'<a href="/item?id={a["id"]}">Comments</a>' if a.get("id") else ""
            feed_rows.append(
                f'<article class="tn-feed-row" data-feed-cat="{esc(cat)}">'
                f'<div class="tn-feed-hl"><a href="{esc(with_ref(u))}" target="_blank" rel="nofollow ugc noopener">{esc(a.get("title") or "")}</a></div>'
                f'<div class="tn-feed-meta"><span class="tn-cat is-{esc(cat)}">{esc(cat)}</span><span style="display:inline-flex;align-items:center;gap:5px">{fav}{esc(dom)}</span>{comm}</div>'
                f'</article>'
            )
        ico_grid = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>'
        ico_list = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>'
        body = f"""
<nav class="tn-crumb"><a href="/">Trader News</a><span>/</span><span>2027</span></nav>
<header class="tn-page-head">
  <div>
    <h1>2027 Global Markets Hub</h1>
    <div class="tn-page-sub">{up_idx}/{len(mkts)} major global indexes positive · 14 global indexes, 11 sectors, and daily macro coverage</div>
  </div>
  <div class="tn-head-nav">
    <a class="tn-pill-link" href="/today">Today</a>
    <a class="tn-pill-link" href="/this-week">7-Day</a>
    <a class="tn-pill-link is-active" href="/2027">2027</a>
    <a class="tn-pill-link" href="/2026">2026 Archive</a>
    <a class="tn-pill-link" href="/indexes">Indexes</a>
    <a class="tn-pill-link" href="/movers">Movers</a>
  </div>
</header>

<section class="tn-panel" id="tn-2027-indexes" style="margin-bottom:20px">
  <div class="tn-panel-head">
    <div class="tn-panel-title">Global Indexes (2027)</div>
    <div class="tn-panel-controls">
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-idx-reg-btn="all">All</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="us">US</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="europe">Europe</button>
        <button type="button" class="tn-seg-btn" data-idx-reg-btn="asia">Asia</button>
      </div>
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-idx-view="chart">{ico_grid}<span>Chart</span></button>
        <button type="button" class="tn-seg-btn" data-idx-view="list">{ico_list}<span>List</span></button>
      </div>
    </div>
  </div>
  <div class="tn-idx-grid" id="tn-2027-idx-chart">{"".join(idx_cards)}</div>
  <div class="tn-idx-list" id="tn-2027-idx-list" style="display:none">{"".join(idx_rows)}</div>
</section>

<section class="tn-panel" id="tn-2027-feed">
  <div class="tn-panel-head">
    <div class="tn-panel-title">2027 Macro &amp; Market Stories ({len(arts_2027)})</div>
    <div class="tn-panel-controls">
      <div class="tn-seg">
        <button type="button" class="tn-seg-btn is-active" data-cat-filter="all">All</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="macro">Macro</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="opinion">Opinions</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="technical">Technical</button>
        <button type="button" class="tn-seg-btn" data-cat-filter="podcast">Podcasts</button>
      </div>
    </div>
  </div>
  <div class="tn-feed-list">{"".join(feed_rows)}</div>
</section>

<script>(function(){{
  var idxBox=document.getElementById('tn-2027-indexes');
  if(idxBox){{
    var reg='all', view='chart';
    function sync(){{
      var g=document.getElementById('tn-2027-idx-chart'), l=document.getElementById('tn-2027-idx-list');
      if(g) g.style.display=view==='chart'?'':'none';
      if(l) l.style.display=view==='list'?'':'none';
      idxBox.querySelectorAll('[data-idx-reg]').forEach(function(el){{ el.style.display=(reg==='all'||el.getAttribute('data-idx-reg')===reg)?'':'none'; }});
    }}
    idxBox.querySelectorAll('[data-idx-reg-btn]').forEach(function(b){{ b.addEventListener('click',function(){{ reg=b.getAttribute('data-idx-reg-btn')||'all'; idxBox.querySelectorAll('[data-idx-reg-btn]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); sync(); }}); }});
    idxBox.querySelectorAll('[data-idx-view]').forEach(function(b){{ b.addEventListener('click',function(){{ view=b.getAttribute('data-idx-view')||'chart'; idxBox.querySelectorAll('[data-idx-view]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); sync(); }}); }});
  }}
  var fBox=document.getElementById('tn-2027-feed');
  if(fBox){{
    fBox.querySelectorAll('[data-cat-filter]').forEach(function(b){{ b.addEventListener('click',function(){{ var c=b.getAttribute('data-cat-filter')||'all'; fBox.querySelectorAll('[data-cat-filter]').forEach(function(x){{x.classList.toggle('is-active',x===b);}}); fBox.querySelectorAll('.tn-feed-row').forEach(function(el){{ el.style.display=(c==='all'||el.getAttribute('data-feed-cat')===c)?'':'none'; }}); }}); }});
  }}
}})();</script>"""
        item_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "2027 Global Markets Hub",
            "url": f"{SITE_URL}/2027",
        }
        return render_tn_native_layout(
            title=f"2027 Global Markets & Macro Hub | {SITE_NAME}",
            description=f"2027 global stock markets hub: 14 major indexes across US, Europe, and Asia ({up_idx}/{len(mkts)} positive), sector breadth, and daily macro reporting.",
            canonical_path="/2027",
            body_html=body,
            json_ld=[item_ld],
            og_image="/og/2027.png",
        )

    def render_og_image(self, subpath: str) -> tuple[int, str, Any]:
        if not og_cards or not og_cards.HAS_PIL:
            return 404, "text/plain; charset=utf-8", "OG image renderer unavailable"
        bucket = int(time.time() // 1200)

        if subpath == "2027":
            mkts = self._canonical_markets()
            quotes, _ = self._load_quotes_and_funds([m["symbol"] for m in mkts if m.get("symbol")])
            ret5 = self._load_5d_returns_map(quotes)
            ranked_m = sorted(mkts, key=lambda m: ret5.get(m.get("symbol", ""), -999.0), reverse=True)
            tiles = []
            for m in ranked_m[:6]:
                sym = m.get("symbol", "")
                q = quotes.get(sym) or {}
                w5 = ret5.get(sym)
                tiles.append((m.get("display") or m["name"], fmt_price(q.get("price")), f"{fmt_pct(w5)} 5D", (w5 or 0) >= 0))
            up_cnt = sum(1 for m in mkts if (ret5.get(m.get("symbol", "")) or 0) >= 0)
            png = og_cards.render_market_board_card(
                f"tn:2027:{bucket}:{up_cnt}",
                badge="2027 Markets Hub",
                title="2027 Global Markets Tracker",
                subtitle=f"{up_cnt}/{len(mkts)} major global indexes positive · 14 indexes, 11 sectors & daily macro notes",
                tiles=tiles,
            )
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath == "2026":
            mkts = self._canonical_markets()
            quotes, _ = self._load_quotes_and_funds([m["symbol"] for m in mkts if m.get("symbol")])
            ytd_map = self._load_ytd_2026_returns_map(quotes)
            ranked_m = sorted(mkts, key=lambda m: ytd_map.get(m.get("symbol", ""), -999.0), reverse=True)
            tiles = []
            for m in ranked_m[:6]:
                sym = m.get("symbol", "")
                q = quotes.get(sym) or {}
                yp = ytd_map.get(sym)
                tiles.append((m.get("display") or m["name"], fmt_price(q.get("price")), f"{fmt_pct(yp)} YTD", (yp or 0) >= 0))
            up_cnt = sum(1 for m in mkts if (ytd_map.get(m.get("symbol", "")) or 0) >= 0)
            png = og_cards.render_market_board_card(
                f"tn:2026:{bucket}:{up_cnt}",
                badge="2026 Year in Review",
                title="2026 Global Markets Report",
                subtitle=f"{up_cnt}/{len(mkts)} major global indexes positive in 2026 · 14 indexes, 11 GICS sectors & top global stocks",
                tiles=tiles,
            )
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath == "podcasts":
            pods = self._collect_podcasts()
            sc = Counter(p["show"] for p in pods)
            tiles = [(s[:20], f"{c} ep", "Spotify · Apple", True) for s, c in sc.most_common(6)]
            png = og_cards.render_market_board_card(
                f"tn:podcasts:{bucket}:{len(pods)}",
                badge="Curated Podcasts Directory",
                title=f"Trading & Macro Podcasts",
                subtitle=f"{len(pods)} curated episodes across {len(sc)} shows · 1-tap Spotify & Apple Podcasts + RSS",
                tiles=tiles,
            )
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath in ("default", "this-week", "today"):
            mkts = self._canonical_markets()
            quotes, _ = self._load_quotes_and_funds([m["symbol"] for m in mkts if m.get("symbol")])
            ret5 = self._load_5d_returns_map(quotes) if subpath == "this-week" else {}
            featured_keys = ("spx", "nasdaq100", "ftse100", "dax", "nikkei225", "nifty50")
            by_k = {m.get("key"): m for m in mkts}
            tiles = []
            for k in featured_keys:
                m = by_k.get(k)
                if not m:
                    continue
                q = quotes.get(m.get("symbol", "")) or {}
                pct = ret5.get(m.get("symbol", "")) if subpath == "this-week" else q.get("day_pct")
                tiles.append((m.get("display") or m["name"], fmt_price(q.get("price")), fmt_pct(pct), (pct or 0) >= 0))
            today_lbl = datetime.date.today().strftime("%b %d, %Y").replace(" 0", " ")
            title = "Global Markets This Week" if subpath == "this-week" else (f"Global Markets Today · {today_lbl}" if subpath == "today" else "Trader News")
            sub = "Live 5-day global index scorecard & top movers" if subpath == "this-week" else ("Live 14-index daily tape, sector leaders & top 1D stock movers" if subpath == "today" else "Live 14 global equity indexes, company stock news, macro & podcasts")
            badge = "5-Day Scorecard" if subpath == "this-week" else ("Daily Briefing" if subpath == "today" else "Live Global Markets")
            png = og_cards.render_market_board_card(f"tn:{subpath}:{bucket}", badge=badge, title=title, subtitle=sub, tiles=tiles)
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath in ("mega-caps", "dividends", "value"):
            quotes, funds = self._load_quotes_and_funds()
            items = []
            for sym, info in self.stock_by_sym.items():
                if sym in SCREENER_EXCLUDE_SYMS:
                    continue
                q = quotes.get(sym) or {}
                f = funds.get(sym) or {}
                if q.get("price") is None:
                    continue
                mu = mcap_to_usd(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD")
                pe = f.get("trailingPE")
                div = f.get("dividendYieldPct")
                if subpath == "mega-caps" and mu >= 1e9:
                    items.append((mu, sym, fmt_mcap(mu, "USD"), fmt_pct(q.get("day_pct")), (q.get("day_pct") or 0) >= 0))
                elif subpath == "dividends" and isinstance(div, (int, float)) and 0.5 <= div <= 15.0 and mu >= 1e9:
                    items.append((div, sym, f"{div:.2f}% yield", fmt_pct(q.get("day_pct")), (q.get("day_pct") or 0) >= 0))
                elif subpath == "value" and isinstance(pe, (int, float)) and 3.0 <= pe <= 25.0 and mu >= 1e9:
                    items.append((-pe, sym, f"{pe:.1f}x P/E", fmt_pct(q.get("day_pct")), (q.get("day_pct") or 0) >= 0))
            items.sort(key=lambda x: x[0], reverse=True)
            tiles = [(sym, val, pct, pos) for _, sym, val, pct, pos in items[:6]]
            titles = {
                "mega-caps": ("Largest Global Companies", "Top public companies ranked by USD-normalized market cap"),
                "dividends": ("Highest Dividend Global Stocks", "Top large-cap dividend yields across US, Europe & Asia"),
                "value": ("Lowest P/E Global Value Stocks", "Profitable large-caps at the lowest trailing P/E multiples"),
            }
            t, s = titles[subpath]
            png = og_cards.render_market_board_card(f"tn:{subpath}:{bucket}", badge="Global Stock Screen", title=t, subtitle=s, tiles=tiles)
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath.startswith("stock/"):
            sym = unquote(subpath.split("/", 1)[1]).upper()
            info = self.stock_by_sym.get(sym)
            if not info:
                return 404, "text/plain; charset=utf-8", "Not found"
            quotes, funds = self._load_quotes_and_funds([sym])
            q = quotes.get(sym) or {}
            f = funds.get(sym) or {}
            closes = [c for _, c in self._load_daily_closes(sym, limit=65)]
            dp = q.get("day_pct")
            mkt = info["markets"][0] if info.get("markets") else {}
            badge = f"{mkt.get('name', 'Equity')} · {mkt.get('region', 'Global')}"
            png = og_cards.render_instrument_card(
                f"tn:stock:{sym}:{bucket}",
                badge=badge,
                symbol=sym,
                name=info["name"],
                price_text=fmt_price(q.get("price"), q.get("currency") or ""),
                pct_text=fmt_pct(dp),
                positive=(dp or 0) >= 0,
                closes=closes,
                stats=[
                    ("Market Cap", fmt_mcap(f.get("marketCap"), f.get("marketCapCurrency") or q.get("currency") or "USD")),
                    ("Trailing P/E", fmt_pe(f)),
                    ("Dividend Yield", fmt_div(f)),
                ],
            )
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        if subpath.startswith("index/"):
            slug = subpath.split("/", 1)[1].lower()
            m = self.index_by_slug.get(slug)
            if not m:
                return 404, "text/plain; charset=utf-8", "Not found"
            isym = m.get("symbol", "")
            quotes, _ = self._load_quotes_and_funds([isym])
            q = quotes.get(isym) or {}
            closes_pairs = self._load_daily_closes(isym, limit=260)
            closes = [c for _, c in closes_pairs[-65:]]
            dp = q.get("day_pct")
            r1m = self._period_return(closes_pairs, q.get("price"), 30)
            r1y = self._period_return(closes_pairs, q.get("price"), 365)
            png = og_cards.render_instrument_card(
                f"tn:index:{slug}:{bucket}",
                badge=f"{m.get('region', 'Global')} Benchmark",
                symbol=m.get("display") or m["name"],
                name=f"{m['name']} ({isym})",
                price_text=fmt_price(q.get("price")),
                pct_text=fmt_pct(dp),
                positive=(dp or 0) >= 0,
                closes=closes,
                stats=[
                    ("Constituents", str(len(m.get("constituents") or []))),
                    ("1M Return", fmt_pct(r1m)),
                    ("1Y Return", fmt_pct(r1y)),
                ],
            )
            return (200, "image/png", png) if png else (404, "text/plain; charset=utf-8", "Unavailable")

        return 404, "text/plain; charset=utf-8", "Not found"

#!/usr/bin/env python3
"""Compounding Source Registry, Hacker News Algolia Miner & RSS Auto-Discovery.

Shared engine for Trader News (`sharc`) and Venture News (`venture-news`).
Provides:
  1. Persistent `data/sources_registry.json` tracking active, candidate,
     probation, and muted sources with live yield & health telemetry.
  2. `mine_hn_sources()` — sweeps https://hn.algolia.com/api/v1/search across
     rotating domain query packs to discover independent blogs, Substacks, and
     research publications that historically perform well on Hacker News.
  3. Automatic RSS/Atom auto-discovery & XML validation for top HN domains.
  4. `run_compounding_audit()` — periodic (e.g. every 3 days) health check,
     yield ranking, broken-feed probation, HN candidate promotion, and
     Markdown audit report generation.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import email.utils
import html
import json
import math
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER_AGENT = "NewsCompoundingBot/1.0 (+https://tradernews.fyi; +https://venturenews.fyi)"

# Major aggregators, social platforms, video hosts, and general news giants
# excluded when hunting for independent high-signal blogs/Substacks/labs.
BLOCKED_DOMAINS = {
    "github.com", "gist.github.com", "youtube.com", "youtu.be", "twitter.com", "x.com",
    "reddit.com", "old.reddit.com", "news.ycombinator.com", "en.wikipedia.org", "wikipedia.org",
    "arxiv.org", "nytimes.com", "wsj.com", "bloomberg.com", "ft.com", "reuters.com",
    "cnbc.com", "theguardian.com", "bbc.com", "bbc.co.uk", "washingtonpost.com",
    "cnn.com", "forbes.com", "businessinsider.com", "theverge.com", "wired.com",
    "techcrunch.com", "arstechnica.com", "archive.is", "archive.ph", "archive.org",
    "web.archive.org", "docs.google.com", "drive.google.com", "linkedin.com", "t.co",
    "amzn.to", "amazon.com", "apple.com", "apps.apple.com", "play.google.com",
    "medium.com", "substack.com", "pdf", "sec.gov", "federalreserve.gov",
    "economist.com", "theatlantic.com", "newyorker.com", "axios.com", "politico.com",
    "apnews.com", "npr.org", "vox.com", "slate.com", "theinformation.com",
    "huggingface.co", "kaggle.com", "stackoverflow.com", "news.google.com",
    "npmjs.com", "pypi.org", "crates.io", "docker.com", "imgur.com", "vimeo.com",
    "podcasts.apple.com", "open.spotify.com", "soundcloud.com",
}

TRADER_HN_QUERIES = [
    "central bank", "yield curve", "market microstructure", "semiconductor supply",
    "inflation", "treasury", "hedge fund", "options pricing", "energy grid",
    "tariff", "valuation", "capital allocation", "private credit", "oil market",
    "bond market", "quantitative finance", "federal reserve", "interest rates",
    "electricity market", "macroeconomics", "financial crisis", "banking",
    "commodities", "equity valuation",
]

VENTURE_HN_QUERIES = [
    "series a", "unit economics", "startup postmortem", "founder", "go-to-market",
    "saas pricing", "gpu cluster", "llm inference", "robotics", "biotech",
    "venture capital", "developer tools", "system architecture", "open weights",
    "product-market fit", "seed round", "data center", "engineering culture",
    "startup lessons", "ai agents", "hardware startup", "b2b saas",
    "distributed systems", "database internals",
]

COMMON_FEED_PATHS = [
    "/feed", "/feed/", "/rss.xml", "/atom.xml", "/index.xml",
    "/rss", "/feed.xml", "/blog/feed", "/blog/rss.xml", "/feeds/posts/default",
]


def _http_get(url: str, timeout: int = 8, max_bytes: int = 262144) -> tuple[int, str, bytes]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, text/html, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, (resp.headers.get("Content-Type") or ""), resp.read(max_bytes)


def normalize_domain(url: str) -> str:
    try:
        parsed = urllib.parse.urlparse(url if "://" in url else f"https://{url}")
        host = (parsed.hostname or "").lower().strip()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def source_key_from_url(url: str) -> tuple[str, str]:
    """Return (canonical_key, site_root_url). Preserves Substack author subdomains."""
    dom = normalize_domain(url)
    if not dom:
        return "", ""
    if dom.endswith(".substack.com") and dom != "substack.com":
        return dom, f"https://{dom}"
    if dom in ("medium.com", "paragraph.xyz"):
        return "", ""
    return dom, f"https://{dom}"


def registry_path(repo_root: Path) -> Path:
    p = repo_root / "data" / "sources_registry.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_registry(repo_root: Path, site_key: str) -> dict:
    p = registry_path(repo_root)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("sources"), list):
                return data
        except Exception:
            pass
    return {
        "site": site_key,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "hn_query_cursor": 0,
        "sources": [],
    }


def save_registry(repo_root: Path, data: dict) -> Path:
    data["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    p = registry_path(repo_root)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)
    return p


def seed_registry_if_needed(
    repo_root: Path,
    site_key: str,
    seed_desks: dict[str, list[tuple[str, str, str]]],
) -> dict:
    """Ensure every baseline seed feed exists in `sources_registry.json` without
    overwriting accumulated performance stats or discovered HN candidates."""
    reg = load_registry(repo_root, site_key)
    by_feed = {s.get("feed_url", "").strip().lower(): s for s in reg["sources"] if s.get("feed_url")}
    by_dom = {s.get("domain", "").strip().lower(): s for s in reg["sources"] if s.get("domain")}
    changed = False
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for desk_key, feeds in seed_desks.items():
        for name, category, feed_url in feeds:
            fk = feed_url.strip().lower()
            dom = normalize_domain(feed_url)
            if fk in by_feed:
                if not by_feed[fk].get("desk"):
                    by_feed[fk]["desk"] = desk_key
                    changed = True
                continue
            entry = {
                "name": name,
                "desk": desk_key,
                "category": category,
                "domain": dom,
                "site_url": f"https://{dom}" if dom else "",
                "feed_url": feed_url,
                "status": "active",
                "discovered_via": "seed",
                "added_at": now_iso,
                "hn_hits": 0,
                "hn_avg_points": 0,
                "hn_top_points": 0,
                "runs_seen": 0,
                "items_selected": 0,
                "avg_quality_score": 0.0,
                "consecutive_failures": 0,
                "last_ok_at": "",
                "last_picked_at": "",
                "yield_score": 50.0,
            }
            reg["sources"].append(entry)
            by_feed[fk] = entry
            if dom:
                by_dom[dom] = entry
            changed = True
    if changed or not registry_path(repo_root).exists():
        save_registry(repo_root, reg)
    return reg


def compute_yield_score(src: dict) -> float:
    """Composite source quality score balancing actual editorial pick rate,
    LLM quality score, HN authority, and feed reliability."""
    sel = int(src.get("items_selected") or 0)
    runs = max(1, int(src.get("runs_seen") or 0))
    avg_q = float(src.get("avg_quality_score") or 0.0)
    hn_hits = int(src.get("hn_hits") or 0)
    hn_top = int(src.get("hn_top_points") or 0)
    fails = int(src.get("consecutive_failures") or 0)

    base = 50.0 if src.get("discovered_via") == "seed" else 35.0
    pick_bonus = min(30.0, (sel / runs) * 28.0 + math.log1p(sel) * 6.0)
    quality_bonus = max(0.0, (avg_q - 6.5) * 6.0) if avg_q > 0 else 0.0
    hn_bonus = min(25.0, math.log1p(hn_hits) * 6.0 + min(hn_top, 500) / 35.0)
    fail_penalty = fails * 18.0
    return round(max(0.0, min(100.0, base + pick_bonus + quality_bonus + hn_bonus - fail_penalty)), 1)


def get_active_feeds(
    repo_root: Path,
    site_key: str,
    seed_desks: dict[str, list[tuple[str, str, str]]],
    desk_key: str,
) -> list[tuple[str, str, str]]:
    """Return active `(name, category, feed_url)` tuples for `desk_key`, ordered
    by compounding `yield_score` descending."""
    reg = seed_registry_if_needed(repo_root, site_key, seed_desks)
    active = [
        s for s in reg["sources"]
        if s.get("status") == "active" and s.get("desk") == desk_key and s.get("feed_url")
    ]
    active.sort(key=lambda s: (float(s.get("yield_score") or 0.0), int(s.get("items_selected") or 0)), reverse=True)
    if not active:
        return list(seed_desks.get(desk_key, []))
    return [(s["name"], s["category"], s["feed_url"]) for s in active]


def record_discovery_run(
    repo_root: Path,
    site_key: str,
    selected_items: list[dict],
) -> None:
    """Update source telemetry and append a compact run record to `data/discovery_runs.jsonl`."""
    reg = load_registry(repo_root, site_key)
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    by_name = {(s.get("name") or "").strip().lower(): s for s in reg["sources"]}
    by_dom = {(s.get("domain") or "").strip().lower(): s for s in reg["sources"] if s.get("domain")}

    for s in reg["sources"]:
        if s.get("status") == "active":
            s["runs_seen"] = int(s.get("runs_seen") or 0) + 1

    by_source_counts: dict[str, int] = {}
    q_scores: list[float] = []
    for item in selected_items:
        src_name = (item.get("source") or "").strip()
        dom = normalize_domain(item.get("url") or "")
        by_source_counts[src_name or dom] = by_source_counts.get(src_name or dom, 0) + 1
        qs = float(item.get("qualityScore") or 0.0)
        if qs > 0:
            q_scores.append(qs)
        rec = by_name.get(src_name.lower()) or by_dom.get(dom)
        if rec:
            prev_n = int(rec.get("items_selected") or 0)
            prev_q = float(rec.get("avg_quality_score") or 0.0)
            rec["items_selected"] = prev_n + 1
            if qs > 0:
                rec["avg_quality_score"] = round(((prev_q * prev_n) + qs) / (prev_n + 1), 2) if prev_q > 0 else round(qs, 2)
            rec["last_picked_at"] = now_iso
            rec["consecutive_failures"] = 0

    for s in reg["sources"]:
        s["yield_score"] = compute_yield_score(s)
    save_registry(repo_root, reg)

    log_path = repo_root / "data" / "discovery_runs.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": now_iso,
        "site": site_key,
        "selected": len(selected_items),
        "avg_quality": round(sum(q_scores) / len(q_scores), 2) if q_scores else 0.0,
        "sources": by_source_counts,
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


# ── RSS / Atom Auto-Discovery & Health Check ─────────────────────────────────

def _parse_feed_health(raw_xml: bytes) -> dict | None:
    try:
        root = ET.fromstring(raw_xml)
    except Exception:
        # Handle huge (>4MB) podcast RSS feeds or minor trailing truncation cleanly
        head = raw_xml[:131072].decode("utf-8", errors="ignore")
        if re.search(r"<(?:rss|feed|rdf:RDF)\b", head, re.I) and re.search(r"<(?:item|entry)\b", head, re.I):
            tm = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", head, re.I | re.S)
            dm = re.search(r"<(?:pubDate|published|updated)[^>]*>([^<]{8,40})</", head, re.I)
            latest_iso = ""
            if dm:
                raw_d = dm.group(1).strip()
                try:
                    latest_iso = email.utils.parsedate_to_datetime(raw_d).date().isoformat()
                except Exception:
                    m2 = re.search(r"(\d{4}-\d{2}-\d{2})", raw_d)
                    if m2:
                        latest_iso = m2.group(1)
            return {
                "ok": True,
                "feed_title": re.sub(r"\s+", " ", html.unescape(tm.group(1))).strip()[:80] if tm else "",
                "item_count": len(re.findall(r"<(?:item|entry)\b", head, re.I)),
                "latest_date": latest_iso,
            }
        return None
    tag = root.tag.lower()
    items = root.findall(".//item")
    if not items:
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
    if not items and ("rss" not in tag and "feed" not in tag and "rdf" not in tag):
        return None
    title = ""
    for candidate in (
        root.findtext("./channel/title"),
        root.findtext("./{http://www.w3.org/2005/Atom}title"),
        root.findtext("./title"),
    ):
        if candidate and candidate.strip():
            title = re.sub(r"\s+", " ", html.unescape(candidate)).strip()
            break
    latest_iso = ""
    for node in items[:5]:
        raw_d = (
            node.findtext("pubDate")
            or node.findtext("{http://www.w3.org/2005/Atom}updated")
            or node.findtext("{http://www.w3.org/2005/Atom}published")
            or node.findtext("{http://purl.org/dc/elements/1.1/}date")
            or ""
        ).strip()
        if not raw_d:
            continue
        try:
            dt = email.utils.parsedate_to_datetime(raw_d)
            latest_iso = dt.date().isoformat()
            break
        except Exception:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", raw_d)
            if m:
                latest_iso = m.group(1)
                break
    return {
        "ok": True,
        "feed_title": title[:80],
        "item_count": len(items),
        "latest_date": latest_iso,
    }


def probe_feed_url(feed_url: str, timeout: int = 10) -> dict:
    try:
        status, _, raw = _http_get(feed_url, timeout=timeout, max_bytes=4194304)
        if status >= 400:
            return {"ok": False, "error": f"HTTP {status}"}
        parsed = _parse_feed_health(raw)
        if not parsed:
            return {"ok": False, "error": "Not valid RSS/Atom XML"}
        return parsed
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:120]}


def discover_rss_for_site(site_url: str, timeout: int = 7) -> dict | None:
    """Given a domain homepage URL, auto-discover and validate a live RSS/Atom feed."""
    if not site_url:
        return None
    candidates: list[str] = []
    # Substack always serves /feed
    if normalize_domain(site_url).endswith(".substack.com"):
        candidates.append(site_url.rstrip("/") + "/feed")

    try:
        status, ctype, raw = _http_get(site_url, timeout=timeout, max_bytes=163840)
        if status < 400 and "html" in ctype.lower():
            text = raw.decode("utf-8", errors="ignore")
            for m in re.finditer(r"<link\b[^>]+>", text, re.I):
                tag_s = m.group(0)
                if not re.search(r'rel=["\'][^"\']*alternate', tag_s, re.I):
                    continue
                if not re.search(r'type=["\'][^"\']*(?:rss|atom|xml)', tag_s, re.I):
                    continue
                hm = re.search(r'href=["\']([^"\']+)["\']', tag_s, re.I)
                if hm:
                    href = urllib.parse.urljoin(site_url, html.unescape(hm.group(1).strip()))
                    if href not in candidates and "comments" not in href.lower():
                        candidates.append(href)
    except Exception:
        pass

    base = site_url.rstrip("/")
    for suffix in COMMON_FEED_PATHS:
        u = base + suffix
        if u not in candidates:
            candidates.append(u)

    for cand in candidates[:6]:
        res = probe_feed_url(cand, timeout=6)
        if res.get("ok") and res.get("item_count", 0) >= 2:
            res["feed_url"] = cand
            return res
    return None


# ── Hacker News Algolia Source Miner ─────────────────────────────────────────

def _classify_desk(site_key: str, domain: str, titles: list[str]) -> tuple[str, str]:
    hay = (domain + " " + " ".join(titles)).lower()
    if site_key == "trader":
        if any(k in hay for k in ("fed", "central bank", "ecb", "bis", "imf", "inflation", "tariff", "macro", "treasury", "energy", "oil", "grid")):
            return "macro", "macro"
        if any(k in hay for k in ("quant", "backtest", "volatility", "options", "factor", "microstructure", "valuation", "pricing", "probability")):
            return "technical", "technical"
        return "opinion", "opinion"
    else:
        if any(k in hay for k in ("gpu", "kernel", "compiler", "inference", "llm", "transformer", "database", "distributed", "rust", "robot", "chip", "biotech", "systems", "architecture")):
            return "technical", "technical"
        if any(k in hay for k in ("vc", "venture", "series a", "series b", "seed round", "valuation", "saas", "arr", "investor", "fund")):
            return "vc", "opinion"
        return "founder", "opinion"


def mine_hn_sources(
    repo_root: Path,
    site_key: str,
    queries: list[str] | None = None,
    query_slice_size: int = 8,
    min_points: int = 60,
    hits_per_query: int = 40,
    max_probe_domains: int = 12,
    auto_promote: int = 0,
    lookback_days: int = 730,
) -> dict:
    """Sweep HN Algolia (`https://hn.algolia.com/api/v1/search`) to discover
    independent sites/authors with strong historical HN performance, probe their
    RSS feeds, and add verified discoveries to `data/sources_registry.json`."""
    reg = load_registry(repo_root, site_key)
    all_queries = queries or (TRADER_HN_QUERIES if site_key == "trader" else VENTURE_HN_QUERIES)
    cursor = int(reg.get("hn_query_cursor") or 0) % max(1, len(all_queries))
    chosen = [all_queries[(cursor + i) % len(all_queries)] for i in range(min(query_slice_size, len(all_queries)))]
    reg["hn_query_cursor"] = (cursor + len(chosen)) % max(1, len(all_queries))

    since_epoch = int(time.time()) - lookback_days * 86400
    domain_stats: dict[str, dict] = {}
    seen_story_ids: set[str] = set()

    for q in chosen:
        params = urllib.parse.urlencode({
            "query": q,
            "tags": "story",
            "hitsPerPage": str(hits_per_query),
            "numericFilters": f"points>={min_points},created_at_i>={since_epoch}",
        })
        api_url = f"https://hn.algolia.com/api/v1/search?{params}"
        try:
            _, _, raw = _http_get(api_url, timeout=10, max_bytes=524288)
            payload = json.loads(raw.decode("utf-8", errors="ignore"))
        except Exception as exc:
            print(f"[hn-miner] query '{q}' skipped: {exc}", file=sys.stderr)
            continue

        for hit in payload.get("hits", []):
            oid = str(hit.get("objectID") or "")
            if not oid or oid in seen_story_ids:
                continue
            seen_story_ids.add(oid)
            url = (hit.get("url") or "").strip()
            if not url.startswith(("http://", "https://")):
                continue
            pts = int(hit.get("points") or 0)
            cmts = int(hit.get("num_comments") or 0)
            if pts < min_points and cmts < 40:
                continue
            key, root_url = source_key_from_url(url)
            if not key or key in BLOCKED_DOMAINS:
                continue
            if key.startswith(("forum.", "forums.", "community.", "discuss.")):
                continue
            # Also exclude subdomains of major blocked roots
            if any(key.endswith("." + b) for b in BLOCKED_DOMAINS if b != "substack.com"):
                continue

            rec = domain_stats.setdefault(key, {
                "domain": key,
                "site_url": root_url,
                "hits": 0,
                "total_points": 0,
                "top_points": 0,
                "sample_titles": [],
                "queries_matched": set(),
            })
            rec["hits"] += 1
            rec["total_points"] += pts
            rec["top_points"] = max(rec["top_points"], pts)
            rec["queries_matched"].add(q)
            title = (hit.get("title") or "").strip()
            if title and len(rec["sample_titles"]) < 4:
                rec["sample_titles"].append(title)

    existing_by_dom = {(s.get("domain") or "").lower(): s for s in reg["sources"] if s.get("domain")}
    ranked = []
    for rec in domain_stats.values():
        avg_pts = rec["total_points"] / max(1, rec["hits"])
        rec["avg_points"] = round(avg_pts, 1)
        rec["compound_score"] = round(rec["hits"] * avg_pts + rec["top_points"], 1)
        ranked.append(rec)
    ranked.sort(key=lambda r: (r["hits"] >= 2, r["compound_score"]), reverse=True)

    # Update HN authority telemetry on existing sources right away
    updated_existing = 0
    new_candidates_to_probe: list[dict] = []
    for rec in ranked:
        dom = rec["domain"].lower()
        if dom in existing_by_dom:
            s = existing_by_dom[dom]
            s["hn_hits"] = max(int(s.get("hn_hits") or 0), rec["hits"])
            s["hn_avg_points"] = max(float(s.get("hn_avg_points") or 0), rec["avg_points"])
            s["hn_top_points"] = max(int(s.get("hn_top_points") or 0), rec["top_points"])
            s["yield_score"] = compute_yield_score(s)
            updated_existing += 1
        elif len(new_candidates_to_probe) < max_probe_domains:
            new_candidates_to_probe.append(rec)

    # Probe RSS/Atom feeds concurrently for the top newly discovered domains
    discovered_with_rss: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        fut_map = {pool.submit(discover_rss_for_site, rec["site_url"]): rec for rec in new_candidates_to_probe}
        for fut in concurrent.futures.as_completed(fut_map):
            rec = fut_map[fut]
            try:
                rss = fut.result()
            except Exception:
                rss = None
            if not rss:
                continue
            desk, category = _classify_desk(site_key, rec["domain"], rec["sample_titles"])
            pretty_name = rss.get("feed_title") or rec["domain"].split(".")[0].replace("-", " ").title()
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
            entry = {
                "name": pretty_name[:56],
                "desk": desk,
                "category": category,
                "domain": rec["domain"],
                "site_url": rec["site_url"],
                "feed_url": rss["feed_url"],
                "status": "candidate",
                "discovered_via": "hn-algolia",
                "added_at": now_iso,
                "hn_hits": rec["hits"],
                "hn_avg_points": rec["avg_points"],
                "hn_top_points": rec["top_points"],
                "hn_sample_titles": rec["sample_titles"],
                "latest_feed_date": rss.get("latest_date") or "",
                "runs_seen": 0,
                "items_selected": 0,
                "avg_quality_score": 0.0,
                "consecutive_failures": 0,
                "last_ok_at": now_iso,
                "last_picked_at": "",
            }
            entry["yield_score"] = compute_yield_score(entry)
            reg["sources"].append(entry)
            existing_by_dom[rec["domain"].lower()] = entry
            discovered_with_rss.append(entry)

    # Optional automatic promotion of highest-confidence verified & fresh RSS discoveries
    promoted: list[dict] = []
    fresh_cutoff = (datetime.date.today() - datetime.timedelta(days=180)).isoformat()
    if auto_promote > 0:
        promo_pool = [
            s for s in reg["sources"]
            if s.get("status") == "candidate"
            and s.get("feed_url")
            and (s.get("latest_feed_date") or "") >= fresh_cutoff
            and (int(s.get("hn_hits") or 0) >= 2 or int(s.get("hn_top_points") or 0) >= 150)
        ]
        promo_pool.sort(key=lambda s: (int(s.get("hn_hits") or 0), int(s.get("hn_top_points") or 0)), reverse=True)
        for s in promo_pool[:auto_promote]:
            s["status"] = "active"
            s["promoted_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            s["yield_score"] = compute_yield_score(s)
            promoted.append(s)

    save_registry(repo_root, reg)
    return {
        "site": site_key,
        "queries_run": chosen,
        "unique_hn_stories": len(seen_story_ids),
        "unique_independent_domains": len(domain_stats),
        "existing_updated": updated_existing,
        "probed_new_domains": len(new_candidates_to_probe),
        "new_verified_rss": len(discovered_with_rss),
        "promoted_to_active": [s["name"] for s in promoted],
        "discovered": [
            {
                "name": s["name"],
                "domain": s["domain"],
                "desk": s["desk"],
                "feed_url": s["feed_url"],
                "hn_hits": s["hn_hits"],
                "hn_top_points": s["hn_top_points"],
                "latest_feed_date": s.get("latest_feed_date", ""),
                "status": s["status"],
            }
            for s in sorted(discovered_with_rss, key=lambda x: x["hn_top_points"], reverse=True)
        ],
    }


# ── 3-Day Compounding Process Audit ──────────────────────────────────────────

def _funding_coverage_stats(repo_root: Path) -> dict | None:
    db_path = repo_root / "arc" / "news" / "venture" / "venture.sqlite3"
    if not db_path.exists():
        db_path = repo_root / "arc" / "news" / "venture.sqlite3"
    if not db_path.exists():
        return None
    try:
        sys.path.insert(0, str(repo_root / "scripts"))
        import venture_service as vs  # type: ignore
        conn = sqlite3.connect(str(db_path))
        total = conn.execute("SELECT COUNT(*) FROM funding_rounds").fetchone()[0]
        by_stage = dict(conn.execute("SELECT stage_group, COUNT(*) FROM funding_rounds GROUP BY stage_group").fetchall())
        hq_rows = conn.execute(
            "SELECT COALESCE(c.hq, '') FROM funding_rounds r LEFT JOIN companies c ON c.slug = r.company_slug"
        ).fetchall()
        by_region: dict[str, int] = {}
        for (hq,) in hq_rows:
            reg_name = vs.normalize_region(hq) or "Unknown"
            by_region[reg_name] = by_region.get(reg_name, 0) + 1
        by_region = dict(sorted(by_region.items(), key=lambda kv: kv[1], reverse=True))
        recent_7d = conn.execute(
            "SELECT COUNT(*) FROM funding_rounds WHERE announced_date >= date('now', '-7 days')"
        ).fetchone()[0]
        conn.close()
        return {"total": total, "recent_7d": recent_7d, "by_stage": by_stage, "by_region": by_region}
    except Exception:
        return None


def run_compounding_audit(
    repo_root: Path,
    site_key: str,
    auto_promote: int = 2,
    mine_hn: bool = True,
) -> dict:
    """Run the 3-day compounding analysis:
      1. Health-check all active RSS feeds (probate dead feeds after 3 fails).
      2. Run a rotating HN Algolia source-mining sweep & auto-promote top verified feeds.
      3. Inspect funding-round geographic/stage coverage (Venture News).
      4. Write Markdown audit report to `data/audit_reports/audit-YYYY-MM-DD.md`.
    """
    reg = load_registry(repo_root, site_key)
    active_sources = [s for s in reg["sources"] if s.get("status") == "active" and s.get("feed_url")]
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    healthy = 0
    broken: list[dict] = []
    probated: list[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(probe_feed_url, s["feed_url"], 8): s for s in active_sources}
        for fut in concurrent.futures.as_completed(futs):
            s = futs[fut]
            res = fut.result()
            if res.get("ok"):
                healthy += 1
                s["consecutive_failures"] = 0
                s["last_ok_at"] = now_iso
                if res.get("latest_date"):
                    s["latest_feed_date"] = res["latest_date"]
            else:
                s["consecutive_failures"] = int(s.get("consecutive_failures") or 0) + 1
                s["last_error"] = res.get("error", "unknown")
                broken.append({"name": s["name"], "feed_url": s["feed_url"], "error": s["last_error"], "fails": s["consecutive_failures"]})
                if s["consecutive_failures"] >= 3:
                    s["status"] = "probation"
                    probated.append(s["name"])
            s["yield_score"] = compute_yield_score(s)

    save_registry(repo_root, reg)

    hn_summary = (
        mine_hn_sources(repo_root=repo_root, site_key=site_key, auto_promote=auto_promote)
        if mine_hn else None
    )

    reg = load_registry(repo_root, site_key)
    top_sources = sorted(
        [s for s in reg["sources"] if s.get("status") == "active"],
        key=lambda s: float(s.get("yield_score") or 0.0),
        reverse=True,
    )[:10]
    candidates = [s for s in reg["sources"] if s.get("status") == "candidate"]
    funding = _funding_coverage_stats(repo_root) if site_key == "venture" else None

    today = datetime.date.today().isoformat()
    report_dir = repo_root / "data" / "audit_reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"audit-{today}.md"

    lines = [
        f"# Compounding Discovery Audit — {site_key.title()} News ({today})",
        "",
        "## Source Registry Health",
        f"- **Active feeds**: {len([s for s in reg['sources'] if s.get('status') == 'active'])} ({healthy}/{len(active_sources)} healthy on check)",
        f"- **Candidates staged**: {len(candidates)}",
        f"- **Broken this sweep**: {len(broken)}" + (f" (probated: {', '.join(probated)})" if probated else ""),
        "",
    ]
    if broken:
        lines.append("### Feeds Needing Attention")
        for b in broken:
            lines.append(f"- **{b['name']}** (`{b['feed_url']}`): {b['error']} (consecutive fails: {b['fails']})")
        lines.append("")

    if hn_summary:
        lines.extend([
            "## HN Algolia Source Mining Sweep",
            f"- **Queries**: {', '.join(hn_summary['queries_run'])}",
            f"- **High-signal HN stories scanned**: {hn_summary['unique_hn_stories']} across {hn_summary['unique_independent_domains']} independent domains",
            f"- **New verified RSS feeds discovered**: {hn_summary['new_verified_rss']}",
            f"- **Promoted to active**: {', '.join(hn_summary['promoted_to_active']) or 'none'}",
            "",
        ])
        if hn_summary["discovered"]:
            lines.append("### Newly Discovered RSS Sources")
            for d in hn_summary["discovered"]:
                lines.append(
                    f"- **{d['name']}** (`{d['domain']}`, desk: `{d['desk']}`, status: `{d['status']}`) — "
                    f"{d['hn_hits']} HN hits, top {d['hn_top_points']} pts · `{d['feed_url']}`"
                )
            lines.append("")

    lines.append("## Top Active Sources by Compounding Yield")
    for s in top_sources:
        lines.append(
            f"- **{s['name']}** (`{s['desk']}`) — yield `{s.get('yield_score', 0)}` · "
            f"picks `{s.get('items_selected', 0)}` · HN top `{s.get('hn_top_points', 0)}`"
        )
    lines.append("")

    if funding:
        lines.extend([
            "## Venture Funding Round Coverage",
            f"- **Total tracked rounds**: {funding['total']} (`{funding['recent_7d']}` in last 7 days)",
            f"- **By stage**: {json.dumps(funding['by_stage'])}",
            f"- **By region**: {json.dumps(funding['by_region'])}",
            "",
        ])

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "site": site_key,
        "report_path": str(report_path),
        "active_count": len([s for s in reg["sources"] if s.get("status") == "active"]),
        "healthy_count": healthy,
        "broken_count": len(broken),
        "probated": probated,
        "candidate_count": len(candidates),
        "hn_mining": hn_summary,
        "funding": funding,
    }


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    default_site = "venture" if "venture" in repo_root.name.lower() else "trader"
    ap = argparse.ArgumentParser(description="Compounding source registry, HN Algolia miner, and 3-day audit.")
    ap.add_argument("action", choices=["mine-hn", "audit", "list"], help="Operation to run")
    ap.add_argument("--site", default=default_site, choices=["trader", "venture"])
    ap.add_argument("--queries", type=int, default=8, help="Number of rotating HN queries per sweep")
    ap.add_argument("--min-points", type=int, default=60, help="Min HN points threshold")
    ap.add_argument("--probe", type=int, default=12, help="Max new domains to probe for RSS")
    ap.add_argument("--auto-promote", type=int, default=2, help="Auto-promote up to N verified high-signal HN feeds")
    ap.add_argument("--no-hn", action="store_true", help="Skip HN mining during audit")
    args = ap.parse_args()

    if args.action == "mine-hn":
        res = mine_hn_sources(
            repo_root=repo_root,
            site_key=args.site,
            query_slice_size=args.queries,
            min_points=args.min_points,
            max_probe_domains=args.probe,
            auto_promote=args.auto_promote,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.action == "audit":
        res = run_compounding_audit(
            repo_root=repo_root,
            site_key=args.site,
            auto_promote=args.auto_promote,
            mine_hn=not args.no_hn,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.action == "list":
        reg = load_registry(repo_root, args.site)
        print(json.dumps(reg, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

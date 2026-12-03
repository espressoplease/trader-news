#!/usr/bin/env python3
"""Shared 5-agent parallel QUALITY research engine for Trader News and Venture News.

Built around one editorial principle: QUALITY, NOT VOLUME.
Just like Hacker News (~15 great new articles per 12 hours), every editorial piece
(Macro, Opinions, Technical/Quant, Podcasts, and HN /newest hidden gems) must pass:

  1. Already-Submitted Deduplication — checks live /articles.json (published + queued),
     local arc/news/backlog, and arc/news/inbox/*.json by BOTH canonical URL and
     semantic title token overlap so identical content is never submitted twice.
  2. Up to 5 Parallel Desk Agents — each beat runs concurrently, fetches the FULL
     article / show-note text (up to 9,000 chars), and evaluates every piece on
     originality, analytical depth, writing craft, and signal-to-noise (bar >= 8/10).
  3. Skeptical Editor-in-Chief Final Cut — compares the best survivors across all
     5 desks against recently published site titles to drop semantic duplicates and
     reject anything mediocre rather than padding to fill a quota.

Zero third-party dependencies (Python 3 stdlib only).
"""
from __future__ import annotations

import concurrent.futures
import datetime
import email.utils
import html
import json
import os
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

USER_AGENT = "DeepResearchCurator/2.0 (+https://tradernews.fyi)"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "when", "where", "why", "how",
    "who", "will", "can", "could", "should", "would", "into", "about", "over",
    "under", "after", "before", "between", "through", "during", "your", "their",
    "our", "its", "more", "most", "very", "just", "than", "then", "now", "new",
    "out", "off", "all", "any", "one", "two", "new", "episode", "podcast",
    "part", "issue", "edition", "weekly", "daily", "report", "update",
}

FLUFF_TITLE_RE = re.compile(
    r"\b(weekly roundup|daily brief|morning brief|market wrap|closing bell|"
    r"top \d+ (things|tips|ways|reasons)|here'?s what you need to know|"
    r"sponsored|partner content|press release|announces partnership|"
    r"webinar|join us at|register now|save the date|open thread|linkfest|"
    r"weekend reading|friday links|sunday links|quick hits)\b",
    re.I,
)


def canonical_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    try:
        p = urllib.parse.urlsplit(url)
        host = (p.hostname or "").lower().removeprefix("www.")
        path = p.path.rstrip("/") or "/"
        qs = [
            (k, v)
            for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=False)
            if not k.lower().startswith(("utm_", "ref", "fbclid", "gclid", "mc_", "si", "s"))
        ]
        query = urllib.parse.urlencode(qs)
        return urllib.parse.urlunsplit((p.scheme.lower() or "https", host, path, query, ""))
    except Exception:
        return url.lower()


def title_tokens(title: str) -> set[str]:
    clean = re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())
    return {w for w in clean.split() if len(w) >= 3 and w not in STOPWORDS}


def title_fingerprint(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (title or "").lower())


def is_similar_title(tokens_a: set[str], tokens_b: set[str]) -> bool:
    if not tokens_a or not tokens_b:
        return False
    inter = len(tokens_a & tokens_b)
    if inter < 3:
        return False
    union = len(tokens_a | tokens_b)
    jaccard = inter / union
    overlap = inter / min(len(tokens_a), len(tokens_b))
    return jaccard >= 0.58 or (inter >= 4 and overlap >= 0.78)


def load_existing_corpus(
    site_url: str = "",
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Load all already-submitted/published/queued URLs & titles from the live site
    AND local arc/news/backlog + arc/news/inbox/*.json so we never submit duplicates.
    """
    urls: set[str] = set()
    fps: set[str] = set()
    token_sets: list[set[str]] = []
    titles: list[str] = []

    def _record(title: str, url: str) -> None:
        cu = canonical_url(url)
        if cu:
            urls.add(cu)
        t = (title or "").strip()
        if t:
            fp = title_fingerprint(t)
            if fp and fp not in fps:
                fps.add(fp)
                titles.append(t)
                toks = title_tokens(t)
                if len(toks) >= 3:
                    token_sets.append(toks)

    # 1. Live server /articles.json?limit=500&queued=1 (includes published + queued)
    if site_url:
        try:
            endpoint = site_url.rstrip("/") + "/articles.json?limit=500&queued=1"
            raw = fetch_bytes(endpoint, timeout=8)
            data = json.loads(raw.decode("utf-8", errors="ignore"))
            for a in data.get("articles") or []:
                if isinstance(a, dict):
                    _record(str(a.get("title") or ""), str(a.get("url") or ""))
        except Exception as exc:
            print(f"[info] live corpus check skipped ({site_url}): {exc}", file=sys.stderr)

    # 2. Local arc/news/backlog (read-only scan of S-expression entries)
    if repo_root:
        root = Path(repo_root)
        backlog_file = root / "arc" / "news" / "backlog"
        if backlog_file.exists():
            try:
                text = backlog_file.read_text("utf-8", errors="ignore")
                for m in re.finditer(r'\("((?:[^"\\]|\\.)*)"\s+"(https?://[^"]+)"', text):
                    t = m.group(1).replace('\\"', '"')
                    u = m.group(2)
                    _record(t, u)
            except Exception as exc:
                print(f"[warn] local backlog read failed: {exc}", file=sys.stderr)

        # 3. Local arc/news/inbox/*.json (pending uningested batches)
        inbox_dir = root / "arc" / "news" / "inbox"
        if inbox_dir.is_dir():
            for p in sorted(inbox_dir.glob("*.json")):
                try:
                    parsed = json.loads(p.read_text("utf-8", errors="ignore"))
                    items = parsed.get("articles") or parsed.get("stories") or [] if isinstance(parsed, dict) else parsed
                    for a in items or []:
                        if isinstance(a, dict):
                            _record(str(a.get("title") or ""), str(a.get("url") or ""))
                except Exception:
                    pass

    return {
        "urls": urls,
        "fps": fps,
        "token_sets": token_sets,
        "titles": titles,
    }


def is_duplicate_candidate(item: dict, corpus: dict[str, Any]) -> bool:
    cu = canonical_url(item.get("url", ""))
    if not cu or cu in corpus["urls"]:
        return True
    title = (item.get("title") or "").strip()
    fp = title_fingerprint(title)
    if fp and fp in corpus["fps"]:
        return True
    toks = title_tokens(title)
    if len(toks) >= 3:
        for existing in corpus["token_sets"]:
            if is_similar_title(toks, existing):
                return True
    return False


def remember_candidate(item: dict, corpus: dict[str, Any]) -> None:
    cu = canonical_url(item.get("url", ""))
    if cu:
        corpus["urls"].add(cu)
    title = (item.get("title") or "").strip()
    fp = title_fingerprint(title)
    if fp:
        corpus["fps"].add(fp)
    toks = title_tokens(title)
    if len(toks) >= 3:
        corpus["token_sets"].append(toks)
    if title:
        corpus["titles"].append(title)


def fetch_bytes(url: str, timeout: int = 12, max_bytes: int = 1_500_000) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/html, application/json, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(max_bytes)


def clean_html_text(raw: str) -> str:
    if not raw:
        return ""
    s = re.sub(r"<(script|style|noscript|svg|nav|header|footer)\b[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def parse_date(raw: str | None) -> datetime.datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except Exception:
        return None


def format_duration(raw: str | None) -> str:
    if not raw:
        return ""
    raw = raw.strip()
    if raw.isdigit():
        secs = int(raw)
        mins = max(1, round(secs / 60))
        return f"{mins // 60}h{mins % 60:02d}m" if mins >= 60 else f"{mins}m"
    parts = raw.split(":")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        h, m, _ = (int(p) for p in parts)
        return f"{h}h{m:02d}m" if h else f"{m}m"
    if len(parts) == 2 and all(p.isdigit() for p in parts):
        return f"{int(parts[0])}m"
    return raw[:10]


def parse_feed_items(
    source_name: str,
    category: str,
    data: bytes,
    max_age_days: int = 21,
    is_podcast: bool = False,
) -> list[dict]:
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=max_age_days)
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        text = data.decode("utf-8", errors="ignore")
        last_item = text.rfind("</item>")
        if last_item > 0:
            repaired = text[: last_item + len("</item>")] + "</channel></rss>"
            root = ET.fromstring(repaired.encode("utf-8"))
        else:
            last_entry = text.rfind("</entry>")
            if last_entry > 0:
                repaired = text[: last_entry + len("</entry>")] + "</feed>"
                root = ET.fromstring(repaired.encode("utf-8"))
            else:
                raise
    items: list[dict] = []

    itunes_ns = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
    content_ns = "{http://purl.org/rss/1.0/modules/content/}"
    dc_ns = "{http://purl.org/dc/elements/1.1/}"

    for item in root.findall(".//item"):
        title = clean_html_text(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            enclosure = item.find("enclosure")
            if enclosure is not None:
                link = (enclosure.attrib.get("url") or "").strip()
        pub = parse_date(item.findtext("pubDate") or item.findtext(f"{dc_ns}date"))
        body_raw = item.findtext(f"{content_ns}encoded") or item.findtext("description") or item.findtext(f"{itunes_ns}summary") or ""
        excerpt = clean_html_text(body_raw)[:5000]
        duration = format_duration(item.findtext(f"{itunes_ns}duration")) if is_podcast else ""
        if title and link.startswith(("http://", "https://")) and (pub is None or pub >= cutoff):
            items.append({
                "title": title,
                "url": link,
                "source": f"{source_name} ({duration})" if (is_podcast and duration) else source_name,
                "base_source": source_name,
                "category": category,
                "published": pub.date().isoformat() if pub else datetime.date.today().isoformat(),
                "excerpt": excerpt,
                "duration": duration,
                "origin": "rss_podcast" if is_podcast else "rss",
            })

    if not items:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//a:entry", ns) or root.findall(".//entry"):
            title = clean_html_text(entry.findtext("a:title", "", ns) or entry.findtext("title") or "")
            link = ""
            for ln in entry.findall("a:link", ns) or entry.findall("link"):
                href = (ln.attrib.get("href") or "").strip()
                rel = ln.attrib.get("rel", "alternate")
                if href and rel in ("alternate", ""):
                    link = href
                    break
            pub = parse_date(
                entry.findtext("a:published", "", ns)
                or entry.findtext("a:updated", "", ns)
                or entry.findtext("published")
                or entry.findtext("updated")
            )
            body_raw = (
                entry.findtext("a:content", "", ns)
                or entry.findtext("a:summary", "", ns)
                or entry.findtext("content")
                or entry.findtext("summary")
                or ""
            )
            excerpt = clean_html_text(body_raw)[:5000]
            if title and link.startswith(("http://", "https://")) and (pub is None or pub >= cutoff):
                items.append({
                    "title": title,
                    "url": link,
                    "source": source_name,
                    "base_source": source_name,
                    "category": category,
                    "published": pub.date().isoformat() if pub else datetime.date.today().isoformat(),
                    "excerpt": excerpt,
                    "duration": "",
                    "origin": "atom",
                })
    return items


def fetch_feeds_parallel(
    feeds: list[tuple[str, str, str]],
    max_age_days: int = 21,
    per_feed_limit: int = 4,
) -> list[dict]:
    out: list[dict] = []

    def _one(spec: tuple[str, str, str]) -> list[dict]:
        name, cat, url = spec
        try:
            data = fetch_bytes(url, timeout=12)
            rows = parse_feed_items(name, cat, data, max_age_days=max_age_days, is_podcast=(cat == "podcast"))
            return rows[:per_feed_limit]
        except Exception as exc:
            print(f"[warn] feed {name}: {exc}", file=sys.stderr)
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for batch in pool.map(_one, feeds):
            out.extend(batch)
    return out


def discover_hn_newest_gems(
    relevance_keywords: list[str],
    default_category: str = "opinion",
    scan_count: int = 180,
    max_hn_score: int = 22,
    max_results: int = 15,
) -> list[dict]:
    """Mine Hacker News /newest for deep, under-the-radar gems while STRICTLY
    excluding anything on HN's front page (topstories / beststories) or already
    trending viral (score >= max_hn_score).
    """
    base = "https://hacker-news.firebaseio.com/v0"
    try:
        top_ids = set(json.loads(fetch_bytes(f"{base}/topstories.json", timeout=10))[:200])
        best_ids = set(json.loads(fetch_bytes(f"{base}/beststories.json", timeout=10))[:200])
        new_ids = json.loads(fetch_bytes(f"{base}/newstories.json", timeout=10))[:scan_count]
    except Exception as exc:
        print(f"[warn] HN /newest fetch failed: {exc}", file=sys.stderr)
        return []

    excluded_ids = top_ids | best_ids
    candidate_ids = [i for i in new_ids if i not in excluded_ids]
    kw_lower = [k.lower() for k in relevance_keywords]

    def _fetch_item(item_id: int) -> dict | None:
        try:
            obj = json.loads(fetch_bytes(f"{base}/item/{item_id}.json", timeout=8))
            if not isinstance(obj, dict) or obj.get("type") != "story":
                return None
            if obj.get("dead") or obj.get("deleted"):
                return None
            url = (obj.get("url") or "").strip()
            title = (obj.get("title") or "").strip()
            score = int(obj.get("score") or 0)
            if not url.startswith(("http://", "https://")) or not title:
                return None
            if score >= max_hn_score:
                return None
            if title.lower().startswith(("ask hn:", "tell hn:", "launch hn:")):
                return None
            hay = f"{title} {url}".lower()
            if not any(k in hay for k in kw_lower):
                return None
            host = (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")
            ts = int(obj.get("time") or 0)
            pub = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).date().isoformat() if ts else datetime.date.today().isoformat()
            return {
                "title": title,
                "url": url,
                "source": host or "Web",
                "base_source": host or "Web",
                "category": default_category,
                "published": pub,
                "excerpt": "",
                "origin": "hn_newest_non_frontpage",
                "hn_id": item_id,
                "hn_score": score,
            }
        except Exception:
            return None

    gems: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for item in pool.map(_fetch_item, candidate_ids):
            if item:
                gems.append(item)
            if len(gems) >= max_results:
                break
    return gems


def enrich_full_text(candidates: list[dict], max_chars: int = 9000) -> list[dict]:
    """Fetch full article/essay/show-note text in parallel so agents spend tokens
    reading deeply rather than judging from headlines.
    """
    def _read_one(item: dict) -> dict:
        if len(item.get("excerpt") or "") >= 2200:
            item["body_text"] = item["excerpt"][:max_chars]
            return item
        try:
            raw = fetch_bytes(item["url"], timeout=10, max_bytes=450_000)
            text = clean_html_text(raw.decode("utf-8", errors="ignore"))
            item["body_text"] = text[:max_chars] if len(text) > len(item.get("excerpt") or "") else (item.get("excerpt") or "")
        except Exception:
            item["body_text"] = item.get("excerpt") or ""
        return item

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(_read_one, candidates))


def _call_llm_json(prompt: str, system: str) -> Any:
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()

    if gemini_key:
        model = os.environ.get("DEEP_RESEARCH_GEMINI_MODEL", "gemini-2.5-flash-lite")
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(gemini_key)}"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.12, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=75) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

    if openai_key:
        model = os.environ.get("DEEP_RESEARCH_OPENAI_MODEL", "gpt-4o-mini")
        payload = {
            "model": model,
            "temperature": 0.12,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt + "\nReturn a JSON object with key 'items' containing the array."},
            ],
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=75) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(data["choices"][0]["message"]["content"])
        return parsed.get("items") if isinstance(parsed, dict) else parsed

    return None


def _heuristic_quality_score(item: dict) -> int:
    """Deterministic quality estimator when running without an LLM API key."""
    title = item.get("title") or ""
    body = item.get("body_text") or item.get("excerpt") or ""
    if FLUFF_TITLE_RE.search(title):
        return 3
    score = 6
    if len(body) >= 2800:
        score += 2
    elif len(body) >= 1200:
        score += 1
    elif len(body) < 280 and item.get("category") != "podcast":
        score -= 2
    # Concrete quantitative/analytical evidence signals
    if re.search(r"(\$\d|\d+%|\d+\s*(bps|billion|million|trillion)|table|chart|appendix|regression|sharpe|benchmark|latency)", body, re.I):
        score += 1
    return max(1, min(10, score))


def _heuristic_tag(item: dict, allowed_categories: list[str], topic_keywords: dict[str, list[str]]) -> dict:
    cat = item.get("category") or allowed_categories[0]
    if cat not in allowed_categories:
        cat = allowed_categories[0]
    hay = f"{item.get('title', '')} {item.get('body_text') or item.get('excerpt', '')}".lower()
    matched = [topic for topic, words in topic_keywords.items() if any(w in hay for w in words)]
    tags = list(dict.fromkeys([cat] + matched[:3]))
    q = _heuristic_quality_score(item)
    return {
        "title": item["title"],
        "url": item["url"],
        "source": item["source"],
        "symbols": list(item.get("symbols") or []),
        "tags": tags,
        "qualityScore": q,
        "depthScore": q,
        "agent": item.get("agent", ""),
        "published": item.get("published", ""),
    }


def _evaluate_desk_agent(
    desk: dict,
    site_name: str,
    allowed_categories: list[str],
    topic_keywords: dict[str, list[str]],
    existing_corpus: dict[str, Any],
    max_age_days: int,
    per_feed_limit: int,
    use_llm: bool,
    min_quality: int,
    batch_size: int = 3,
) -> list[dict]:
    """Run one specialized editorial desk agent:
    fetch beat -> pre-dedup against already-submitted content -> full-text read
    -> ruthless 4-dimension QUALITY gate (originality, depth, craft, signal-to-noise).
    """
    desk_name = desk["name"]
    raw_items: list[dict] = []
    if desk.get("feeds"):
        raw_items.extend(fetch_feeds_parallel(desk["feeds"], max_age_days=max_age_days, per_feed_limit=per_feed_limit))
    if callable(desk.get("fetcher")):
        try:
            raw_items.extend(desk["fetcher"]())
        except Exception as exc:
            print(f"[warn] agent {desk_name} fetcher failed: {exc}", file=sys.stderr)

    # Local dedup + already-submitted filter BEFORE spending tokens
    local_seen: set[str] = set()
    fresh: list[dict] = []
    for item in raw_items:
        item["agent"] = desk_name
        cu = canonical_url(item.get("url", ""))
        if not cu or cu in local_seen:
            continue
        if is_duplicate_candidate(item, existing_corpus):
            continue
        if FLUFF_TITLE_RE.search(item.get("title") or ""):
            continue
        local_seen.add(cu)
        fresh.append(item)

    if not fresh:
        print(f"[agent:{desk_name}] 0 fresh candidates after dedup", file=sys.stderr)
        return []

    enriched = enrich_full_text(fresh, max_chars=9000)
    has_llm = use_llm and bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY"))

    if not has_llm:
        survivors = []
        for b in enriched:
            row = _heuristic_tag(b, allowed_categories, topic_keywords)
            if row["qualityScore"] >= min(min_quality, 7):
                survivors.append(row)
        survivors.sort(key=lambda r: (r["qualityScore"], r.get("published", "")), reverse=True)
        cap = int(desk.get("max_picks") or 6)
        print(f"[agent:{desk_name}] heuristic kept {min(len(survivors), cap)}/{len(enriched)} fresh", file=sys.stderr)
        return survivors[:cap]

    system = (
        f"You are the {desk_name} Agent for {site_name}. "
        f"Our #1 obsession is QUALITY, QUALITY, QUALITY — just like Hacker News's front page "
        f"(only ~15 truly exceptional new pieces every 12 hours, zero filler). "
        f"You have a generous token budget so you MUST actually read the full article / show notes below. "
        f"Ask ruthlessly: Is this opinion piece / technical writeup / podcast episode ACTUALLY GOOD? "
        f"Would a demanding practitioner bookmark it, share it with colleagues, and come back tomorrow because of it? "
        f"REJECT: press releases, shallow news summaries, generic listicles, PR fluff, obvious takes, daily/weekly recaps, "
        f"thin blog posts without concrete evidence, and mediocre filler. "
        f"BE SKEPTICAL: a score of 8/10 means genuinely standout; 9-10 means must-read. Most candidates should score 4-7 and be REJECTED. "
        f"Allowed categories: {', '.join(allowed_categories)}. {desk.get('rubric', '')}"
    )

    survivors: list[dict] = []
    for idx in range(0, len(enriched), batch_size):
        batch = enriched[idx : idx + batch_size]
        prompt_items = [
            {
                "index": i,
                "title": b["title"],
                "url": b["url"],
                "source": b["source"],
                "suggested_category": b["category"],
                "origin": b.get("origin", "rss"),
                "body_text": (b.get("body_text") or b.get("excerpt") or "")[:7500],
            }
            for i, b in enumerate(batch)
        ]
        prompt = (
            "Evaluate each candidate ruthlessly for QUALITY. Return a JSON array where each object has:\n"
            "{\n"
            '  "index": int,\n'
            '  "keep": bool (true ONLY if genuinely standout, high-craft, and worth a discerning reader\'s time),\n'
            '  "originality": 1-10,\n'
            '  "depth": 1-10,\n'
            '  "craft": 1-10,\n'
            '  "signalToNoise": 1-10,\n'
            '  "qualityScore": 1-10 (overall holistic editorial bar; >=8 means front-page worthy),\n'
            '  "category": one of allowed categories,\n'
            '  "tags": [2-3 specific lowercase kebab-case topic tags — NEVER generic filler like "news" or "article"],\n'
            '  "symbols": [optional uppercase public stock tickers if directly relevant],\n'
            '  "rationale": "1 crisp sentence stating the concrete insight or why it was rejected"\n'
            "}\n\n"
            + json.dumps(prompt_items, ensure_ascii=False)
        )
        try:
            verdicts = _call_llm_json(prompt, system) or []
        except Exception as exc:
            print(f"[warn] [agent:{desk_name}] LLM batch failed ({exc}); skipping fallback padding", file=sys.stderr)
            verdicts = []
        by_idx = {int(v["index"]): v for v in verdicts if isinstance(v, dict) and "index" in v}
        for i, b in enumerate(batch):
            v = by_idx.get(i)
            if not v or not v.get("keep"):
                continue
            q_score = int(v.get("qualityScore") or 0)
            sub_scores = [int(v.get(k) or q_score) for k in ("originality", "depth", "craft", "signalToNoise")]
            avg_sub = sum(sub_scores) / len(sub_scores)
            if q_score < min_quality or avg_sub < (min_quality - 0.5):
                continue
            cat = str(v.get("category") or b["category"]).strip().lower()
            if cat not in allowed_categories:
                cat = b["category"] if b["category"] in allowed_categories else allowed_categories[0]
            raw_tags = [str(t).strip().lower() for t in (v.get("tags") or []) if str(t).strip()]
            tags = list(dict.fromkeys([cat] + raw_tags))[:5]
            syms = list(dict.fromkeys([str(s).strip().upper() for s in (v.get("symbols") or []) if str(s).strip()]))[:4]
            survivors.append({
                "title": b["title"],
                "url": b["url"],
                "source": b["source"],
                "symbols": syms,
                "tags": tags,
                "qualityScore": q_score,
                "depthScore": int(v.get("depth") or q_score),
                "subScores": {
                    "originality": sub_scores[0],
                    "depth": sub_scores[1],
                    "craft": sub_scores[2],
                    "signalToNoise": sub_scores[3],
                },
                "rationale": str(v.get("rationale") or "").strip(),
                "agent": desk_name,
                "published": b.get("published", ""),
            })

    survivors.sort(key=lambda r: (r["qualityScore"], r["depthScore"], r.get("published", "")), reverse=True)
    cap = int(desk.get("max_picks") or 6)
    print(f"[agent:{desk_name}] LLM kept {min(len(survivors), cap)}/{len(enriched)} (bar >= {min_quality}/10)", file=sys.stderr)
    return survivors[:cap]


def editor_in_chief_cut(
    survivors: list[dict],
    site_name: str,
    existing_titles: list[str],
    limit: int,
    use_llm: bool,
) -> list[dict]:
    """Final skeptical Editor-in-Chief pass across all 5 parallel desks:
    - Removes cross-desk semantic duplicates & anything overlapping recent site titles
    - Never pads to reach `limit` — keeps only truly high-quality pieces!
    """
    if not survivors:
        return []

    has_llm = use_llm and bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY"))
    if not has_llm or len(survivors) <= 1:
        return survivors[:limit]

    system = (
        f"You are the Editor-in-Chief of {site_name}. Five specialist research agents just submitted their top picks "
        f"for today's drip-feed. Your job is ruthless quality control and semantic deduplication:\n"
        f"1. DROP any candidate that covers the same underlying story, essay, or podcast topic as an ALREADY-PUBLISHED title below OR another candidate in today's batch.\n"
        f"2. DROP any piece that feels borderline, repetitive, or below Hacker-News-front-page caliber.\n"
        f"3. NEVER pad to fill a quota — better to approve 8 truly great pieces than {limit} with mediocre filler.\n"
        f"4. Return at most {limit} approved indices ranked from strongest to weakest."
    )
    prompt = (
        "ALREADY PUBLISHED / QUEUED RECENT TITLES (do NOT approve duplicates of these):\n"
        + json.dumps(existing_titles[:80], ensure_ascii=False)
        + "\n\nTODAY'S CANDIDATES FROM THE 5 PARALLEL DESK AGENTS:\n"
        + json.dumps(
            [
                {
                    "index": i,
                    "title": s["title"],
                    "source": s["source"],
                    "category": (s.get("tags") or [""])[0],
                    "qualityScore": s.get("qualityScore", 8),
                    "agent": s.get("agent", ""),
                    "rationale": s.get("rationale", ""),
                }
                for i, s in enumerate(survivors)
            ],
            ensure_ascii=False,
        )
        + '\n\nReturn a JSON array of objects: [{"index": int, "approve": bool, "reason": "short note"}].'
    )
    try:
        verdicts = _call_llm_json(prompt, system) or []
        approved: list[dict] = []
        seen_idx: set[int] = set()
        for v in verdicts:
            if not isinstance(v, dict) or not v.get("approve"):
                continue
            idx = int(v.get("index", -1))
            if 0 <= idx < len(survivors) and idx not in seen_idx:
                seen_idx.add(idx)
                approved.append(survivors[idx])
                if len(approved) >= limit:
                    break
        print(f"[editor-in-chief] approved {len(approved)}/{len(survivors)} final picks", file=sys.stderr)
        return approved
    except Exception as exc:
        print(f"[warn] Editor-in-Chief pass failed ({exc}); using desk-ranked survivors", file=sys.stderr)
        return survivors[:limit]


def run_parallel_quality_agents(
    desks: list[dict],
    site_name: str,
    allowed_categories: list[str],
    topic_keywords: dict[str, list[str]],
    category_order: list[str],
    max_age_days: int = 14,
    per_feed_limit: int = 3,
    limit: int = 18,
    use_llm: bool = False,
    min_quality: int = 8,
    site_url: str = "",
    repo_root: str | Path | None = None,
) -> list[dict]:
    """Run up to 5 specialized editorial desk agents in parallel, enforce
    already-submitted URL + semantic title deduplication, apply Editor-in-Chief
    final quality cut, and interleave categories cleanly.
    """
    existing = load_existing_corpus(site_url=site_url, repo_root=repo_root)
    print(
        f"[dedup] loaded {len(existing['urls'])} existing URLs and {len(existing['titles'])} titles before launching {len(desks)} parallel agents",
        file=sys.stderr,
    )

    desk_results: list[list[dict]] = []
    workers = min(5, max(1, len(desks)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [
            pool.submit(
                _evaluate_desk_agent,
                desk,
                site_name,
                allowed_categories,
                topic_keywords,
                existing,
                max_age_days,
                per_feed_limit,
                use_llm,
                min_quality,
            )
            for desk in desks
        ]
        for fut in concurrent.futures.as_completed(futs):
            try:
                desk_results.append(fut.result())
            except Exception as exc:
                print(f"[warn] parallel desk agent error: {exc}", file=sys.stderr)

    # Merge cross-desk survivors & dedup across desks (both URL and semantic title)
    merged: list[dict] = []
    batch_corpus = {
        "urls": set(existing["urls"]),
        "fps": set(existing["fps"]),
        "token_sets": list(existing["token_sets"]),
        "titles": list(existing["titles"]),
    }
    flat = [row for grp in desk_results for row in grp]
    flat.sort(key=lambda r: (r.get("qualityScore", 0), r.get("depthScore", 0), r.get("published", "")), reverse=True)
    for row in flat:
        if is_duplicate_candidate(row, batch_corpus):
            continue
        remember_candidate(row, batch_corpus)
        merged.append(row)

    # Editor-in-Chief final cut (HN-caliber bar, never pads mediocre items)
    final_picks = editor_in_chief_cut(
        survivors=merged,
        site_name=site_name,
        existing_titles=existing["titles"],
        limit=limit,
        use_llm=use_llm,
    )

    # Interleave categories cleanly for balanced drip order
    by_cat: dict[str, list[dict]] = {}
    for row in final_picks:
        c = (row.get("tags") or [category_order[0]])[0]
        by_cat.setdefault(c, []).append(row)
    balanced: list[dict] = []
    while len(balanced) < limit and any(by_cat.values()):
        for c in category_order:
            bucket = by_cat.get(c)
            if bucket:
                balanced.append(bucket.pop(0))
                if len(balanced) >= limit:
                    break
    return balanced

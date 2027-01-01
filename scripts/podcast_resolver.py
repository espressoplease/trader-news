#!/usr/bin/env python3
"""Shared podcast episode deep-link resolver for all news.fyi sites.

Resolves real Spotify episode deep links (`https://open.spotify.com/episode/<id>`)
and Apple Podcasts episode deep links (`https://podcasts.apple.com/.../id<show>?i=<ep>`)
using 100% free, zero-auth official endpoints + SQLite caching.

Never generates broken `open.spotify.com/search/.../episodes` URLs (which hit a
login/empty-results wall for unauthenticated browsers and fail mobile deep-linking).
"""
from __future__ import annotations

import html
import json
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# 100% live-verified Spotify Show IDs (verified directly against open.spotify.com/show/<id> JSON-LD).
VERIFIED_SPOTIFY_SHOWS: dict[str, str] = {
    # Finance & Macro (Trader News)
    "odd lots": "1te7oSFyRVekxMBJUSethH",
    "excess returns": "0JzCmFLftf4BzWbKdcnMBO",
    "first principles": "0JzCmFLftf4BzWbKdcnMBO",
    "top traders unplugged": "2OnOvLbIV3AttbFLxuoaBW",
    "systematic investor": "2OnOvLbIV3AttbFLxuoaBW",
    "meb faber": "4RajWGfe80Wfy9J6rswE4L",
    "the meb faber show": "4RajWGfe80Wfy9J6rswE4L",
    "flirting with models": "1IXldCXztfTaZeHbtcDRQI",
    "animal spirits": "71siUnIMn0iQY7Kz5BQSqJ",
    "animal spirits podcast": "71siUnIMn0iQY7Kz5BQSqJ",
    "goldman sachs exchanges": "1T6xOGR2S5tY6bZ7XbpAC3",
    "exchanges at goldman sachs": "1T6xOGR2S5tY6bZ7XbpAC3",
    "forward guidance": "4YWyPCna1Sg50fmRJGF0LV",
    "invest like the best": "22fi0RqfoBACCuQDv97wFO",
    "acquired": "7Fj0XEuUQLUqoMZQdsLXqp",
    "all-in": "2IqXAVFR4e0Bmyjsdc8QzF",
    "all-in podcast": "2IqXAVFR4e0Bmyjsdc8QzF",
    "founders": "7txiovdzPARhjm18NwMUYj",
    "bg2pod": "3dVqgYXN29DwwnqdY3YsCk",
    "bg2": "3dVqgYXN29DwwnqdY3YsCk",
    # Venture & Tech (Venture News)
    "a16z": "5bC65RDvs3oxnLyqqvkUYX",
    "the a16z show": "5bC65RDvs3oxnLyqqvkUYX",
    "a16z podcast": "5bC65RDvs3oxnLyqqvkUYX",
    "lenny's podcast": "2dR1MUZEHCOnz1LVfNac0j",
    "lennys podcast": "2dR1MUZEHCOnz1LVfNac0j",
    "20vc": "3j2KMcZTtgTNBKwtZBMHvl",
    "the twenty minute vc": "3j2KMcZTtgTNBKwtZBMHvl",
    "no priors": "0O65xhqvGVhpgdIrrdlEYk",
    "latent space": "2p7zZVwVF6Yk0Zsb4QmT7t",
    "hard fork": "44fllCS2FTFr2x2kjP9xeT",
    "the cognitive revolution": "6yHyok3M3BjqzR0VB5MSyk",
    "cognitive revolution": "6yHyok3M3BjqzR0VB5MSyk",
    "training data": "3UrDMnInpYog0hc2QCHAXk",
    # AI & ML (ML News)
    "dwarkesh": "4JH4tybY1zX6e5hjCwU6gF",
    "dwarkesh podcast": "4JH4tybY1zX6e5hjCwU6gF",
    "machine learning street talk": "02e6PZeIOdpmBGT9THuzwR",
    "ml street talk": "02e6PZeIOdpmBGT9THuzwR",
    "mlst": "02e6PZeIOdpmBGT9THuzwR",
    "lex fridman": "2MAi0BvDc6GTFvKFPXnkCL",
    "lex fridman podcast": "2MAi0BvDc6GTFvKFPXnkCL",
    "gradient dissent": "7o9r3fFig3MhTJwehXDbXm",
    # Formula 1 (F1 News — all live-verified against open.spotify.com/show/<id>)
    "beyond the grid": "44YvwJyqsCEEhNZBxuXZQ9",
    "f1 beyond the grid": "44YvwJyqsCEEhNZBxuXZQ9",
    "the race f1 podcast": "5jYPRckNa9oSZAiuURm8WZ",
    "the race f1 tech show": "3X3wNbFCgo4C2ledTDFG2v",
    "the race f1 rewind": "74upRMOSpYqPzzkhgIux4n",
    "bring back v10s": "1zMZOoghjPYi1zTDWmriap",
    "f1 nation": "4NGpuDYjOYyVzH6OqZXtCF",
    "missed apex": "6Ru3YXjbgKmQtt0dvxTs42",
    "missed apex podcast": "6Ru3YXjbgKmQtt0dvxTs42",
    "missed apex tech time": "6Ru3YXjbgKmQtt0dvxTs42",
    "nailing the apex": "7Lrdqo6oTssbnM9jaxK6g8",
    "nailing the apex with tim hauraney": "7Lrdqo6oTssbnM9jaxK6g8",
    "shift+f1": "372ltEFNF8MUiqbFmELmO5",
    "shift f1": "372ltEFNF8MUiqbFmELmO5",
    "the autosport f1 podcast": "0kE9rbLWjCuvhpV6tjXt03",
    "autosport f1 podcast": "0kE9rbLWjCuvhpV6tjXt03",
    "the fast and the curious": "3WksoKM9wSSSf7lbfwTA3a",
}

APPLE_ID_TO_SPOTIFY_SHOW: dict[str, str] = {
    "1056200096": "1te7oSFyRVekxMBJUSethH",  # Odd Lots
    "1490296778": "0JzCmFLftf4BzWbKdcnMBO",  # Excess Returns
    "888420325": "2OnOvLbIV3AttbFLxuoaBW",   # Top Traders Unplugged
    "1402620531": "1IXldCXztfTaZeHbtcDRQI",  # Flirting with Models
    "1310192007": "71siUnIMn0iQY7Kz5BQSqJ",  # Animal Spirits
    "948913991": "1T6xOGR2S5tY6bZ7XbpAC3",   # Goldman Sachs Exchanges
    "1154105909": "22fi0RqfoBACCuQDv97wFO",  # Invest Like the Best
    "1050462261": "7Fj0XEuUQLUqoMZQdsLXqp",  # Acquired
    "1502871393": "2IqXAVFR4e0Bmyjsdc8QzF",  # All-In
    "842818711": "5bC65RDvs3oxnLyqqvkUYX",   # The a16z Show
    "1627920305": "2dR1MUZEHCOnz1LVfNac0j",  # Lenny's Podcast
    "958230465": "3j2KMcZTtgTNBKwtZBMHvl",   # 20VC
    "1668002688": "0O65xhqvGVhpgdIrrdlEYk",  # No Priors
    "1674008350": "2p7zZVwVF6Yk0Zsb4QmT7t",  # Latent Space
    "1528594034": "44fllCS2FTFr2x2kjP9xeT",  # Hard Fork
    "1516093381": "4JH4tybY1zX6e5hjCwU6gF",  # Dwarkesh Podcast
    "1510472996": "02e6PZeIOdpmBGT9THuzwR",  # MLST
    "1434243584": "2MAi0BvDc6GTFvKFPXnkCL",  # Lex Fridman
    "1669813431": "6yHyok3M3BjqzR0VB5MSyk",  # Cognitive Revolution
    "1405972616": "44YvwJyqsCEEhNZBxuXZQ9",  # F1 Beyond The Grid
    "1495557562": "5jYPRckNa9oSZAiuURm8WZ",  # The Race F1 Podcast
    "1500765521": "5jYPRckNa9oSZAiuURm8WZ",  # The Race F1 Podcast (legacy id)
    "1502430647": "3X3wNbFCgo4C2ledTDFG2v",  # The Race F1 Tech Show
    "1502628252": "1zMZOoghjPYi1zTDWmriap",  # Bring Back V10s
    "1510367515": "4NGpuDYjOYyVzH6OqZXtCF",  # F1 Nation
    "1097310026": "6Ru3YXjbgKmQtt0dvxTs42",  # Missed Apex Formula 1 Podcast
    "1675431019": "7Lrdqo6oTssbnM9jaxK6g8",  # Nailing The Apex with Tim Hauraney
    "1091772717": "372ltEFNF8MUiqbFmELmO5",  # Shift+F1
    "276293870": "0kE9rbLWjCuvhpV6tjXt03",   # The Autosport F1 Podcast
    "1672650209": "3WksoKM9wSSSf7lbfwTA3a",  # The Fast and the Curious
}

SPOTIFY_SHOW_TO_APPLE_ID: dict[str, str] = {}
for _aid, _sid in APPLE_ID_TO_SPOTIFY_SHOW.items():
    if _sid not in SPOTIFY_SHOW_TO_APPLE_ID:
        SPOTIFY_SHOW_TO_APPLE_ID[_sid] = _aid

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "what",
    "when", "where", "which", "your", "their", "they", "them", "have", "will",
    "been", "more", "than", "over", "under", "after", "before", "does", "just",
    "like", "how", "why", "who", "are", "was", "were", "can", "could", "would",
    "should", "not", "but", "our", "out", "all", "new", "now", "one", "two",
    "podcast", "episode", "show", "feat", "featuring", "with", "part",
}

_SHOW_CACHE_LOCK = threading.Lock()
_SHOW_EPISODES_CACHE: dict[str, tuple[float, list[tuple[str, str]]]] = {}
_APPLE_SHOW_EPISODES_CACHE: dict[str, tuple[float, list[tuple[str, str]]]] = {}
_SHOW_CACHE_TTL = 1800.0  # 30 min

_BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def init_podcast_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS podcast_links (
            url_key TEXT PRIMARY KEY,
            source_url TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            show_name TEXT NOT NULL DEFAULT '',
            spotify_url TEXT NOT NULL DEFAULT '',
            spotify_match TEXT NOT NULL DEFAULT 'none',
            apple_url TEXT NOT NULL DEFAULT '',
            apple_match TEXT NOT NULL DEFAULT 'none',
            resolved_at INTEGER NOT NULL DEFAULT 0
        )
        """
    )


def normalize_url_key(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        u = urllib.parse.urlsplit(raw)
        qs = urllib.parse.parse_qsl(u.query, keep_blank_values=True)
        qs = [(k, v) for (k, v) in qs if k.lower() not in ("utm_source", "utm_medium", "utm_campaign", "ref", "l", "uo")]
        clean_q = urllib.parse.urlencode(qs)
        path = u.path.rstrip("/")
        return urllib.parse.urlunsplit((u.scheme.lower() or "https", u.netloc.lower(), path, clean_q, "")).lower()
    except Exception:
        return raw.rstrip("/").lower()


def clean_show_name(raw: str) -> str:
    s = re.sub(r"\s*\((?:youtube|apple(?:\s+podcasts)?|spotify|podcast|video|audio|systematic investor)\)\s*$", "", (raw or "").strip(), flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    if s.lower() in ("podcast", "podcasts", "episode", "video", "youtube", "apple podcasts", "spotify", "macro", "opinion", "technical", ""):
        return ""
    return s


def _tokens(text: str) -> set[str]:
    s = html.unescape(text or "").lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return {w for w in s.split() if len(w) >= 2 and w not in STOPWORDS}


def _episode_nums(text: str) -> set[str]:
    # Extract distinctive episode numbers like #563, Ep. 495, SI431, S8E2, #660, #506
    nums = set()
    for m in re.finditer(r"(?:#|ep\.?\s*|episode\s*|si)(\d{2,4})\b", text or "", re.I):
        nums.add(m.group(1))
    for m in re.finditer(r"\bs(\d+)e(\d+)\b", text or "", re.I):
        nums.add(f"s{m.group(1)}e{m.group(2)}")
    return nums


def _title_match_score(query_title: str, cand_title: str, show_name: str = "") -> float:
    q = html.unescape(query_title or "").strip()
    c = html.unescape(cand_title or "").strip()
    if not q or not c:
        return 0.0
    # Strip show prefix from query if present (e.g. "20VC: ..." or "Beyond The Grid: ...")
    if show_name:
        low_s = show_name.lower().strip()
        if q.lower().startswith(low_s + ":"):
            q = q[len(low_s) + 1:].strip()
    q_toks = _tokens(q)
    c_toks = _tokens(c)
    if show_name:
        s_toks = _tokens(show_name)
        if len(q_toks - s_toks) >= 2:
            q_toks = q_toks - s_toks
        if len(c_toks - s_toks) >= 2:
            c_toks = c_toks - s_toks
    if not q_toks or not c_toks:
        return 0.0

    # Episode number bonus/penalty
    q_nums = _episode_nums(query_title)
    c_nums = _episode_nums(cand_title)
    num_bonus = 0.0
    if q_nums and c_nums:
        if q_nums & c_nums:
            num_bonus = 0.35
        else:
            # Explicitly different episode numbers!
            return 0.0

    overlap = q_toks & c_toks
    if not overlap:
        return 0.0
    recall_q = len(overlap) / len(q_toks)
    recall_c = len(overlap) / len(c_toks)
    f1 = (2 * recall_q * recall_c) / max(recall_q + recall_c, 1e-6)
    # Also reward strong containment (when one title has a guest subtitle or shorter headline)
    containment = max(recall_q, recall_c) if len(overlap) >= 3 else 0.0
    return min(1.0, max(f1, containment * 0.85) + num_bonus)


def lookup_spotify_show_id(show_name: str = "", title: str = "", url: str = "") -> str:
    # 1. Check direct open.spotify.com/show/<id> in URL
    m = re.search(r"open\.spotify\.com/show/([A-Za-z0-9]{22})", url or "")
    if m:
        return m.group(1)
    # 2. Check Apple Podcasts collection ID in URL (id1234567890)
    m = re.search(r"podcasts\.apple\.com/[^?]*?/id(\d{6,12})", url or "")
    if m and m.group(1) in APPLE_ID_TO_SPOTIFY_SHOW:
        return APPLE_ID_TO_SPOTIFY_SHOW[m.group(1)]
    # 3. Check cleaned show name & title prefix against verified registry
    candidates = []
    cs = clean_show_name(show_name)
    if cs:
        candidates.append(cs.lower())
        for part in re.split(r"[/|•—–-]+", cs):
            p = part.strip().lower()
            if len(p) >= 3:
                candidates.append(p)
    if title and ":" in title[:45]:
        candidates.append(title.split(":", 1)[0].strip().lower())
    haystack = (cs + " " + (title or "") + " " + (url or "")).lower()

    for cand in candidates:
        if cand in VERIFIED_SPOTIFY_SHOWS:
            return VERIFIED_SPOTIFY_SHOWS[cand]
    # Substring match longest keys first
    for key in sorted(VERIFIED_SPOTIFY_SHOWS.keys(), key=len, reverse=True):
        if len(key) >= 4 and key in haystack:
            return VERIFIED_SPOTIFY_SHOWS[key]
    return ""


def fetch_spotify_show_episodes(show_id: str) -> list[tuple[str, str]]:
    """Fetch recent (episode_id, title) pairs from official Spotify Show SSR HTML via curl UA."""
    if not show_id or not re.fullmatch(r"[A-Za-z0-9]{22}", show_id):
        return []
    now = time.time()
    with _SHOW_CACHE_LOCK:
        cached = _SHOW_EPISODES_CACHE.get(show_id)
        if cached and (now - cached[0]) < _SHOW_CACHE_TTL:
            return cached[1]
    episodes: list[tuple[str, str]] = []
    try:
        req = urllib.request.Request(
            f"https://open.spotify.com/show/{show_id}",
            headers={"User-Agent": "curl/8.7.1", "Accept-Language": "en-US,en;q=0.9"},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            body = r.read().decode("utf-8", "ignore")
        seen = set()
        for eid, inner in re.findall(r'href="/episode/([A-Za-z0-9]{22})"[^>]*>(.*?)</a>', body, re.S):
            if eid in seen:
                continue
            txt = html.unescape(re.sub(r"<[^>]+>", " ", inner))
            txt = re.sub(r"\s+", " ", txt).strip()
            if txt:
                seen.add(eid)
                episodes.append((eid, txt))
    except Exception:
        return []
    with _SHOW_CACHE_LOCK:
        _SHOW_EPISODES_CACHE[show_id] = (now, episodes)
    return episodes


def _scrape_source_page_links(url: str) -> dict[str, str]:
    """Extract embedded Spotify episode/show & Apple Podcasts deep links from the source article page."""
    out = {"spotify_episode": "", "spotify_show": "", "apple_episode": ""}
    if not url or not url.startswith(("http://", "https://")):
        return out
    low = url.lower()
    # Don't scrape giant apple/spotify/youtube HTML if not needed — wait, podcasters.spotify.com & podcast homepages ARE gold!
    if "podcasts.apple.com/" in low or "open.spotify.com/" in low:
        return out
    if "youtube.com/" in low or "youtu.be/" in low:
        # YouTube descriptions sometimes embed open.spotify.com/episode/... or /show/...
        pass
    read_limit = 1_800_000 if ("youtube.com/" in low or "youtu.be/" in low) else 600_000
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(read_limit).decode("utf-8", "ignore")
        # Unescape JSON-encoded slashes in YouTube/Next.js blobs
        body_norm = body.replace("\\/", "/").replace("\\u002F", "/").replace("\\u002f", "/")
        is_yt = ("youtube.com/" in low or "youtu.be/" in low)
        # On YouTube descriptions, creators often paste a footer promo link to a DIFFERENT episode;
        # extract only the show ID on YouTube and let exact episode title matching handle the episode URL.
        if not is_yt:
            m_ep = re.search(r"https?://open\.spotify\.com/episode/([A-Za-z0-9]{22})", body_norm)
            if m_ep:
                out["spotify_episode"] = f"https://open.spotify.com/episode/{m_ep.group(1)}"
            m_ap = re.search(r"https?://podcasts\.apple\.com/[a-z]{2}/podcast/[^\"'<>\\\s]+/id\d+\?i=\d+", body_norm)
            if m_ap:
                out["apple_episode"] = html.unescape(m_ap.group(0))
        m_sh = re.search(r"https?://open\.spotify\.com/show/([A-Za-z0-9]{22})", body_norm)
        if m_sh:
            out["spotify_show"] = m_sh.group(1)
    except Exception:
        pass
    return out


def _lookup_itunes_show_episodes(collection_id: str) -> list[tuple[str, str]]:
    """Fetch recent (trackViewUrl, trackName) pairs for a known Apple Podcasts show via official iTunes Lookup API."""
    if not collection_id or not re.fullmatch(r"\d{6,12}", str(collection_id)):
        return []
    now = time.time()
    with _SHOW_CACHE_LOCK:
        cached = _APPLE_SHOW_EPISODES_CACHE.get(collection_id)
        if cached and (now - cached[0]) < _SHOW_CACHE_TTL:
            return cached[1]
    episodes: list[tuple[str, str]] = []
    try:
        api_url = f"https://itunes.apple.com/lookup?id={collection_id}&media=podcast&entity=podcastEpisode&limit=50"
        req = urllib.request.Request(api_url, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
        for item in data.get("results") or []:
            if item.get("wrapperType") != "podcastEpisode":
                continue
            turl = str(item.get("trackViewUrl") or "").strip()
            tname = str(item.get("trackName") or "").strip()
            if turl and "podcasts.apple.com" in turl and tname:
                episodes.append((re.sub(r"[&?]uo=\d+", "", turl), tname))
    except Exception:
        return []
    with _SHOW_CACHE_LOCK:
        _APPLE_SHOW_EPISODES_CACHE[collection_id] = (now, episodes)
    return episodes


def _search_itunes_episode(title: str, show_name: str = "", known_apple_cid: str = "") -> tuple[str, str]:
    """Query Apple's official free iTunes Lookup & Search APIs for an exact Apple Podcasts episode deep link.
    Returns (apple_episode_url, apple_collection_id)."""
    cs = clean_show_name(show_name)
    if not cs and title and ":" in title[:45]:
        cs = clean_show_name(title.split(":", 1)[0])

    # Layer 4a: Exact show episode lookup (immune to punctuation/search flakiness!)
    if known_apple_cid:
        eps = _lookup_itunes_show_episodes(known_apple_cid)
        best_sc = 0.0
        best_u = ""
        for turl, tname in eps:
            sc = _title_match_score(title, tname, cs)
            if sc > best_sc:
                best_sc = sc
                best_u = turl
        if best_u and best_sc >= 0.42:
            return best_u, known_apple_cid

    q_title = (title or "").strip()
    if " | " in q_title and q_title.index(" | ") > 14:
        q_title = q_title.split(" | ", 1)[0].strip()
    if cs and q_title.lower().startswith(cs.lower() + ":"):
        q_title = q_title[len(cs) + 1:].strip()
    # Keep concise search term (iTunes search works best with ~6-10 key words)
    term_parts = []
    if cs:
        term_parts.append(cs)
    words = re.sub(r"[^\w\s'#-]", " ", q_title).split()
    term_parts.append(" ".join(words[:10]))
    term = " ".join(term_parts).strip()[:100]
    if not term:
        return "", ""
    try:
        api_url = "https://itunes.apple.com/search?" + urllib.parse.urlencode({
            "media": "podcast",
            "entity": "podcastEpisode",
            "limit": "8",
            "term": term,
        })
        req = urllib.request.Request(api_url, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return "", ""

    best_score = 0.0
    best_url = ""
    best_cid = ""
    show_toks = _tokens(cs) if cs else set()
    for item in data.get("results") or []:
        tname = str(item.get("trackName") or "")
        cname = str(item.get("collectionName") or "")
        turl = str(item.get("trackViewUrl") or "")
        cid = str(item.get("collectionId") or "")
        if not turl or "podcasts.apple.com" not in turl:
            continue
        score = _title_match_score(title, tname, cs)
        if show_toks:
            c_toks = _tokens(cname)
            if show_toks & c_toks:
                score += 0.15
            elif len(show_toks) >= 2:
                # Wrong show penalty
                score -= 0.25
        if score > best_score:
            best_score = score
            # Clean trailing &uo=4 noise
            best_url = re.sub(r"[&?]uo=\d+", "", turl)
            best_cid = cid
    if best_score >= 0.45:
        return best_url, best_cid
    return "", ""


def resolve_podcast_links(url: str, title: str, show_name: str = "") -> dict[str, str]:
    """Resolve real Spotify & Apple Podcasts deep links for one podcast story."""
    src_url = (url or "").strip()
    cs = clean_show_name(show_name)
    if not cs and title and ":" in title[:45]:
        cs = clean_show_name(title.split(":", 1)[0])
    spotify_url = ""
    spotify_match = "none"
    apple_url = ""
    apple_match = "none"

    # Layer 1: Direct canonical URLs already in story link
    m_sp_ep = re.search(r"https?://open\.spotify\.com/episode/([A-Za-z0-9]{22})", src_url)
    if m_sp_ep:
        spotify_url = f"https://open.spotify.com/episode/{m_sp_ep.group(1)}"
        spotify_match = "episode"
    m_ap_ep = re.search(r"https?://podcasts\.apple\.com/[a-z]{2}/podcast/[^?\s]+/id\d+\?i=\d+", src_url)
    if m_ap_ep:
        apple_url = m_ap_ep.group(0)
        apple_match = "episode"

    # Layer 2: Source page scrape (finds direct open.spotify.com/episode/... or /show/...)
    scraped_show_id = ""
    if not spotify_url or not apple_url:
        scraped = _scrape_source_page_links(src_url)
        if not spotify_url and scraped["spotify_episode"]:
            spotify_url = scraped["spotify_episode"]
            spotify_match = "episode"
        if scraped["spotify_show"]:
            scraped_show_id = scraped["spotify_show"]
        if not apple_url and scraped["apple_episode"]:
            apple_url = scraped["apple_episode"]
            apple_match = "episode"

    known_sp_id = scraped_show_id or lookup_spotify_show_id(cs, title, src_url)
    known_apple_cid = SPOTIFY_SHOW_TO_APPLE_ID.get(known_sp_id, "") if known_sp_id else ""

    # Layer 4 (run before Layer 3 if apple_url missing, because iTunes also reveals Apple collectionId!)
    itunes_cid = ""
    if not apple_url:
        ap_u, cid = _search_itunes_episode(title, cs, known_apple_cid=known_apple_cid)
        if ap_u:
            apple_url = ap_u
            apple_match = "episode"
            itunes_cid = cid

    # Layer 3: Official Spotify Show SSR Episode Matcher
    if not spotify_url:
        show_id = (
            scraped_show_id
            or lookup_spotify_show_id(cs, title, src_url)
            or (APPLE_ID_TO_SPOTIFY_SHOW.get(itunes_cid, "") if itunes_cid else "")
        )
        if show_id:
            episodes = fetch_spotify_show_episodes(show_id)
            best_score = 0.0
            best_eid = ""
            q_non_show = _tokens(title) - (_tokens(cs) if cs else set())
            for eid, etitle in episodes:
                c_non_show = _tokens(etitle) - (_tokens(cs) if cs else set())
                if len(q_non_show & c_non_show) < 2 and not (_episode_nums(title) & _episode_nums(etitle)):
                    continue
                sc = _title_match_score(title, etitle, cs)
                if sc > best_score:
                    best_score = sc
                    best_eid = eid
            if best_eid and best_score >= 0.41:
                spotify_url = f"https://open.spotify.com/episode/{best_eid}"
                spotify_match = "episode"
            else:
                spotify_url = f"https://open.spotify.com/show/{show_id}"
                spotify_match = "show"

    return {
        "spotifyUrl": spotify_url,
        "spotifyMatch": spotify_match,
        "appleUrl": apple_url,
        "appleMatch": apple_match,
    }


def resolve_batch_cached(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    max_live_resolves: int = 6,
    force_refresh: bool = False,
) -> dict[str, dict[str, str]]:
    """Resolve a batch of podcast items using SQLite cache + bounded live resolution."""
    init_podcast_schema(conn)
    now = int(time.time())
    out: dict[str, dict[str, str]] = {}
    live_done = 0
    changed = False

    for item in items:
        raw_url = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()
        show = str(item.get("source") or item.get("show") or "").strip()
        key = normalize_url_key(raw_url) or f"title:{title.lower()[:120]}"
        if not key:
            continue

        row = None
        if not force_refresh:
            row = conn.execute(
                "SELECT spotify_url, spotify_match, apple_url, apple_match, resolved_at FROM podcast_links WHERE url_key = ?",
                (key,),
            ).fetchone()

        # Re-attempt incomplete matches only after 6 hours (so newly uploaded Spotify episodes get caught)
        if row:
            sp_m = row[1] if not isinstance(row, sqlite3.Row) else row["spotify_match"]
            ap_m = row[3] if not isinstance(row, sqlite3.Row) else row["apple_match"]
            r_at = row[4] if not isinstance(row, sqlite3.Row) else row["resolved_at"]
            sp_u = row[0] if not isinstance(row, sqlite3.Row) else row["spotify_url"]
            ap_u = row[2] if not isinstance(row, sqlite3.Row) else row["apple_url"]
            stale = (sp_m != "episode" or ap_m != "episode") and (now - int(r_at or 0)) > 21600
            if not stale:
                out[raw_url or key] = {
                    "spotifyUrl": sp_u,
                    "spotifyMatch": sp_m,
                    "appleUrl": ap_u,
                    "appleMatch": ap_m,
                }
                continue

        if live_done >= max_live_resolves:
            # Return show-level Spotify fallback immediately if known, without stalling request
            sid = lookup_spotify_show_id(show, title, raw_url)
            m_ap = re.search(r"https?://podcasts\.apple\.com/[a-z]{2}/podcast/[^?\s]+/id\d+\?i=\d+", raw_url)
            out[raw_url or key] = {
                "spotifyUrl": f"https://open.spotify.com/show/{sid}" if sid else "",
                "spotifyMatch": "show" if sid else "none",
                "appleUrl": m_ap.group(0) if m_ap else "",
                "appleMatch": "episode" if m_ap else "none",
            }
            continue

        res = resolve_podcast_links(raw_url, title, show)
        live_done += 1
        if force_refresh:
            conn.execute(
                """
                INSERT INTO podcast_links (url_key, source_url, title, show_name, spotify_url, spotify_match, apple_url, apple_match, resolved_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url_key) DO UPDATE SET
                    title = excluded.title,
                    show_name = excluded.show_name,
                    spotify_url = excluded.spotify_url,
                    spotify_match = excluded.spotify_match,
                    apple_url = excluded.apple_url,
                    apple_match = excluded.apple_match,
                    resolved_at = excluded.resolved_at
                """,
                (key, raw_url, title, show, res["spotifyUrl"], res["spotifyMatch"], res["appleUrl"], res["appleMatch"], now),
            )
        else:
            conn.execute(
                """
                INSERT INTO podcast_links (url_key, source_url, title, show_name, spotify_url, spotify_match, apple_url, apple_match, resolved_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url_key) DO UPDATE SET
                    title = excluded.title,
                    show_name = excluded.show_name,
                    spotify_url = CASE WHEN excluded.spotify_match = 'episode' OR podcast_links.spotify_match != 'episode' THEN excluded.spotify_url ELSE podcast_links.spotify_url END,
                    spotify_match = CASE WHEN excluded.spotify_match = 'episode' OR podcast_links.spotify_match != 'episode' THEN excluded.spotify_match ELSE podcast_links.spotify_match END,
                    apple_url = CASE WHEN excluded.apple_match = 'episode' OR podcast_links.apple_match != 'episode' THEN excluded.apple_url ELSE podcast_links.apple_url END,
                    apple_match = CASE WHEN excluded.apple_match = 'episode' OR podcast_links.apple_match != 'episode' THEN excluded.apple_match ELSE podcast_links.apple_match END,
                    resolved_at = excluded.resolved_at
                """,
                (key, raw_url, title, show, res["spotifyUrl"], res["spotifyMatch"], res["appleUrl"], res["appleMatch"], now),
            )
        changed = True
        out[raw_url or key] = res

    if changed:
        conn.commit()
    return out


def backfill_from_articles_url(db_path: Path, articles_url: str, host_header: str = "") -> dict[str, Any]:
    """Fetch live /articles.json and backfill verified Spotify & Apple episode deep links into SQLite."""
    headers = {"User-Agent": _BROWSER_UA}
    if host_header:
        headers["Host"] = host_header
    req = urllib.request.Request(articles_url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8", "ignore"))
    arts = data.get("articles") or data.get("items") or (data if isinstance(data, list) else [])
    pod_hosts = (
        "podcasts.apple.com", "open.spotify.com", "podcasters.spotify.com",
        "shows.acast.com", "audioboom.com", "omny.fm", "transistor.fm",
        "simplecast.com", "megaphone.fm", "dwarkesh.com/p/", "latent.space/p/",
        "lexfridman.com/", "toptradersunplugged.com/", "themebfabershow.com/",
        "cognitiverevolution.ai/", "macrovoices.com/",
    )
    pods = []
    for a in arts:
        cat = str(a.get("category") or "").lower()
        tags = [str(t).lower() for t in (a.get("tags") or [])]
        u = str(a.get("url") or "")
        ul = u.lower()
        if cat in ("podcast", "podcasts") or "podcast" in tags or any(h in ul for h in pod_hosts):
            pods.append({"url": u, "title": a.get("title") or "", "source": a.get("source") or ""})

    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        res = resolve_batch_cached(conn, pods, max_live_resolves=len(pods) + 5, force_refresh=True)
    finally:
        conn.close()

    sp_ep = sum(1 for v in res.values() if v["spotifyMatch"] == "episode")
    sp_sh = sum(1 for v in res.values() if v["spotifyMatch"] == "show")
    ap_ep = sum(1 for v in res.values() if v["appleMatch"] == "episode")
    return {
        "total_podcasts": len(pods),
        "spotify_episode_exact": sp_ep,
        "spotify_show_fallback": sp_sh,
        "spotify_none": len(pods) - sp_ep - sp_sh,
        "apple_episode_exact": ap_ep,
        "sample": list(res.items())[:8],
    }


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Backfill verified Spotify & Apple Podcasts deep links into SQLite")
    p.add_argument("--db", required=True, help="Path to site SQLite DB")
    p.add_argument("--articles-url", required=True, help="Live /articles.json?limit=500 URL")
    p.add_argument("--host", default="", help="Optional HTTP Host header for loopback")
    args = p.parse_args()
    summary = backfill_from_articles_url(Path(args.db), args.articles_url, args.host)
    print(json.dumps(summary, indent=2))

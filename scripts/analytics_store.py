#!/usr/bin/env python3
"""
First-party, cookie-free, privacy-first SQLite web analytics engine.
Shared by Venture News (venturenews.fyi) and Trader News (tradernews.fyi).

- Zero cookies, zero raw IP storage, GDPR/UK-PECR friendly.
- Uses a daily-rotating random salt: sha256(salt | ip | ua) for unique daily
  visitors and rolling 30-minute sessions.
- Filters bots, crawlers, and headless scrapers automatically.
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

BOT_RE = re.compile(
    r"(bot|crawl|spider|slurp|bingpreview|facebookexternalhit|facebot|"
    r"linkedinbot|twitterbot|whatsapp|telegrambot|discordbot|applebot|"
    r"semrush|ahrefs|mj12bot|dotbot|bytespider|gptbot|oai-searchbot|"
    r"claudebot|anthropic|perplexitybot|ccbot|yandex|baiduspider|"
    r"duckduckbot|petalbot|sogou|exabot|ia_archiver|archive\.org|"
    r"headlesschrome|phantomjs|playwright|puppeteer|selenium|webdriver|"
    r"curl/|wget/|python-requests|python-urllib|httpx/|aiohttp/|"
    r"go-http-client|axios/|node-fetch|undici|java/|okhttp|libwww|"
    r"lighthouse|pagespeed|gtmetrix|pingdom|uptimerobot|statuscake|"
    r"datadog|newrelic|site24x7|check_http|kube-probe|monitor|scraper)",
    re.IGNORECASE,
)

REFERRER_ALIASES = {
    "old.reddit.com": "reddit.com",
    "new.reddit.com": "reddit.com",
    "out.reddit.com": "reddit.com",
    "amp.reddit.com": "reddit.com",
    "m.reddit.com": "reddit.com",
    "t.co": "x.com",
    "twitter.com": "x.com",
    "mobile.twitter.com": "x.com",
    "l.facebook.com": "facebook.com",
    "lm.facebook.com": "facebook.com",
    "m.facebook.com": "facebook.com",
    "l.instagram.com": "instagram.com",
    "lnkd.in": "linkedin.com",
    "m.youtube.com": "youtube.com",
    "youtu.be": "youtube.com",
    "duckduckgo.com": "duckduckgo.com",
    "bing.com": "bing.com",
    "search.brave.com": "brave.com",
}

ALLOWED_EVENTS = {
    "pageview",
    "engagement",
    "outbound",
    "tab",
    "upvote",
    "search",
    "radar_open",
    "ad_click",
    "signup",
    "login",
}


def _clean_str(val: Any, max_len: int = 240) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if len(s) > max_len:
        s = s[:max_len]
    return s


def _parse_int(val: Any, default: int = 0, lo: int = 0, hi: int = 3600000) -> int:
    try:
        n = int(float(val))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def is_bot_ua(ua: str) -> bool:
    if not ua or len(ua.strip()) < 10:
        return True
    return bool(BOT_RE.search(ua))


def parse_ua(ua: str, screen_w: int = 0) -> tuple[str, str, str]:
    u = ua or ""
    ul = u.lower()

    # Device
    if "ipad" in ul or ("tablet" in ul) or (screen_w and 641 <= screen_w <= 1024 and "mobile" in ul):
        device = "Tablet"
    elif "mobile" in ul or "iphone" in ul or ("android" in ul and "mobile" in ul) or (0 < screen_w <= 640):
        device = "Mobile"
    else:
        device = "Desktop"

    # OS
    if "iphone" in ul or "ipad" in ul or "ios" in ul:
        os_name = "iOS"
    elif "android" in ul:
        os_name = "Android"
    elif "mac os x" in ul or "macintosh" in ul:
        os_name = "macOS"
    elif "windows" in ul:
        os_name = "Windows"
    elif "cros" in ul:
        os_name = "ChromeOS"
    elif "linux" in ul:
        os_name = "Linux"
    else:
        os_name = "Other"

    # Browser
    if "edg/" in ul or "edge/" in ul:
        browser = "Edge"
    elif "opr/" in ul or "opera" in ul:
        browser = "Opera"
    elif "firefox/" in ul or "fxios/" in ul:
        browser = "Firefox"
    elif "crios/" in ul or ("chrome/" in ul and "chromium" not in ul):
        browser = "Chrome"
    elif "safari/" in ul and "chrome/" not in ul:
        browser = "Safari"
    else:
        browser = "Other"

    return device, browser, os_name


def normalize_referrer(ref_url: str, self_hosts: set[str]) -> tuple[str, str]:
    raw = _clean_str(ref_url, 500)
    if not raw:
        return "", ""
    try:
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https"):
            return "", ""
        host = (parsed.hostname or "").lower().strip(".")
        if host.startswith("www."):
            host = host[4:]
        if not host or host in self_hosts or host in ("localhost", "127.0.0.1"):
            return "", ""
        if host.startswith("google.") or ".google." in host:
            host = "google.com"
        elif host in REFERRER_ALIASES:
            host = REFERRER_ALIASES[host]
        clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"[:300]
        return host, clean_url
    except Exception:
        return "", ""


def normalize_path(path: str) -> str:
    raw = _clean_str(path, 240)
    if not raw:
        return "/"
    if raw.startswith("http://") or raw.startswith("https://"):
        try:
            raw = urlparse(raw).path or "/"
        except Exception:
            raw = "/"
    if "?" in raw:
        raw = raw.split("?", 1)[0]
    if "#" in raw:
        raw = raw.split("#", 1)[0]
    if not raw.startswith("/"):
        raw = "/" + raw
    if len(raw) > 1 and raw.endswith("/"):
        raw = raw.rstrip("/")
    return raw


class AnalyticsStore:
    def __init__(self, db_path: str | Path, site_name: str, self_hosts: list[str] | set[str]):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.site_name = site_name
        self.self_hosts = {h.lower().removeprefix("www.") for h in self_hosts}
        self._lock = threading.Lock()
        self._salt_cache: dict[str, str] = {}
        self._sessions: dict[str, tuple[str, int]] = {}  # visitor_hash -> (session_id, last_ts)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=10000")
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS daily_salts (
                    day TEXT PRIMARY KEY,
                    salt TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    day TEXT NOT NULL,
                    hour TEXT NOT NULL,
                    visitor_hash TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    path TEXT NOT NULL DEFAULT '/',
                    tab TEXT NOT NULL DEFAULT '',
                    ref_host TEXT NOT NULL DEFAULT '',
                    ref_url TEXT NOT NULL DEFAULT '',
                    utm_source TEXT NOT NULL DEFAULT '',
                    utm_medium TEXT NOT NULL DEFAULT '',
                    utm_campaign TEXT NOT NULL DEFAULT '',
                    target_url TEXT NOT NULL DEFAULT '',
                    target_label TEXT NOT NULL DEFAULT '',
                    device TEXT NOT NULL DEFAULT 'Desktop',
                    browser TEXT NOT NULL DEFAULT 'Other',
                    os TEXT NOT NULL DEFAULT 'Other',
                    screen_w INTEGER NOT NULL DEFAULT 0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    signed_in INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
                CREATE INDEX IF NOT EXISTS idx_events_type_ts ON events(event_type, ts);
                CREATE INDEX IF NOT EXISTS idx_events_day_type ON events(day, event_type);
                CREATE INDEX IF NOT EXISTS idx_events_visitor_ts ON events(visitor_hash, ts);
                CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id);

                CREATE TABLE IF NOT EXISTS cohort_users (
                    cid TEXT PRIMARY KEY,
                    first_day TEXT NOT NULL,
                    first_ts INTEGER NOT NULL,
                    last_day TEXT NOT NULL,
                    signed_in INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS cohort_activity (
                    cid TEXT NOT NULL,
                    day TEXT NOT NULL,
                    PRIMARY KEY (cid, day)
                );
                CREATE INDEX IF NOT EXISTS idx_cohort_users_first_day ON cohort_users(first_day);
                CREATE INDEX IF NOT EXISTS idx_cohort_activity_day ON cohort_activity(day);
                """
            )
            conn.commit()
        finally:
            conn.close()

    def _daily_salt(self, conn: sqlite3.Connection, day: str) -> str:
        cached = self._salt_cache.get(day)
        if cached:
            return cached
        row = conn.execute("SELECT salt FROM daily_salts WHERE day = ?", (day,)).fetchone()
        if row:
            salt = row["salt"]
        else:
            salt = secrets.token_hex(24)
            conn.execute("INSERT OR IGNORE INTO daily_salts(day, salt) VALUES (?, ?)", (day, salt))
            row2 = conn.execute("SELECT salt FROM daily_salts WHERE day = ?", (day,)).fetchone()
            salt = row2["salt"] if row2 else salt
            # Keep only last 3 days of salts in DB so older hashes can never be re-derived.
            cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
            conn.execute("DELETE FROM daily_salts WHERE day < ?", (cutoff,))
        self._salt_cache = {day: salt}
        return salt

    def _session_for(self, visitor_hash: str, ts: int) -> str:
        prev = self._sessions.get(visitor_hash)
        if prev and (ts - prev[1]) <= 1800:
            sid = prev[0]
            self._sessions[visitor_hash] = (sid, ts)
            return sid
        sid = hashlib.sha256(f"{visitor_hash}|{ts}|{secrets.token_hex(4)}".encode()).hexdigest()[:16]
        self._sessions[visitor_hash] = (sid, ts)
        if len(self._sessions) > 10000:
            cutoff = ts - 3600
            self._sessions = {k: v for k, v in self._sessions.items() if v[1] >= cutoff}
        return sid

    def record(self, payload: dict[str, Any]) -> dict[str, Any]:
        ua = _clean_str(payload.get("ua"), 400)
        if payload.get("wd") in (1, "1", True, "true"):
            return {"ok": True, "ignored": "webdriver"}
        if is_bot_ua(ua):
            return {"ok": True, "ignored": "bot"}

        event_type = _clean_str(payload.get("t") or payload.get("event_type") or "pageview", 32).lower()
        if event_type not in ALLOWED_EVENTS:
            return {"ok": False, "error": "invalid_event_type"}

        path = normalize_path(payload.get("p") or payload.get("path") or "/")
        if path == "/analytics":
            return {"ok": True, "ignored": "self_dashboard"}

        ip = _clean_str(payload.get("ip") or "0.0.0.0", 80)
        ts = int(time.time())
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        day = dt.strftime("%Y-%m-%d")
        hour = dt.strftime("%Y-%m-%d %H:00")

        screen_w = _parse_int(payload.get("w"), 0, 0, 10000)
        duration_ms = _parse_int(payload.get("d"), 0, 0, 1800000)
        signed_in = 1 if payload.get("si") in (1, "1", True, "true") else 0
        raw_cid = _clean_str(payload.get("cid"), 40)
        cid = raw_cid if re.fullmatch(r"[A-Za-z0-9]{12,32}", raw_cid) else ""
        device, browser, os_name = parse_ua(ua, screen_w)

        ref_host, ref_url = normalize_referrer(payload.get("r") or "", self.self_hosts)
        utm_source = _clean_str(payload.get("us"), 80).lower()
        utm_medium = _clean_str(payload.get("um"), 80).lower()
        utm_campaign = _clean_str(payload.get("uc"), 120).lower()
        tab = _clean_str(payload.get("tab"), 64)
        target_url = _clean_str(payload.get("u"), 500)
        target_label = _clean_str(payload.get("l"), 140)

        if event_type == "outbound" and target_url and not target_label:
            try:
                th = (urlparse(target_url).hostname or "").lower().removeprefix("www.")
                target_label = th
            except Exception:
                pass

        with self._lock:
            conn = self._connect()
            try:
                salt = self._daily_salt(conn, day)
                vhash = hashlib.sha256(f"{salt}|{ip}|{ua}".encode("utf-8", errors="ignore")).hexdigest()[:16]
                sid = self._session_for(vhash, ts)
                conn.execute(
                    """
                    INSERT INTO events (
                        ts, day, hour, visitor_hash, session_id, event_type,
                        path, tab, ref_host, ref_url,
                        utm_source, utm_medium, utm_campaign,
                        target_url, target_label,
                        device, browser, os, screen_w, duration_ms, signed_in
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ts, day, hour, vhash, sid, event_type,
                        path, tab, ref_host, ref_url,
                        utm_source, utm_medium, utm_campaign,
                        target_url, target_label,
                        device, browser, os_name, screen_w, duration_ms, signed_in,
                    ),
                )
                # Bot-filtered cohort tracking: only real human pageviews with a valid viewport & persistent localStorage ID
                if event_type == "pageview" and cid and screen_w > 0:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO cohort_users (cid, first_day, first_ts, last_day, signed_in)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (cid, day, ts, day, signed_in),
                    )
                    conn.execute(
                        """
                        UPDATE cohort_users
                        SET last_day = CASE WHEN ? > last_day THEN ? ELSE last_day END,
                            signed_in = CASE WHEN ? > signed_in THEN ? ELSE signed_in END
                        WHERE cid = ?
                        """,
                        (day, day, signed_in, signed_in, cid),
                    )
                    conn.execute(
                        "INSERT OR IGNORE INTO cohort_activity (cid, day) VALUES (?, ?)",
                        (cid, day),
                    )
                conn.commit()
            finally:
                conn.close()
        return {"ok": True}

    def _window_stats(self, conn: sqlite3.Connection, start_ts: int, end_ts: int) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT
                COUNT(DISTINCT CASE WHEN event_type = 'pageview' THEN visitor_hash END) AS visitors,
                SUM(CASE WHEN event_type = 'pageview' THEN 1 ELSE 0 END) AS pageviews,
                COUNT(DISTINCT CASE WHEN event_type = 'pageview' THEN session_id END) AS sessions,
                SUM(CASE WHEN event_type = 'outbound' THEN 1 ELSE 0 END) AS outbound_clicks,
                COUNT(DISTINCT CASE WHEN event_type = 'pageview' AND signed_in = 1 THEN visitor_hash END) AS signed_in_visitors
            FROM events
            WHERE ts >= ? AND ts < ?
            """,
            (start_ts, end_ts),
        ).fetchone()

        visitors = int(row["visitors"] or 0)
        pageviews = int(row["pageviews"] or 0)
        sessions = int(row["sessions"] or 0)
        outbound = int(row["outbound_clicks"] or 0)
        signed_in_visitors = int(row["signed_in_visitors"] or 0)

        # Bounce rate: sessions with only 1 pageview and no outbound/tab/upvote/engagement > 10s
        bounce_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_sess,
                SUM(CASE WHEN pv_cnt = 1 AND interact_cnt = 0 AND max_dur < 10000 THEN 1 ELSE 0 END) AS bounced
            FROM (
                SELECT
                    session_id,
                    SUM(CASE WHEN event_type = 'pageview' THEN 1 ELSE 0 END) AS pv_cnt,
                    SUM(CASE WHEN event_type IN ('outbound','tab','upvote','radar_open','search','ad_click') THEN 1 ELSE 0 END) AS interact_cnt,
                    MAX(CASE WHEN event_type = 'engagement' THEN duration_ms ELSE 0 END) AS max_dur
                FROM events
                WHERE ts >= ? AND ts < ?
                GROUP BY session_id
                HAVING pv_cnt > 0
            )
            """,
            (start_ts, end_ts),
        ).fetchone()
        total_sess = int(bounce_row["total_sess"] or 0)
        bounced = int(bounce_row["bounced"] or 0)
        bounce_rate = round((bounced / total_sess) * 100, 1) if total_sess > 0 else 0.0

        dur_row = conn.execute(
            """
            SELECT AVG(sess_dur) AS avg_ms
            FROM (
                SELECT session_id, SUM(duration_ms) AS sess_dur
                FROM events
                WHERE ts >= ? AND ts < ? AND event_type = 'engagement' AND duration_ms > 0
                GROUP BY session_id
            )
            """,
            (start_ts, end_ts),
        ).fetchone()
        avg_duration_sec = round((float(dur_row["avg_ms"] or 0)) / 1000.0, 1)

        return {
            "visitors": visitors,
            "pageviews": pageviews,
            "sessions": sessions,
            "bounceRate": bounce_rate,
            "avgDurationSec": avg_duration_sec,
            "outboundClicks": outbound,
            "signedInVisitors": signed_in_visitors,
            "signedInPct": round((signed_in_visitors / visitors) * 100, 1) if visitors > 0 else 0.0,
        }

    def summary(self, rng: str = "7d") -> dict[str, Any]:
        rng = (rng or "7d").lower().strip()
        if rng not in ("24h", "7d", "30d", "90d", "all"):
            rng = "7d"

        now_ts = int(time.time())
        now_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)

        if rng == "24h":
            span = 86400
            start_ts = now_ts - span
            prev_start = start_ts - span
        elif rng == "7d":
            span = 7 * 86400
            start_ts = now_ts - span
            prev_start = start_ts - span
        elif rng == "30d":
            span = 30 * 86400
            start_ts = now_ts - span
            prev_start = start_ts - span
        elif rng == "90d":
            span = 90 * 86400
            start_ts = now_ts - span
            prev_start = start_ts - span
        else:
            start_ts = 0
            prev_start = None

        conn = self._connect()
        try:
            live_row = conn.execute(
                "SELECT COUNT(DISTINCT visitor_hash) AS live FROM events WHERE ts >= ?",
                (now_ts - 300,),
            ).fetchone()
            live_visitors = int(live_row["live"] or 0)

            kpis = self._window_stats(conn, start_ts, now_ts + 1)
            deltas: dict[str, float | None] = {}
            if prev_start is not None:
                prev = self._window_stats(conn, prev_start, start_ts)
                for key in ("visitors", "pageviews", "sessions", "outboundClicks"):
                    p = prev.get(key, 0)
                    c = kpis.get(key, 0)
                    if p > 0:
                        deltas[key] = round(((c - p) / p) * 100, 1)
                    else:
                        deltas[key] = None
            kpis["deltas"] = deltas

            # Time series
            series = []
            if rng == "24h":
                rows = conn.execute(
                    """
                    SELECT hour AS bucket,
                           COUNT(DISTINCT CASE WHEN event_type = 'pageview' THEN visitor_hash END) AS visitors,
                           SUM(CASE WHEN event_type = 'pageview' THEN 1 ELSE 0 END) AS pageviews,
                           SUM(CASE WHEN event_type = 'outbound' THEN 1 ELSE 0 END) AS outbound
                    FROM events
                    WHERE ts >= ?
                    GROUP BY hour
                    ORDER BY hour ASC
                    """,
                    (start_ts,),
                ).fetchall()
                by_b = {r["bucket"]: r for r in rows}
                base = now_dt.replace(minute=0, second=0, microsecond=0) - timedelta(hours=23)
                for i in range(24):
                    d = base + timedelta(hours=i)
                    bk = d.strftime("%Y-%m-%d %H:00")
                    r = by_b.get(bk)
                    series.append(
                        {
                            "bucket": bk,
                            "label": d.strftime("%H:%M"),
                            "visitors": int(r["visitors"]) if r else 0,
                            "pageviews": int(r["pageviews"]) if r else 0,
                            "outbound": int(r["outbound"]) if r else 0,
                        }
                    )
            else:
                rows = conn.execute(
                    """
                    SELECT day AS bucket,
                           COUNT(DISTINCT CASE WHEN event_type = 'pageview' THEN visitor_hash END) AS visitors,
                           SUM(CASE WHEN event_type = 'pageview' THEN 1 ELSE 0 END) AS pageviews,
                           SUM(CASE WHEN event_type = 'outbound' THEN 1 ELSE 0 END) AS outbound
                    FROM events
                    WHERE ts >= ?
                    GROUP BY day
                    ORDER BY day ASC
                    """,
                    (start_ts,),
                ).fetchall()
                by_b = {r["bucket"]: r for r in rows}
                if rng == "all":
                    if rows:
                        first_day = datetime.strptime(rows[0]["bucket"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                        days_n = max(1, (now_dt.date() - first_day.date()).days + 1)
                    else:
                        first_day = now_dt - timedelta(days=6)
                        days_n = 7
                else:
                    days_n = {"7d": 7, "30d": 30, "90d": 90}[rng]
                    first_day = now_dt - timedelta(days=days_n - 1)
                for i in range(days_n):
                    d = first_day + timedelta(days=i)
                    bk = d.strftime("%Y-%m-%d")
                    r = by_b.get(bk)
                    series.append(
                        {
                            "bucket": bk,
                            "label": d.strftime("%b %-d") if os.name != "nt" else d.strftime("%b %d"),
                            "visitors": int(r["visitors"]) if r else 0,
                            "pageviews": int(r["pageviews"]) if r else 0,
                            "outbound": int(r["outbound"]) if r else 0,
                        }
                    )

            # Top referrers (include Direct)
            ref_rows = conn.execute(
                """
                SELECT
                    CASE
                        WHEN utm_source != '' THEN utm_source
                        WHEN ref_host != '' THEN ref_host
                        ELSE 'Direct / None'
                    END AS source,
                    COUNT(DISTINCT visitor_hash) AS visitors,
                    COUNT(*) AS pageviews
                FROM events
                WHERE ts >= ? AND event_type = 'pageview'
                GROUP BY source
                ORDER BY visitors DESC, pageviews DESC
                LIMIT 12
                """,
                (start_ts,),
            ).fetchall()
            referrers = [
                {"source": r["source"], "visitors": int(r["visitors"]), "pageviews": int(r["pageviews"])}
                for r in ref_rows
            ]

            # UTM campaigns
            utm_rows = conn.execute(
                """
                SELECT utm_source, utm_medium, utm_campaign,
                       COUNT(DISTINCT visitor_hash) AS visitors,
                       COUNT(*) AS pageviews
                FROM events
                WHERE ts >= ? AND event_type = 'pageview' AND (utm_source != '' OR utm_campaign != '')
                GROUP BY utm_source, utm_medium, utm_campaign
                ORDER BY visitors DESC, pageviews DESC
                LIMIT 10
                """,
                (start_ts,),
            ).fetchall()
            campaigns = [
                {
                    "source": r["utm_source"] or "(none)",
                    "medium": r["utm_medium"] or "",
                    "campaign": r["utm_campaign"] or "",
                    "visitors": int(r["visitors"]),
                    "pageviews": int(r["pageviews"]),
                }
                for r in utm_rows
            ]

            # Top pages
            page_rows = conn.execute(
                """
                SELECT path,
                       COUNT(DISTINCT visitor_hash) AS visitors,
                       COUNT(*) AS pageviews
                FROM events
                WHERE ts >= ? AND event_type = 'pageview'
                GROUP BY path
                ORDER BY pageviews DESC, visitors DESC
                LIMIT 12
                """,
                (start_ts,),
            ).fetchall()
            pages = [
                {"path": r["path"], "visitors": int(r["visitors"]), "pageviews": int(r["pageviews"])}
                for r in page_rows
            ]

            # Feed tabs
            tab_rows = conn.execute(
                """
                SELECT tab,
                       COUNT(DISTINCT visitor_hash) AS visitors,
                       COUNT(*) AS clicks
                FROM events
                WHERE ts >= ? AND event_type = 'tab' AND tab != ''
                GROUP BY tab
                ORDER BY clicks DESC
                LIMIT 10
                """,
                (start_ts,),
            ).fetchall()
            tabs = [
                {"tab": r["tab"], "visitors": int(r["visitors"]), "clicks": int(r["clicks"])}
                for r in tab_rows
            ]

            # Top outbound clicks
            out_rows = conn.execute(
                """
                SELECT target_url,
                       MAX(target_label) AS label,
                       COUNT(*) AS clicks,
                       COUNT(DISTINCT visitor_hash) AS visitors
                FROM events
                WHERE ts >= ? AND event_type = 'outbound' AND target_url != ''
                GROUP BY target_url
                ORDER BY clicks DESC, visitors DESC
                LIMIT 12
                """,
                (start_ts,),
            ).fetchall()
            outbound = [
                {
                    "url": r["target_url"],
                    "label": r["label"] or r["target_url"],
                    "clicks": int(r["clicks"]),
                    "visitors": int(r["visitors"]),
                }
                for r in out_rows
            ]

            # Custom interaction events
            ev_rows = conn.execute(
                """
                SELECT event_type,
                       COUNT(*) AS count,
                       COUNT(DISTINCT visitor_hash) AS visitors
                FROM events
                WHERE ts >= ? AND event_type NOT IN ('pageview', 'engagement')
                GROUP BY event_type
                ORDER BY count DESC
                """,
                (start_ts,),
            ).fetchall()
            custom_events = [
                {"type": r["event_type"], "count": int(r["count"]), "visitors": int(r["visitors"])}
                for r in ev_rows
            ]

            # Devices, Browsers, OS
            def _group_col(col: str) -> list[dict[str, Any]]:
                rs = conn.execute(
                    f"""
                    SELECT {col} AS name, COUNT(DISTINCT visitor_hash) AS visitors
                    FROM events
                    WHERE ts >= ? AND event_type = 'pageview'
                    GROUP BY {col}
                    ORDER BY visitors DESC
                    LIMIT 8
                    """,
                    (start_ts,),
                ).fetchall()
                return [{"name": r["name"], "visitors": int(r["visitors"])} for r in rs]

            return {
                "ok": True,
                "site": self.site_name,
                "range": rng,
                "generatedAt": now_ts,
                "liveVisitors": live_visitors,
                "kpis": kpis,
                "series": series,
                "cohorts": self._cohort_summary(conn, start_ts, now_ts),
                "referrers": referrers,
                "campaigns": campaigns,
                "pages": pages,
                "tabs": tabs,
                "outbound": outbound,
                "events": custom_events,
                "devices": _group_col("device"),
                "browsers": _group_col("browser"),
                "os": _group_col("os"),
            }
        finally:
            conn.close()

    def _cohort_summary(self, conn: sqlite3.Connection, start_ts: int, now_ts: int) -> dict[str, Any]:
        today_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc).date()
        start_day = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime("%Y-%m-%d")
        today_str = today_dt.isoformat()

        total_tracked = int(conn.execute("SELECT COUNT(*) FROM cohort_users").fetchone()[0] or 0)
        multi_day_readers = int(
            conn.execute("SELECT COUNT(*) FROM cohort_users WHERE last_day > first_day").fetchone()[0] or 0
        )

        # Active cohort users in current window: new (first_day >= start_day and active) vs returning (first_day < active_day)
        active_rows = conn.execute(
            """
            SELECT a.cid, u.first_day, MAX(a.day) AS max_day, COUNT(DISTINCT a.day) AS active_days
            FROM cohort_activity a
            JOIN cohort_users u ON u.cid = a.cid
            WHERE a.day >= ?
            GROUP BY a.cid
            """,
            (start_day,),
        ).fetchall()
        active_in_window = len(active_rows)
        new_in_window = sum(1 for r in active_rows if r["first_day"] >= start_day)
        returning_in_window = sum(
            1 for r in active_rows if (r["first_day"] < start_day) or (int(r["active_days"] or 0) >= 2)
        )
        returning_pct = round(returning_in_window * 100.0 / active_in_window, 1) if active_in_window else 0.0

        # Load recent 45 days of cohorts + activity for daily (14d) and weekly (8w) retention matrices
        lookback_day = (today_dt - timedelta(days=60)).isoformat()
        user_rows = conn.execute(
            "SELECT cid, first_day, last_day FROM cohort_users WHERE first_day >= ?",
            (lookback_day,),
        ).fetchall()
        act_rows = conn.execute(
            """
            SELECT a.cid, a.day
            FROM cohort_activity a
            JOIN cohort_users u ON u.cid = a.cid
            WHERE u.first_day >= ?
            """,
            (lookback_day,),
        ).fetchall()

        user_days: dict[str, set[str]] = {}
        for r in act_rows:
            user_days.setdefault(r["cid"], set()).add(r["day"])

        # --- Daily Cohorts (last 14 days with activity, newest first) ---
        daily_offsets = [1, 2, 3, 5, 7, 14]
        by_first_day: dict[str, list[str]] = {}
        for r in user_rows:
            by_first_day.setdefault(r["first_day"], []).append(r["cid"])

        daily_cohorts: list[dict[str, Any]] = []
        d1_num = d1_den = d7_num = d7_den = 0
        recent_days = sorted([d for d in by_first_day.keys() if d >= (today_dt - timedelta(days=13)).isoformat()], reverse=True)
        for cday in recent_days:
            cids = by_first_day[cday]
            size = len(cids)
            if not size:
                continue
            try:
                cdt = datetime.strptime(cday, "%Y-%m-%d").date()
            except Exception:
                continue
            cells = []
            for off in daily_offsets:
                target_dt = cdt + timedelta(days=off)
                eligible = target_dt <= today_dt
                target_str = target_dt.isoformat()
                retained = sum(1 for c in cids if target_str in user_days.get(c, ())) if eligible else 0
                pct = round(retained * 100.0 / size, 1) if eligible and size else None
                if eligible and off == 1:
                    d1_num += retained
                    d1_den += size
                if eligible and off == 7:
                    d7_num += retained
                    d7_den += size
                cells.append({
                    "offset": off,
                    "label": f"D{off}",
                    "eligible": eligible,
                    "retained": retained,
                    "pct": pct,
                })
            any_ret = sum(1 for c in cids if any(d > cday for d in user_days.get(c, ())))
            daily_cohorts.append({
                "cohort": cday,
                "label": cdt.strftime("%b %d").replace(" 0", " "),
                "size": size,
                "cells": cells,
                "anyReturn": any_ret,
                "anyReturnPct": round(any_ret * 100.0 / size, 1) if size else 0.0,
            })

        # --- Weekly Cohorts (Monday-anchored ISO weeks, last 8 weeks, newest first) ---
        def _week_start(d_str: str) -> Any:
            d = datetime.strptime(d_str, "%Y-%m-%d").date()
            return d - timedelta(days=d.weekday())

        cur_week = today_dt - timedelta(days=today_dt.weekday())
        by_first_week: dict[Any, list[str]] = {}
        user_weeks: dict[str, set[Any]] = {}
        for r in user_rows:
            try:
                ws = _week_start(r["first_day"])
            except Exception:
                continue
            by_first_week.setdefault(ws, []).append(r["cid"])
            for ad in user_days.get(r["cid"], ()):
                try:
                    user_weeks.setdefault(r["cid"], set()).add(_week_start(ad))
                except Exception:
                    pass

        weekly_offsets = [1, 2, 3, 4]
        weekly_cohorts: list[dict[str, Any]] = []
        min_week = cur_week - timedelta(weeks=7)
        for ws in sorted([w for w in by_first_week.keys() if w >= min_week], reverse=True):
            cids = by_first_week[ws]
            size = len(cids)
            if not size:
                continue
            cells = []
            for off in weekly_offsets:
                target_w = ws + timedelta(weeks=off)
                eligible = target_w <= cur_week
                retained = sum(1 for c in cids if target_w in user_weeks.get(c, ())) if eligible else 0
                pct = round(retained * 100.0 / size, 1) if eligible and size else None
                cells.append({
                    "offset": off,
                    "label": f"W{off}",
                    "eligible": eligible,
                    "retained": retained,
                    "pct": pct,
                })
            any_ret = sum(1 for c in cids if any(w > ws for w in user_weeks.get(c, ())))
            weekly_cohorts.append({
                "cohort": ws.isoformat(),
                "label": f"Wk of {ws.strftime('%b %d').replace(' 0', ' ')}",
                "size": size,
                "cells": cells,
                "anyReturn": any_ret,
                "anyReturnPct": round(any_ret * 100.0 / size, 1) if size else 0.0,
            })

        return {
            "summary": {
                "totalTracked": total_tracked,
                "activeInWindow": active_in_window,
                "newInWindow": new_in_window,
                "returningInWindow": returning_in_window,
                "returningPct": returning_pct,
                "multiDayReaders": multi_day_readers,
                "avgD1Pct": round(d1_num * 100.0 / d1_den, 1) if d1_den else None,
                "avgD7Pct": round(d7_num * 100.0 / d7_den, 1) if d7_den else None,
            },
            "dailyOffsets": [f"D{o}" for o in daily_offsets],
            "weeklyOffsets": [f"W{o}" for o in weekly_offsets],
            "daily": daily_cohorts,
            "weekly": weekly_cohorts,
        }

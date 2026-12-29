#!/usr/bin/env python3
"""1-command updater for the news.fyi Network Mission Control dashboard (SmallDocs Cloud).

Any Antigravity agent chat or scheduled automation can update the Trello-style board cleanly:

  # Refresh live 4-site analytics, health & sidecar statuses and push to SmallDocs Cloud:
  python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --sync

  # Log a concise (<= 12 word) update for a property or global agent and sync:
  python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
    --log-update venture-news --agent "VC Builder" --text "Wave 6: Lux Capital (48 cos) & Atomico (44 cos)" --sync

  # Add or resolve a blocker for the user:
  python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \
    --add-blocker "dns-golf" --site "Golf News" --title "Point DNS A record" --action "Point golfnews.fyi to 178.156.150.201" --sync
  python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --resolve-blocker "f1-editor-disabled" --sync
"""
from __future__ import annotations

import argparse
import datetime
import fcntl
import html as _html
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "docs" / "network-dashboard-state.json"
STANDALONE_STATE_PATH = Path("/Users/mac/code/news-mission-control/data/state.json")
MD_PATH = ROOT / "docs" / "NEWS_NETWORK_DASHBOARD.md"
SIDECAR_DATA_DIR = Path.home() / ".gemini" / "antigravity" / "sidecar_data"
BACKUP_LOG_PATH = Path.home() / "Backups" / "news-sites" / "backup.log"
VC_ROSTER_PATH = Path("/Users/mac/code/venture-news/data/vc-roster.json")
F1_ROSTER_PATH = Path("/Users/mac/code/f1-news/data/historical-transcripts-roster.json")
SDOC_BIN = Path.home() / ".sdocs" / "bin" / "sdoc"
NEWS_NETWORK_LIBRARY = "10c5c8fd-6321-4f6a-9985-ff43304b6856"
MAX_UPDATES_PER_PROP = 4


def esc(s: Any) -> str:
    return _html.escape(str(s or ""), quote=True)


def fetch_json(url: str, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "news-network-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def sidecar_status(sidecar_id: str) -> tuple[str, str]:
    """Return (status, last_run_display) from ~/.gemini/antigravity/sidecar_data/<id>."""
    d = SIDECAR_DATA_DIR / sidecar_id
    if not d.is_dir():
        return "disabled", "Not enabled"
    mtime = d.stat().st_mtime
    log_f = d / "logs" / "sidecar.log"
    if log_f.is_file():
        mtime = max(mtime, log_f.stat().st_mtime)
    dt = datetime.datetime.fromtimestamp(mtime, datetime.timezone.utc)
    age_h = (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 3600.0
    label = dt.strftime("%b %d %H:%M")
    return ("active" if age_h < 36 else "stale"), label


def latest_backup_info() -> tuple[str, str]:
    if not BACKUP_LOG_PATH.is_file():
        return "unknown", "No log"
    lines = BACKUP_LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()
    for line in reversed(lines):
        if "Backup complete!" in line:
            m = re.match(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", line)
            return "active", (m.group(1) if m else "Today")
    return "stale", "Check log"


def trim_brief(text: str, max_words: int = 14) -> str:
    words = re.sub(r"\s+", " ", (text or "").strip()).split()
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]).rstrip(",.;:-") + "..."


def fmt_age(ts: int) -> str:
    if not ts:
        return "—"
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    mins = max(0, int((now - ts) / 60))
    if mins < 60:
        return f"{mins}m ago"
    hrs = mins / 60.0
    if hrs < 48:
        return f"{hrs:.1f}h ago"
    return f"{int(hrs // 24)}d ago"


def fmt_dur(sec: Any) -> str:
    try:
        s = float(sec or 0)
    except Exception:
        return "—"
    if s >= 60:
        m = int(s // 60)
        rem = int(round(s % 60))
        return f"{m}m {rem:02d}s"
    return f"{int(round(s))}s"


def collect_live_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    """Pull live 7d analytics, feed freshness, health counters & sidecar status."""
    live: dict[str, Any] = {"properties": {}, "totals": {}}
    tot_uv = 0
    tot_pv = 0
    tot_out = 0
    tot_ret = 0

    # Refresh global agents from local logs/sidecars
    for ga in state.get("global_agents") or []:
        if ga.get("id") == "daily-local-backup":
            st, lbl = latest_backup_info()
            ga["status"] = st
            ga["last_run"] = lbl
        elif ga.get("sidecar_id"):
            st, lbl = sidecar_status(ga["sidecar_id"])
            ga["status"] = st
            ga["last_run"] = lbl

    # Auto-resolve sidecar blockers if that sidecar has now run
    kept_blockers = []
    for b in state.get("blockers") or []:
        sid = b.get("auto_resolve_sidecar")
        if sid:
            st, _ = sidecar_status(sid)
            if st == "active":
                continue
        kept_blockers.append(b)
    state["blockers"] = kept_blockers

    # Read roster progress counters
    vc_done, vc_total = 0, 0
    if VC_ROSTER_PATH.is_file():
        try:
            vr = json.loads(VC_ROSTER_PATH.read_text(encoding="utf-8")).get("vcs") or []
            vc_total = len(vr)
            vc_done = sum(1 for v in vr if v.get("status") == "enriched")
        except Exception:
            pass
    f1_done, f1_total = 0, 0
    if F1_ROSTER_PATH.is_file():
        try:
            fr = json.loads(F1_ROSTER_PATH.read_text(encoding="utf-8"))
            items = fr if isinstance(fr, list) else (fr.get("entries") or fr.get("races") or fr.get("transcripts") or fr.get("items") or [])
            f1_total = len(items)
            f1_done = sum(1 for x in items if str(x.get("status") or "").lower() in ("done", "enriched", "ingested", "complete"))
        except Exception:
            pass

    for prop in state.get("properties") or []:
        pid = prop["id"]
        base = prop["url"].rstrip("/")
        # Refresh sidecar agents inside each property
        for ag in prop.get("agents") or []:
            if ag.get("sidecar_id"):
                st, lbl = sidecar_status(ag["sidecar_id"])
                ag["status"] = st
                ag["last_run"] = lbl
            elif ag.get("id") == "daily-vc-portfolio-builder" and vc_total:
                ag["badge"] = f"{vc_done}/{vc_total} VCs"
            elif ag.get("id") == "daily-f1-historical-transcripts" and f1_total:
                ag["badge"] = f"{f1_done}/{f1_total} historical"

        pinfo: dict[str, Any] = {
            "ok": False,
            "visitors_7d": 0,
            "pageviews_7d": 0,
            "bounce_7d": 0.0,
            "avg_dur_7d": 0.0,
            "outbound_7d": 0,
            "returning_pct_7d": 0.0,
            "returning_cnt_7d": 0,
            "google_7d": 0,
            "ai_hn_label": "",
            "feed_age": "—",
            "feed_24h": 0,
            "health_pill": "",
        }
        try:
            d7 = fetch_json(f"{base}/stats-data?range=7d")
            k7 = d7.get("kpis") or {}
            c7 = (d7.get("cohorts") or {}).get("summary") or {}
            refs = {str(r.get("source") or "").lower(): int(r.get("visitors") or 0) for r in (d7.get("referrers") or [])}
            uv = int(k7.get("visitors") or 0)
            pv = int(k7.get("pageviews") or 0)
            outc = int(k7.get("outboundClicks") or 0)
            retc = int(c7.get("returningInWindow") or 0)
            pinfo.update({
                "ok": True,
                "visitors_7d": uv,
                "pageviews_7d": pv,
                "bounce_7d": float(k7.get("bounceRate") or 0),
                "avg_dur_7d": float(k7.get("avgDurationSec") or 0),
                "outbound_7d": outc,
                "returning_pct_7d": float(c7.get("returningPct") or 0),
                "returning_cnt_7d": retc,
                "google_7d": refs.get("google.com", 0),
            })
            extras = []
            if refs.get("google.com", 0):
                extras.append(f"Google {refs['google.com']}")
            if refs.get("chatgpt.com", 0):
                extras.append(f"ChatGPT {refs['chatgpt.com']}")
            if refs.get("news.ycombinator.com", 0):
                extras.append(f"HN {refs['news.ycombinator.com']}")
            pinfo["ai_hn_label"] = " · ".join(extras) if extras else "Direct only"
            tot_uv += uv
            tot_pv += pv
            tot_out += outc
            tot_ret += retc
        except Exception:
            pass

        try:
            arts = fetch_json(f"{base}/articles.json?limit=40")
            items = arts if isinstance(arts, list) else (arts.get("articles") or arts.get("items") or [])
            now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
            latest_ts = max((int(a.get("time") or 0) for a in items), default=0)
            pinfo["feed_age"] = fmt_age(latest_ts)
            pinfo["feed_24h"] = sum(1 for a in items if now_ts - int(a.get("time") or 0) <= 86400)
        except Exception:
            pass

        try:
            h = fetch_json(f"{base}{prop['health_path']}")
            if pid == "trader-news":
                pinfo["health_pill"] = f"{h.get('quotes', 0)}/{h.get('instruments', 0)} quotes"
            elif pid == "venture-news":
                pinfo["health_pill"] = f"{h.get('rounds', 0):,} rounds · {vc_done} deep VCs"
            elif pid == "ml-news":
                pinfo["health_pill"] = f"{h.get('evals', 0)} evals · {h.get('openrouterModels', 0)} models"
            elif pid == "f1-news":
                total_tr = int(h.get("fullDialogues", 0)) + f1_done
                pinfo["health_pill"] = f"{total_tr} transcripts · {h.get('radioTranscribed', 0)} radio"
        except Exception:
            pass

        live["properties"][pid] = pinfo

    live["totals"] = {
        "visitors_7d": tot_uv,
        "pageviews_7d": tot_pv,
        "outbound_7d": tot_out,
        "returning_7d": tot_ret,
        "sites_live": sum(1 for p in live["properties"].values() if p.get("ok")),
        "sites_total": len(state.get("properties") or []),
        "blockers_count": len(state.get("blockers") or []),
    }
    return live


# Authentic Lucide inline SVGs (viewBox="0 0 24 24", stroke="currentColor", stroke-width="2")
ICO = {
    "globe": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>',
    "alert": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>',
    "bot": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg>',
    "clock": '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "ext": '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>',
    "activity": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/></svg>',
    "check": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    "layers": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>',
}


def status_pill(status: str) -> str:
    s = (status or "active").lower()
    if s == "active":
        return '<span class="pill is-on">Active</span>'
    if s == "disabled":
        return '<span class="pill is-off">Disabled</span>'
    return f'<span class="pill is-warn">{esc(s.title())}</span>'


def render_dashboard_markdown(state: dict[str, Any], live: dict[str, Any]) -> str:
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%b %d, %Y · %H:%M UTC")
    tot = live["totals"]

    # Global agents strip
    global_cards = []
    for ga in state.get("global_agents") or []:
        global_cards.append(
            '<div class="g-card">'
            '<div class="g-top">'
            f'<span class="g-name">{ICO["bot"]}<span>{esc(ga["name"])}</span></span>'
            f'{status_pill(ga.get("status", "active"))}'
            '</div>'
            f'<div class="g-desc">{esc(ga["purpose"])}</div>'
            '<div class="g-meta">'
            f'<span class="meta-chip">{ICO["clock"]}<span>{esc(ga.get("schedule", ""))}</span></span>'
            f'<span class="meta-note">{esc(ga.get("last_note") or ga.get("last_run") or "")}</span>'
            '</div>'
            '</div>'
        )

    # Column 1: Blockers for You
    blockers = state.get("blockers") or []
    blocker_cards = []
    for b in blockers:
        sev = (b.get("severity") or "medium").lower()
        sev_cls = "is-high" if sev == "high" else ("is-med" if sev == "medium" else "is-low")
        blocker_cards.append(
            f'<div class="b-card {sev_cls}">'
            '<div class="b-top">'
            f'<span class="site-tag">{esc(b.get("site", "Global"))}</span>'
            f'<span class="b-date">{esc(b.get("created_at", ""))}</span>'
            '</div>'
            f'<div class="b-title">{esc(b["title"])}</div>'
            f'<div class="b-action">{esc(b["action"])}</div>'
            '</div>'
        )
    if not blocker_cards:
        blocker_cards.append(
            '<div class="empty-ok">'
            f'{ICO["check"]}<span>Zero blockers — all agents clear.</span>'
            '</div>'
        )

    blockers_col = (
        '<section class="col col-blockers">'
        '<div class="col-head">'
        f'<div class="col-title-row"><span class="col-ico is-amber">{ICO["alert"]}</span><h2>Blockers for You</h2><span class="cnt-badge is-amber">{len(blockers)}</span></div>'
        '<div class="col-sub">Quick unblocks only you can flip</div>'
        '</div>'
        f'<div class="col-body">{"".join(blocker_cards)}</div>'
        '</section>'
    )

    # Property columns
    prop_cols = []
    for prop in state.get("properties") or []:
        pid = prop["id"]
        lv = live["properties"].get(pid) or {}
        accent = prop.get("accent", "#1d4ed8")
        soft = prop.get("accent_soft", "#eff6ff")
        bdr = prop.get("accent_border", "#bfdbfe")

        # Agents list
        agent_rows = []
        for ag in prop.get("agents") or []:
            extra_badge = f'<span class="meta-chip">{esc(ag["badge"])}</span>' if ag.get("badge") else ""
            last_run_badge = (
                f'<span class="meta-chip">Ran {esc(ag["last_run"])}</span>'
                if ag.get("last_run") and ag.get("status") == "active" else ""
            )
            agent_rows.append(
                '<div class="a-card">'
                '<div class="a-top">'
                f'<span class="a-name">{esc(ag["name"])}</span>'
                f'{status_pill(ag.get("status", "active"))}'
                '</div>'
                f'<div class="a-purpose">{esc(ag["purpose"])}</div>'
                '<div class="a-meta">'
                f'<span class="meta-chip">{ICO["clock"]}<span>{esc(ag.get("schedule", ""))}</span></span>'
                f'{last_run_badge}'
                f'{extra_badge}'
                '</div>'
                '</div>'
            )

        # Updates list (max 4 ultra-short 1-liners)
        upd_rows = []
        for u in (prop.get("updates") or [])[:MAX_UPDATES_PER_PROP]:
            dshort = str(u.get("date") or "")[5:]  # MM-DD
            upd_rows.append(
                '<div class="u-row">'
                f'<span class="u-date">{esc(dshort)}</span>'
                f'<span class="u-txt">{esc(u.get("text", ""))}</span>'
                '</div>'
            )

        prop_cols.append(
            f'<section class="col" style="--acc:{esc(accent)};--acc-soft:{esc(soft)};--acc-bdr:{esc(bdr)}">'
            '<div class="col-head is-prop">'
            '<div class="col-title-row">'
            f'<a class="prop-link" href="{esc(prop["url"])}" target="_blank" rel="noopener"><h2>{esc(prop["name"])}</h2>{ICO["ext"]}</a>'
            f'<span class="fresh-chip">{esc(lv.get("feed_age", "—"))}</span>'
            '</div>'
            f'<div class="col-sub">{esc(prop["domain"])} · {esc(lv.get("health_pill") or f"{lv.get("feed_24h", 0)} posts / 24h")}</div>'
            '</div>'
            '<div class="col-body">'
            # Analytics mini-grid at top
            '<div class="kpi-box">'
            '<div class="kpi-grid">'
            f'<div class="kpi"><div class="kpi-v">{lv.get("visitors_7d", 0):,}</div><div class="kpi-k">7d Visits</div></div>'
            f'<div class="kpi"><div class="kpi-v">{lv.get("bounce_7d", 0):.0f}%</div><div class="kpi-k">Bounce</div></div>'
            f'<div class="kpi"><div class="kpi-v">{fmt_dur(lv.get("avg_dur_7d", 0))}</div><div class="kpi-k">Avg Dur</div></div>'
            f'<div class="kpi"><div class="kpi-v">{lv.get("returning_pct_7d", 0):.1f}%</div><div class="kpi-k">Returning</div></div>'
            '</div>'
            f'<div class="kpi-foot"><span>{esc(lv.get("ai_hn_label") or "Direct")}</span><span>{lv.get("outbound_7d", 0)} clicks · <a href="{esc(prop["url"])}/analytics" target="_blank" rel="noopener">Stats</a></span></div>'
            '</div>'
            # Agents
            f'<div class="sec-lbl">{ICO["bot"]}<span>Recurring Agents ({len(prop.get("agents") or [])})</span></div>'
            f'<div class="stack">{"".join(agent_rows)}</div>'
            # Updates
            f'<div class="sec-lbl">{ICO["activity"]}<span>Recent Done</span></div>'
            f'<div class="u-list">{"".join(upd_rows)}</div>'
            '</div>'
            '</section>'
        )

    app_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>news.fyi Network — Mission Control</title>
<style>
  :root {{
    --bg: #f6f5f1;
    --surface: #ffffff;
    --ink: #141418;
    --muted: #66645e;
    --border: #e5e2da;
    --radius: 10px;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 14px;
    background: var(--bg);
    color: var(--ink);
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 13px;
    line-height: 1.4;
  }}
  .top-bar {{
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
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .brand h1 {{
    margin: 0;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .updated {{
    font-size: 11.5px;
    color: var(--muted);
  }}
  .rollup {{
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    font-size: 12px;
  }}
  .rollup-item strong {{
    font-weight: 700;
    color: var(--ink);
    font-size: 13.5px;
  }}
  .rollup-item span {{
    color: var(--muted);
    margin-left: 3px;
  }}
  .global-wrap {{
    margin-bottom: 14px;
  }}
  .bar-lbl {{
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin: 0 0 6px 2px;
  }}
  .global-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 8px;
  }}
  .g-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 9px 11px;
  }}
  .g-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }}
  .g-name {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-weight: 650;
    font-size: 12.5px;
  }}
  .g-desc {{
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 6px;
  }}
  .g-meta {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .meta-note {{
    font-size: 11px;
    color: var(--muted);
    line-height: 1.35;
  }}
  .board {{
    display: grid;
    grid-template-columns: repeat({1 + len(state.get("properties") or [])}, minmax(248px, 1fr));
    gap: 10px;
    overflow-x: auto;
    padding-bottom: 6px;
    align-items: start;
  }}
  .col {{
    background: #efede7;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .col-blockers {{
    background: #fdf6ec;
    border-color: #f3d4a0;
  }}
  .col-head {{
    padding: 10px 11px 8px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
  }}
  .col-head.is-prop {{
    border-top: 3px solid var(--acc);
  }}
  .col-blockers .col-head {{
    border-top: 3px solid #d97706;
    background: #fffbeb;
    border-bottom-color: #f3d4a0;
  }}
  .col-title-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }}
  .col-title-row h2 {{
    margin: 0;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }}
  .prop-link {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    color: var(--ink);
    text-decoration: none;
  }}
  .prop-link:hover {{ color: var(--acc); }}
  .col-ico.is-amber {{ color: #b45309; display: inline-flex; }}
  .cnt-badge.is-amber {{
    background: #fef3c7;
    color: #92400e;
    border: 1px solid #fcd34d;
    border-radius: 999px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
    margin-left: auto;
  }}
  .col-sub {{
    font-size: 11px;
    color: var(--muted);
    margin-top: 3px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .fresh-chip {{
    font-size: 11px;
    font-weight: 600;
    padding: 1px 6px;
    border-radius: 999px;
    background: var(--acc-soft);
    color: var(--acc);
    border: 1px solid var(--acc-bdr);
    white-space: nowrap;
  }}
  .col-body {{
    padding: 9px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .kpi-box {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6px;
  }}
  .kpi {{
    background: #faf9f6;
    border-radius: 6px;
    padding: 5px 7px;
  }}
  .kpi-v {{
    font-size: 14px;
    font-weight: 700;
    color: var(--ink);
    line-height: 1.2;
  }}
  .kpi-k {{
    font-size: 10.5px;
    color: var(--muted);
  }}
  .kpi-foot {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-top: 6px;
    padding-top: 5px;
    border-top: 1px solid #f0eee8;
    font-size: 11px;
    color: var(--muted);
  }}
  .kpi-foot a {{
    color: var(--acc);
    font-weight: 600;
    text-decoration: none;
  }}
  .sec-lbl {{
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin: 2px 0 -2px 2px;
  }}
  .stack {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .a-card, .b-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 9px;
  }}
  .b-card {{
    border-left: 3px solid #d97706;
  }}
  .b-card.is-high {{
    border-left-color: #dc2626;
  }}
  .b-card.is-low {{
    border-left-color: #9ca3af;
  }}
  .b-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 4px;
  }}
  .site-tag {{
    font-size: 10.5px;
    font-weight: 700;
    background: #fef3c7;
    color: #92400e;
    padding: 1px 6px;
    border-radius: 5px;
  }}
  .b-date {{
    font-size: 10.5px;
    color: var(--muted);
  }}
  .b-title {{
    font-weight: 700;
    font-size: 12.5px;
    margin-bottom: 3px;
  }}
  .b-action {{
    font-size: 11.5px;
    color: var(--muted);
  }}
  .a-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-bottom: 3px;
  }}
  .a-name {{
    font-weight: 650;
    font-size: 12px;
  }}
  .a-purpose {{
    font-size: 11.5px;
    color: var(--muted);
    margin-bottom: 5px;
  }}
  .a-meta {{
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }}
  .meta-chip {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    color: var(--muted);
    background: #f5f4ef;
    padding: 1px 6px;
    border-radius: 5px;
  }}
  .pill {{
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .pill.is-on {{ background: #dcfce7; color: #166534; }}
  .pill.is-off {{ background: #fee2e2; color: #991b1b; }}
  .pill.is-warn {{ background: #fef3c7; color: #92400e; }}
  .u-list {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 4px 8px;
  }}
  .u-row {{
    display: flex;
    gap: 7px;
    padding: 5px 0;
    border-bottom: 1px solid #f0eee8;
    font-size: 11.5px;
  }}
  .u-row:last-child {{ border-bottom: none; }}
  .u-date {{
    font-weight: 700;
    color: var(--muted);
    font-size: 10.5px;
    flex-shrink: 0;
    padding-top: 1px;
  }}
  .u-txt {{ color: var(--ink); }}
  .empty-ok {{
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
  }}
</style>
</head>
<body>
  <header class="top-bar">
    <div class="brand">
      {ICO["layers"]}
      <div>
        <h1>news.fyi Network — Mission Control</h1>
        <div class="updated">Live snapshot · {esc(now_utc)} (click Expand above for full Trello view)</div>
      </div>
    </div>
    <div class="rollup">
      <div class="rollup-item"><strong>{tot["sites_live"]}/{tot["sites_total"]}</strong><span>sites live</span></div>
      <div class="rollup-item"><strong>{tot["visitors_7d"]:,}</strong><span>7d visits</span></div>
      <div class="rollup-item"><strong>{tot["pageviews_7d"]:,}</strong><span>7d views</span></div>
      <div class="rollup-item"><strong>{tot["outbound_7d"]:,}</strong><span>7d clicks</span></div>
      <div class="rollup-item"><strong>{tot["returning_7d"]:,}</strong><span>returning</span></div>
      <div class="rollup-item"><strong>{tot["blockers_count"]}</strong><span>blockers</span></div>
    </div>
  </header>

  <section class="global-wrap">
    <div class="bar-lbl">{ICO["globe"]}<span>Global Agents (All Properties)</span></div>
    <div class="global-grid">{"".join(global_cards)}</div>
  </section>

  <main class="board">
    {blockers_col}
    {"".join(prop_cols)}
  </main>
</body>
</html>"""

    return f"""# news.fyi Network — Mission Control

> Click **Expand** on the board below for full-screen Trello view. Updated automatically by Antigravity agents (`{now_utc}`).

```sdoc-app
{app_html}
```

---

### How Agents Update This Board (1 Command, Max 12 Words)

```bash
# Refresh live 4-site analytics + health + sidecar statuses & push to SmallDocs Cloud
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --sync

# Log a concise update (auto-capped to 14 words, max 4 per column) & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \\
  --log-update <trader-news|venture-news|ml-news|f1-news|global> \\
  --agent "<Agent Name>" --text "<Short 1-line summary>" --sync

# Add or clear a user blocker & push
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py \\
  --add-blocker "<id>" --site "<Site>" --title "<Short title>" --action "<1-line unblock>" --sync
python3 /Users/mac/code/sharc/scripts/update_network_dashboard.py --resolve-blocker "<id>" --sync
```
"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Update news.fyi Network Mission Control dashboard")
    ap.add_argument("--log-update", help="Property id (trader-news, venture-news, ml-news, f1-news) or global agent id")
    ap.add_argument("--agent", default="Agent", help="Short agent label for update")
    ap.add_argument("--text", help="Short 1-line update (<= 14 words)")
    ap.add_argument("--add-blocker", help="Blocker id to add/update")
    ap.add_argument("--site", default="Global", help="Site name for blocker")
    ap.add_argument("--severity", default="medium", choices=["high", "medium", "low"])
    ap.add_argument("--title", help="Blocker short title")
    ap.add_argument("--action", help="1-line action for user")
    ap.add_argument("--resolve-blocker", help="Blocker id to remove")
    ap.add_argument("--mark-reviewed", help="Mark a traction page reviewed (format: <site-id>:<path>)")
    ap.add_argument("--list-pending-notes", action="store_true", help="Print pending founder notes per agent as JSON and exit")
    ap.add_argument("--apply-note", help="Mark an agent note applied by note ID")
    ap.add_argument("--note", default="Reviewed", help="Short note for --mark-reviewed or --apply-note")
    ap.add_argument("--sync", action="store_true", help="Fetch live 4-site stats, regenerate MD, and push to SmallDocs Cloud")
    ap.add_argument("--open", dest="open_browser", action="store_true", help="Open in browser on sdoc save (default: headless --no-open)")
    ap.add_argument("--reason", default="", help="SmallDocs Cloud edit reason")
    args = ap.parse_args()

    lock_path = ROOT / "docs" / ".network-dashboard.lock"
    with open(lock_path, "w") as lock_f:
        fcntl.flock(lock_f, fcntl.LOCK_EX)
        _run_update(args)


def _run_update(args: argparse.Namespace) -> None:
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    today_iso = datetime.date.today().isoformat()
    reason_parts = []

    if args.log_update and args.text:
        short_txt = trim_brief(args.text, max_words=14)
        matched = False
        for prop in state.get("properties") or []:
            if prop["id"] == args.log_update:
                upds = prop.setdefault("updates", [])
                upds.insert(0, {"date": today_iso, "agent": args.agent, "text": short_txt})
                prop["updates"] = upds[:MAX_UPDATES_PER_PROP]
                matched = True
                reason_parts.append(f"{prop['name']}: {short_txt}")
                break
        if not matched:
            for ga in state.get("global_agents") or []:
                if ga["id"] == args.log_update or args.log_update == "global":
                    ga["last_run"] = today_iso
                    ga["last_note"] = short_txt
                    matched = True
                    reason_parts.append(f"Global ({ga['name']}): {short_txt}")
                    break
        if not matched:
            raise SystemExit(f"Unknown property/global id: {args.log_update}")

    if args.add_blocker:
        if not args.title or not args.action:
            raise SystemExit("--add-blocker requires --title and --action")
        blockers = [b for b in (state.get("blockers") or []) if b.get("id") != args.add_blocker]
        blockers.insert(0, {
            "id": args.add_blocker,
            "site": args.site,
            "severity": args.severity,
            "title": trim_brief(args.title, 8),
            "action": trim_brief(args.action, 18),
            "created_at": today_iso,
        })
        state["blockers"] = blockers
        reason_parts.append(f"Added blocker {args.add_blocker}")

    if args.resolve_blocker:
        before = len(state.get("blockers") or [])
        state["blockers"] = [b for b in (state.get("blockers") or []) if b.get("id") != args.resolve_blocker]
        if len(state["blockers"]) < before:
            reason_parts.append(f"Resolved blocker {args.resolve_blocker}")

    # Preserve reviewed_pages & agent_notes toggled in the standalone Mission Control web UI
    merged_reviews: dict[str, Any] = dict(state.get("reviewed_pages") or {})
    merged_notes: dict[str, Any] = dict(state.get("agent_notes") or {})
    if STANDALONE_STATE_PATH.is_file():
        try:
            sa = json.loads(STANDALONE_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(sa.get("reviewed_pages"), dict):
                merged_reviews.update(sa["reviewed_pages"])
            if isinstance(sa.get("agent_notes"), dict):
                merged_notes = dict(sa["agent_notes"])
        except Exception:
            pass
    if args.list_pending_notes:
        pend = []
        for aid, nlist in merged_notes.items():
            for n in nlist or []:
                if n.get("status") != "applied":
                    pend.append({"agentId": aid, **n})
        print(json.dumps({"ok": True, "count": len(pend), "notes": pend}, indent=2))
        return
    if args.apply_note:
        for aid, nlist in merged_notes.items():
            for n in nlist or []:
                if n.get("id") == args.apply_note:
                    n["status"] = "applied"
                    n["applied_at"] = today_iso
                    n["applied_note"] = trim_brief(args.note, max_words=14)
                    reason_parts.append(f"Applied note {args.apply_note} ({aid})")
    if args.mark_reviewed and ":" in args.mark_reviewed:
        merged_reviews[args.mark_reviewed.strip()] = {
            "reviewed_at": today_iso,
            "note": trim_brief(args.note, max_words=12),
        }
        reason_parts.append(f"Reviewed {args.mark_reviewed.strip()}")
    state["reviewed_pages"] = merged_reviews
    state["agent_notes"] = merged_notes

    live = collect_live_snapshot(state)
    state["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    serialized = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    STATE_PATH.write_text(serialized, encoding="utf-8")
    if STANDALONE_STATE_PATH.parent.is_dir():
        tmp = STANDALONE_STATE_PATH.with_suffix(".json.tmp")
        tmp.write_text(serialized, encoding="utf-8")
        os.replace(tmp, STANDALONE_STATE_PATH)

    md = render_dashboard_markdown(state, live)
    MD_PATH.write_text(md, encoding="utf-8")
    print(f"Generated {MD_PATH} ({len(md):,} bytes) | totals={live['totals']}")

    if args.sync:
        edit_reason = args.reason or ("; ".join(reason_parts) if reason_parts else f"Refresh live 4-site analytics, agent statuses & blockers ({today_iso})")
        cmd = [
            str(SDOC_BIN),
            str(MD_PATH),
            "--cloud",
            "--account", NEWS_NETWORK_LIBRARY,
            "--json",
            "--reason", edit_reason,
            "+news-network", "+dashboards", "+strategy", "+todo",
        ]
        if not args.open_browser:
            cmd.insert(3, "--no-open")
        proc = subprocess.run(cmd, capture_output=True, text=True)
        print(proc.stdout.strip())
        if proc.returncode != 0:
            print(proc.stderr.strip(), file=sys.stderr)
            sys.exit(proc.returncode)


if __name__ == "__main__":
    main()

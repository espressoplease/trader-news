#!/usr/bin/env python3
"""Bold light-mode 1200x630 PNG OpenGraph social card renderer for Trader News.

Rendered at 2x supersampling (2400x1260 -> 1200x630 LANCZOS) for razor-sharp
logos, sparklines, and typography on X, LinkedIn, Slack, and iMessage.
Uses O(log n) binary-search truncation (guaranteed terminating) + 20-min LRU cache.
"""

from __future__ import annotations

import io
import os
import threading
import time
from collections import OrderedDict
from typing import Any, Optional

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except Exception:
    HAS_PIL = False

S = 2
W, H = 1200 * S, 630 * S
OUT_W, OUT_H = 1200, 630
CACHE_TTL = 1200.0
CACHE_MAX = 128

_CACHE_LOCK = threading.Lock()
_CACHE: "OrderedDict[str, tuple[float, bytes]]" = OrderedDict()

_BOLD_PATHS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_REG_PATHS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_CACHE: dict[tuple[bool, int], Any] = {}


def _font(size: int, bold: bool = False):
    px = size * S
    key = (bold, px)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = _BOLD_PATHS if bold else _REG_PATHS
    for p in paths:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, px)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                continue
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _text_w(draw, text: str, font) -> int:
    try:
        box = draw.textbbox((0, 0), text, font=font)
        return int(box[2] - box[0])
    except Exception:
        return len(text) * 10 * S


def _truncate(draw, text: str, font, max_w: int) -> str:
    s = (text or "").strip()
    if not s or max_w <= 24 * S:
        return ""
    if _text_w(draw, s, font) <= max_w:
        return s
    ell = "..."
    lo, hi = 0, len(s)
    best = ""
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = s[:mid].rstrip() + ell
        if _text_w(draw, cand, font) <= max_w:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return best or ell


def _wrap(draw, text: str, font, max_w: int, max_lines: int = 2) -> list[str]:
    words = (text or "").split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if _text_w(draw, cand, font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    lines[-1] = _truncate(draw, lines[-1] + " " + w, font, max_w)
                    return lines
            cur = w
    if cur and len(lines) < max_lines:
        lines.append(_truncate(draw, cur, font, max_w))
    return lines


def _cached(key: str, builder) -> Optional[bytes]:
    if not HAS_PIL:
        return None
    now = time.time()
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            _CACHE.move_to_end(key)
            return hit[1]
    data = builder()
    if data:
        with _CACHE_LOCK:
            _CACHE[key] = (now, data)
            _CACHE.move_to_end(key)
            while len(_CACHE) > CACHE_MAX:
                _CACHE.popitem(last=False)
    return data


def _to_png(img: "Image.Image") -> bytes:
    out = img.convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _draw_tn_logo(draw, x: int, y: int, size: int) -> None:
    """Draw Trader News forest-green rounded-square logo with crisp trendline + green dot."""
    rx = int(size * 0.25)
    draw.rounded_rectangle((x, y, x + size, y + size), radius=rx, fill=(29, 92, 56))
    u = size / 24.0
    pts = [
        (x + int(5.0 * u), y + int(16.0 * u)),
        (x + int(9.5 * u), y + int(11.5 * u)),
        (x + int(12.5 * u), y + int(14.5 * u)),
        (x + int(19.0 * u), y + int(8.0 * u)),
    ]
    lw = max(4, int(2.35 * u))
    draw.line(pts, fill=(255, 255, 255), width=lw, joint="curve")
    jr = lw // 2
    for px, py in pts:
        draw.ellipse((px - jr, py - jr, px + jr, py + jr), fill=(255, 255, 255))
    gx, gy = x + int(19.0 * u), y + int(8.0 * u)
    gr = max(4, int(2.3 * u))
    draw.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=(74, 222, 128))


def _light_frame(badge: str, *, accent: tuple[int, int, int] = (29, 92, 56), is_hero: bool = False):
    cream = (246, 246, 239)
    white = (255, 255, 255)
    border = (224, 219, 206)
    brand = (29, 92, 56)
    pill_bg = (236, 248, 241)
    pill_border = (178, 224, 198)

    img = Image.new("RGBA", (W, H), cream + (255,))
    draw = ImageDraw.Draw(img)

    pad = 26 * S
    draw.rounded_rectangle((pad, pad, W - pad, H - pad), radius=26 * S, fill=white, outline=border, width=2 * S)
    draw.rounded_rectangle((pad, pad, W - pad, pad + 26 * S), radius=26 * S, fill=accent)
    draw.rectangle((pad, pad + 14 * S, W - pad, pad + 32 * S), fill=white)

    if badge:
        bf = _font(19 if is_hero else 17, bold=True)
        btxt = _truncate(draw, badge.upper(), bf, 400 * S)
        bw = _text_w(draw, btxt, bf)
        bx1 = W - 64 * S
        bx0 = bx1 - bw - 36 * S
        by0 = (74 if is_hero else 66) * S
        by1 = by0 + (44 if is_hero else 38) * S
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=22 * S, fill=pill_bg, outline=pill_border, width=2 * S)
        draw.text((bx0 + 18 * S, by0 + (10 if is_hero else 8) * S), btxt, font=bf, fill=brand)

    fy = H - 96 * S
    draw.line((64 * S, fy, W - 64 * S, fy), fill=(235, 231, 222), width=2 * S)
    draw.text((64 * S, fy + 16 * S), "tradernews.fyi", font=_font(26, bold=True), fill=brand)
    rf = _font(21, bold=False)
    rtxt = "Free · Updated daily · 14 global equity markets"
    rw = _text_w(draw, rtxt, rf)
    draw.text((W - 64 * S - rw, fy + 20 * S), rtxt, font=rf, fill=(104, 100, 90))

    return img, draw


def _draw_sparkline(img: "Image.Image", box: tuple[int, int, int, int], closes: list[float], positive: bool) -> None:
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(img)
    bg = (244, 250, 246) if positive else (253, 245, 245)
    bd = (198, 230, 211) if positive else (243, 206, 206)
    draw.rounded_rectangle(box, radius=18 * S, fill=bg, outline=bd, width=2 * S)
    if not closes or len(closes) < 2:
        draw.text((x0 + 36 * S, (y0 + y1) // 2 - 14 * S), "Live chart", font=_font(22), fill=(120, 120, 114))
        return
    mn, mx = min(closes), max(closes)
    span = (mx - mn) or 1.0
    pad_x, pad_y = 22 * S, 24 * S
    cw = (x1 - x0) - 2 * pad_x
    ch = (y1 - y0) - 2 * pad_y
    pts = []
    n = len(closes)
    for i, val in enumerate(closes):
        px = x0 + pad_x + int(cw * (i / max(n - 1, 1)))
        py = y0 + pad_y + int(ch * (1.0 - (val - mn) / span))
        pts.append((px, py))

    # Subtle shaded fill under sparkline
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    fill_col = (22, 163, 74, 34) if positive else (220, 38, 38, 34)
    poly = pts + [(pts[-1][0], y1 - 8 * S), (pts[0][0], y1 - 8 * S)]
    od.polygon(poly, fill=fill_col)
    img.alpha_composite(overlay)

    draw = ImageDraw.Draw(img)
    line_col = (21, 128, 61) if positive else (220, 38, 38)
    draw.line(pts, fill=line_col, width=4 * S, joint="curve")
    lx, ly = pts[-1]
    r = 7 * S
    draw.ellipse((lx - r, ly - r, lx + r, ly + r), fill=line_col, outline=(255, 255, 255), width=2 * S)


def render_instrument_card(
    cache_key: str,
    *,
    badge: str,
    symbol: str,
    name: str,
    price_text: str,
    pct_text: str,
    positive: bool,
    closes: list[float],
    stats: list[tuple[str, str]],
) -> Optional[bytes]:
    def _build() -> bytes:
        accent = (22, 163, 74) if positive else (220, 38, 38)
        img, draw = _light_frame(badge, accent=accent, is_hero=False)
        ink = (20, 20, 19)

        _draw_tn_logo(draw, 64 * S, 60 * S, 54 * S)
        draw.text((132 * S, 68 * S), "Trader News", font=_font(32, bold=True), fill=ink)

        # Left hero column
        sym_f = _font(68 if len(symbol) <= 7 else 52, bold=True)
        draw.text((64 * S, 140 * S), _truncate(draw, symbol, sym_f, 540 * S), font=sym_f, fill=ink)

        nf = _font(28, bold=False)
        ny = 224 * S
        for ln in _wrap(draw, name, nf, 540 * S, max_lines=2):
            draw.text((64 * S, ny), ln, font=nf, fill=(84, 80, 72))
            ny += 36 * S

        py = max(ny + 14 * S, 298 * S)
        pf = _font(50, bold=True)
        draw.text((64 * S, py), price_text, font=pf, fill=ink)
        pw = _text_w(draw, price_text, pf)

        pct_f = _font(28, bold=True)
        pct_col = (21, 128, 61) if positive else (185, 28, 28)
        pill_bg = (220, 252, 231) if positive else (254, 226, 226)
        pct_w = _text_w(draw, pct_text, pct_f) + 28 * S
        px = 64 * S + pw + 18 * S
        if px + pct_w < 630 * S:
            draw.rounded_rectangle((px, py + 8 * S, px + pct_w, py + 52 * S), radius=12 * S, fill=pill_bg)
            draw.text((px + 14 * S, py + 13 * S), pct_text, font=pct_f, fill=pct_col)

        # Right live light-mode sparkline
        _draw_sparkline(img, (648 * S, 146 * S, W - 64 * S, 368 * S), closes, positive)

        # Stat strip
        draw = ImageDraw.Draw(img)
        n = min(len(stats), 4)
        if n > 0:
            gap = 18 * S
            tile_w = (W - 128 * S - gap * (n - 1)) // n
            ty0, ty1 = 396 * S, 502 * S
            for i, (lbl, val) in enumerate(stats[:n]):
                x0 = 64 * S + i * (tile_w + gap)
                x1 = x0 + tile_w
                draw.rounded_rectangle((x0, ty0, x1, ty1), radius=14 * S, fill=(248, 247, 242), outline=(228, 223, 212), width=2 * S)
                draw.text((x0 + 20 * S, ty0 + 16 * S), _truncate(draw, lbl.upper(), _font(15, bold=True), tile_w - 40 * S), font=_font(15, bold=True), fill=(104, 100, 90))
                draw.text((x0 + 20 * S, ty0 + 44 * S), _truncate(draw, str(val), _font(30, bold=True), tile_w - 40 * S), font=_font(30, bold=True), fill=ink)

        return _to_png(img)

    return _cached(cache_key, _build)


def render_market_board_card(
    cache_key: str,
    *,
    badge: str,
    title: str,
    subtitle: str,
    tiles: list[tuple[str, str, str, bool]],
) -> Optional[bytes]:
    # Homepage default card gets the extra-bold Hero lockup
    if cache_key.startswith("tn:default:"):
        def _build_hero() -> bytes:
            img, draw = _light_frame("Updated Daily", accent=(29, 92, 56), is_hero=True)
            ink = (20, 20, 19)

            # HUGE logo + HUGE wordmark
            _draw_tn_logo(draw, 64 * S, 68 * S, 114 * S)
            draw.text((202 * S, 80 * S), "Trader News", font=_font(82, bold=True), fill=ink)

            # Big bold 2-line explainer
            explainer = "Daily updates on global markets, live indexes, stock news, and macro essays."
            ef = _font(42, bold=True)
            ey = 216 * S
            for ln in _wrap(draw, explainer, ef, W - 128 * S, max_lines=2):
                draw.text((64 * S, ey), ln, font=ef, fill=(38, 42, 54))
                ey += 56 * S

            # 3 big live market index tiles across the bottom
            shown = tiles[:3] if tiles else [("S&P 500", "Live", "US", True), ("FTSE 100", "Live", "UK", True), ("Nikkei 225", "Live", "Asia", True)]
            gap = 22 * S
            n = len(shown)
            tile_w = (W - 128 * S - gap * (n - 1)) // n
            ty0, ty1 = 368 * S, 502 * S
            for i, (lbl, val, pct, pos) in enumerate(shown):
                x0 = 64 * S + i * (tile_w + gap)
                x1 = x0 + tile_w
                bg = (238, 249, 242) if pos else (254, 242, 242)
                bd = (182, 227, 200) if pos else (245, 198, 198)
                pct_col = (21, 128, 61) if pos else (185, 28, 28)
                draw.rounded_rectangle((x0, ty0, x1, ty1), radius=18 * S, fill=bg, outline=bd, width=2 * S)
                draw.text((x0 + 24 * S, ty0 + 18 * S), _truncate(draw, lbl, _font(22, bold=True), tile_w - 48 * S), font=_font(22, bold=True), fill=(68, 72, 68))
                draw.text((x0 + 24 * S, ty0 + 54 * S), _truncate(draw, val, _font(36, bold=True), tile_w - 140 * S), font=_font(36, bold=True), fill=ink)
                pf = _font(28, bold=True)
                pw = _text_w(draw, pct, pf)
                draw.text((x1 - 24 * S - pw, ty0 + 60 * S), pct, font=pf, fill=pct_col)

            return _to_png(img)

        return _cached(cache_key, _build_hero)

    def _build() -> bytes:
        img, draw = _light_frame(badge, accent=(29, 92, 56), is_hero=False)
        ink = (20, 20, 19)

        _draw_tn_logo(draw, 64 * S, 60 * S, 54 * S)
        draw.text((132 * S, 68 * S), "Trader News", font=_font(32, bold=True), fill=ink)

        draw.text((64 * S, 136 * S), _truncate(draw, title, _font(50, bold=True), W - 128 * S), font=_font(50, bold=True), fill=ink)
        if subtitle:
            draw.text((64 * S, 200 * S), _truncate(draw, subtitle, _font(24), W - 128 * S), font=_font(24), fill=(84, 80, 72))

        cols, rows = 3, 2
        gap_x, gap_y = 18 * S, 16 * S
        grid_x, grid_y = 64 * S, 254 * S
        tile_w = (W - 128 * S - gap_x * (cols - 1)) // cols
        tile_h = 112 * S
        for idx, (lbl, val, pct, pos) in enumerate(tiles[: cols * rows]):
            r, c = idx // cols, idx % cols
            x0 = grid_x + c * (tile_w + gap_x)
            y0 = grid_y + r * (tile_h + gap_y)
            bg = (242, 250, 245) if pos else (254, 244, 244)
            bd = (188, 228, 204) if pos else (244, 202, 202)
            pct_col = (21, 128, 61) if pos else (185, 28, 28)
            draw.rounded_rectangle((x0, y0, x0 + tile_w, y0 + tile_h), radius=14 * S, fill=bg, outline=bd, width=2 * S)
            draw.text((x0 + 18 * S, y0 + 14 * S), _truncate(draw, lbl, _font(20, bold=True), tile_w - 36 * S), font=_font(20, bold=True), fill=(68, 72, 68))
            draw.text((x0 + 18 * S, y0 + 52 * S), _truncate(draw, val, _font(28, bold=True), tile_w - 120 * S), font=_font(28, bold=True), fill=ink)
            pf = _font(23, bold=True)
            pw = _text_w(draw, pct, pf)
            draw.text((x0 + tile_w - 18 * S - pw, y0 + 56 * S), pct, font=pf, fill=pct_col)

        return _to_png(img)

    return _cached(cache_key, _build)

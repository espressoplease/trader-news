#!/usr/bin/env python3
"""Dynamic 1200x630 PNG OpenGraph social card renderer for Trader News.

Uses Pillow (PIL) with system TrueType fonts, live sparkline rendering, and a
thread-safe 20-minute TTL in-memory LRU cache.
"""

from __future__ import annotations

import io
import math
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

W, H = 1200, 630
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
    key = (bold, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    paths = _BOLD_PATHS if bold else _REG_PATHS
    for p in paths:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, size)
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
        return len(text) * 10


def _truncate(draw, text: str, font, max_w: int) -> str:
    raw = (text or "").strip()
    if not raw or _text_w(draw, raw, font) <= max_w:
        return raw
    lo, hi = 1, len(raw)
    best = raw[:1] + "..."
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = raw[:mid].rstrip(" .,;:-") + "..."
        if _text_w(draw, cand, font) <= max_w:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _wrap(draw, text: str, font, max_w: int, max_lines: int = 2) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if _text_w(draw, cand, font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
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
    with _CACHE_LOCK:
        _CACHE[key] = (now, data)
        _CACHE.move_to_end(key)
        while len(_CACHE) > CACHE_MAX:
            _CACHE.popitem(last=False)
    return data


def _draw_base_canvas(badge_right: str = "", accent: tuple[int, int, int] = (29, 138, 78)):
    img = Image.new("RGBA", (W, H), (10, 16, 14, 255))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((32, 32, W - 32, H - 32), radius=24, fill=(16, 24, 21, 255), outline=(36, 56, 48, 255), width=2)
    draw.rounded_rectangle((32, 32, W - 32, 42), radius=6, fill=(*accent, 255))

    # Top-left brand mark + Trader News wordmark
    bx, by = 72, 74
    draw.rounded_rectangle((bx, by, bx + 44, by + 44), radius=11, fill=(29, 92, 56, 255))
    draw.line([(bx + 9, by + 30), (bx + 18, by + 21), (bx + 24, by + 26), (bx + 35, by + 13)], fill=(255, 255, 255, 255), width=4)
    draw.ellipse((bx + 31, by + 9, bx + 39, by + 17), fill=(74, 222, 128, 255))
    draw.text((bx + 58, by + 7), "TRADER NEWS", font=_font(24, bold=True), fill=(241, 245, 244, 255))

    if badge_right:
        bf = _font(18, bold=True)
        bt = badge_right.upper()
        bw = _text_w(draw, bt, bf) + 32
        rx = W - 72 - bw
        draw.rounded_rectangle((rx, by + 4, rx + bw, by + 40), radius=18, fill=(24, 40, 34, 255), outline=(*accent, 255), width=1)
        draw.text((rx + 16, by + 11), bt, font=bf, fill=(167, 243, 208, 255))

    draw.line([(72, H - 96), (W - 72, H - 96)], fill=(31, 46, 40, 255), width=2)
    draw.text((72, H - 76), "tradernews.fyi", font=_font(22, bold=True), fill=(74, 222, 128, 255))
    rt = "14 Global Equity Indexes · Live Quotes & News"
    draw.text((W - 72 - _text_w(draw, rt, _font(20)), H - 75), rt, font=_font(20), fill=(148, 168, 160, 255))
    return img, draw


def _draw_sparkline(img, box: tuple[int, int, int, int], closes: list[float], positive: bool):
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(box, radius=18, fill=(21, 32, 28, 255), outline=(38, 58, 50, 255), width=1)
    pts = [float(c) for c in (closes or []) if isinstance(c, (int, float)) and math.isfinite(c)]
    if len(pts) < 2:
        draw.text((x0 + 30, (y0 + y1) // 2 - 12), "Live price history", font=_font(20), fill=(120, 145, 135, 255))
        return
    lo, hi = min(pts), max(pts)
    span = hi - lo or max(abs(hi) * 0.01, 1.0)
    pad_x, pad_y = 22, 26
    w_in = (x1 - x0) - pad_x * 2
    h_in = (y1 - y0) - pad_y * 2
    coords = [
        (x0 + pad_x + (i / (len(pts) - 1)) * w_in, y1 - pad_y - ((v - lo) / span) * h_in)
        for i, v in enumerate(pts)
    ]
    stroke = (52, 211, 153, 255) if positive else (248, 113, 113, 255)
    fill = (52, 211, 153, 45) if positive else (248, 113, 113, 45)

    # Translucent area under curve
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    poly = [(coords[0][0], y1 - pad_y + 6)] + coords + [(coords[-1][0], y1 - pad_y + 6)]
    od.polygon(poly, fill=fill)
    img.alpha_composite(overlay)

    draw = ImageDraw.Draw(img)
    draw.line(coords, fill=stroke, width=4, joint="curve")
    lx, ly = coords[-1]
    draw.ellipse((lx - 6, ly - 6, lx + 6, ly + 6), fill=stroke)


def _draw_stat_strip(draw, stats: list[tuple[str, str]], y: int = 418):
    if not stats:
        return
    n = min(len(stats), 3)
    gap = 20
    total_w = W - 144
    box_w = (total_w - gap * (n - 1)) // n
    for i, (k, v) in enumerate(stats[:n]):
        x0 = 72 + i * (box_w + gap)
        x1 = x0 + box_w
        draw.rounded_rectangle((x0, y, x1, y + 92), radius=14, fill=(22, 34, 29, 255), outline=(40, 62, 53, 255), width=1)
        draw.text((x0 + 20, y + 14), k.upper(), font=_font(15, bold=True), fill=(148, 168, 160, 255))
        vf = _font(27, bold=True)
        val = _truncate(draw, v or "—", vf, box_w - 40)
        draw.text((x0 + 20, y + 42), val, font=vf, fill=(248, 250, 249, 255))


def _to_png(img) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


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
        accent = (34, 197, 94) if positive else (239, 68, 68)
        img, draw = _draw_base_canvas(badge, accent=accent)

        # Left hero column
        sym_f = _font(64 if len(symbol) <= 7 else 50, bold=True)
        draw.text((72, 148), symbol, font=sym_f, fill=(255, 255, 255, 255))

        nf = _font(28)
        name_lines = _wrap(draw, name, nf, 560, max_lines=2)
        ny = 228
        for line in name_lines:
            draw.text((72, ny), line, font=nf, fill=(195, 212, 205, 255))
            ny += 34

        py = max(ny + 14, 304)
        pf = _font(48, bold=True)
        draw.text((72, py), price_text, font=pf, fill=(255, 255, 255, 255))
        pw = _text_w(draw, price_text, pf)

        pct_f = _font(28, bold=True)
        pct_col = (74, 222, 128, 255) if positive else (248, 113, 113, 255)
        pill_bg = (20, 62, 42, 255) if positive else (72, 24, 28, 255)
        pct_w = _text_w(draw, pct_text, pct_f) + 28
        px = 72 + pw + 20
        if px + pct_w < 640:
            draw.rounded_rectangle((px, py + 8, px + pct_w, py + 50), radius=12, fill=pill_bg)
            draw.text((px + 14, py + 13), pct_text, font=pct_f, fill=pct_col)

        # Right live sparkline chart
        _draw_sparkline(img, (660, 152, W - 72, 388), closes, positive)
        _draw_stat_strip(draw, stats, y=418)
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
    def _build() -> bytes:
        img, draw = _draw_base_canvas(badge, accent=(34, 197, 94))
        draw.text((72, 146), title, font=_font(52, bold=True), fill=(255, 255, 255, 255))
        if subtitle:
            draw.text((72, 212), subtitle[:90], font=_font(24), fill=(186, 204, 196, 255))

        # 3x2 grid of live global index/screener tiles
        cols, rows = 3, 2
        gap_x, gap_y = 20, 18
        grid_x, grid_y = 72, 268
        tile_w = (W - 144 - gap_x * (cols - 1)) // cols
        tile_h = 110
        for idx, (lbl, val, pct, pos) in enumerate(tiles[: cols * rows]):
            r = idx // cols
            c = idx % cols
            x0 = grid_x + c * (tile_w + gap_x)
            y0 = grid_y + r * (tile_h + gap_y)
            border = (34, 120, 74, 255) if pos else (120, 44, 48, 255)
            draw.rounded_rectangle((x0, y0, x0 + tile_w, y0 + tile_h), radius=14, fill=(22, 34, 29, 255), outline=border, width=2)
            draw.text((x0 + 18, y0 + 14), lbl[:22], font=_font(20, bold=True), fill=(220, 232, 226, 255))
            draw.text((x0 + 18, y0 + 52), val[:18], font=_font(28, bold=True), fill=(255, 255, 255, 255))
            pct_col = (74, 222, 128, 255) if pos else (248, 113, 113, 255)
            pw = _text_w(draw, pct, _font(22, bold=True))
            draw.text((x0 + tile_w - 18 - pw, y0 + 56), pct, font=_font(22, bold=True), fill=pct_col)

        return _to_png(img)

    return _cached(cache_key, _build)

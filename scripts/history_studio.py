"""Animated maps & historical timelines for طيف (Taif).

Two presentation formats built on the studio's renderer:

* ``render_animated_map`` — an illustrated map (parchment / midnight) with a
  route that draws itself, pulsing location markers, a moving traveller and
  Arabic labels.  Perfect for "the journey of..." historical explainers.

* ``render_historical_timeline`` — a horizontal time axis that fills over time
  with dated event cards appearing one after another.

Both return a report dict and write a ready-to-use MP4 via
``video_kit.FFmpegVideoWriter``.  Everything is procedural (no image assets).
"""

from __future__ import annotations

import math
import os
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from video_kit import (
    FFmpegVideoWriter,
    THEMES,
    clamp01,
    ease_in_out_cubic,
    ease_out_cubic,
    load_font,
    rtl_kwargs,
    rtl_text,
)


MAP_THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "parchment": {
        "bg_top": (34, 26, 18), "bg_bot": (62, 46, 28),
        "land": (96, 74, 44), "land_edge": (150, 118, 70),
        "sea": (54, 78, 92), "ink": (244, 224, 178),
        "accent": (212, 148, 42), "accent2": (150, 60, 40),
        "muted": (214, 190, 140),
    },
    "midnight": {
        "bg_top": (8, 12, 26), "bg_bot": (18, 26, 48),
        "land": (26, 38, 64), "land_edge": (60, 84, 120),
        "sea": (14, 30, 54), "ink": (236, 242, 255),
        "accent": (56, 189, 248), "accent2": (251, 191, 36),
        "muted": (180, 196, 226),
    },
}


def _font(size: int, key: str = "kufi_bold") -> ImageFont.FreeTypeFont:
    try:
        return load_font(key, size)
    except Exception:
        try:
            return load_font("sans_ar_bold", size)
        except Exception:
            return ImageFont.load_default()


def _px(pt: Sequence[float], w: int, h: int) -> Tuple[int, int]:
    """Accept either pixel coordinates or relative (0..1) coordinates."""
    x, y = float(pt[0]), float(pt[1])
    if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
        return int(x * w), int(y * h)
    return int(x), int(y)


def _polyline_point(points: Sequence[Tuple[int, int]], t: float) -> Tuple[int, int]:
    """Point at normalised distance ``t`` along a polyline."""
    if not points:
        return (0, 0)
    if len(points) == 1:
        return points[0]
    segs = []
    total = 0.0
    for i in range(len(points) - 1):
        d = math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
        segs.append(d)
        total += d
    if total <= 1e-6:
        return points[0]
    target = t * total
    acc = 0.0
    for i, d in enumerate(segs):
        if acc + d >= target:
            f = (target - acc) / max(1e-6, d)
            return (int(points[i][0] + (points[i + 1][0] - points[i][0]) * f),
                    int(points[i][1] + (points[i + 1][1] - points[i][1]) * f))
        acc += d
    return points[-1]


def _polyline_prefix(points: Sequence[Tuple[int, int]], t: float) -> List[Tuple[int, int]]:
    if not points:
        return []
    out = [points[0]]
    total = sum(math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
                for i in range(len(points) - 1))
    if total <= 1e-6:
        return out
    target = t * total
    acc = 0.0
    for i in range(len(points) - 1):
        d = math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
        if acc + d >= target:
            f = (target - acc) / max(1e-6, d)
            out.append((points[i][0] + (points[i + 1][0] - points[i][0]) * f,
                        points[i][1] + (points[i + 1][1] - points[i][1]) * f))
            break
        acc += d
        out.append(points[i + 1])
    return out


def _map_backdrop(width: int, height: int, theme: str, seed: int = 3) -> Image.Image:
    pal = MAP_THEMES.get(theme, MAP_THEMES["parchment"])
    top = np.array(pal["bg_top"], dtype=np.float32)
    bot = np.array(pal["bg_bot"], dtype=np.float32)
    grad = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    arr = (top[None, None, :] * (1 - grad) + bot[None, None, :] * grad)
    arr = np.repeat(arr, width, axis=1).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(seed)

    # sea / land bands with soft coastlines
    sea = tuple(pal["sea"]) + (150,)
    land = tuple(pal["land"]) + (130,)
    edge = tuple(pal["land_edge"]) + (120,)
    horizon = int(height * 0.62)
    pts = [(0, height)]
    x = 0
    while x <= width:
        pts.append((x, horizon + int(26 * math.sin(x * 0.011 + seed) + 14 * math.sin(x * 0.031))))
        x += max(40, width // 12)
    pts.append((width, height))
    draw.polygon(pts, fill=land)
    pts_sea = [(0, height)] + [(x, horizon + 40 + int(20 * math.sin(x * 0.013 + 2)))
                               for x in range(0, width + 1, max(40, width // 12))] + [(width, height)]
    draw.polygon(pts_sea, fill=sea)
    draw.line(pts_sea[1:-1], fill=edge, width=3)

    # faint map grid
    grid = tuple(pal["muted"]) + (26,)
    for gx in range(0, width, max(60, width // 10)):
        draw.line((gx, 0, gx, height), fill=grid, width=1)
    for gy in range(0, height, max(60, height // 14)):
        draw.line((0, gy, width, gy), fill=grid, width=1)

    # ornamental border
    border = tuple(pal["accent"]) + (150,)
    draw.rounded_rectangle((22, 22, width - 22, height - 22), radius=26,
                           outline=border, width=4)
    draw.rounded_rectangle((34, 34, width - 34, height - 34), radius=20,
                           outline=tuple(pal["accent2"]) + (90,), width=2)
    # corner rosettes
    for (cx, cy) in ((22, 22), (width - 22, 22), (22, height - 22), (width - 22, height - 22)):
        draw.ellipse((cx - 12, cy - 12, cx + 12, cy + 12),
                     outline=border, width=3)
    return img


def _draw_marker(draw: ImageDraw.ImageDraw, center: Tuple[int, int], color,
                 pulse: float, label: str, font, ink, sub: Optional[str] = None,
                 f_sub=None) -> None:
    cx, cy = center
    r = 10 + 8 * pulse
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color + (220,), width=4)
    if pulse > 0.05:
        pr = int(r + 10 + 14 * pulse)
        draw.ellipse((cx - pr, cy - pr, cx + pr, cy + pr), outline=color + (int(90 * pulse),), width=3)
    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=color + (255,))
    if label:
        rtl = rtl_text(label)
        bb = draw.textbbox((0, 0), rtl, font=font, **rtl_kwargs())
        tw = bb[2] - bb[0]
        draw.text((cx - tw / 2, cy - r - (bb[3] - bb[1]) - 16), rtl, font=font,
                  fill=ink + (255,))
        if sub and f_sub:
            rtl_s = rtl_text(sub)
            bb2 = draw.textbbox((0, 0), rtl_s, font=f_sub, **rtl_kwargs())
            tw2 = bb2[2] - bb2[0]
            draw.text((cx - tw2 / 2, cy + r + 8), rtl_s, font=f_sub,
                      fill=ink + (200,))


def render_animated_map(
    events: Sequence[Dict],
    out_path: str,
    width: int = 1080,
    height: int = 1920,
    duration: float = 12.0,
    fps: int = 24,
    theme: str = "parchment",
    title: str = "خريطة الرحلة",
    subtitle: Optional[str] = None,
    seed: int = 3,
    with_audio: bool = False,
    audio_path: Optional[str] = None,
    crf: int = 21,
    preset: str = "medium",
) -> Dict[str, object]:
    """Render an animated route map.  ``events`` need name + x,y (relative or px)."""
    pal = MAP_THEMES.get(theme, MAP_THEMES["parchment"])
    base = _map_backdrop(width, height, theme, seed=seed)
    f_title = _font(int(height * 0.052), "kufi_bold")
    f_sub = _font(int(height * 0.026), "naskh_reg")
    f_label = _font(int(height * 0.030), "kufi_bold")
    f_year = _font(int(height * 0.024), "naskh_bold")

    points = []
    for e in events:
        points.append(_px((e.get("x", 0.5), e.get("y", 0.5)), width, height))
    # keep labels inside the frame
    margin = int(width * 0.16)
    points = [(min(max(p[0], margin), width - margin),
               min(max(p[1], int(height * 0.20)), int(height * 0.86))) for p in points]

    n_frames = max(1, int(round(duration * fps)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    writer = FFmpegVideoWriter(out_path, width, height, fps=fps,
                               audio_path=audio_path if (with_audio and audio_path) else None,
                               crf=crf, preset=preset)
    ink = tuple(pal["ink"])
    accent = tuple(pal["accent"])
    accent2 = tuple(pal["accent2"])

    with writer:
        for i in range(n_frames):
            t = i / max(1, n_frames - 1)
            frame = base.copy()
            draw = ImageDraw.Draw(frame, "RGBA")

            # title
            rtl_t = rtl_text(title)
            bb = draw.textbbox((0, 0), rtl_t, font=f_title, **rtl_kwargs())
            draw.text(((width - (bb[2] - bb[0])) / 2, int(height * 0.045)), rtl_t,
                      font=f_title, fill=ink + (255,))
            if subtitle:
                rtl_s = rtl_text(subtitle)
                bb2 = draw.textbbox((0, 0), rtl_s, font=f_sub, **rtl_kwargs())
                draw.text(((width - (bb2[2] - bb2[0])) / 2, int(height * 0.105)), rtl_s,
                          font=f_sub, fill=tuple(pal["muted"]) + (230,))

            # route drawing itself
            route_t = ease_out_cubic(clamp01(t / 0.85))
            prefix = _polyline_prefix(points, route_t)
            if len(prefix) > 1:
                draw.line(prefix, fill=accent + (235,), width=8, joint="curve")
                # dashed centre line
                for k in range(len(prefix) - 1):
                    (x0, y0), (x1, y1) = prefix[k], prefix[k + 1]
                    seg = math.hypot(x1 - x0, y1 - y0)
                    d = 0.0
                    while d < seg:
                        p0 = (x0 + (x1 - x0) * d / seg, y0 + (y1 - y0) * d / seg)
                        d2 = min(d + 14, seg)
                        p1 = (x0 + (x1 - x0) * d2 / seg, y0 + (y1 - y0) * d2 / seg)
                        draw.line((p0, p1), fill=accent2 + (200,), width=3)
                        d += 26

            # markers revealed as the route reaches them
            if len(points) > 1:
                cum = [0.0]
                for k in range(len(points) - 1):
                    cum.append(cum[-1] + math.hypot(points[k + 1][0] - points[k][0],
                                                    points[k + 1][1] - points[k][1]))
                total = cum[-1] or 1.0
                for idx, e in enumerate(events):
                    reveal = clamp01((route_t * total - cum[idx]) / max(1.0, total * 0.12))
                    if reveal <= 0.0:
                        continue
                    pulse = 0.5 + 0.5 * math.sin(i * 0.35 + idx)
                    _draw_marker(draw, points[idx], accent if idx % 2 == 0 else accent2,
                                 pulse * reveal,
                                 str(e.get("name") or e.get("label") or f"موقع {idx + 1}"),
                                 f_label, ink, sub=str(e.get("year") or "") or None,
                                 f_sub=f_year)
            else:
                _draw_marker(draw, points[0], accent, 0.8, str(events[0].get("name", "")),
                             f_label, ink, sub=str(events[0].get("year", "")) or None,
                             f_sub=f_year)

            # traveller dot on the route
            if len(points) > 1 and route_t > 0.01:
                pos = _polyline_point(points, route_t)
                r = 13
                draw.ellipse((pos[0] - r - 6, pos[1] - r - 6, pos[0] + r + 6, pos[1] + r + 6),
                             fill=accent + (90,))
                draw.ellipse((pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r),
                             fill=accent2 + (255,), outline=ink + (255,), width=3)

            # compass rose
            cx, cy = width - int(width * 0.14), int(height * 0.20)
            draw.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), outline=ink + (180,), width=3)
            draw.polygon([(cx, cy - 28), (cx + 8, cy), (cx, cy + 28), (cx - 8, cy)],
                         fill=accent + (230,))
            rtl_n = rtl_text("ش")
            bb = draw.textbbox((0, 0), rtl_n, font=f_sub, **rtl_kwargs())
            draw.text((cx - (bb[2] - bb[0]) / 2, cy - 34 - (bb[3] - bb[1])), rtl_n,
                      font=f_sub, fill=ink + (220,))

            writer.write_image(frame)

    return {
        "path": out_path, "format": "animated_map",
        "duration_sec": round(duration, 2), "frames": n_frames, "fps": fps,
        "markers": len(events), "theme": theme,
    }


def render_historical_timeline(
    events: Sequence[Dict],
    out_path: str,
    width: int = 1080,
    height: int = 1920,
    duration: float = 14.0,
    fps: int = 24,
    theme: str = "midnight",
    title: str = "الخط الزمني",
    subtitle: Optional[str] = None,
    seed: int = 5,
    with_audio: bool = False,
    audio_path: Optional[str] = None,
    crf: int = 21,
    preset: str = "medium",
) -> Dict[str, object]:
    """Render a dated timeline: axis fills, event cards pop in one by one."""
    pal = THEMES.get(theme, THEMES["midnight_tech"])
    top = np.array(pal["bg_top"], dtype=np.float32)
    bot = np.array(pal["bg_bot"], dtype=np.float32)
    grad = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    arr = (top[None, None, :] * (1 - grad) + bot[None, None, :] * grad)
    arr = np.repeat(arr, width, axis=1).astype(np.uint8)
    base = Image.fromarray(arr, "RGB")

    f_title = _font(int(height * 0.055), "kufi_bold")
    f_sub = _font(int(height * 0.027), "naskh_reg")
    f_year = _font(int(height * 0.040), "kufi_bold")
    f_card = _font(int(height * 0.028), "naskh_bold")
    f_desc = _font(int(height * 0.022), "naskh_reg")

    accent = pal["accent"]
    accent2 = pal["accent2"]
    text = pal["text"]
    muted = pal["muted"]

    def _year_num(y) -> Optional[float]:
        if y in (None, ""):
            return None
        m = re.search(r"-?\d+(?:\.\d+)?", str(y))
        return float(m.group()) if m else None

    numeric = [n for n in (_year_num(e.get("year")) for e in events) if n is not None]
    y_min, y_max = (min(numeric), max(numeric)) if numeric else (0.0, 1.0)
    span = (y_max - y_min) or 1.0

    def appear_time(e: Dict, idx: int) -> float:
        n = _year_num(e.get("year"))
        if n is not None:
            return 0.08 + 0.74 * (n - y_min) / span
        return 0.08 + 0.74 * (idx / max(1, len(events) - 1))

    axis_y = int(height * 0.52)
    x0, x1 = int(width * 0.10), int(width * 0.90)
    n_frames = max(1, int(round(duration * fps)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    writer = FFmpegVideoWriter(out_path, width, height, fps=fps,
                               audio_path=audio_path if (with_audio and audio_path) else None,
                               crf=crf, preset=preset)

    with writer:
        for i in range(n_frames):
            t = i / max(1, n_frames - 1)
            frame = base.copy()
            draw = ImageDraw.Draw(frame, "RGBA")

            rtl_t = rtl_text(title)
            bb = draw.textbbox((0, 0), rtl_t, font=f_title, **rtl_kwargs())
            draw.text(((width - (bb[2] - bb[0])) / 2, int(height * 0.05)), rtl_t,
                      font=f_title, fill=text)
            if subtitle:
                rtl_s = rtl_text(subtitle)
                bb2 = draw.textbbox((0, 0), rtl_s, font=f_sub, **rtl_kwargs())
                draw.text(((width - (bb2[2] - bb2[0])) / 2, int(height * 0.115)), rtl_s,
                          font=f_sub, fill=muted)

            fill_x = x0 + (x1 - x0) * ease_out_cubic(clamp01(t / 0.9))
            draw.line((x0, axis_y, x1, axis_y), fill=muted + (70,), width=8)
            draw.line((x0, axis_y, int(fill_x), axis_y), fill=accent + (255,), width=10)

            for idx, e in enumerate(events):
                at = appear_time(e, idx)
                if t < at:
                    continue
                f = ease_out_cubic(clamp01((t - at) / 0.18))
                px = x0 + (x1 - x0) * (idx / max(1, len(events) - 1))
                above = (idx % 2 == 0)
                col = accent if above else accent2
                # node
                r = int(12 * f)
                draw.ellipse((int(px) - r, axis_y - r, int(px) + r, axis_y + r),
                             fill=col, outline=text, width=3)
                # connector
                card_y = int(axis_y - height * 0.16) if above else int(axis_y + height * 0.06)
                draw.line((int(px), axis_y, int(px), card_y), fill=col + (200,), width=4)
                # card
                card_w = int(width * 0.34)
                card_h = int(height * 0.15)
                left = int(min(max(px - card_w / 2, 30), width - card_w - 30))
                top_y = card_y - card_h if above else card_y
                alpha = int(235 * f)
                draw.rounded_rectangle((left, top_y, left + card_w, top_y + card_h),
                                       radius=22, fill=(255, 255, 255, int(20 * f)),
                                       outline=col + (alpha,), width=3)
                year_txt = rtl_text(str(e.get("year") or ""))
                draw.text((left + 18, top_y + 14), year_txt, font=f_year, fill=col)
                name_txt = rtl_text(str(e.get("title") or e.get("name") or ""))
                draw.text((left + 18, top_y + 14 + int(height * 0.045)), name_txt,
                          font=f_card, fill=text)
                desc = str(e.get("desc") or "")
                if desc:
                    rtl_d = rtl_text(desc)
                    max_chars = 34
                    line = rtl_d[:max_chars] + ("…" if len(rtl_d) > max_chars else "")
                    draw.text((left + 18, top_y + 14 + int(height * 0.045) + int(height * 0.038)),
                              line, font=f_desc, fill=muted)

            writer.write_image(frame)

    return {
        "path": out_path, "format": "historical_timeline",
        "duration_sec": round(duration, 2), "frames": n_frames, "fps": fps,
        "events": len(events),
    }

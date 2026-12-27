"""Procedural visual studio for طيف (Taif) — zero-dependency still imagery.

Everything here is generated locally with Pillow + NumPy so the skill never
needs an external image-generation engine.  It produces the stills that the
cinematic / slideshow templates animate:

  * themed cinematic scenes (mountains, city, dunes, ocean, arabesque, ...)
  * infographic charts (bar, donut, line, radial) drawn with Pillow
  * a small vector icon set, logo lockups, avatars and thumbnail composites

Typical use::

    from visual_studio import generate_scene, chart_donut
    img = generate_scene("mountains", 1080, 1920, "royal_gold", seed=3)
    img.save("scene.png")
"""

from __future__ import annotations

import math
import os
import random
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from character_animator import apply_color_grade
from video_kit import (
    RGB,
    THEMES,
    GradientBackdrop,
    apply_film_grain,
    apply_vignette,
    clamp01,
    draw_centered_multiline,
    draw_mixed_centered_line,
    ease_in_out_cubic,
    load_font,
    rtl_kwargs,
    rtl_text,
)

# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------


def _theme(name: str) -> Dict[str, RGB]:
    return THEMES.get(name, THEMES["midnight_tech"])


def _np_to_img(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def _vertical_gradient(width: int, height: int, top: RGB, bottom: RGB) -> Image.Image:
    t = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)[None, None, :]
    bot_a = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = top_a * (1.0 - t) + bot_a * t
    return _np_to_img(np.repeat(arr, width, axis=1))


def _radial_glow(base: Image.Image, cx: float, cy: float, radius: float, color: RGB, intensity: float = 1.0) -> Image.Image:
    """Add a soft radial glow (cx/cy/radius normalised 0..1) to an image."""
    w, h = base.size
    yy, xx = np.mgrid[0:h, 0:w]
    dx = (xx / w - cx) ** 2 + ((yy / h - cy) * (h / w)) ** 2
    glow = np.exp(-dx / max(1e-6, (radius ** 2))) * intensity
    arr = np.asarray(base.convert("RGB"), dtype=np.float32)
    arr += glow[:, :, None] * np.array(color, dtype=np.float32)[None, None, :]
    return _np_to_img(arr)


def _lerp_rgb(a: RGB, b: RGB, t: float) -> RGB:
    t = clamp01(t)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))  # type: ignore[return-value]


def _silhouette_poly(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    base_y: float,
    amp: float,
    freq: float,
    phase: float,
    color: RGB,
    jag: float = 1.0,
    seed: int = 0,
) -> None:
    """Draw a jagged mountain/dune silhouette across the full width."""
    rng = random.Random(seed)
    pts: List[Tuple[float, float]] = []
    steps = max(24, int(width / 12))
    for i in range(steps + 1):
        x = width * i / steps
        n = math.sin(i * freq + phase) * 0.55 + math.sin(i * freq * 2.7 + phase * 1.7) * 0.30
        n += rng.uniform(-0.25, 0.25) * jag
        y = base_y - amp * (0.45 + 0.55 * n)
        pts.append((x, y))
    pts += [(width, height), (0, height)]
    draw.polygon(pts, fill=color)


def _stars(draw: ImageDraw.ImageDraw, width: int, height: int, count: int, seed: int, alpha: int = 200) -> None:
    rng = random.Random(seed)
    for _ in range(count):
        x = rng.uniform(0, width)
        y = rng.uniform(0, height * 0.62)
        r = rng.uniform(0.6, 2.2)
        a = int(rng.uniform(0.35, 1.0) * alpha)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))


def _particles_img(width: int, height: int, count: int, seed: int, color: RGB = (255, 244, 214)) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    rng = random.Random(seed)
    for _ in range(count):
        x = rng.uniform(0, width)
        y = rng.uniform(0, height)
        r = rng.uniform(1.0, 4.0)
        a = int(rng.uniform(20, 110))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(color[0], color[1], color[2], a))
    return img


def _light_beams(draw: ImageDraw.ImageDraw, width: int, height: int, count: int, seed: int, color: RGB = (255, 236, 190)) -> None:
    rng = random.Random(seed)
    for _ in range(count):
        x0 = rng.uniform(-0.2, 1.0) * width
        w = rng.uniform(40, 190)
        a = int(rng.uniform(8, 30))
        poly = [(x0, -50), (x0 + w, -50), (x0 + w + height * 0.55, height), (x0 + height * 0.55, height)]
        draw.polygon(poly, fill=(color[0], color[1], color[2], a))


def _finish(img: Image.Image, grain: float = 3.2, vignette: float = 0.3, grade: str = "none") -> Image.Image:
    arr = np.asarray(img.convert("RGB"))
    if grade and grade != "none":
        arr = apply_color_grade(arr, preset=grade)
    out = _np_to_img(arr)
    if vignette > 0:
        out = apply_vignette(out, strength=vignette)
    if grain > 0:
        out = apply_film_grain(out, strength=grain)
    return out


# ---------------------------------------------------------------------------
# Cinematic scene generators
# ---------------------------------------------------------------------------


def scene_mountains(width: int, height: int, theme_name: str = "royal_gold", seed: int = 1, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    sky_top = _lerp_rgb(th["bg_top"], (0, 0, 0), 0.25)
    sky_bot = _lerp_rgb(th["accent2"], th["bg_bot"], 0.45)
    img = _vertical_gradient(width, height, sky_top, sky_bot)
    img = _radial_glow(img, 0.72, 0.30, 0.30, th["accent"], 0.55)
    d = ImageDraw.Draw(img, "RGBA")
    _stars(d, width, height, 90, seed)
    # sun / moon
    sx, sy, sr = width * 0.70, height * 0.28, width * 0.085
    for r_mult, a in ((1.6, 26), (1.25, 46), (1.0, 255)):
        d.ellipse((sx - sr * r_mult, sy - sr * r_mult, sx + sr * r_mult, sy + sr * r_mult),
                  fill=(th["accent"][0], th["accent"][1], th["accent"][2], a))
    layers = [
        (0.62, 0.20, 1.1, 0.0, _lerp_rgb(th["bg_bot"], (0, 0, 0), 0.35)),
        (0.72, 0.26, 1.6, 1.7, _lerp_rgb(th["bg_bot"], (0, 0, 0), 0.15)),
        (0.84, 0.32, 2.2, 3.1, _lerp_rgb(th["bg_bot"], (0, 0, 0), 0.0)),
        (0.95, 0.28, 3.0, 5.0, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.1)),
    ]
    for i, (by, amp, freq, phase, col) in enumerate(layers):
        _silhouette_poly(d, width, height, height * by, height * amp * 0.5, freq, phase, col,
                         jag=0.8 if i < 2 else 0.5, seed=seed * 7 + i)
    img = Image.alpha_composite(img.convert("RGBA"), _particles_img(width, height, 60, seed + 5)).convert("RGB")
    return _finish(img, grade=grade)


def scene_city(width: int, height: int, theme_name: str = "midnight_tech", seed: int = 2, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.35), _lerp_rgb(th["accent2"], th["bg_bot"], 0.5))
    img = _radial_glow(img, 0.25, 0.22, 0.28, th["accent"], 0.35)
    d = ImageDraw.Draw(img, "RGBA")
    _stars(d, width, height, 110, seed)
    mx, my, mr = width * 0.78, height * 0.20, width * 0.06
    d.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(255, 248, 225, 235))
    d.ellipse((mx - mr * 1.8, my - mr * 1.8, mx + mr * 1.8, my + mr * 1.8), outline=(255, 248, 225, 40), width=8)
    rng = random.Random(seed)
    x = -20
    while x < width + 20:
        bw = rng.uniform(70, 190)
        bh = rng.uniform(height * 0.22, height * 0.62)
        top = height - bh
        col = _lerp_rgb(th["bg_top"], (0, 0, 0), rng.uniform(0.0, 0.35))
        d.rectangle((x, top, x + bw, height), fill=col)
        # rooftop details
        if rng.random() < 0.5:
            d.rectangle((x + bw * 0.35, top - 26, x + bw * 0.65, top), fill=col)
        # windows
        cols = max(2, int(bw // 34))
        rows = max(3, int(bh // 44))
        for c in range(cols):
            for r in range(rows):
                if rng.random() < 0.42:
                    wx = x + 12 + c * (bw - 20) / max(1, cols - 1) - 5
                    wy = top + 18 + r * (bh - 30) / max(1, rows - 1) - 6
                    warm = rng.random() < 0.75
                    wc = (255, 214, 140) if warm else th["accent"]
                    d.rectangle((wx, wy, wx + 10, wy + 14), fill=(wc[0], wc[1], wc[2], int(rng.uniform(120, 235))))
        x += bw + rng.uniform(6, 26)
    img = Image.alpha_composite(img.convert("RGBA"), _particles_img(width, height, 40, seed + 9)).convert("RGB")
    return _finish(img, grade=grade)


def scene_dunes(width: int, height: int, theme_name: str = "warm_editorial", seed: int = 3, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (255, 200, 140), 0.25), _lerp_rgb(th["accent2"], th["bg_bot"], 0.35))
    img = _radial_glow(img, 0.5, 0.34, 0.32, (255, 226, 170), 0.8)
    d = ImageDraw.Draw(img, "RGBA")
    sx, sy, sr = width * 0.5, height * 0.36, width * 0.10
    for r_mult, a in ((2.0, 22), (1.4, 40), (1.0, 255)):
        d.ellipse((sx - sr * r_mult, sy - sr * r_mult, sx + sr * r_mult, sy + sr * r_mult),
                  fill=(255, 236, 190, a))
    sand_lo = _lerp_rgb(th["accent2"], (120, 70, 30), 0.35)
    sand_hi = _lerp_rgb(th["accent"], (200, 130, 60), 0.30)
    for i, (by, amp, freq, phase, col) in enumerate([
        (0.60, 0.10, 0.9, 0.4, sand_lo),
        (0.74, 0.14, 1.3, 2.1, _lerp_rgb(sand_lo, sand_hi, 0.5)),
        (0.88, 0.16, 1.8, 4.2, sand_hi),
    ]):
        _silhouette_poly(d, width, height, height * by, height * amp, freq, phase, col, jag=0.25, seed=seed + i)
    return _finish(img, grade=grade)


def scene_ocean(width: int, height: int, theme_name: str = "ocean_calm", seed: int = 4, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (120, 220, 255), 0.20), th["bg_bot"])
    img = _radial_glow(img, 0.5, 0.24, 0.30, (180, 240, 255), 0.55)
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(seed)
    for i in range(7):
        base_y = height * (0.45 + i * 0.09)
        amp = rng.uniform(14, 42)
        freq = rng.uniform(1.5, 3.5)
        phase = rng.uniform(0, 6.28)
        col = _lerp_rgb(th["accent"], th["bg_bot"], i / 7.0)
        pts = [(x, base_y + amp * math.sin(x / width * freq * math.tau + phase)) for x in range(0, width + 20, 20)]
        pts += [(width, height), (0, height)]
        d.polygon(pts, fill=col)
    for _ in range(120):
        x = rng.uniform(0, width)
        y = rng.uniform(height * 0.42, height)
        r = rng.uniform(0.8, 2.6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(rng.uniform(30, 110))))
    return _finish(img, grade=grade)


def scene_arabesque(width: int, height: int, theme_name: str = "royal_gold", seed: int = 5, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.2), _lerp_rgb(th["bg_bot"], th["accent2"], 0.15))
    img = _radial_glow(img, 0.5, 0.5, 0.55, th["accent"], 0.30)
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cell = width / 6.0
    col = (th["accent"][0], th["accent"][1], th["accent"][2], 26)
    for gy in range(-1, int(height / cell) + 2):
        for gx in range(-1, 7):
            cx = gx * cell + (cell / 2 if gy % 2 else 0)
            cy = gy * cell
            r = cell * 0.42
            # 8-point star approximated with two rotated squares
            for rot in (0, math.pi / 4):
                pts = []
                for k in range(4):
                    a = rot + k * math.pi / 2
                    pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
                d.polygon(pts, outline=col, width=3)
            d.ellipse((cx - r * 0.28, cy - r * 0.28, cx + r * 0.28, cy + r * 0.28), outline=col, width=3)
    # center medallion
    cx, cy = width / 2, height / 2
    for rr, aa in ((width * 0.26, 70), (width * 0.22, 120), (width * 0.18, 60)):
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(th["accent"][0], th["accent"][1], th["accent"][2], aa), width=6)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    return _finish(img, vignette=0.38, grade=grade)


def scene_light_rays(width: int, height: int, theme_name: str = "emerald_growth", seed: int = 6, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.4), th["bg_bot"])
    img = _radial_glow(img, 0.35, 0.15, 0.45, th["accent"], 0.55)
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    _light_beams(d, width, height, 6, seed, th["accent"])
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    img = Image.alpha_composite(img.convert("RGBA"), _particles_img(width, height, 90, seed + 2)).convert("RGB")
    return _finish(img, grade=grade)


def scene_grid_tech(width: int, height: int, theme_name: str = "midnight_tech", seed: int = 7, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.3), _lerp_rgb(th["bg_bot"], th["accent2"], 0.2))
    img = _radial_glow(img, 0.5, 0.35, 0.5, th["accent"], 0.35)
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    horizon = height * 0.42
    col = (th["accent"][0], th["accent"][1], th["accent"][2], 42)
    for i in range(1, 13):
        y = horizon + (height - horizon) * (i / 13.0) ** 1.7
        d.line((0, y, width, y), fill=col, width=2)
    for i in range(-8, 9):
        x_bottom = width / 2 + i * width * 0.11
        d.line((width / 2, horizon, x_bottom, height), fill=col, width=2)
    rng = random.Random(seed)
    for _ in range(40):
        x = rng.uniform(0, width)
        y = rng.uniform(horizon, height)
        r = rng.uniform(2, 6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(th["accent"][0], th["accent"][1], th["accent"][2], int(rng.uniform(80, 200))))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    return _finish(img, grade=grade)


def scene_window_arch(width: int, height: int, theme_name: str = "warm_editorial", seed: int = 8, grade: str = "none") -> Image.Image:
    """Qamariya-style arched window with warm exterior light."""
    th = _theme(theme_name)
    wall = _lerp_rgb(th["bg_top"], (70, 45, 30), 0.35)
    img = _vertical_gradient(width, height, _lerp_rgb(wall, (0, 0, 0), 0.3), wall)
    d = ImageDraw.Draw(img, "RGBA")
    # arch geometry
    ax, ay = width * 0.5, height * 0.16
    aw, ah = width * 0.30, height * 0.62
    arch = [(ax - aw / 2, ay + ah), (ax - aw / 2, ay + aw / 2)]
    arch += [(ax + aw / 2 * math.cos(t), ay + aw / 2 - aw / 2 * math.sin(t)) for t in np.linspace(math.pi, 0, 40)]
    arch += [(ax + aw / 2, ay + ah)]
    # exterior glow
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.polygon(arch, fill=(255, 226, 170, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon(arch, fill=(255, 214, 150, 255))
    # distant skyline silhouette inside the arch
    rng = random.Random(seed)
    x = ax - aw / 2
    while x < ax + aw / 2:
        bw = rng.uniform(24, 60)
        bh = rng.uniform(ah * 0.12, ah * 0.34)
        d.rectangle((x, ay + ah - bh, x + bw, ay + ah), fill=(120, 70, 40, 255))
        x += bw + rng.uniform(4, 12)
    # arch frame
    d.line(arch, fill=(60, 35, 20, 255), width=14)
    # floor light pool
    d.ellipse((ax - aw * 0.7, ay + ah - 10, ax + aw * 0.7, ay + ah + 60), fill=(255, 220, 160, 60))
    img = Image.alpha_composite(img.convert("RGBA"), _particles_img(width, height, 70, seed + 4)).convert("RGB")
    return _finish(img, vignette=0.42, grade=grade)


def scene_coffee(width: int, height: int, theme_name: str = "warm_editorial", seed: int = 9, grade: str = "none") -> Image.Image:
    """Dallah / coffee cup still — pairs with the steam emitter in character_animator."""
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (120, 70, 30), 0.3), _lerp_rgb(th["bg_bot"], (60, 30, 15), 0.4))
    img = _radial_glow(img, 0.5, 0.35, 0.45, (255, 205, 140), 0.55)
    d = ImageDraw.Draw(img, "RGBA")
    # table
    d.rectangle((0, height * 0.72, width, height), fill=_lerp_rgb(th["bg_top"], (40, 22, 12), 0.5))
    d.line((0, height * 0.72, width, height * 0.72), fill=(255, 220, 170, 90), width=4)
    # cup body
    cx, cy = width * 0.5, height * 0.60
    cw, chh = width * 0.20, height * 0.13
    cup_col = (238, 226, 208)
    d.rounded_rectangle((cx - cw / 2, cy - chh / 2, cx + cw / 2, cy + chh / 2), radius=26, fill=cup_col)
    d.ellipse((cx - cw / 2, cy - chh / 2 - 12, cx + cw / 2, cy - chh / 2 + 12), fill=(90, 55, 30))
    # handle
    d.arc((cx + cw / 2 - 10, cy - chh * 0.35, cx + cw / 2 + 44, cy + chh * 0.35), start=-80, end=90, fill=cup_col, width=18)
    # saucer
    d.ellipse((cx - cw * 0.85, cy + chh / 2 - 6, cx + cw * 0.85, cy + chh / 2 + 26), fill=(226, 214, 196))
    # static steam wisps (character_animator can animate more)
    for i, off in enumerate((-18, 0, 18)):
        pts = []
        for k in range(24):
            t = k / 23.0
            pts.append((cx + off + math.sin(t * 5.0 + i) * 16 * t, cy - chh / 2 - 14 - t * height * 0.22))
        d.line(pts, fill=(255, 245, 230, 110), width=10)
    return _finish(img, grain=4.0, vignette=0.4, grade=grade)


def scene_bokeh(width: int, height: int, theme_name: str = "crimson_alert", seed: int = 10, grade: str = "none") -> Image.Image:
    th = _theme(theme_name)
    img = _vertical_gradient(width, height, _lerp_rgb(th["bg_top"], (0, 0, 0), 0.3), th["bg_bot"])
    rng = random.Random(seed)
    palette = [th["accent"], th["accent2"], (255, 255, 255), th["accent"]]
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(26):
        x = rng.uniform(0, width)
        y = rng.uniform(0, height)
        r = rng.uniform(30, 150)
        c = rng.choice(palette)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(c[0], c[1], c[2], int(rng.uniform(18, 70))))
    ov = ov.filter(ImageFilter.GaussianBlur(14))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    img = Image.alpha_composite(img.convert("RGBA"), _particles_img(width, height, 50, seed + 1)).convert("RGB")
    return _finish(img, vignette=0.34, grade=grade)


SCENE_GENERATORS = {
    "mountains": scene_mountains,
    "city": scene_city,
    "dunes": scene_dunes,
    "ocean": scene_ocean,
    "arabesque": scene_arabesque,
    "light_rays": scene_light_rays,
    "grid_tech": scene_grid_tech,
    "window_arch": scene_window_arch,
    "coffee": scene_coffee,
    "bokeh": scene_bokeh,
}

SCENE_PRESETS: Dict[str, List[str]] = {
    "midnight_tech": ["grid_tech", "city", "light_rays", "bokeh"],
    "emerald_growth": ["mountains", "light_rays", "ocean", "window_arch"],
    "royal_gold": ["dunes", "arabesque", "mountains", "window_arch"],
    "warm_editorial": ["coffee", "window_arch", "dunes", "bokeh"],
    "crimson_alert": ["city", "bokeh", "light_rays", "grid_tech"],
    "ocean_calm": ["ocean", "mountains", "light_rays", "bokeh"],
}


def generate_scene(
    kind: str,
    width: int = 1080,
    height: int = 1920,
    theme_name: str = "midnight_tech",
    seed: int = 1,
    grade: str = "none",
) -> Image.Image:
    """Generate one procedural scene image."""
    gen = SCENE_GENERATORS.get(kind, scene_mountains)
    return gen(width, height, theme_name=theme_name, seed=seed, grade=grade)


def generate_scene_library(
    out_dir: str,
    theme_name: str = "midnight_tech",
    width: int = 1080,
    height: int = 1920,
    kinds: Optional[Sequence[str]] = None,
    grade: str = "none",
    seed: int = 1,
) -> List[str]:
    """Write a set of themed scenes and return their paths."""
    os.makedirs(out_dir, exist_ok=True)
    kinds = list(kinds or SCENE_PRESETS.get(theme_name, SCENE_PRESETS["midnight_tech"]))
    paths: List[str] = []
    for i, kind in enumerate(kinds):
        path = os.path.join(out_dir, f"scene_{i + 1:02d}_{kind}.png")
        generate_scene(kind, width, height, theme_name, seed=seed + i * 13, grade=grade).save(path)
        paths.append(path)
    return paths


# ---------------------------------------------------------------------------
# Charts (pure Pillow — no matplotlib required)
# ---------------------------------------------------------------------------


def _chart_canvas(width: int, height: int, theme_name: str, bg_alpha: int = 0) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    th = _theme(theme_name)
    img = Image.new("RGBA", (width, height), (0, 0, 0, bg_alpha))
    return img, ImageDraw.Draw(img)


def chart_bar(
    data: Sequence[Tuple[str, float]],
    width: int = 900,
    height: int = 620,
    theme_name: str = "midnight_tech",
    title: str = "",
    horizontal: bool = False,
) -> Image.Image:
    th = _theme(theme_name)
    img, d = _chart_canvas(width, height, theme_name)
    font_v = load_font("latin_bold", 46)
    font_l = load_font("kufi_bold", 34)
    max_v = max([v for _, v in data], default=1.0) or 1.0
    if title:
        draw_centered_multiline(d, rtl_text(title), font_l, width / 2, 54, fill=(255, 255, 255, 245), line_gap=10)
    if horizontal:
        bar_h = min(70, (height - 140) / max(1, len(data)) - 18)
        y = 120
        for label, value in data:
            d.rounded_rectangle((24, y, width - 24, y + bar_h), radius=14, fill=(255, 255, 255, 28))
            fill_w = (width - 240) * clamp01(value / max_v)
            d.rounded_rectangle((24, y, 24 + fill_w, y + bar_h), radius=14, fill=(*th["accent"], 235))
            d.text((width - 220, y + bar_h / 2 - 24), f"{value:,.0f}", font=font_v, fill=(255, 255, 255, 235))
            draw_centered_multiline(d, rtl_text(label), font_l, width / 2, y + bar_h / 2, fill=(255, 255, 255, 220), line_gap=6)
            y += bar_h + 18
    else:
        plot_l, plot_r, plot_t, plot_b = 90, width - 40, 110, height - 90
        d.line((plot_l, plot_t, plot_l, plot_b), fill=(255, 255, 255, 70), width=3)
        d.line((plot_l, plot_b, plot_r, plot_b), fill=(255, 255, 255, 70), width=3)
        n = len(data)
        slot = (plot_r - plot_l) / max(1, n)
        bw = slot * 0.55
        for i, (label, value) in enumerate(data):
            x = plot_l + slot * (i + 0.5)
            bh = (plot_b - plot_t) * clamp01(value / max_v)
            d.rounded_rectangle((x - bw / 2, plot_b - bh, x + bw / 2, plot_b), radius=12, fill=(*th["accent"], 235))
            bb = d.textbbox((0, 0), f"{value:,.0f}", font=font_v)
            d.text((x - (bb[2] - bb[0]) / 2, plot_b - bh - 56), f"{value:,.0f}", font=font_v, fill=(255, 255, 255, 235))
            draw_centered_multiline(d, rtl_text(label), font_l, x, plot_b + 44, fill=(255, 255, 255, 210), line_gap=6)
    return img.convert("RGB")


def chart_donut(
    parts: Sequence[Tuple[str, float]],
    width: int = 760,
    height: int = 760,
    theme_name: str = "emerald_growth",
    center_label: str = "",
    center_value: str = "",
) -> Image.Image:
    th = _theme(theme_name)
    img, d = _chart_canvas(width, height, theme_name)
    palette = [th["accent"], th["accent2"], (255, 255, 255), (251, 146, 60), (52, 211, 153), (96, 165, 250)]
    total = sum(v for _, v in parts) or 1.0
    cx, cy, r_out, r_in = width / 2, height / 2 - 40, width * 0.36, width * 0.22
    start = -90.0
    for i, (label, value) in enumerate(parts):
        sweep = 360.0 * (value / total)
        col = palette[i % len(palette)]
        d.pieslice((cx - r_out, cy - r_out, cx + r_out, cy + r_out), start=start, end=start + sweep, fill=(*col, 255))
        mid = math.radians(start + sweep / 2.0)
        lx = cx + (r_out + 46) * math.cos(mid)
        ly = cy + (r_out + 46) * math.sin(mid)
        pct = f"{100.0 * value / total:.0f}%"
        font_p = load_font("latin_bold", 34)
        bb = d.textbbox((0, 0), pct, font=font_p)
        d.text((lx - (bb[2] - bb[0]) / 2, ly - 20), pct, font=font_p, fill=(255, 255, 255, 235))
        start += sweep
    d.ellipse((cx - r_in, cy - r_in, cx + r_in, cy + r_in), fill=_lerp_rgb(th["bg_top"], (0, 0, 0), 0.2))
    font_cv = load_font("latin_bold", 84)
    font_cl = load_font("kufi_bold", 34)
    if center_value:
        bb = d.textbbox((0, 0), center_value, font=font_cv)
        d.text((cx - (bb[2] - bb[0]) / 2, cy - 40), center_value, font=font_cv, fill=(255, 255, 255, 250))
    if center_label:
        draw_centered_multiline(d, rtl_text(center_label), font_cl, cx, cy + 44, fill=(255, 255, 255, 215), line_gap=6)
    return img.convert("RGB")


def chart_line(
    points: Sequence[float],
    width: int = 900,
    height: int = 560,
    theme_name: str = "ocean_calm",
    title: str = "",
    labels: Sequence[str] = (),
) -> Image.Image:
    th = _theme(theme_name)
    img, d = _chart_canvas(width, height, theme_name)
    font_v = load_font("latin_bold", 34)
    font_l = load_font("kufi_bold", 30)
    if title:
        draw_centered_multiline(d, rtl_text(title), font_l, width / 2, 50, fill=(255, 255, 255, 245), line_gap=8)
    plot_l, plot_r, plot_t, plot_b = 90, width - 40, 100, height - 90
    lo, hi = min(points, default=0), max(points, default=1)
    span = (hi - lo) or 1.0
    n = len(points)
    coords = []
    for i, v in enumerate(points):
        x = plot_l + (plot_r - plot_l) * (i / max(1, n - 1))
        y = plot_b - (plot_b - plot_t) * clamp01((v - lo) / span)
        coords.append((x, y))
    # area fill
    area = coords + [(coords[-1][0], plot_b), (coords[0][0], plot_b)] if coords else []
    if area:
        d.polygon(area, fill=(*th["accent"], 60))
    for i in range(1, len(coords)):
        d.line((coords[i - 1], coords[i]), fill=(*th["accent"], 255), width=8)
    for i, (x, y) in enumerate(coords):
        d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(255, 255, 255, 255))
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(*th["accent"], 255))
        if i < len(labels):
            draw_centered_multiline(d, rtl_text(labels[i]), font_l, x, plot_b + 40, fill=(255, 255, 255, 200), line_gap=6)
    return img.convert("RGB")


def chart_radial(
    ratio: float,
    width: int = 620,
    height: int = 620,
    theme_name: str = "royal_gold",
    value_text: str = "",
    label: str = "",
) -> Image.Image:
    th = _theme(theme_name)
    img, d = _chart_canvas(width, height, theme_name)
    cx, cy, r = width / 2, height / 2, width * 0.36
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 60), width=34)
    start, end = -90.0, -90.0 + 360.0 * clamp01(ratio)
    if end > start:
        d.arc((cx - r, cy - r, cx + r, cy + r), start=start, end=end, fill=(*th["accent"], 255), width=34)
    font_v = load_font("latin_bold", 110)
    font_l = load_font("kufi_bold", 38)
    bb = d.textbbox((0, 0), value_text, font=font_v)
    d.text((cx - (bb[2] - bb[0]) / 2, cy - 50), value_text, font=font_v, fill=(255, 255, 255, 250))
    draw_centered_multiline(d, rtl_text(label), font_l, cx, cy + 70, fill=(255, 255, 255, 215), line_gap=6)
    return img.convert("RGB")


# ---------------------------------------------------------------------------
# Vector icon set
# ---------------------------------------------------------------------------


def icon(kind: str, size: int = 256, color: RGB = (255, 255, 255), theme_name: str = "midnight_tech") -> Image.Image:
    """Render a small vector icon with transparency."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = (color[0], color[1], color[2], 255)
    s = size
    m = s * 0.14
    k = kind.lower()
    if k == "check":
        d.line((m, s * 0.52, s * 0.40, s * 0.68, s * 0.72, s * 0.30), fill=c, width=int(s * 0.12), joint="curve")
    elif k == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rr = s * 0.44 if i % 2 == 0 else s * 0.19
            pts.append((s / 2 + rr * math.cos(ang), s / 2 + rr * math.sin(ang)))
        d.polygon(pts, fill=c)
    elif k == "arrow":
        d.line((s * 0.16, s * 0.5, s * 0.74, s * 0.5), fill=c, width=int(s * 0.11))
        d.polygon([(s * 0.62, s * 0.24), (s * 0.90, s * 0.5), (s * 0.62, s * 0.76)], fill=c)
    elif k == "clock":
        d.ellipse((m, m, s - m, s - m), outline=c, width=int(s * 0.09))
        d.line((s / 2, s / 2, s / 2, s * 0.30), fill=c, width=int(s * 0.09))
        d.line((s / 2, s / 2, s * 0.66, s * 0.56), fill=c, width=int(s * 0.09))
    elif k == "money":
        d.ellipse((m, m, s - m, s - m), outline=c, width=int(s * 0.08))
        d.line((s / 2, s * 0.30, s / 2, s * 0.70), fill=c, width=int(s * 0.10))
        d.arc((s * 0.32, s * 0.26, s * 0.68, s * 0.62), start=200, end=340, fill=c, width=int(s * 0.09))
    elif k == "heart":
        d.polygon([(s * 0.5, s * 0.82), (s * 0.16, s * 0.48), (s * 0.16, s * 0.28)], fill=c)
        d.ellipse((s * 0.16, s * 0.16, s * 0.5, s * 0.5), fill=c)
        d.ellipse((s * 0.5, s * 0.16, s * 0.84, s * 0.5), fill=c)
        d.polygon([(s * 0.5, s * 0.82), (s * 0.84, s * 0.48), (s * 0.84, s * 0.28)], fill=c)
    elif k == "bulb":
        d.ellipse((s * 0.26, s * 0.14, s * 0.74, s * 0.62), fill=c)
        d.rectangle((s * 0.38, s * 0.64, s * 0.62, s * 0.80), fill=c)
        d.line((s * 0.42, s * 0.86, s * 0.58, s * 0.86), fill=c, width=int(s * 0.06))
    elif k == "chart":
        d.rectangle((s * 0.18, s * 0.52, s * 0.34, s * 0.84), fill=c)
        d.rectangle((s * 0.43, s * 0.32, s * 0.59, s * 0.84), fill=c)
        d.rectangle((s * 0.68, s * 0.14, s * 0.84, s * 0.84), fill=c)
    elif k == "shield":
        d.polygon([(s * 0.5, s * 0.10), (s * 0.86, s * 0.24), (s * 0.86, s * 0.55), (s * 0.5, s * 0.90), (s * 0.14, s * 0.55), (s * 0.14, s * 0.24)], fill=c)
    elif k == "rocket":
        d.polygon([(s * 0.5, s * 0.08), (s * 0.68, s * 0.38), (s * 0.68, s * 0.66), (s * 0.32, s * 0.66), (s * 0.32, s * 0.38)], fill=c)
        d.ellipse((s * 0.42, s * 0.30, s * 0.58, s * 0.46), fill=(0, 0, 0, 120))
        d.polygon([(s * 0.32, s * 0.56), (s * 0.16, s * 0.78), (s * 0.34, s * 0.72)], fill=c)
        d.polygon([(s * 0.68, s * 0.56), (s * 0.84, s * 0.78), (s * 0.66, s * 0.72)], fill=c)
    elif k == "book":
        d.rectangle((s * 0.20, s * 0.18, s * 0.48, s * 0.82), fill=c)
        d.rectangle((s * 0.52, s * 0.18, s * 0.80, s * 0.82), fill=c)
    elif k == "mic":
        d.rounded_rectangle((s * 0.38, s * 0.12, s * 0.62, s * 0.56), radius=s * 0.12, fill=c)
        d.arc((s * 0.24, s * 0.34, s * 0.76, s * 0.82), start=0, end=180, fill=c, width=int(s * 0.07))
        d.line((s * 0.5, s * 0.78, s * 0.5, s * 0.90), fill=c, width=int(s * 0.07))
    elif k == "globe":
        d.ellipse((m, m, s - m, s - m), outline=c, width=int(s * 0.08))
        d.ellipse((s * 0.30, m, s * 0.70, s - m), outline=c, width=int(s * 0.06))
        d.line((m, s / 2, s - m, s / 2), fill=c, width=int(s * 0.06))
    elif k == "coffee":
        d.rounded_rectangle((s * 0.20, s * 0.30, s * 0.66, s * 0.76), radius=10, fill=c)
        d.arc((s * 0.60, s * 0.38, s * 0.86, s * 0.62), start=-80, end=80, fill=c, width=int(s * 0.08))
        d.line((s * 0.34, s * 0.16, s * 0.34, s * 0.28), fill=c, width=int(s * 0.06))
        d.line((s * 0.50, s * 0.16, s * 0.50, s * 0.28), fill=c, width=int(s * 0.06))
    elif k == "mountain":
        d.polygon([(s * 0.10, s * 0.82), (s * 0.38, s * 0.26), (s * 0.56, s * 0.56), (s * 0.70, s * 0.36), (s * 0.92, s * 0.82)], fill=c)
    elif k == "sun":
        d.ellipse((s * 0.32, s * 0.32, s * 0.68, s * 0.68), fill=c)
        for i in range(8):
            a = i * math.pi / 4
            d.line((s / 2 + s * 0.30 * math.cos(a), s / 2 + s * 0.30 * math.sin(a),
                    s / 2 + s * 0.46 * math.cos(a), s / 2 + s * 0.46 * math.sin(a)), fill=c, width=int(s * 0.06))
    elif k == "moon":
        d.ellipse((s * 0.22, s * 0.16, s * 0.80, s * 0.84), fill=c)
        d.ellipse((s * 0.40, s * 0.10, s * 0.92, s * 0.72), fill=(0, 0, 0, 0))
    elif k == "play":
        d.polygon([(s * 0.30, s * 0.18), (s * 0.84, s * 0.50), (s * 0.30, s * 0.82)], fill=c)
    elif k == "target":
        for rr, aa in ((0.44, 255), (0.30, 255), (0.16, 255)):
            d.ellipse((s / 2 - s * rr, s / 2 - s * rr, s / 2 + s * rr, s / 2 + s * rr), outline=c, width=int(s * 0.07))
        d.ellipse((s * 0.46, s * 0.46, s * 0.54, s * 0.54), fill=c)
    elif k == "fire":
        d.polygon([(s * 0.5, s * 0.08), (s * 0.78, s * 0.42), (s * 0.78, s * 0.72), (s * 0.22, s * 0.72), (s * 0.22, s * 0.42)], fill=c)
        d.polygon([(s * 0.5, s * 0.40), (s * 0.64, s * 0.58), (s * 0.64, s * 0.74), (s * 0.36, s * 0.74), (s * 0.36, s * 0.58)], fill=(0, 0, 0, 110))
    elif k == "gem":
        d.polygon([(s * 0.28, s * 0.20), (s * 0.72, s * 0.20), (s * 0.88, s * 0.42), (s * 0.5, s * 0.88), (s * 0.12, s * 0.42)], fill=c)
    elif k == "flag":
        d.line((s * 0.28, s * 0.10, s * 0.28, s * 0.90), fill=c, width=int(s * 0.08))
        d.polygon([(s * 0.28, s * 0.12), (s * 0.84, s * 0.12), (s * 0.84, s * 0.48), (s * 0.28, s * 0.48)], fill=c)
    elif k == "calendar":
        d.rounded_rectangle((s * 0.14, s * 0.18, s * 0.86, s * 0.86), radius=10, outline=c, width=int(s * 0.07))
        d.line((s * 0.14, s * 0.38, s * 0.86, s * 0.38), fill=c, width=int(s * 0.07))
        d.line((s * 0.32, s * 0.10, s * 0.32, s * 0.26), fill=c, width=int(s * 0.07))
        d.line((s * 0.68, s * 0.10, s * 0.68, s * 0.26), fill=c, width=int(s * 0.07))
    elif k == "user":
        d.ellipse((s * 0.30, s * 0.12, s * 0.70, s * 0.52), fill=c)
        d.pieslice((s * 0.14, s * 0.52, s * 0.86, s * 1.16), start=180, end=360, fill=c)
    elif k == "chat":
        d.rounded_rectangle((s * 0.14, s * 0.16, s * 0.86, s * 0.68), radius=18, fill=c)
        d.polygon([(s * 0.32, s * 0.66), (s * 0.32, s * 0.88), (s * 0.52, s * 0.66)], fill=c)
    elif k == "bell":
        d.pieslice((s * 0.20, s * 0.16, s * 0.80, s * 0.78), start=180, end=360, fill=c)
        d.rectangle((s * 0.14, s * 0.72, s * 0.86, s * 0.80), fill=c)
        d.ellipse((s * 0.44, s * 0.82, s * 0.56, s * 0.94), fill=c)
    else:
        d.ellipse((m, m, s - m, s - m), fill=c)
    return img


# ---------------------------------------------------------------------------
# Logo / avatar / thumbnail
# ---------------------------------------------------------------------------


def render_logo(
    text: str,
    theme_name: str = "midnight_tech",
    size: int = 320,
    style: str = "rounded",
) -> Image.Image:
    th = _theme(theme_name)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if style == "rounded":
        d.rounded_rectangle((8, 8, size - 8, size - 8), radius=int(size * 0.24), fill=(*th["accent"], 255))
    elif style == "circle":
        d.ellipse((8, 8, size - 8, size - 8), fill=(*th["accent"], 255))
    else:
        d.rectangle((8, 8, size - 8, size - 8), fill=(*th["accent"], 255))
    initial = rtl_text(text.strip()[:1] or "ط")
    font_i = load_font("kufi_bold", int(size * 0.44))
    bb = d.textbbox((0, 0), initial, font=font_i, **rtl_kwargs())
    d.text((size / 2 - (bb[2] - bb[0]) / 2, size / 2 - (bb[3] - bb[1]) / 2 - bb[1]), initial,
           font=font_i, fill=(12, 16, 30, 255), **rtl_kwargs())
    return img


def render_avatar(
    name: str,
    theme_name: str = "midnight_tech",
    size: int = 320,
    seed: int = 1,
) -> Image.Image:
    th = _theme(theme_name)
    rng = random.Random(seed)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, size - 6, size - 6), fill=(*th["accent"], 255))
    d.ellipse((size * 0.12, size * 0.12, size * 0.88, size * 0.88), outline=(255, 255, 255, 90), width=4)
    initials = "".join([w[0] for w in name.split()[:2]]) or "ط"
    font_i = load_font("kufi_bold", int(size * 0.36))
    drawn = rtl_text(initials)
    bb = d.textbbox((0, 0), drawn, font=font_i, **rtl_kwargs())
    d.text((size / 2 - (bb[2] - bb[0]) / 2, size / 2 - (bb[3] - bb[1]) / 2 - bb[1]), drawn,
           font=font_i, fill=(12, 16, 30, 255), **rtl_kwargs())
    return img


def render_thumbnail(
    bg: Image.Image,
    title: str,
    theme_name: str = "midnight_tech",
    kicker: str = "",
    width: int = 1280,
    height: int = 720,
) -> Image.Image:
    """Compose a bold thumbnail (16:9) from a scene image + title."""
    th = _theme(theme_name)
    img = ImageOps.fit(bg.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
    # left scrim
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x in range(0, int(width * 0.75), 8):
        a = int(220 * (1 - x / (width * 0.75)) ** 1.2)
        d.rectangle((x, 0, x + 8, height), fill=(5, 8, 16, a))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    font_k = load_font("kufi_bold", 40)
    font_t = load_font("kufi_bold", 92)
    if kicker:
        kb = d.textbbox((0, 0), rtl_text(kicker), font=font_k, **rtl_kwargs())
        kw = kb[2] - kb[0]
        d.rounded_rectangle((70, 70, 70 + kw + 48, 70 + 76), radius=38, fill=(*th["accent"], 235))
        d.text((70 + 24, 70 + 18), rtl_text(kicker), font=font_k, fill=(12, 16, 30, 255), **rtl_kwargs())
    lines = title.split("\n")
    y = height * 0.40
    for ln in lines[:3]:
        draw_centered_multiline(d, ln, font_t, width * 0.48, y, fill=(255, 255, 255, 252), line_gap=18)
        y += 150
    return img


def save_img(img: Image.Image, path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path)
    return path

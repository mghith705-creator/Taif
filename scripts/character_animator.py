"""Pro-grade 2.5D living character, volumetric atmosphere & color-grade engine for طيف (Taif).

Animates still character illustrations locally using OpenCV, SciPy/NumPy,
and Pillow — completely free with zero external APIs or package installs.

Capabilities:
  - Breathing torso micro-motion (localized sinusoidal warp)
  - Organic head/upper-body subtle sway around a pivot point
  - 2.5D depth-weighted handheld camera float (Lissajous drift)
  - Hook/beat impact zoom pulse (`impact_times`)
  - Soft volumetric Gaussian-blurred curling steam / aroma wisps
  - Warm sunlit floating dust motes & diagonal sunbeam shimmer
  - Broadcast-style LUT-free color grading presets (`COLOR_GRADES`)
  - Arabic caption punctuation sanitizer for NotoKufiArabic (prevents tofu boxes)
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

# Precomputed safe replacements for glyphs missing in NotoKufiArabic
_ARABIC_PUNCT_MAP = {
    "...": "",
    "..": "",
    "!": "",
    ".": "",
    ";": "؛",
    ",": "،",
    "?": "؟",
}

# Lightweight numpy color-grading presets (gain RGB, lift RGB, saturation, contrast)
COLOR_GRADES: Dict[str, Dict[str, object]] = {
    "none": {"gain": (1.0, 1.0, 1.0), "lift": (0.0, 0.0, 0.0), "sat": 1.0, "contrast": 1.0},
    "yemen_golden": {
        "gain": (1.07, 1.02, 0.91),
        "lift": (6.0, 2.0, -4.0),
        "sat": 1.12,
        "contrast": 1.06,
    },
    "teal_orange": {
        "gain": (1.06, 1.00, 0.94),
        "lift": (-5.0, 3.0, 9.0),
        "sat": 1.10,
        "contrast": 1.08,
    },
    "vintage_heritage": {
        "gain": (1.05, 1.01, 0.90),
        "lift": (12.0, 9.0, 3.0),
        "sat": 0.88,
        "contrast": 0.98,
    },
    "crisp_modern": {
        "gain": (1.02, 1.02, 1.04),
        "lift": (-2.0, 0.0, 2.0),
        "sat": 1.14,
        "contrast": 1.10,
    },
}


def sanitize_arabic_caption(text: str) -> str:
    """Replace/strip punctuation missing from NotoKufiArabic to avoid tofu boxes."""
    if not text:
        return ""
    out = text
    for bad, good in _ARABIC_PUNCT_MAP.items():
        out = out.replace(bad, good)
    return " ".join(out.split())


def apply_color_grade(arr_rgb: np.ndarray, preset: str = "none") -> np.ndarray:
    """Apply a fast cinema-grade lift/gain/contrast/saturation transform to uint8 RGB array."""
    cfg = COLOR_GRADES.get(preset)
    if not cfg or preset == "none":
        return arr_rgb

    x = arr_rgb.astype(np.float32)
    contrast = float(cfg["contrast"])
    x = (x - 128.0) * contrast + 128.0

    gain = np.array(cfg["gain"], dtype=np.float32).reshape(1, 1, 3)
    lift = np.array(cfg["lift"], dtype=np.float32).reshape(1, 1, 3)
    x = x * gain + lift

    sat = float(cfg["sat"])
    if abs(sat - 1.0) > 1e-3:
        luma = (0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2])[:, :, None]
        x = luma + (x - luma) * sat

    return np.clip(x, 0, 255).astype(np.uint8)


def _cover_resize(img: Image.Image, width: int, height: int, overscan: float = 1.10) -> np.ndarray:
    """Resize RGB PIL image to cover (width * overscan, height * overscan) as uint8 RGB array."""
    tw = int(round(width * overscan))
    th = int(round(height * overscan))
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    cropped = resized.crop((x0, y0, x0 + tw, y0 + th))
    return np.asarray(cropped, dtype=np.uint8)


class LivingSceneAnimator:
    """Stateful studio-grade renderer applying layered 2.5D living motion to a single image."""

    def __init__(
        self,
        image: Image.Image,
        width: int = 1080,
        height: int = 1920,
        seed: int = 42,
        overscan: float = 1.12,
        color_grade: str = "none",
    ) -> None:
        self.width = width
        self.height = height
        self.overscan = overscan
        self.color_grade = color_grade
        base = _cover_resize(image.convert("RGB"), width, height, overscan=overscan)
        self.base = apply_color_grade(base, preset=color_grade)
        self.bh, self.bw = self.base.shape[:2]

        self.ox = (self.bw - width) * 0.5
        self.oy = (self.bh - height) * 0.5
        gx = np.arange(width, dtype=np.float32) + self.ox
        gy = np.arange(height, dtype=np.float32) + self.oy
        self.grid_x, self.grid_y = np.meshgrid(gx, gy)

        rng = random.Random(seed)
        self.motes = [
            {
                "x": rng.uniform(0.0, width),
                "y": rng.uniform(0.0, height * 0.85),
                "r": rng.uniform(1.8, 5.0),
                "vx": rng.uniform(-10.0, 14.0),
                "vy": rng.uniform(-22.0, -6.0),
                "phase": rng.uniform(0.0, math.tau),
                "alpha": rng.uniform(0.28, 0.72),
            }
            for _ in range(36)
        ]
        self._steam_seeds = [
            (rng.uniform(-1.0, 1.0), rng.uniform(0.0, 1.0), rng.uniform(0.7, 1.25))
            for _ in range(24)
        ]

    @staticmethod
    def _impact_pulse(t: float, impact_times: Optional[Sequence[float]], strength: float = 0.032) -> float:
        """Short damped zoom punch synced to audio hooks/cuts."""
        if not impact_times:
            return 0.0
        boost = 0.0
        for it in impact_times:
            dt = t - it
            if 0.0 <= dt < 0.45:
                boost += strength * math.exp(-dt * 11.0) * math.sin(min(1.0, dt * 18.0) * math.pi * 0.5)
        return boost

    def _compute_warp_maps(
        self,
        t: float,
        duration: float,
        zoom_start: float = 1.00,
        zoom_end: float = 1.07,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
        breathing: Optional[Dict[str, float]] = None,
        head_sway: Optional[Dict[str, float]] = None,
        handheld_px: float = 4.5,
        impact_times: Optional[Sequence[float]] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        prog = max(0.0, min(1.0, t / max(0.01, duration)))
        # Cubic ease-in-out for cinema-smooth camera acceleration
        eased = 4 * prog * prog * prog if prog < 0.5 else 1.0 - ((-2.0 * prog + 2.0) ** 3) / 2.0
        zoom = zoom_start + (zoom_end - zoom_start) * eased + self._impact_pulse(t, impact_times)

        # Organic handheld Lissajous drift
        drift_x = handheld_px * math.sin(t * 0.75 + 0.3) + 0.45 * handheld_px * math.sin(t * 1.45)
        drift_y = handheld_px * 0.65 * math.cos(t * 0.62 + 0.8)

        cx = self.bw * 0.5
        cy = self.bh * 0.5

        max_px = self.ox * 0.75
        max_py = self.oy * 0.75
        mx = (self.grid_x - cx) / max(0.5, zoom) + cx + pan_x * max_px * (eased - 0.5) + drift_x
        my = (self.grid_y - cy) / max(0.5, zoom) + cy + pan_y * max_py * (eased - 0.5) + drift_y

        # Localized torso breathing expansion
        if breathing:
            bx = breathing.get("cx", 0.50) * self.bw
            by = breathing.get("cy", 0.56) * self.bh
            rx = breathing.get("rx", 0.22) * self.bw
            ry = breathing.get("ry", 0.16) * self.bh
            amp = breathing.get("amp_px", 5.5)
            freq = breathing.get("freq_hz", 0.36)
            breath = math.sin(math.tau * freq * t)

            dx = (mx - bx) / max(1.0, rx)
            dy = (my - by) / max(1.0, ry)
            mask = np.exp(-0.5 * (dx * dx + dy * dy)).astype(np.float32)
            my = my + breath * amp * mask
            mx = mx - breath * (amp * 0.38) * dx * mask

        # Subtle rotational head/upper-body sway around a neck pivot
        if head_sway:
            px = head_sway.get("cx", 0.50) * self.bw
            py = head_sway.get("cy", 0.44) * self.bh
            rad = head_sway.get("radius", 0.24) * self.bw
            max_deg = head_sway.get("deg", 1.35)
            freq = head_sway.get("freq_hz", 0.24)
            angle = math.radians(max_deg * math.sin(math.tau * freq * t + 0.5))

            rel_x = mx - px
            rel_y = my - py
            dist2 = (rel_x * rel_x + rel_y * rel_y) / max(1.0, rad * rad)
            up_bias = np.clip((py + rad * 0.15 - my) / max(1.0, rad * 0.55), 0.0, 1.0)
            w_mask = (np.exp(-0.5 * dist2) * up_bias).astype(np.float32)

            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            rot_x = px + rel_x * cos_a - rel_y * sin_a
            rot_y = py + rel_x * sin_a + rel_y * cos_a
            mx = mx + (rot_x - mx) * w_mask
            my = my + (rot_y - my) * w_mask

        return mx.astype(np.float32), my.astype(np.float32)

    def _render_soft_steam_layer(self, t: float, steam_points: Sequence[Tuple[float, float]]) -> np.ndarray:
        """Render soft volumetric Gaussian-blurred steam wisps as float32 alpha mask [0, 1]."""
        # Render at 1/4 resolution for soft natural diffusion & fast CPU performance
        sw = max(64, self.width // 4)
        sh = max(64, self.height // 4)
        canvas = np.zeros((sh, sw), dtype=np.float32)
        for (sx_norm, sy_norm) in steam_points:
            sx = sx_norm * sw
            sy = sy_norm * sh
            for idx, (ox_seed, phase, speed) in enumerate(self._steam_seeds[:16]):
                life = (t * 0.38 * speed + phase) % 1.0
                rise = life * (sh * 0.16)
                curl = math.sin(life * 5.2 + t * 1.4 + idx) * (3.5 + life * 7.5)
                px = int(sx + ox_seed * (2.5 + life * 6.0) + curl)
                py = int(sy - rise)
                rad = max(3, int(4 + life * 12))
                alpha = 0.22 * math.sin(math.pi * life)
                if alpha > 0.01:
                    cv2.circle(canvas, (px, py), rad, float(alpha), thickness=-1)
        canvas = cv2.GaussianBlur(canvas, (0, 0), sigmaX=4.5, sigmaY=6.0)
        return cv2.resize(canvas, (self.width, self.height), interpolation=cv2.INTER_LINEAR)

    def render_frame(
        self,
        t: float,
        duration: float,
        zoom_start: float = 1.00,
        zoom_end: float = 1.07,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
        breathing: Optional[Dict[str, float]] = None,
        head_sway: Optional[Dict[str, float]] = None,
        handheld_px: float = 4.5,
        steam_points: Optional[Sequence[Tuple[float, float]]] = None,
        dust_motes: bool = True,
        sunbeam_strength: float = 0.0,
        rim_glow_strength: float = 0.0,
        impact_times: Optional[Sequence[float]] = None,
        mote_color: Tuple[int, int, int] = (255, 232, 185),
    ) -> Image.Image:
        """Render a single studio-grade living animated RGB PIL frame at time t (seconds)."""
        mx, my = self._compute_warp_maps(
            t,
            duration,
            zoom_start=zoom_start,
            zoom_end=zoom_end,
            pan_x=pan_x,
            pan_y=pan_y,
            breathing=breathing,
            head_sway=head_sway,
            handheld_px=handheld_px,
            impact_times=impact_times,
        )
        warped = cv2.remap(
            self.base,
            mx,
            my,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )

        # Soft volumetric steam compositing
        if steam_points:
            steam_a = self._render_soft_steam_layer(t, steam_points)[:, :, None]
            steam_rgb = np.array([255.0, 248.0, 236.0], dtype=np.float32).reshape(1, 1, 3)
            warped = np.clip(warped.astype(np.float32) * (1.0 - steam_a) + steam_rgb * steam_a, 0, 255).astype(np.uint8)

        frame = Image.fromarray(warped, mode="RGB")

        if not dust_motes and sunbeam_strength <= 0 and rim_glow_strength <= 0:
            return frame

        overlay = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if sunbeam_strength > 0:
            pulse = 0.68 + 0.32 * math.sin(t * 0.9)
            a_beam = int(max(0, min(55, 24 * sunbeam_strength * pulse)))
            poly = [
                (int(self.width * 0.08), 0),
                (int(self.width * 0.56), 0),
                (int(self.width * 0.98), int(self.height * 0.72)),
                (int(self.width * 0.40), int(self.height * 0.78)),
            ]
            draw.polygon(poly, fill=(255, 224, 155, a_beam))

        if rim_glow_strength > 0:
            gp = 0.65 + 0.35 * math.sin(t * 0.7 + 0.4)
            ga = int(max(0, min(48, 22 * rim_glow_strength * gp)))
            draw.ellipse(
                (int(-self.width * 0.25), int(-self.height * 0.12), int(self.width * 0.75), int(self.height * 0.35)),
                fill=(255, 212, 130, ga),
            )

        if dust_motes:
            for m in self.motes:
                x = (m["x"] + m["vx"] * t + 14.0 * math.sin(t * 0.9 + m["phase"])) % self.width
                y = (m["y"] + m["vy"] * t) % (self.height * 0.88)
                twinkle = 0.55 + 0.45 * math.sin(t * 2.1 + m["phase"])
                a = int(165 * m["alpha"] * twinkle)
                r = m["r"]
                draw.ellipse(
                    (x - r, y - r, x + r, y + r),
                    fill=(mote_color[0], mote_color[1], mote_color[2], a),
                )

        return Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")

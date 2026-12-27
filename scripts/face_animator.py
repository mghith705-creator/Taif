"""Face & expression animation for طيف (Taif).

Complements ``lip_sync``: while the mouth is driven by the voice, this module
adds the *performance* — periodic blinks, expressive eyebrows, smiles/frowns,
jaw movement and a gentle head tilt.  Everything is layered over the original
portrait so the character keeps its identity (no regeneration, no morphing of
the face geometry beyond soft local edits).

Designed to be optional and subtle: every layer has a strength factor, and a
zeroed strength returns the source frame untouched.
"""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from lip_sync import detect_face_box, mouth_box_from_face, default_mouth_box, resolve_mouth_box


@dataclass
class Expression:
    """Facial performance weights in [-1, 1] (0 = neutral)."""
    brow_raise: float = 0.0      # + surprise, - neutral
    brow_frown: float = 0.0      # + anger/sadness
    smile: float = 0.0           # + happy, - frown
    eye_widen: float = 0.0       # + alert/surprised
    jaw_open: float = 0.0        # 0..1 mouth opening (from lip-sync)
    head_tilt: float = 0.0       # degrees, + clockwise
    head_nod: float = 0.0        # vertical bob

    def lerp(self, other: "Expression", t: float) -> "Expression":
        return Expression(**{
            k: float(getattr(self, k)) * (1.0 - t) + float(getattr(other, k)) * t
            for k in self.__dataclass_fields__
        })


BLINK_INTERVALS = (2.6, 4.4)


@dataclass
class FaceLayout:
    face_box: Tuple[int, int, int, int]
    mouth_box: Tuple[int, int, int, int]
    eye_left: Tuple[int, int, int]   # cx, cy, rx
    eye_right: Tuple[int, int, int]
    brow_left: Tuple[int, int, int]
    brow_right: Tuple[int, int, int]
    mouth_center: Tuple[int, int]


def compute_layout(image: Image.Image,
                   mouth_box: Optional[Tuple[int, int, int, int]] = None,
                   auto_detect: bool = True) -> FaceLayout:
    face = detect_face_box(image) if auto_detect else None
    if face is None:
        face = (int(image.width * 0.18), int(image.height * 0.06),
                int(image.width * 0.82), int(image.height * 0.78))
    x0, y0, x1, y1 = face
    w, h = x1 - x0, y1 - y0
    mb = mouth_box if mouth_box is not None else mouth_box_from_face(face)
    eye_y = int(y0 + 0.34 * h)
    rx = int(0.10 * w)
    left = (int(x0 + 0.30 * w), eye_y, rx)
    right = (int(x0 + 0.70 * w), eye_y, rx)
    brow_y = int(y0 + 0.245 * h)
    brx = int(0.13 * w)
    return FaceLayout(
        face_box=face, mouth_box=mb,
        eye_left=left, eye_right=right,
        brow_left=(left[0], brow_y, brx), brow_right=(right[0], brow_y, brx),
        mouth_center=((mb[0] + mb[2]) // 2, (mb[1] + mb[3]) // 2),
    )


class FaceAnimator:
    """Stateful face performer: blinks, expressions, head motion."""

    def __init__(self, image: Image.Image, layout: Optional[FaceLayout] = None,
                 mouth_box: Optional[Tuple[int, int, int, int]] = None,
                 seed: int = 7, blink: bool = True, blink_strength: float = 0.85,
                 expression_strength: float = 0.6, motion_strength: float = 0.5):
        self.base = image.convert("RGB")
        self.layout = layout or compute_layout(self.base, mouth_box=mouth_box)
        self.blink = blink
        self.blink_strength = blink_strength
        self.expression_strength = expression_strength
        self.motion_strength = motion_strength
        rng = random.Random(seed)
        self._blink_period = rng.uniform(*BLINK_INTERVALS)
        self._blink_phase = rng.uniform(0.0, self._blink_period)

    # -- blink scheduling -------------------------------------------------
    def _blink_amount(self, t: float) -> float:
        if not self.blink:
            return 0.0
        local = (t + self._blink_phase) % self._blink_period
        # blink lasts ~0.16 s: quick close, quick open
        if local > 0.16:
            return 0.0
        return math.sin(math.pi * local / 0.16) * self.blink_strength

    def _expression_at(self, t: float, timeline: Optional[Sequence[Tuple[float, Expression]]]) -> Expression:
        if not timeline:
            return Expression()
        if len(timeline) == 1 or t <= timeline[0][0]:
            return timeline[0][1]
        if t >= timeline[-1][0]:
            return timeline[-1][1]
        for i in range(len(timeline) - 1):
            t0, e0 = timeline[i]
            t1, e1 = timeline[i + 1]
            if t0 <= t <= t1:
                f = (t - t0) / max(1e-6, t1 - t0)
                f = f * f * (3 - 2 * f)
                return e0.lerp(e1, f)
        return timeline[-1][1]

    def render(self, t: float, expression: Optional[Expression] = None,
               jaw_open: float = 0.0,
               timeline: Optional[Sequence[Tuple[float, Expression]]] = None,
               skin_shadow: Tuple[int, int, int] = (90, 60, 48),
               iris: Tuple[int, int, int] = (45, 30, 22)) -> Image.Image:
        """Render one animated face frame at time ``t`` (seconds)."""
        img = self.base.copy()
        expr = expression or self._expression_at(t, timeline)
        expr = Expression(**{k: float(getattr(expr, k)) * self.expression_strength
                             for k in expr.__dataclass_fields__})

        # --- head motion (very soft, whole-face) ---
        if abs(expr.head_tilt) > 0.01 or abs(expr.head_nod) > 0.01:
            angle = expr.head_tilt * self.motion_strength
            nod = expr.head_nod * 8.0 * self.motion_strength
            fb = self.layout.face_box
            img = img.rotate(angle, resample=Image.Resampling.BILINEAR,
                             center=((fb[0] + fb[2]) / 2.0, (fb[1] + fb[3]) / 2.0))
            if abs(nod) > 0.01:
                img = img.transform(img.size, Image.Transform.AFFINE,
                                    (1, 0, 0, 0, 1, nod), resample=Image.Resampling.BILINEAR)

        lay = self.layout
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # --- eyes + blink ---
        blink = self._blink_amount(t)
        for (cx, cy, rx) in (lay.eye_left, lay.eye_right):
            widen = 1.0 + 0.35 * max(0.0, expr.eye_widen)
            ry = max(2, int(rx * 0.42 * widen))
            # iris
            draw.ellipse((cx - rx * 0.5, cy - ry, cx + rx * 0.5, cy + ry), fill=(*iris, 220))
            if blink > 0.02:
                # upper lid descends
                lid = ry * (1.0 + 2.2 * blink)
                draw.pieslice((cx - rx * 0.62, cy - lid, cx + rx * 0.62, cy + lid),
                              180, 360, fill=(255, 255, 255, int(190 * blink)))
                draw.line((cx - rx * 0.62, cy, cx + rx * 0.62, cy),
                          fill=(70, 50, 40, int(200 * blink)), width=max(2, int(rx * 0.16)))

        # --- eyebrows ---
        brow_shift = 7.0 * expr.brow_raise - 9.0 * expr.brow_frown
        brow_tilt_l = -6.0 * expr.brow_frown
        brow_tilt_r = 6.0 * expr.brow_frown
        for (bx, by, brx), tilt in ((lay.brow_left, brow_tilt_l), (lay.brow_right, brow_tilt_r)):
            y = by - brow_shift
            pts = [(bx - brx, y + tilt), (bx, y - 4), (bx + brx, y - tilt)]
            draw.line(pts, fill=(60, 42, 32, 200), width=max(3, int(brx * 0.22)))

        # --- mouth: jaw + smile/frown ---
        mx0, my0, mx1, my1 = lay.mouth_box
        cx, cy = lay.mouth_center
        mw = int((mx1 - mx0) * (0.46 + 0.06 * max(0.0, expr.smile) - 0.06 * max(0.0, -expr.smile)))
        mh = int((my1 - my0) * (0.08 + 1.15 * max(0.0, min(1.0, jaw_open))))
        curve = int(10.0 * expr.smile) - int(8.0 * max(0.0, -expr.smile))
        draw.line((cx - mw, cy + curve, cx, cy - curve, cx + mw, cy + curve),
                  fill=(58, 26, 22, 220), width=max(2, mh))
        if jaw_open > 0.03:
            draw.ellipse((cx - mw // 2, cy - mh // 2, cx + mw // 2, cy + mh // 2),
                         fill=(58, 26, 22, 235))

        # soft shading under the brows/eyes so overlays blend with the portrait
        overlay = overlay.filter(ImageFilter.GaussianBlur(0.6))
        return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def render_face_animation(face_path: str, out_path: str, duration: float = 6.0,
                          fps: int = 24, width: int = 1080, height: int = 1920,
                          expressions: Optional[Sequence[Tuple[float, Expression]]] = None,
                          jaw_path: Optional[str] = None, seed: int = 7,
                          with_audio: bool = True, crf: int = 21,
                          preset: str = "medium") -> Dict[str, object]:
    """Render a full talking/acting portrait clip.

    ``jaw_path`` may be a WAV whose energy drives the jaw (normally the same
    narration clip passed to lip-sync); without it the expression timeline's
    ``jaw_open`` values are used.
    """
    from video_kit import FFmpegVideoWriter
    from lip_sync import estimate_openness

    img = Image.open(face_path).convert("RGB")
    scale = max(width / img.width, height / img.height)
    nw, nh = int(round(img.width * scale)), int(round(img.height * scale))
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - width) // 2, (nh - height) // 2
    base = img.crop((left, top, left + width, top + height))

    anim = FaceAnimator(base, seed=seed)
    n_frames = max(1, int(round(duration * fps)))
    times = [i / fps for i in range(n_frames)]
    jaw = None
    if jaw_path:
        jaw = estimate_openness(jaw_path, times)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    writer = FFmpegVideoWriter(out_path, width, height, fps=fps,
                               audio_path=jaw_path if (with_audio and jaw_path) else None,
                               crf=crf, preset=preset)
    with writer:
        for i, t in enumerate(times):
            expr = anim._expression_at(t, expressions)
            jo = float(jaw[i]) if jaw else float(getattr(expr, "jaw_open", 0.0))
            writer.write_image(anim.render(t, expression=expr, jaw_open=jo,
                                           timeline=expressions))
    return {"path": out_path, "duration_sec": round(duration, 2),
            "frames": n_frames, "fps": fps}

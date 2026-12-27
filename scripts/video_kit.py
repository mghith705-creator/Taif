"""Studio-grade local video toolkit for طيف (Taif), the self-contained production skill.

Relies exclusively on pre-installed libraries: numpy, Pillow, standard library,
and ffmpeg/ffprobe binaries. Includes Arabic RTL + mixed-script rendering,
curated themes, smooth Ken Burns interpolation, kinetic text reveals,
procedural ambient music & SFX, RGB FFmpeg piping, and automated QC helpers.
"""

from __future__ import annotations

import math
import os
import re
import subprocess
import wave
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

# Verified system font paths in Gemini's sandbox VM
FONTS: Dict[str, str] = {
    "kufi_bold": "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf",
    "kufi_reg": "/usr/share/fonts/truetype/noto/NotoKufiArabic-Regular.ttf",
    "sans_ar_bold": "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "sans_ar_reg": "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "naskh_bold": "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "naskh_reg": "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "latin_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "latin_reg": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    # Rubik (user's house font) — drop Rubik-Regular/Bold/Medium.ttf into
    # TAIF_FONTS_DIR or ~/.fonts; templates keep Noto defaults otherwise.
    "rubik_bold": "Rubik-Bold.ttf",
    "rubik_reg": "Rubik-Regular.ttf",
    "rubik_med": "Rubik-Medium.ttf",
    "rubik_black": "Rubik-Black.ttf",
}

RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]

# ---------------------------------------------------------------------------
# Arabic text shaping/bidi (self-contained fallbacks live in arabic_text.py)
# ---------------------------------------------------------------------------
from arabic_text import RAQM_OK, backend_name, rtl_kwargs, rtl_text  # noqa: E402

_FONT_DIRS = (
    "/usr/share/fonts/truetype/noto",
    "/usr/share/fonts/noto",
    "/usr/share/fonts/truetype",
    "/usr/local/share/fonts",
    os.path.join(os.path.expanduser("~"), ".fonts"),
)


def _resolve_font_path(key_or_path: str) -> str:
    """Resolve a font key/path, honouring TAIF_FONTS_DIR and common dirs."""
    path = FONTS.get(key_or_path, key_or_path)
    if os.path.exists(path):
        return path
    candidates = []
    env_dir = os.environ.get("TAIF_FONTS_DIR")
    if env_dir:
        candidates.append(os.path.join(env_dir, os.path.basename(path)))
    for directory in _FONT_DIRS:
        candidates.append(os.path.join(directory, os.path.basename(path)))
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return path


# Curated cohesive visual themes
THEMES: Dict[str, Dict[str, RGB]] = {
    "midnight_tech": {
        "bg_top": (10, 14, 28),
        "bg_bot": (16, 20, 42),
        "accent": (56, 189, 248),
        "accent2": (99, 102, 241),
        "text": (255, 255, 255),
        "muted": (214, 224, 246),
    },
    "emerald_growth": {
        "bg_top": (6, 22, 18),
        "bg_bot": (10, 32, 28),
        "accent": (52, 211, 153),
        "accent2": (56, 189, 248),
        "text": (255, 255, 255),
        "muted": (209, 242, 232),
    },
    "royal_gold": {
        "bg_top": (18, 14, 12),
        "bg_bot": (32, 22, 14),
        "accent": (251, 191, 36),
        "accent2": (217, 119, 6),
        "text": (255, 251, 235),
        "muted": (245, 228, 190),
    },
    "warm_editorial": {
        "bg_top": (28, 22, 26),
        "bg_bot": (44, 28, 34),
        "accent": (244, 114, 182),
        "accent2": (251, 146, 60),
        "text": (255, 248, 244),
        "muted": (240, 220, 226),
    },
    "crimson_alert": {
        "bg_top": (24, 10, 14),
        "bg_bot": (38, 14, 22),
        "accent": (248, 113, 113),
        "accent2": (251, 146, 60),
        "text": (255, 255, 255),
        "muted": (250, 218, 218),
    },
    "ocean_calm": {
        "bg_top": (7, 20, 34),
        "bg_bot": (12, 34, 52),
        "accent": (34, 211, 238),
        "accent2": (96, 165, 250),
        "text": (248, 252, 255),
        "muted": (205, 232, 246),
    },
}

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+")
_LATIN_RE = re.compile(r"[A-Za-z]+")


def load_font(key_or_path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(_resolve_font_path(key_or_path), size)


# ---------------------------------------------------------------------------
# Easing & kinetic timing helpers
# ---------------------------------------------------------------------------

def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def ease_out_expo(x: float) -> float:
    x = clamp01(x)
    return 1.0 if x >= 1.0 else 1.0 - (2.0 ** (-10.0 * x))


def ease_out_back(x: float, overshoot: float = 1.45) -> float:
    x = clamp01(x)
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + overshoot * ((x - 1.0) ** 2)


def scene_envelope(
    local_t: float,
    scene_dur: float,
    fade_in: float = 0.5,
    fade_out: float = 0.35,
) -> Tuple[float, float, float]:
    """Returns (enter_p, exit_p, combined_alpha_p) for a scene."""
    enter_p = ease_out_cubic(local_t / fade_in) if fade_in > 0 else 1.0
    if fade_out > 0 and local_t > scene_dur - fade_out:
        exit_p = 1.0 - ease_in_out_cubic((local_t - (scene_dur - fade_out)) / fade_out)
    else:
        exit_p = 1.0
    return enter_p, exit_p, clamp01(enter_p * exit_p)


def reveal_words(text: str, progress: float) -> str:
    """Progressively reveal words for kinetic captions (0.0 -> 1.0)."""
    words = text.split()
    if not words:
        return ""
    count = max(1, min(len(words), int(math.ceil(clamp01(progress) * len(words)))))
    return " ".join(words[:count])


def format_counter(target: float, progress: float, decimals: int = 0, prefix: str = "", suffix: str = "") -> str:
    """Smooth eased numeric counter text for KPI/stat animations."""
    val = target * ease_out_cubic(progress)
    num_str = f"{val:,.{decimals}f}"
    return f"{prefix}{num_str}{suffix}"


# ---------------------------------------------------------------------------
# Visual primitives & Ken Burns
# ---------------------------------------------------------------------------

class GradientBackdrop:
    """Fast vectorized dark gradient + drifting glowing orbs background."""

    def __init__(self, width: int, height: int, top_rgb: RGB = (10, 14, 28), bottom_rgb: RGB = (16, 20, 42)):
        self.width = width
        self.height = height
        yy, xx = np.mgrid[0:height, 0:width]
        self.ny = yy.astype(np.float32) / height
        self.nx = xx.astype(np.float32) / width
        c_top = np.array(top_rgb, dtype=np.float32)
        c_bot = np.array(bottom_rgb, dtype=np.float32)
        self.base = c_top[None, None, :] * (1.0 - self.ny[:, :, None]) + c_bot[None, None, :] * self.ny[:, :, None]

    def render(self, t: float, accent1: RGB, accent2: RGB, intensity1: float = 0.30, intensity2: float = 0.22) -> Image.Image:
        cx1 = 0.5 + 0.24 * math.sin(t * 0.7)
        cy1 = 0.30 + 0.07 * math.cos(t * 0.55)
        d1 = (self.nx - cx1) ** 2 + ((self.ny - cy1) * (self.height / self.width)) ** 2
        glow1 = np.exp(-d1 * 5.0)[:, :, None] * np.array(accent1, dtype=np.float32) * intensity1

        cx2 = 0.5 - 0.26 * math.cos(t * 0.6)
        cy2 = 0.74 + 0.06 * math.sin(t * 0.5)
        d2 = (self.nx - cx2) ** 2 + ((self.ny - cy2) * (self.height / self.width)) ** 2
        glow2 = np.exp(-d2 * 4.6)[:, :, None] * np.array(accent2, dtype=np.float32) * intensity2

        arr = np.clip(self.base + glow1 + glow2, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")


def ken_burns_frame(
    img: Image.Image,
    progress: float,
    out_w: int,
    out_h: int,
    zoom_start: float = 1.0,
    zoom_end: float = 1.14,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> Image.Image:
    """Jitter-free Ken Burns zoom & pan crop rendered via Pillow Lanczos."""
    p = ease_in_out_cubic(progress)
    zoom = zoom_start + (zoom_end - zoom_start) * p
    base = ImageOps.fit(img.convert("RGB"), (out_w, out_h), method=Image.Resampling.LANCZOS)
    crop_w = max(2, int(round(out_w / zoom)))
    crop_h = max(2, int(round(out_h / zoom)))
    max_dx = out_w - crop_w
    max_dy = out_h - crop_h
    cx = max_dx * (0.5 + pan_x * (p - 0.5))
    cy = max_dy * (0.5 + pan_y * (p - 0.5))
    left = max(0, min(max_dx, int(round(cx))))
    top = max(0, min(max_dy, int(round(cy))))
    return base.crop((left, top, left + crop_w, top + crop_h)).resize((out_w, out_h), Image.Resampling.LANCZOS)


def make_particles(count: int = 28, seed: int = 42) -> List[Tuple[float, float, float, float, int]]:
    rng = np.random.default_rng(seed)
    return [
        (
            float(rng.uniform(0.05, 0.95)),
            float(rng.uniform(0.05, 0.95)),
            float(rng.uniform(2.5, 8.5)),
            float(rng.uniform(0.015, 0.045)),
            int(rng.integers(28, 88)),
        )
        for _ in range(count)
    ]


def draw_particles(draw: ImageDraw.ImageDraw, particles: Sequence[Tuple[float, float, float, float, int]], t: float, width: int, height: int) -> None:
    for px, py, r, speed, alpha in particles:
        cy = ((py - t * speed) % 1.0) * height
        cx = px * width
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, alpha))


def draw_progress_bars(
    draw: ImageDraw.ImageDraw,
    width: int,
    scene_idx: int,
    num_scenes: int,
    local_progress: float,
    accent: RGB,
    margin_x: int = 64,
    y: int = 84,
    height: int = 8,
    gap: int = 16,
) -> None:
    bar_w = (width - 2 * margin_x - gap * (num_scenes - 1)) / num_scenes
    for i in range(num_scenes):
        bx = margin_x + i * (bar_w + gap)
        draw.rounded_rectangle((bx, y, bx + bar_w, y + height), radius=height / 2, fill=(255, 255, 255, 55))
        frac = 1.0 if i < scene_idx else (clamp01(local_progress) if i == scene_idx else 0.0)
        if frac > 0:
            draw.rounded_rectangle(
                (bx, y, bx + bar_w * frac, y + height),
                radius=height / 2,
                fill=(accent[0], accent[1], accent[2], 240),
            )


def draw_waveform(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    t: float,
    accent: RGB,
    num_bars: int = 24,
    bar_w: int = 8,
    gap: int = 10,
    max_h: int = 72,
    alpha: int = 200,
) -> None:
    """Decorative animated audio waveform equalizer bars."""
    total_w = num_bars * bar_w + (num_bars - 1) * gap
    start_x = cx - total_w / 2.0
    for i in range(num_bars):
        phase = t * 5.2 + i * 0.55
        amp = 0.25 + 0.75 * abs(math.sin(phase) * math.cos(phase * 0.43 + i * 0.17))
        h = max(8, max_h * amp)
        x0 = start_x + i * (bar_w + gap)
        draw.rounded_rectangle(
            (x0, cy - h / 2, x0 + bar_w, cy + h / 2),
            radius=bar_w / 2,
            fill=(accent[0], accent[1], accent[2], alpha),
        )


def draw_glass_card(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    accent: RGB,
    visibility: float = 1.0,
    radius: int = 48,
    border_width: int = 3,
) -> None:
    v = clamp01(visibility)
    draw.rounded_rectangle(
        box,
        radius=radius,
        fill=(255, 255, 255, int(38 * v)),
        outline=(accent[0], accent[1], accent[2], int(95 * v)),
        width=border_width,
    )


# ---------------------------------------------------------------------------
# Typography: Arabic RTL + Mixed Arabic/Latin (prevents tofu boxes)
# ---------------------------------------------------------------------------

def draw_centered_multiline(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    cx: float,
    cy: float,
    fill: RGBA,
    line_gap: int = 24,
    direction: Optional[str] = "rtl",
) -> None:
    lines = [rtl_text(ln) for ln in text.split("\n")]
    kw = rtl_kwargs(direction)
    bboxes = [draw.textbbox((0, 0), ln, font=font, **kw) for ln in lines]
    heights = [bb[3] - bb[1] for bb in bboxes]
    total_h = sum(heights) + line_gap * max(0, len(lines) - 1)
    y = cy - total_h / 2.0
    for ln, bb, h in zip(lines, bboxes, heights):
        w = bb[2] - bb[0]
        x = cx - w / 2.0
        draw.text((x, y - bb[1]), ln, font=font, fill=fill, **kw)
        y += h + line_gap


def draw_mixed_centered_line(
    draw: ImageDraw.ImageDraw,
    text: str,
    ar_font: ImageFont.FreeTypeFont,
    latin_font: ImageFont.FreeTypeFont,
    cx: float,
    cy: float,
    fill: RGBA,
    rtl_base: bool = True,
    space_px: int = 10,
) -> None:
    """Render a line mixing Arabic and Latin tokens without missing-glyph tofu boxes."""
    tokens = text.split(" ")
    ordered = list(reversed(tokens)) if rtl_base else list(tokens)
    measured = []
    total_w = 0.0
    max_h = 0.0
    for i, tok in enumerate(ordered):
        is_latin = bool(_LATIN_RE.search(tok)) and not bool(_ARABIC_RE.search(tok))
        fnt = latin_font if is_latin else ar_font
        drawn = tok if (is_latin or RAQM_OK) else rtl_text(tok)
        kw = {} if is_latin else rtl_kwargs("rtl")
        bb = draw.textbbox((0, 0), drawn, font=fnt, **kw)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        measured.append((drawn, fnt, kw, bb, w, h))
        total_w += w + (space_px if i < len(ordered) - 1 else 0)
        max_h = max(max_h, h)

    x = cx - total_w / 2.0
    for tok, fnt, kw, bb, w, h in measured:
        y = cy - h / 2.0 - bb[1]
        draw.text((x, y), tok, font=fnt, fill=fill, **kw)
        x += w + space_px


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    direction: Optional[str] = "rtl",
) -> str:
    words = text.split()
    if not words:
        return ""
    kw = rtl_kwargs(direction)
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        candidate = f"{cur} {w}"
        bb = draw.textbbox((0, 0), rtl_text(candidate), font=font, **kw)
        if (bb[2] - bb[0]) <= max_width:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Subtitles & procedural audio / SFX
# ---------------------------------------------------------------------------

def _fmt_srt_ts(sec: float) -> str:
    ms = int(round((sec - int(sec)) * 1000))
    s = int(sec) % 60
    m = (int(sec) // 60) % 60
    h = int(sec) // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(segments: Sequence[Tuple[float, float, str]], out_path: str) -> str:
    """Write an SRT subtitle file from [(start_sec, end_sec, text), ...]."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for idx, (s, e, txt) in enumerate(segments, 1):
            f.write(f"{idx}\n{_fmt_srt_ts(s)} --> {_fmt_srt_ts(e)}\n{txt}\n\n")
    return out_path


def synth_sfx(kind: str = "chime", sample_rate: int = 44100, gain: float = 0.25) -> np.ndarray:
    """Generate short procedural sound effects: 'chime', 'pop', 'whoosh', 'tick'."""
    if kind == "pop":
        dur = 0.09
        lt = np.linspace(0, dur, int(sample_rate * dur), endpoint=False)
        freq = 520.0 * np.exp(-lt * 22.0) + 120.0
        sig = np.sin(2 * np.pi * freq * lt) * np.exp(-lt * 32.0)
    elif kind == "whoosh":
        dur = 0.35
        n = int(sample_rate * dur)
        lt = np.linspace(0, dur, n, endpoint=False)
        rng = np.random.default_rng(7)
        noise = rng.normal(0, 1, n).astype(np.float32)
        env = np.sin(np.pi * lt / dur) ** 2
        # Simple moving-average soften
        kernel = np.ones(18, dtype=np.float32) / 18.0
        sig = np.convolve(noise, kernel, mode="same") * env
    elif kind == "tick":
        dur = 0.045
        lt = np.linspace(0, dur, int(sample_rate * dur), endpoint=False)
        sig = np.sin(2 * np.pi * 1200.0 * lt) * np.exp(-lt * 70.0)
    else:  # chime
        dur = 0.85
        lt = np.linspace(0, dur, int(sample_rate * dur), endpoint=False)
        env = np.exp(-lt * 4.5) * np.minimum(lt / 0.015, 1.0)
        sig = (0.7 * np.sin(2 * np.pi * 783.99 * lt) + 0.3 * np.sin(2 * np.pi * 1567.98 * lt)) * env
    peak = float(np.max(np.abs(sig)))
    if peak > 0:
        sig = sig / peak * gain
    return sig.astype(np.float32)


def build_ambient_audio(
    wav_path: str,
    duration: float,
    scene_durations: Optional[Sequence[float]] = None,
    sample_rate: int = 44100,
    volume: float = 0.60,
    include_chimes: bool = True,
) -> str:
    """Generate a soft royalty-free ambient pad WAV with optional transition chimes."""
    n = int(sample_rate * duration)
    audio = np.zeros(n, dtype=np.float32)

    chords = [
        [261.63, 329.63, 392.00],  # C major
        [220.00, 261.63, 329.63],  # A minor
        [174.61, 220.00, 261.63],  # F major
        [196.00, 261.63, 293.66],  # G sus4
    ]

    seg_durs = (
        [min(3.0, duration - i * 3.0) for i in range(int(math.ceil(duration / 3.0)))]
        if scene_durations is None
        else list(scene_durations)
    )

    cursor = 0
    for i, sd in enumerate(seg_durs):
        if cursor >= n:
            break
        seg_len = min(int(sd * sample_rate), n - cursor)
        if seg_len <= 0:
            continue
        chord = chords[i % len(chords)]
        lt = np.linspace(0, seg_len / sample_rate, seg_len, endpoint=False)
        env = np.clip(np.sin(np.pi * lt / max(0.01, seg_len / sample_rate)) ** 0.5 * 1.15, 0.0, 1.0)
        pad = np.zeros(seg_len, dtype=np.float32)
        for freq in chord:
            pad += 0.07 * np.sin(2 * np.pi * freq * lt)
            pad += 0.025 * np.sin(2 * np.pi * freq * 2 * lt)
        pad += 0.06 * np.sin(2 * np.pi * (chord[0] / 2.0) * lt)
        audio[cursor:cursor + seg_len] += pad * env

        if include_chimes:
            chime_env = np.exp(-lt * 4.5) * np.minimum(lt / 0.015, 1.0)
            audio[cursor:cursor + seg_len] += 0.085 * np.sin(2 * np.pi * chord[-1] * 2.0 * lt) * chime_env
        cursor += seg_len

    fade_in = min(int(0.35 * sample_rate), n // 4)
    fade_out = min(int(0.75 * sample_rate), n // 3)
    if fade_in > 0:
        audio[:fade_in] *= np.linspace(0, 1, fade_in)
    if fade_out > 0:
        audio[-fade_out:] *= np.linspace(1, 0, fade_out)

    peak = float(np.max(np.abs(audio)))
    if peak > 0:
        audio = audio / peak * clamp01(volume)

    pcm = (audio * 32767).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    os.makedirs(os.path.dirname(wav_path), exist_ok=True)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(stereo.tobytes())
    return wav_path


# ---------------------------------------------------------------------------
# FFmpeg RGB Pipe Writer & Verification
# ---------------------------------------------------------------------------

class FFmpegVideoWriter:
    """Context manager piping raw RGB frames into a compatible H.264/AAC MP4."""

    def __init__(
        self,
        output_path: str,
        width: int,
        height: int,
        fps: int = 30,
        audio_path: Optional[str] = None,
        crf: int = 21,
        preset: str = "medium",
    ):
        if width % 2 != 0 or height % 2 != 0:
            raise ValueError(f"H.264 requires even dimensions, got {width}x{height}")
        self.output_path = output_path
        self.width = width
        self.height = height
        self.fps = fps
        self.audio_path = audio_path
        self.crf = crf
        self.preset = preset
        self.proc: Optional[subprocess.Popen] = None

    def __enter__(self) -> "FFmpegVideoWriter":
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", "rgb24",
            "-r", str(self.fps),
            "-i", "-",
        ]
        if self.audio_path:
            cmd += ["-i", self.audio_path]
        cmd += [
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", self.preset,
            "-crf", str(self.crf),
        ]
        if self.audio_path:
            # apad pads short narration with silence so -shortest ends at the
            # video length instead of killing the encoder mid-pipe.
            cmd += ["-af", "apad", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-movflags", "+faststart", self.output_path]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        return self

    def write_image(self, img: Image.Image) -> None:
        if img.mode != "RGB":
            img = img.convert("RGB")
        self.write_rgb(img.tobytes())

    def write_rgb(self, data: bytes | np.ndarray) -> None:
        if self.proc is None or self.proc.stdin is None:
            raise RuntimeError("Writer not opened")
        self.proc.stdin.write(data.tobytes() if isinstance(data, np.ndarray) else data)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.proc and self.proc.stdin:
            self.proc.stdin.close()
        if self.proc:
            ret = self.proc.wait()
            if exc_type is None and ret != 0:
                raise RuntimeError(f"FFmpeg exited with status {ret}")


def probe_video(path: str) -> str:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
        "-show_entries", "stream=codec_name,width,height,pix_fmt,r_frame_rate",
        "-of", "default=noprint_wrappers=1",
        path,
    ]
    return subprocess.check_output(cmd, text=True).strip()


def get_media_duration(path: str) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        text=True,
    ).strip()
    return float(out)


def extract_check_frames(video_path: str, timestamps: Iterable[float], out_dir: str) -> List[str]:
    os.makedirs(out_dir, exist_ok=True)
    paths: List[str] = []
    for ts in timestamps:
        out_png = os.path.join(out_dir, f"check_{ts:.2f}.png")
        subprocess.check_call(
            ["ffmpeg", "-y", "-ss", str(ts), "-i", video_path, "-frames:v", "1", out_png, "-loglevel", "error"]
        )
        paths.append(out_png)
    return paths


# ---------------------------------------------------------------------------
# Cinematic & Living Motion Helpers
# ---------------------------------------------------------------------------

def apply_film_grain(img: Image.Image, strength: float = 4.5, seed: Optional[int] = None) -> Image.Image:
    """Add subtle organic film grain so gradients and cards feel tactile and alive."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, strength, size=(arr.shape[0], arr.shape[1], 1)).astype(np.float32)
    return Image.fromarray(np.clip(arr + grain, 0, 255).astype(np.uint8), mode="RGB")


def apply_vignette(img: Image.Image, strength: float = 0.36) -> Image.Image:
    """Apply soft radial lens falloff to pull viewer focus toward center."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - w / 2.0) / (w / 2.0)
    ny = (yy - h / 2.0) / (h / 2.0)
    dist2 = np.clip(nx * nx + ny * ny, 0.0, 2.0)
    mask = np.clip(1.0 - strength * (dist2 / 1.8), 0.35, 1.0)[:, :, None]
    return Image.fromarray(np.clip(arr * mask, 0, 255).astype(np.uint8), mode="RGB")


def make_bokeh_orbs(count: int = 12, seed: int = 123) -> List[Tuple[float, float, float, float, float, int]]:
    """Create multi-depth drifting bokeh circles: (x, y, radius, vx, vy, alpha)."""
    rng = np.random.default_rng(seed)
    return [
        (
            float(rng.uniform(0.0, 1.0)),
            float(rng.uniform(0.0, 1.0)),
            float(rng.uniform(28.0, 110.0)),
            float(rng.uniform(-0.012, 0.012)),
            float(rng.uniform(-0.025, -0.006)),
            int(rng.integers(10, 28)),
        )
        for _ in range(count)
    ]


def draw_bokeh_orbs(
    draw: ImageDraw.ImageDraw,
    orbs: Sequence[Tuple[float, float, float, float, float, int]],
    t: float,
    width: int,
    height: int,
    tint: RGB,
) -> None:
    """Render soft atmospheric bokeh orbs drifting across the background plane."""
    for ox, oy, r, vx, vy, alpha in orbs:
        cx = ((ox + t * vx) % 1.0) * width
        cy = ((oy + t * vy) % 1.0) * height
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(tint[0], tint[1], tint[2], alpha))


def draw_light_sweep(
    overlay: Image.Image,
    box: Tuple[int, int, int, int],
    progress: float,
    alpha: int = 42,
    band_w: int = 130,
) -> None:
    """Draw a diagonal glossy shimmer sweep clipped to a rectangular card area."""
    p = clamp01(progress)
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0 or p <= 0.0 or p >= 1.0:
        return
    sweep = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sweep)
    sx = -band_w + (w + band_w * 2) * p
    poly = [(sx, 0), (sx + band_w, 0), (sx + band_w - h * 0.35, h), (sx - h * 0.35, h)]
    sd.polygon(poly, fill=(255, 255, 255, alpha))
    overlay.alpha_composite(sweep, (x0, y0))


def draw_active_word_caption(
    draw: ImageDraw.ImageDraw,
    words: Sequence[str],
    active_idx: int,
    font: ImageFont.FreeTypeFont,
    cx: float,
    cy: float,
    active_color: RGBA = (56, 189, 248, 255),
    normal_color: RGBA = (255, 255, 255, 235),
    space_px: int = 16,
    rtl: bool = True,
) -> None:
    """Render Reels/TikTok-style living captions highlighting the currently spoken word."""
    if not words:
        return
    indices = list(range(len(words) - 1, -1, -1)) if rtl else list(range(len(words)))
    kw = rtl_kwargs("rtl" if rtl else None)
    measured = []
    total_w = 0.0
    for pos, idx in enumerate(indices):
        word = words[idx]
        drawn = word if (not rtl or RAQM_OK) else rtl_text(word)
        bb = draw.textbbox((0, 0), drawn, font=font, **kw)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        measured.append((idx, drawn, bb, w, h))
        total_w += w + (space_px if pos < len(indices) - 1 else 0)

    x = cx - total_w / 2.0
    for idx, word, bb, w, h in measured:
        is_active = idx == active_idx
        y = cy - h / 2.0 - bb[1] - (4 if is_active else 0)
        if is_active:
            draw.rounded_rectangle(
                (x - 12, cy - h / 2 - 10, x + w + 12, cy + h / 2 + 10),
                radius=14,
                fill=(12, 10, 18, 210),
                outline=(active_color[0], active_color[1], active_color[2], 235),
                width=2,
            )
        draw.text((x, y), word, font=font, fill=active_color if is_active else normal_color, **kw)
        x += w + space_px

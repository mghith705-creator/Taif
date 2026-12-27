"""Cinematic transitions & masks for طيف (Taif).

Beyond the plain cross-dissolve, this module renders directional wipes, slide,
zoom-through, circular/diamond iris, blur, pixelate, flash, luma and spin
transitions as raw RGB frame lists.  Frames are returned as uint8 RGB arrays
ready for ``video_kit.FFmpegVideoWriter``.

All transitions degrade gracefully to a cross-fade if given odd input.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np

try:
    import cv2
    _HAS_CV2 = True
except Exception:  # pragma: no cover
    _HAS_CV2 = False


TRANSITION_KINDS: Tuple[str, ...] = (
    "fade", "fade_black", "fade_white", "wipe_left", "wipe_right",
    "wipe_up", "wipe_down", "slide_left", "slide_right", "zoom_in",
    "zoom_out", "circle", "diamond", "blur", "pixelate", "flash",
    "luma", "spin",
)


def _ease(t: float, kind: str = "in_out") -> float:
    t = max(0.0, min(1.0, float(t)))
    if kind == "linear":
        return t
    if kind == "out":
        return 1.0 - (1.0 - t) ** 3
    if kind == "in":
        return t ** 3
    return t * t * (3.0 - 2.0 * t)


def _as_rgb(img) -> np.ndarray:
    arr = np.asarray(img)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    if arr.shape[-1] == 4:
        arr = arr[:, :, :3]
    return np.ascontiguousarray(arr.astype(np.uint8))


def _blend(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    return np.clip(a.astype(np.float32) * (1.0 - t) + b.astype(np.float32) * t, 0, 255).astype(np.uint8)


def _resize(arr: np.ndarray, size: Tuple[int, int]) -> np.ndarray:
    if not _HAS_CV2:
        from PIL import Image
        return np.asarray(Image.fromarray(arr).resize(size, Image.Resampling.BILINEAR))
    return cv2.resize(arr, size, interpolation=cv2.INTER_LINEAR)


def _wipe_mask(shape: Tuple[int, int, int], t: float, direction: str) -> np.ndarray:
    h, w = shape[:2]
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    if direction == "left":
        m = (xs <= t).astype(np.float32)
    elif direction == "right":
        m = (xs >= 1.0 - t).astype(np.float32)
    elif direction == "up":
        m = (ys <= t).astype(np.float32)
    else:  # down
        m = (ys >= 1.0 - t).astype(np.float32)
    return np.repeat(m[:, :, None], 3, axis=2)


def _shape_mask(shape: Tuple[int, int, int], t: float, kind: str) -> np.ndarray:
    h, w = shape[:2]
    cx, cy = w / 2.0, h / 2.0
    xs = np.arange(w, dtype=np.float32)[None, :] - cx
    ys = np.arange(h, dtype=np.float32)[:, None] - cy
    max_r = math.hypot(w, h) / 2.0
    if kind == "circle":
        d = np.sqrt(xs ** 2 + ys ** 2) / max_r
    else:  # diamond
        d = (np.abs(xs) + np.abs(ys)) / max_r
    m = (d <= t * 1.2).astype(np.float32)
    if _HAS_CV2 and m.shape[0] > 64:
        m = cv2.GaussianBlur(m, (0, 0), sigmaX=max(2.0, w * 0.004))
    return np.repeat(m[:, :, None], 3, axis=2)


def _rotate(arr: np.ndarray, angle_deg: float) -> np.ndarray:
    h, w = arr.shape[:2]
    if not _HAS_CV2:
        from PIL import Image
        return np.asarray(Image.fromarray(arr).rotate(angle_deg, resample=Image.Resampling.BILINEAR))
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)
    return cv2.warpAffine(arr, M, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT_101)


def render_transition(img_a, img_b, kind: str = "fade", duration: float = 0.6,
                      fps: int = 30, ease: str = "in_out") -> List[np.ndarray]:
    """Return the list of RGB frames for a transition from A to B."""
    a = _as_rgb(img_a)
    b = _as_rgb(img_b)
    if a.shape != b.shape:
        b = _resize(b, (a.shape[1], a.shape[0]))
    h, w = a.shape[:2]
    n = max(2, int(round(duration * fps)))
    frames: List[np.ndarray] = []

    if kind == "fade":
        for i in range(n):
            frames.append(_blend(a, b, _ease(i / (n - 1), ease)))
        return frames

    if kind in ("fade_black", "fade_white"):
        mid = np.zeros_like(a) if kind == "fade_black" else np.full_like(a, 255)
        for i in range(n):
            t = i / (n - 1)
            frames.append(_blend(a, mid, _ease(t * 2.0 if t < 0.5 else 1.0, ease))
                         if t < 0.5 else _blend(mid, b, _ease((t - 0.5) * 2.0, ease)))
        return frames

    if kind in ("wipe_left", "wipe_right", "wipe_up", "wipe_down"):
        direction = kind.split("_")[1]
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            m = _wipe_mask(a.shape, t, direction)
            frames.append(np.clip(a.astype(np.float32) * (1 - m) + b.astype(np.float32) * m,
                                 0, 255).astype(np.uint8))
        return frames

    if kind in ("slide_left", "slide_right"):
        sign = -1.0 if kind == "slide_left" else 1.0
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            shift = int(round(sign * t * w))
            canvas = np.zeros_like(a)
            if shift < 0:  # a exits left, b enters right
                canvas[:, :w + shift] = a[:, -shift:]
                canvas[:, w + shift:] = b[:, : -shift]
            else:
                canvas[:, shift:] = a[:, :w - shift]
                canvas[:, :shift] = b[:, w - shift:]
            frames.append(canvas)
        return frames

    if kind in ("zoom_in", "zoom_out"):
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            if kind == "zoom_in":
                sa = 1.0 + 0.9 * t
                frame = _resize(a, (int(w * sa), int(h * sa)))
                frame = frame[(frame.shape[0] - h) // 2:(frame.shape[0] - h) // 2 + h,
                              (frame.shape[1] - w) // 2:(frame.shape[1] - w) // 2 + w]
                frames.append(_blend(frame, b, max(0.0, t - 0.5) * 2.0))
            else:
                sa = max(0.08, 1.0 - 0.9 * t)
                frame = _resize(a, (max(2, int(w * sa)), max(2, int(h * sa))))
                canvas = b.copy()
                y0, x0 = (h - frame.shape[0]) // 2, (w - frame.shape[1]) // 2
                canvas[y0:y0 + frame.shape[0], x0:x0 + frame.shape[1]] = frame
                frames.append(canvas)
        return frames

    if kind in ("circle", "diamond"):
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            m = _shape_mask(a.shape, t, kind)
            frames.append(np.clip(a.astype(np.float32) * (1 - m) + b.astype(np.float32) * m,
                                 0, 255).astype(np.uint8))
        return frames

    if kind == "blur":
        for i in range(n):
            t = i / (n - 1)
            k = int(abs(t - 0.5) * 2.0 * 12) * 2 + 1
            if _HAS_CV2 and k > 1:
                fa = cv2.GaussianBlur(a, (k, k), 0)
                fb = cv2.GaussianBlur(b, (k, k), 0)
            else:
                fa, fb = a, b
            frames.append(_blend(fa, fb, _ease(t, ease)))
        return frames

    if kind == "pixelate":
        for i in range(n):
            t = i / (n - 1)
            block = int(4 + abs(t - 0.5) * 2.0 * 60)
            if _HAS_CV2:
                small = cv2.resize(a, (max(2, w // block), max(2, h // block)),
                                   interpolation=cv2.INTER_LINEAR)
                fa = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
            else:
                fa = a
            frames.append(_blend(fa, b, _ease(t, ease)))
        return frames

    if kind == "flash":
        for i in range(n):
            t = i / (n - 1)
            if t < 0.5:
                frames.append(_blend(a, np.full_like(a, 255), _ease(t * 2.0, ease)))
            else:
                frames.append(_blend(np.full_like(a, 255), b, _ease((t - 0.5) * 2.0, ease)))
        return frames

    if kind == "luma":
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            lum = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])
            m = ((lum > (t * 320.0)).astype(np.float32))[:, :, None]
            m = np.repeat(m, 3, axis=2)
            frames.append(np.clip(a.astype(np.float32) * (1 - m) + b.astype(np.float32) * m,
                                 0, 255).astype(np.uint8))
        return frames

    if kind == "spin":
        for i in range(n):
            t = _ease(i / (n - 1), ease)
            frame = _rotate(a, 25.0 * t) if t < 0.5 else _rotate(b, 25.0 * (1.0 - t))
            frames.append(_blend(frame, b if t >= 0.5 else a, abs(t - 0.5) * 2.0))
        return frames

    # unknown kind -> plain fade
    return render_transition(a, b, "fade", duration, fps, ease)


def transition_for_beat(index: int, total: int, style: str = "cinematic") -> str:
    """Pick a transition for a scene cut, deterministic and varied."""
    if style == "cinematic":
        pool = ("wipe_left", "wipe_down", "zoom_in", "blur", "fade_black",
                "circle", "slide_right", "luma")
    elif style == " energetic":
        pool = ("flash", "pixelate", "zoom_in", "spin", "wipe_right", "slide_left")
    else:
        pool = ("fade", "wipe_up", "blur")
    if style == "energetic":
        pool = ("flash", "pixelate", "zoom_in", "spin", "wipe_right", "slide_left")
    return pool[index % len(pool)]


def apply_transition_to_frames(frames_a: Sequence[np.ndarray],
                               frames_b: Sequence[np.ndarray], kind: str,
                               duration: float = 0.6, fps: int = 30) -> List[np.ndarray]:
    """Build a transition between the last frame of A and the first of B."""
    if not frames_a or not frames_b:
        return list(frames_a) + list(frames_b)
    return render_transition(frames_a[-1], frames_b[0], kind, duration, fps)


# ---------------------------------------------------------------------------
# FFmpeg xfade chain (works on finished videos; older FFmpeg builds without
# the xfade filter report ``skipped`` instead of failing the production).
# ---------------------------------------------------------------------------

_XFADE_NAMES = {
    "fade": "fade", "fade_black": "fadeblack", "fade_white": "fadewhite",
    "wipe_left": "wipeleft", "wipe_right": "wiperight",
    "wipe_up": "wipeup", "wipe_down": "wipedown",
    "slide_left": "slideleft", "slide_right": "slideright",
    "circle": "circleopen", "diamond": "circleopen",
    "zoom_in": "fade", "zoom_out": "fade", "blur": "fade",
    "pixelate": "fade", "flash": "fadewhite", "luma": "fade", "spin": "fade",
}


def _ff_duration(path: str) -> float:
    try:
        import subprocess as _sp
        out = _sp.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", path], text=True)
        return float(out.strip())
    except Exception:
        return 0.0


def apply_xfade_chain(video_path: str, out_path: str, cuts: Sequence[float],
                      kinds: Optional[Sequence[str]] = None,
                      duration: float = 0.5, style: str = "cinematic") -> dict:
    """Apply xfade transitions at the given scene cuts of a finished video.

    ``cuts`` are scene start times (seconds, including 0.0).  Returns a report;
    ``{"skipped": True, ...}`` when there is nothing to do or the local FFmpeg
    lacks the xfade filter.
    """
    import os as _os
    import subprocess as _sp

    cuts = sorted(float(c) for c in cuts if c is not None)
    total = _ff_duration(video_path)
    if total <= 0 or len(cuts) < 2:
        return {"skipped": True, "reason": "single_scene", "path": video_path}
    # probe xfade availability
    probe = _sp.run(["ffmpeg", "-hide_banner", "-h", "filter=xfade"],
                    stdout=_sp.PIPE, stderr=_sp.STDOUT, text=True)
    if "Unknown filter" in (probe.stdout or ""):
        return {"skipped": True, "reason": "xfade_unavailable", "path": video_path}

    n_seg = len(cuts)
    bounds = cuts + [total]
    kinds = list(kinds or []) + [None] * n_seg
    parts: List[str] = [f"[0:v]split={n_seg}" + "".join(f"[sv{i}]" for i in range(n_seg))]
    parts.append("[0:a]asplit=" + "".join(f"[sa{i}]" for i in range(n_seg)))
    for i in range(n_seg):
        s, e = bounds[i], bounds[i + 1]
        parts.append(f"[sv{i}]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}]")
        parts.append(f"[sa{i}]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{i}]")
    cur_v, cur_a = "v0", "a0"
    for k in range(n_seg - 1):
        kind = kinds[k] or transition_for_beat(k, n_seg, style)
        xname = _XFADE_NAMES.get(kind, "fade")
        offset = max(0.0, cuts[k + 1] - duration * (k + 1))
        parts.append(f"[{cur_v}][v{k + 1}]xfade=transition={xname}:duration={duration:.3f}"
                     f":offset={offset:.3f}[vx{k}]")
        parts.append(f"[{cur_a}][a{k + 1}]acrossfade=d={duration:.3f}:c1=tri:c2=tri[ax{k}]")
        cur_v, cur_a = f"vx{k}", f"ax{k}"
    fc = ";".join(parts)
    _os.makedirs(_os.path.dirname(_os.path.abspath(out_path)), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-i", video_path, "-filter_complex", fc,
           "-map", f"[{cur_v}]", "-map", f"[{cur_a}]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", out_path, "-loglevel", "error"]
    try:
        _sp.check_call(cmd)
        return {"path": out_path, "skipped": False, "cuts": cuts,
                "kinds": [kinds[k] or transition_for_beat(k, n_seg, style)
                          for k in range(n_seg - 1)],
                "duration": duration}
    except _sp.CalledProcessError:
        return {"skipped": True, "reason": "ffmpeg_failed", "path": video_path}

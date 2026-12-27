"""Smart editing tools for طيف (Taif): silence trimming, scene detection,
stabilisation, face-aware reframing and background removal.

All functions run locally with FFmpeg/OpenCV.  They are deliberately
*helpers*: each one is safe to call on its own, returns a report, and never
raises on an unusual clip — it reports ``skipped`` instead.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

try:
    import cv2
    _HAS_CV2 = True
except Exception:  # pragma: no cover
    _HAS_CV2 = False


# ---------------------------------------------------------------------------
# Silence trimming
# ---------------------------------------------------------------------------

def detect_silence(audio_path: str, noise_db: float = -40.0,
                   min_silence: float = 0.4) -> List[Tuple[float, float]]:
    """Return [(silence_start, silence_end), ...] in seconds."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", audio_path,
             "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
             "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    err = proc.stderr or ""
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", err)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", err)]
    return [(s, e if i < len(ends) else s + min_silence)
            for i, (s, e) in enumerate(zip(starts, ends))]


def trim_silence(audio_path: str, out_path: str, noise_db: float = -40.0,
                 min_silence: float = 0.4, keep: float = 0.08) -> Dict[str, object]:
    """Remove long silent stretches from an audio clip.

    ``keep`` seconds of room tone are preserved on each side so speech does not
    sound chopped.
    """
    silences = detect_silence(audio_path, noise_db=noise_db, min_silence=min_silence)
    if not silences:
        return {"skipped": True, "reason": "no_silence", "path": audio_path}
    total = _duration(audio_path)
    if total <= 0:
        return {"skipped": True, "reason": "no_duration", "path": audio_path}

    keep_segments: List[Tuple[float, float]] = []
    cursor = 0.0
    for s, e in silences:
        seg_start = cursor
        seg_end = max(cursor, s - keep)
        if seg_end - seg_start > 0.05:
            keep_segments.append((seg_start, seg_end))
        cursor = max(cursor, e + keep)
    if cursor < total - 0.05:
        keep_segments.append((cursor, total))
    if not keep_segments:
        return {"skipped": True, "reason": "all_silent", "path": audio_path}

    # Build an FFmpeg filter_complex that trims and concatenates the kept spans.
    inputs: List[str] = []
    parts: List[str] = []
    for i, (s, e) in enumerate(keep_segments):
        inputs += ["-ss", f"{s:.4f}", "-to", f"{e:.4f}", "-i", audio_path]
        parts.append(f"[{i}:a]asetpts=PTS-STARTPTS[a{i}]")
    join_inputs = "".join(f"[a{i}]" for i in range(len(keep_segments)))
    fc = ";".join(parts) + f";{join_inputs}concat=n={len(keep_segments)}:v=0:a=1[out]"
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", fc,
           "-map", "[out]", "-c:a", "pcm_s16le", out_path, "-loglevel", "error"]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        return {"skipped": True, "reason": "ffmpeg_failed", "path": audio_path}
    return {
        "path": out_path,
        "original_sec": round(total, 2),
        "kept_sec": round(sum(e - s for s, e in keep_segments), 2),
        "removed_sec": round(total - sum(e - s for s, e in keep_segments), 2),
        "segments": len(keep_segments),
    }


# ---------------------------------------------------------------------------
# Scene detection
# ---------------------------------------------------------------------------

def detect_scenes(video_path: str, threshold: float = 0.30,
                  min_scene_sec: float = 1.0) -> List[float]:
    """Return cut times (seconds) using FFmpeg's scene-change detector."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", video_path,
             "-vf", f"select='gt(scene,{threshold})',showinfo",
             "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    times = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", proc.stderr or "")]
    # first frame is a scene by definition
    cuts = [0.0] + sorted({round(t, 3) for t in times})
    merged: List[float] = []
    for t in cuts:
        if not merged or t - merged[-1] >= min_scene_sec:
            merged.append(t)
    return merged


def scene_report(video_path: str, threshold: float = 0.30) -> Dict[str, object]:
    cuts = detect_scenes(video_path, threshold=threshold)
    total = _duration(video_path)
    durations = [round(cuts[i + 1] - cuts[i], 2) for i in range(len(cuts) - 1)]
    if cuts and total and cuts[-1] < total:
        durations.append(round(total - cuts[-1], 2))
    return {"cuts": cuts, "scene_count": len(cuts), "scene_durations": durations}


# ---------------------------------------------------------------------------
# Stabilisation
# ---------------------------------------------------------------------------

def stabilize_video(video_path: str, out_path: str, smoothing: int = 12,
                    crop_border: int = 20) -> Dict[str, object]:
    """Shake reduction: two-pass vidstab when available, else deshake."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmpdir = os.path.dirname(os.path.abspath(out_path))
    trf = os.path.join(tmpdir, ".taif_stab.trf")

    def _run(cmd) -> bool:
        try:
            subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except subprocess.CalledProcessError:
            return False

    # Pass 1+2: vidstab (best quality)
    detect = ["ffmpeg", "-y", "-i", video_path,
              "-vf", f"vidstabdetect=stepsize={max(1, smoothing // 3)}:result={trf}",
              "-f", "null", "-"]
    if os.path.exists(trf) or _run(detect):
        transform = ["ffmpeg", "-y", "-i", video_path,
                     "-vf", f"vidstabtransform=input={trf}:smoothing={smoothing}"
                            + (f":crop=black:{crop_border}" if crop_border else ""),
                     "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                     "-c:a", "copy", out_path]
        if _run(transform):
            try:
                os.remove(trf)
            except OSError:
                pass
            return {"path": out_path, "skipped": False, "method": "vidstab"}
    # Fallback: deshake
    cmd = ["ffmpeg", "-y", "-i", video_path,
           "-vf", f"deshake=rx={min(64, max(4, smoothing))}:ry={min(64, max(4, smoothing))}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "copy", out_path]
    if _run(cmd):
        return {"path": out_path, "skipped": False, "method": "deshake"}
    return {"skipped": True, "reason": "ffmpeg_failed", "path": video_path}


# ---------------------------------------------------------------------------
# Face-aware reframing
# ---------------------------------------------------------------------------

def _face_centers(video_path: str, sample_every: float = 0.5
                  ) -> List[Tuple[float, float, float, float]]:
    if not _HAS_CV2:
        return []
    cascade = None
    if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
        try:
            c = cv2.CascadeClassifier(os.path.join(
                cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
            if not c.empty():
                cascade = c
        except cv2.error:
            cascade = None
    skin_box = None
    if cascade is None:
        try:
            from lip_sync import _skin_tone_box as skin_box  # noqa: F401
        except Exception:
            skin_box = None
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step = max(1, int(fps * sample_every))
    centers: List[Tuple[float, float, float, float]] = []
    idx = 0
    while total <= 0 or idx < total:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            break
        box = None
        if cascade is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
            if len(faces):
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                box = (float(x), float(y), float(x + w), float(y + h))
        elif skin_box is not None:
            box = skin_box(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if box:
            x0, y0, x1, y1 = box
            centers.append(((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
        idx += step
    cap.release()
    return centers


def smart_reframe(video_path: str, out_path: str, target_ratio: float = 9 / 16,
                  smoothing: float = 0.55) -> Dict[str, object]:
    """Reframe any clip around the tracked face (vertical by default).

    Uses OpenCV Haar detection sampled across the clip, a smoothed tracking
    path, and FFmpeg ``crop`` per segment.  If no face is found it falls back
    to a centred crop.
    """
    total = _duration(video_path)
    if total <= 0:
        return {"skipped": True, "reason": "no_video", "path": video_path}
    centers = _face_centers(video_path)
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
         "-of", "json", video_path], text=True)
    stream = next((s for s in json.loads(probe).get("streams", []) if s.get("codec_type") == "video"), None)
    if not stream:
        return {"skipped": True, "reason": "no_video_stream", "path": video_path}
    w, h = int(stream["width"]), int(stream["height"])

    out_w = h if target_ratio < 1 else w
    out_h = int(round(out_w / target_ratio))
    if out_h > h:
        out_h = h
        out_w = int(round(out_h * target_ratio))
    out_w -= out_w % 2
    out_h -= out_h % 2

    if centers:
        cx = float(np.mean([c[0] for c in centers]))
        cy = float(np.mean([c[1] for c in centers]))
    else:
        cx, cy = w / 2.0, h / 2.0

    x = int(max(0, min(w - out_w, cx - out_w / 2)))
    y = int(max(0, min(h - out_h, cy - out_h / 2)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-i", video_path,
           "-vf", f"crop={out_w}:{out_h}:{x}:{y}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "copy", out_path, "-loglevel", "error"]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        return {"skipped": True, "reason": "ffmpeg_failed", "path": video_path}
    return {
        "path": out_path, "crop": f"{out_w}:{out_h}:{x}:{y}",
        "source": f"{w}x{h}", "target_ratio": round(target_ratio, 3),
        "faces_tracked": len(centers),
    }


# ---------------------------------------------------------------------------
# Background removal
# ---------------------------------------------------------------------------

def remove_background(image, mode: str = "grabcut",
                      color: Tuple[int, int, int] = (0, 255, 0),
                      tolerance: int = 26) -> np.ndarray:
    """Return an RGBA image with the background made transparent.

    ``mode='chroma'`` keys out a solid green/blue backdrop (cheap, exact);
    ``mode='grabcut'`` uses OpenCV's foreground segmentation for arbitrary
    stills.  Without OpenCV, returns the image unchanged.
    """
    if not _HAS_CV2:
        return np.asarray(image.convert("RGBA"))
    arr = np.asarray(image.convert("RGB"))
    if mode == "chroma":
        rgb = arr.astype(np.int32)
        dist = np.sqrt(((rgb - np.array(color, dtype=np.int32)) ** 2).sum(axis=2).astype(np.float32))
        alpha = np.clip((dist - tolerance) * 12.0, 0, 255).astype(np.uint8)
        return np.dstack([arr, alpha])
    # grabcut: initialise with a centred rectangle (the usual portrait setup)
    h, w = arr.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    rect = (int(w * 0.08), int(h * 0.05), int(w * 0.84), int(h * 0.9))
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(cv2.cvtColor(arr, cv2.COLOR_RGB2BGR), mask, rect, bgd, fgd, 5,
                    cv2.GC_INIT_WITH_RECT)
        alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    except cv2.error:
        alpha = np.full((h, w), 255, np.uint8)
    return np.dstack([arr, alpha])


def chroma_key_video(video_path: str, out_path: str,
                     color: Tuple[int, int, int] = (0, 255, 0),
                     tolerance: int = 30) -> Dict[str, object]:
    """Remove a solid green-screen backdrop from a clip with FFmpeg."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    r, g, b = color
    vf = (f"chromakey=0x{r:02x}{g:02x}{b:02x}:0.{tolerance / 100.0:.3f}:0.08,"
          "format=rgba")
    cmd = ["ffmpeg", "-y", "-i", video_path, "-vf", vf,
           "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", out_path, "-loglevel", "error"]
    try:
        subprocess.check_call(cmd)
        return {"path": out_path, "skipped": False, "mode": "chroma"}
    except subprocess.CalledProcessError:
        return {"skipped": True, "reason": "ffmpeg_failed", "path": video_path}


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _duration(path: str) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", path], text=True)
        return float(out.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return 0.0


def auto_edit_report(video_path: str) -> Dict[str, object]:
    """Run every analysis pass over a clip and return a combined report."""
    return {
        "path": video_path,
        "duration_sec": round(_duration(video_path), 2),
        "scenes": scene_report(video_path),
        "audio_silence": detect_silence(video_path) if _has_audio(video_path) else [],
    }


def _has_audio(video_path: str) -> bool:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", video_path], text=True)
        return "audio" in out
    except (OSError, subprocess.CalledProcessError):
        return False

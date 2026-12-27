"""Lip-sync for طيف (Taif): audio-driven mouth animation on a face image.

Two backends, one interface:

* ``render_lip_sync_video`` — the built-in conservative local engine.  It
  analyses the voice clip (energy in the 300-3000 Hz speech band), converts
  that into a mouth-openness signal, then vertically deforms the mouth region
  of the face and paints a dark mouth cavity.  No network, no weights, no
  external model; it is deliberately safe (it never invents a face) and works
  on any portrait or character illustration.

* ``try_musetalk`` — if the optional MuseTalk package and its weights are
  installed in the host environment, this shells out to it for a learned
  lip-sync.  The studio never *requires* it; the built-in engine is the
  default and MuseTalk is an opt-in upgrade.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

from video_kit import FFmpegVideoWriter


# ---------------------------------------------------------------------------
# Face / mouth localisation
# ---------------------------------------------------------------------------

def _skin_tone_box(arr: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
    """Largest skin-coloured region — a robust no-weights face approximation."""
    if not hasattr(cv2, "cvtColor"):
        return None
    try:
        hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
        mask = cv2.inRange(hsv, (0, 38, 60), (26, 190, 255))
        mask |= cv2.inRange(hsv, (162, 38, 60), (179, 190, 255))
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return None
        c = max(cnts, key=cv2.contourArea)
        if cv2.contourArea(c) < (arr.shape[0] * arr.shape[1]) * 0.015:
            return None
        x, y, w, h = cv2.boundingRect(c)
        return (int(x), int(y), int(x + w), int(y + h))
    except cv2.error:
        return None


def detect_face_box(image: Image.Image) -> Optional[Tuple[int, int, int, int]]:
    """Locate the face: Haar cascade when available, else skin-tone segmentation."""
    arr = np.asarray(image.convert("RGB"))
    if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
        try:
            casc_path = os.path.join(cv2.data.haarcascades,
                                     "haarcascade_frontalface_default.xml")
            cascade = cv2.CascadeClassifier(casc_path)
            if not cascade.empty():
                gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
                faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5,
                                                 minSize=(60, 60))
                if len(faces):
                    faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
                    x, y, w, h = [int(v) for v in faces[0]]
                    return (x, y, x + w, y + h)
        except cv2.error:
            pass
    return _skin_tone_box(arr)


def mouth_box_from_face(face_box: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    """Lower-middle third of the face = mouth region."""
    x0, y0, x1, y1 = face_box
    w, h = x1 - x0, y1 - y0
    return (int(x0 + 0.26 * w), int(y0 + 0.60 * h),
            int(x0 + 0.76 * w), int(y0 + 0.92 * h))


def default_mouth_box(width: int, height: int) -> Tuple[int, int, int, int]:
    return (int(width * 0.32), int(height * 0.66),
            int(width * 0.68), int(height * 0.90))


def resolve_mouth_box(image: Image.Image,
                      mouth_box: Optional[Tuple[int, int, int, int]] = None,
                      auto_detect: bool = True) -> Tuple[int, int, int, int]:
    if mouth_box is not None:
        return mouth_box
    if auto_detect:
        face = detect_face_box(image)
        if face is not None:
            return mouth_box_from_face(face)
    return default_mouth_box(*image.size)


# ---------------------------------------------------------------------------
# Audio analysis -> mouth openness
# ---------------------------------------------------------------------------

def _read_pcm(audio_path: str, sr: int = 16000) -> Optional[np.ndarray]:
    """Decode any audio file to mono float32 PCM at ``sr`` with FFmpeg."""
    cmd = ["ffmpeg", "-v", "error", "-i", audio_path,
           "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"]
    try:
        raw = subprocess.check_output(cmd)
    except (OSError, subprocess.SubprocessError):
        return None
    if not raw:
        return None
    return np.frombuffer(raw, dtype=np.float32)


def estimate_openness(audio_path: str, times: Sequence[float], sr: int = 16000,
                      band_lo: float = 300.0, band_hi: float = 3000.0,
                      smooth: float = 0.28) -> List[float]:
    """Estimate mouth openness in [0, 1] for each timestamp from speech energy."""
    pcm = _read_pcm(audio_path, sr=sr)
    if pcm is None or len(pcm) < sr // 10:
        return [0.0 for _ in times]
    win = max(64, int(0.025 * sr))
    hop = max(32, int(0.010 * sr))
    n_frames = max(1, (len(pcm) - win) // hop)
    energy = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        seg = pcm[i * hop: i * hop + win]
        if len(seg) < win:
            break
        window = seg * np.hanning(len(seg)).astype(np.float32)
        spec = np.abs(np.fft.rfft(window))
        freqs = np.fft.rfftfreq(len(seg), 1.0 / sr)
        mask = (freqs >= band_lo) & (freqs <= band_hi)
        energy[i] = float(np.sqrt(np.mean(spec[mask] ** 2))) if mask.any() else 0.0

    if n_frames <= 1 or float(np.max(energy)) <= 1e-9:
        return [0.0 for _ in times]

    energy = energy / float(np.max(energy))
    # light temporal smoothing
    if smooth > 0:
        k = max(1, int(smooth / 0.010))
        kernel = np.ones(k, dtype=np.float32) / k
        energy = np.convolve(energy, kernel, mode="same")

    total = len(pcm) / sr
    out: List[float] = []
    for t in times:
        idx = int((max(0.0, min(total, float(t))) / total) * (n_frames - 1))
        v = float(energy[idx])
        # speech energy is noisy; squash for a stable, readable signal
        out.append(max(0.0, min(1.0, max(0.0, (v - 0.08) / 0.62) ** 1.15)))
    return out


# ---------------------------------------------------------------------------
# Frame deformation
# ---------------------------------------------------------------------------

def deform_mouth(image: Image.Image, box: Tuple[int, int, int, int],
                 openness: float, strength: float = 1.0,
                 mouth_color: Tuple[int, int, int] = (58, 26, 22)) -> Image.Image:
    """Open the mouth: vertically stretch the region + paint a mouth cavity."""
    if openness <= 0.02:
        return image
    img = np.asarray(image.convert("RGB")).copy()
    h_img, w_img = img.shape[:2]
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w_img, x1), min(h_img, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return image

    region = img[y0:y1, x0:x1].astype(np.float32)
    rh, rw = region.shape[:2]
    grow = 1.0 + 1.5 * strength * openness
    new_h = max(4, int(round(rh * grow)))
    stretched = cv2.resize(region.astype(np.uint8), (rw, new_h),
                           interpolation=cv2.INTER_LINEAR).astype(np.float32)

    # keep the mouth centred on its original horizontal axis, anchored low
    top = int(round(rh * (1.0 - grow) * 0.45))
    canvas = np.zeros((rh, rw, 3), dtype=np.float32)
    src_y0 = max(0, -top)
    dst_y0 = max(0, top)
    copy_h = min(new_h - src_y0, rh - dst_y0)
    if copy_h > 0:
        canvas[dst_y0:dst_y0 + copy_h] = stretched[src_y0:src_y0 + copy_h]

    # soft blend at the seam so the stretch does not look like a cut
    seam = 3
    if dst_y0 > 0:
        canvas[:dst_y0 + seam] = (canvas[:dst_y0 + seam] * 0.55
                                  + region[:dst_y0 + seam] * 0.45)
    img[y0:y1, x0:x1] = np.clip(canvas, 0, 255).astype(np.uint8)

    # paint the cavity as a dark rounded shape whose height follows openness
    pil = Image.fromarray(img)
    draw = ImageDraw.Draw(pil)
    pad = int(rw * 0.10)
    cw = max(4, int((x1 - x0) * (0.42 + 0.20 * openness)))
    ch = max(2, int((y1 - y0) * (0.10 + 1.05 * openness)))
    cx = (x0 + x1) // 2
    cy = int(y0 + (y1 - y0) * (0.45 + 0.18 * openness))
    draw.ellipse((cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2), fill=mouth_color)
    return pil


@dataclass
class LipSyncConfig:
    mouth_box: Optional[Tuple[int, int, int, int]] = None
    auto_detect: bool = True
    strength: float = 1.0
    fps: int = 24
    smooth: float = 0.28
    mouth_color: Tuple[int, int, int] = (58, 26, 22)


def render_lip_sync_video(face_path: str, audio_path: str, out_path: str,
                          width: int = 1080, height: int = 1920,
                          duration: Optional[float] = None,
                          config: Optional[LipSyncConfig] = None,
                          crf: int = 21, preset: str = "medium",
                          with_audio: bool = True) -> Dict[str, object]:
    """Render a speaking-portrait clip driven by the voice audio.

    Returns a report dict; the video always renders, even if the face cannot
    be detected (the built-in default mouth box is used).
    """
    cfg = config or LipSyncConfig()
    img = Image.open(face_path).convert("RGB")
    # cover-fit the portrait into the frame
    scale = max(width / img.width, height / img.height)
    nw, nh = int(round(img.width * scale)), int(round(img.height * scale))
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - width) // 2
    top = (nh - height) // 2
    base = img.crop((left, top, left + width, top + height))

    box = resolve_mouth_box(base, cfg.mouth_box, auto_detect=cfg.auto_detect)
    if duration is None:
        try:
            probe = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=nk=1:nw=1", audio_path], text=True)
            duration = float(probe.strip())
        except (OSError, subprocess.SubprocessError, ValueError):
            duration = 5.0
    duration = max(0.5, float(duration))
    fps = max(8, int(cfg.fps))
    n_frames = max(1, int(round(duration * fps)))
    times = [i / fps for i in range(n_frames)]
    openness = estimate_openness(audio_path, times, smooth=cfg.smooth)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    writer = FFmpegVideoWriter(out_path, width, height, fps=fps,
                               audio_path=audio_path if with_audio else None,
                               crf=crf, preset=preset)
    with writer:
        for op in openness:
            frame = deform_mouth(base, box, float(op), strength=cfg.strength,
                                 mouth_color=cfg.mouth_color)
            writer.write_image(frame)

    return {
        "path": out_path,
        "duration_sec": round(duration, 2),
        "frames": n_frames,
        "fps": fps,
        "mouth_box": box,
        "openness_mean": round(float(np.mean(openness)), 3) if openness else 0.0,
        "backend": "builtin",
    }


# ---------------------------------------------------------------------------
# Optional MuseTalk backend
# ---------------------------------------------------------------------------

def musetalk_available() -> bool:
    """True when the optional MuseTalk package and weights are present."""
    if shutil.which("musewtalk") or shutil.which("musetalk") or shutil.which("inference_musetalk"):
        return True
    try:
        import musetalk  # noqa: F401
        return True
    except Exception:
        return False


def try_musetalk(face_path: str, audio_path: str, out_path: str,
                 checkpoint: Optional[str] = None) -> bool:
    """Run MuseTalk if the host has it installed; returns True on success.

    The studio keeps this strictly optional — a missing MuseTalk never blocks
    a production, ``render_lip_sync_video`` is used instead.
    """
    exe = None
    for name in ("musewtalk", "musetalk", "inference_musetalk"):
        exe = shutil.which(name)
        if exe:
            break
    if exe is None:
        try:
            import musetalk  # noqa: F401
            exe = "python3 -m musetalk"
        except Exception:
            return False
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = [exe, "-f", face_path, "-a", audio_path, "-o", out_path]
    if checkpoint:
        cmd += ["-c", checkpoint]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.exists(out_path)
    except (OSError, subprocess.SubprocessError):
        return False

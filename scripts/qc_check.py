#!/usr/bin/env python3
"""Automated QC verifier and contact-sheet generator for طيف (Taif) videos.

Technical checks (codec/dimensions/audio) plus *visual-linguistic* checks:
black/frozen stretches, loudness sanity, duplicate frames, face-shape
heuristics, and Arabic caption sanity (overflow risk, bidi control chars,
tatweel abuse).  Visual findings land in ``warnings``; ``passed`` stays a
purely technical verdict for backward compatibility, ``strict_passed``
requires both.
"""

import json
import os
import re
import subprocess
import sys


_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_BIDI_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069\u200e\u200f\ufeff]")
_TATWEEL_RUN_RE = re.compile(r"\u0640{4,}")


def _ffmpeg_stderr(video_path: str, vf: str) -> str:
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", video_path, "-vf", vf,
             "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        return proc.stderr or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _spans(stderr: str, start_key: str, end_key: str):
    starts = [float(m) for m in re.findall(rf"{start_key}:\s*([0-9.]+)", stderr)]
    ends = [float(m) for m in re.findall(rf"{end_key}:\s*([0-9.]+)", stderr)]
    return [(s, e if i < len(ends) else s) for i, (s, e) in enumerate(zip(starts, ends))]


def _loudness_db(video_path: str):
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", video_path, "-af", "volumedetect",
             "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        err = proc.stderr or ""
    except (OSError, subprocess.SubprocessError):
        return None, None
    mean_m = re.search(r"mean_volume:\s*(-?[0-9.]+) dB", err)
    max_m = re.search(r"max_volume:\s*(-?[0-9.]+) dB", err)
    mean = float(mean_m.group(1)) if mean_m else None
    peak = float(max_m.group(1)) if max_m else None
    return mean, peak


def _sample_gray_frames(video_path: str, count: int = 8, size: int = 64):
    """Return small grayscale frames (list of bytes) or [] when unavailable."""
    try:
        import numpy  # noqa: F401
    except Exception:
        return []
    w = h = size
    cmd = ["ffmpeg", "-v", "error", "-i", video_path,
           "-vf", f"fps=1,scale={w}:{h},format=gray",
           "-frames:v", str(count), "-f", "rawvideo", "-"]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    raw = proc.stdout or b""
    frame_bytes = w * h
    return [raw[i:i + frame_bytes] for i in range(0, len(raw) - frame_bytes + 1, frame_bytes)]


def visual_checks(video_path: str, duration: float = 0.0, texts=None) -> dict:
    """Visual-linguistic QC pass.  Every sub-check fails soft (empty = skip)."""
    warnings: list = []
    report: dict = {
        "black_segments": [],
        "freeze_segments": [],
        "loudness": {},
        "duplicate_frame_ratio": None,
        "face_aspect": None,
        "arabic_text_issues": [],
    }

    black = _spans(_ffmpeg_stderr(video_path, "blackdetect=d=0.5:pix_th=0.10"),
                   "black_start", "black_end")
    report["black_segments"] = [[round(s, 2), round(e, 2)] for s, e in black]
    long_black = [s for s in report["black_segments"] if s[1] - s[0] >= 1.0]
    if long_black:
        warnings.append(f"long_black_segments:{len(long_black)}")

    freeze = _spans(_ffmpeg_stderr(video_path, "freezedetect=n=-60dB:d=1.0"),
                    "freeze_start", "freeze_end")
    report["freeze_segments"] = [[round(s, 2), round(e, 2)] for s, e in freeze]
    if duration and freeze:
        frozen = sum(e - s for s, e in freeze)
        if frozen / max(duration, 1e-6) > 0.45:
            warnings.append("excessive_frozen_frames")

    mean_db, peak_db = _loudness_db(video_path)
    report["loudness"] = {"mean_db": mean_db, "peak_db": peak_db}
    if mean_db is not None and mean_db < -45.0:
        warnings.append("audio_near_silent")
    if peak_db is not None and peak_db > -0.4:
        warnings.append("audio_clipping_risk")

    frames = _sample_gray_frames(video_path)
    if len(frames) >= 3:
        try:
            import numpy as np
            arrs = [np.frombuffer(f, dtype=np.uint8).astype(np.float32) for f in frames]
            dups = sum(1 for i in range(1, len(arrs))
                       if float(np.abs(arrs[i] - arrs[i - 1]).mean()) < 0.35)
            ratio = dups / max(1, len(arrs) - 1)
            report["duplicate_frame_ratio"] = round(ratio, 3)
            if ratio > 0.85:
                warnings.append("mostly_duplicate_frames")
        except Exception:
            pass

    # Face-shape heuristic on sampled frames (skin-tone box aspect ratio).
    try:
        from PIL import Image
        import io as _io
        from lip_sync import _skin_tone_box
        import numpy as np
        aspects = []
        for ts in ([0.5, duration * 0.5, max(0.0, duration - 0.6)] if duration else []):
            try:
                proc = subprocess.run(
                    ["ffmpeg", "-v", "error", "-ss", f"{ts:.2f}", "-i", video_path,
                     "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                im = Image.open(_io.BytesIO(proc.stdout)).convert("RGB")
                box = _skin_tone_box(np.asarray(im))
                if box:
                    bw, bh = box[2] - box[0], box[3] - box[1]
                    cy = (box[1] + box[3]) / 2.0
                    # plausibility gate: a face-sized region in the upper 2/3
                    plausible = (
                        bh > 0
                        and 0.05 * im.width < bw < 0.85 * im.width
                        and 0.10 * im.height < bh < 0.80 * im.height
                        and cy < 0.70 * im.height
                    )
                    if plausible:
                        aspects.append(round(bw / bh, 3))
            except Exception:
                continue
        if aspects:
            report["face_aspect"] = aspects
            bad = [a for a in aspects if a < 0.45 or a > 1.25]
            if aspects and len(bad) == len(aspects):
                warnings.append("possible_face_distortion")
    except Exception:
        pass

    if texts:
        report["arabic_text_issues"] = check_arabic_texts(texts)
        report["arabic_text_issues"] and warnings.append("arabic_text_issues")
    report["warnings"] = warnings
    return report


def check_arabic_texts(texts) -> list:
    """Heuristic Arabic caption sanity checks (no rendering needed)."""
    issues: list = []
    for i, t in enumerate(texts or []):
        text = str(t or "")
        if not text.strip():
            issues.append({"line": i, "issue": "empty_caption"})
            continue
        if _ARABIC_RE.search(text):
            if len(text) > 48:
                issues.append({"line": i, "issue": "long_line_overflow_risk",
                               "chars": len(text)})
            if _BIDI_RE.search(text):
                issues.append({"line": i, "issue": "bidi_control_chars"})
            if _TATWEEL_RUN_RE.search(text):
                issues.append({"line": i, "issue": "excessive_tatweel"})
            if text.count("؟") + text.count("?") > 1:
                issues.append({"line": i, "issue": "repeated_question_marks"})
    return issues


def inspect_video(video_path: str, out_dir: str | None = None, texts=None) -> dict:
    if not os.path.exists(video_path):
        raise FileNotFoundError(video_path)

    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size",
            "-show_entries", "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate,channels",
            "-of", "json",
            video_path,
        ],
        text=True,
    )
    info = json.loads(raw)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration", 0.0))
    size_mb = round(int(info.get("format", {}).get("size", 0)) / (1024 * 1024), 2)

    checks = {
        "has_video": v_stream is not None,
        "codec_h264": bool(v_stream and v_stream.get("codec_name") == "h264"),
        "pix_fmt_yuv420p": bool(v_stream and v_stream.get("pix_fmt") == "yuv420p"),
        "even_dimensions": bool(
            v_stream and v_stream.get("width", 1) % 2 == 0 and v_stream.get("height", 1) % 2 == 0
        ),
        "has_audio": a_stream is not None,
        "duration_positive": dur > 0.1,
    }

    sheet_path = None
    if out_dir and dur > 0.2:
        os.makedirs(out_dir, exist_ok=True)
        sheet_path = os.path.join(out_dir, "qc_contact_sheet.png")
        fps_sample = max(0.2, 8.0 / dur)
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-i", video_path,
                "-vf", f"fps={fps_sample:.4f},scale=360:-1,tile=4x2",
                "-frames:v", "1", sheet_path, "-loglevel", "error",
            ]
        )

    visual = visual_checks(video_path, duration=dur, texts=texts)
    passed = all(checks.values())
    return {
        "path": video_path,
        "duration_sec": round(dur, 2),
        "size_mb": size_mb,
        "video": v_stream,
        "audio": a_stream,
        "checks": checks,
        "passed": passed,
        "visual": visual,
        "warnings": visual.get("warnings", []),
        "strict_passed": bool(passed and not visual.get("warnings")),
        "contact_sheet": sheet_path,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 qc_check.py <video.mp4> [out_dir]")
        sys.exit(1)
    vid = sys.argv[1]
    odir = sys.argv[2] if len(sys.argv) >= 3 else os.path.dirname(os.path.abspath(vid))
    report = inspect_video(vid, odir)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    sys.exit(0 if report["passed"] else 2)

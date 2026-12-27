#!/usr/bin/env python3
"""Automated QC verifier and contact-sheet generator for طيف (Taif) videos."""

import json
import os
import subprocess
import sys


def inspect_video(video_path: str, out_dir: str | None = None) -> dict:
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

    return {
        "path": video_path,
        "duration_sec": round(dur, 2),
        "size_mb": size_mb,
        "video": v_stream,
        "audio": a_stream,
        "checks": checks,
        "passed": all(checks.values()),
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

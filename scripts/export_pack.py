#!/usr/bin/env python3
"""Multi-asset delivery packager for طيف (Taif) Productions.

Creates from a master MP4:
  - thumbnail.jpg (crisp frame extracted at chosen timestamp)
  - preview.gif (lightweight 5-second animated preview)
  - optional reframed derivative (9:16, 16:9, or 1:1 with blurred backdrop)
  - delivery_manifest.json (complete asset report + QC summary)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import qc_check

ASPECT_MAP = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}


def export_delivery_pack(
    master_mp4: str,
    out_dir: str,
    thumb_at: float = 1.5,
    gif_seconds: float = 4.0,
    reframe_to: str | None = None,
) -> dict:
    if not os.path.exists(master_mp4):
        raise FileNotFoundError(master_mp4)
    os.makedirs(out_dir, exist_ok=True)

    qc = qc_check.inspect_video(master_mp4, out_dir=out_dir)
    dur = float(qc["duration_sec"])
    thumb_ts = min(max(0.0, thumb_at), max(0.0, dur - 0.1))

    # 1. Cover thumbnail
    thumb_path = os.path.join(out_dir, "thumbnail.jpg")
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-ss", f"{thumb_ts:.2f}", "-i", master_mp4,
            "-frames:v", "1", "-q:v", "2", thumb_path, "-loglevel", "error",
        ]
    )

    # 2. Animated preview GIF (two-pass palette for clean colors)
    gif_dur = min(gif_seconds, dur)
    gif_path = os.path.join(out_dir, "preview.gif")
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-t", f"{gif_dur:.2f}", "-i", master_mp4,
            "-vf", "fps=10,scale=360:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse",
            gif_path, "-loglevel", "error",
        ]
    )

    assets = {
        "master_mp4": master_mp4,
        "thumbnail_jpg": thumb_path,
        "preview_gif": gif_path,
        "qc_contact_sheet": qc.get("contact_sheet"),
    }

    # 3. Optional blurred-background multi-platform reframe
    if reframe_to:
        if reframe_to not in ASPECT_MAP:
            raise ValueError(f"Unsupported aspect '{reframe_to}'. Choose from {list(ASPECT_MAP)}")
        tw, th = ASPECT_MAP[reframe_to]
        tag = reframe_to.replace(":", "x")
        reframed_path = os.path.join(out_dir, f"reframed_{tag}.mp4")
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-i", master_mp4,
                "-vf",
                f"split[bg][fg];"
                f"[bg]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=25:5[bg2];"
                f"[fg]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg2];"
                f"[bg2][fg2]overlay=(W-w)/2:(H-h)/2,format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                "-c:a", "copy", "-movflags", "+faststart",
                reframed_path, "-loglevel", "error",
            ]
        )
        assets[f"reframed_{tag}_mp4"] = reframed_path

    manifest = {
        "studio": "Taif (طيف) Productions",
        "qc_passed": qc["passed"],
        "duration_sec": qc["duration_sec"],
        "size_mb": qc["size_mb"],
        "assets": assets,
        "qc_checks": qc["checks"],
    }
    manifest_path = os.path.join(out_dir, "delivery_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    manifest["manifest_json"] = manifest_path
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a complete Taif delivery pack.")
    parser.add_argument("master_mp4", help="Path to rendered master MP4")
    parser.add_argument("out_dir", help="Output directory for delivery pack")
    parser.add_argument("--thumb-at", type=float, default=1.5, help="Thumbnail timestamp in seconds")
    parser.add_argument("--gif-seconds", type=float, default=4.0, help="Preview GIF duration")
    parser.add_argument("--reframe", default=None, help="Optional derivative aspect: 9:16, 16:9, 1:1, 4:5")
    args = parser.parse_args()
    res = export_delivery_pack(
        args.master_mp4,
        args.out_dir,
        thumb_at=args.thumb_at,
        gif_seconds=args.gif_seconds,
        reframe_to=args.reframe,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Environment self-test for طيف (Taif).

Verifies the local toolchain the skill depends on and (optionally) renders a
tiny end-to-end MP4 through the full pipeline.  Never installs anything.

Usage:
  python3 selftest.py            # environment checks only
  python3 selftest.py --render    # + tiny 540x960 render through director.py
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

CRITICAL = ("ffmpeg", "ffprobe", "python3")


def _run(cmd: list) -> bool:
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return True
    except Exception:
        return False


def check_binaries() -> dict:
    out = {}
    for name in ("ffmpeg", "ffprobe", "python3"):
        path = shutil.which(name)
        out[name] = {"path": path, "ok": bool(path)}
    # Required ffmpeg capabilities for the skill.
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        try:
            enc = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
            flt = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
            out["libx264"] = "libx264" in enc
            out["aac"] = " aac " in enc or "aac" in enc
            for f in ("loudnorm", "sidechaincompress", "boxblur", "palettegen", "subtitles"):
                out[f"filter:{f}"] = f in flt
        except Exception as e:  # pragma: no cover
            out["capability_error"] = str(e)
    return out


def check_python() -> dict:
    out = {}
    for mod in ("numpy", "PIL", "cv2", "moviepy", "pydub", "matplotlib", "scipy", "cairo"):
        try:
            __import__(mod)
            out[mod] = True
        except Exception:
            out[mod] = False
    try:
        from PIL import features

        out["pillow_raqm"] = bool(features.check("raqm"))
    except Exception:
        out["pillow_raqm"] = False
    try:
        import arabic_text

        out["arabic_backend"] = arabic_text.backend_name()
    except Exception as e:  # pragma: no cover
        out["arabic_backend"] = f"unavailable: {e}"
    return out


def check_fonts() -> dict:
    import video_kit

    out = {}
    for key in ("kufi_bold", "kufi_reg", "sans_ar_bold", "naskh_bold", "latin_bold"):
        try:
            f = video_kit.load_font(key, 40)
            out[key] = bool(f)
        except Exception as e:
            out[key] = False
    return out


def check_render() -> dict:
    """Tiny end-to-end render through the director (no TTS)."""
    out: dict = {"attempted": True}
    try:
        import director

        with tempfile.TemporaryDirectory() as td:
            brief = director.CreativeBrief(
                topic="فحص طيف",
                platform="9:16",
                format="shorts_tips",
                tone="tech",
                output_dir=td,
                output_name="selftest.mp4",
            )
            rep = director.produce(brief)
            out["status"] = rep.get("status")
            out["qc_passed"] = bool(rep.get("qc", {}).get("passed"))
            out["output"] = rep.get("output_mp4")
            out["duration_sec"] = rep.get("qc", {}).get("duration_sec")
    except Exception as e:  # pragma: no cover
        out["error"] = repr(e)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Taif environment self-test")
    parser.add_argument("--render", action="store_true", help="also run a tiny end-to-end render")
    args = parser.parse_args()

    report = {
        "binaries": check_binaries(),
        "python": check_python(),
        "fonts": check_fonts(),
    }
    if args.render:
        report["render"] = check_render()

    critical_ok = all(report["binaries"].get(b, {}).get("ok") for b in CRITICAL)
    ffmpeg_caps = [k for k, v in report["binaries"].items() if k.startswith("filter:") and not v]
    if not report["binaries"].get("libx264"):
        critical_ok = False
    if ffmpeg_caps:
        critical_ok = False

    report["critical_ok"] = critical_ok
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if critical_ok else 2


if __name__ == "__main__":
    sys.exit(main())

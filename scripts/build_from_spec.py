#!/usr/bin/env python3
"""Declarative JSON-to-MP4 orchestrator for طيف (Taif).

Usage:
  python3 build_from_spec.py project.json [--qc]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import qc_check
import templates


def build(spec_path: str, run_qc: bool = True) -> dict:
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    template_name = spec.get("template", "shorts_tips")
    output_mp4 = spec["output_mp4"]
    intermediate_dir = spec.get(
        "intermediate_dir",
        os.path.join(os.path.dirname(os.path.abspath(output_mp4)), "..", "intermediate"),
    )
    os.makedirs(intermediate_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(output_mp4)), exist_ok=True)

    width = int(spec.get("width", 1080))
    height = int(spec.get("height", 1920))
    fps = int(spec.get("fps", 30))
    theme = spec.get("theme", "midnight_tech")
    footer_text = spec.get("footer_text", "صُنع مجاناً عبر طيف")

    if template_name == "shorts_tips":
        templates.render_shorts_tips(
            scenes=spec["scenes"],
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            theme_name=theme,
            width=width,
            height=height,
            fps=fps,
            footer_text=footer_text,
            show_waveform=bool(spec.get("show_waveform", True)),
        )
    elif template_name == "kpi_showcase":
        templates.render_kpi_showcase(
            kpis=spec["kpis"],
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            theme_name=theme,
            sec_per_kpi=float(spec.get("sec_per_kpi", 3.2)),
            width=width,
            height=height,
            fps=fps,
            footer_text=footer_text,
        )
    elif template_name == "quote_card":
        templates.render_quote_card(
            quote_text=spec["quote_text"],
            author=spec.get("author", ""),
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            duration=float(spec.get("duration", 8.0)),
            theme_name=theme,
            width=width,
            height=height,
            fps=fps,
            footer_text=footer_text,
        )
    elif template_name == "comparison_video":
        templates.render_comparison_video(
            title=spec["title"],
            left_label=spec["left_label"],
            left_points=spec["left_points"],
            right_label=spec["right_label"],
            right_points=spec["right_points"],
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            duration=float(spec.get("duration", 9.0)),
            theme_name=theme,
            width=width,
            height=height,
            fps=fps,
            footer_text=footer_text,
        )
    elif template_name == "ken_burns_slideshow":
        templates.render_ken_burns_slideshow(
            image_paths=spec["image_paths"],
            captions=spec.get("captions", []),
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            sec_per_slide=float(spec.get("sec_per_slide", 4.0)),
            fade_sec=float(spec.get("fade_sec", 0.5)),
            width=width,
            height=height,
            fps=fps,
        )
    elif template_name == "cinematic_broll_video":
        templates.render_cinematic_broll_video(
            scenes=spec["scenes"],
            output_mp4=output_mp4,
            intermediate_dir=intermediate_dir,
            voiceover_wav=spec.get("voiceover_wav"),
            theme_name=theme,
            width=width,
            height=height,
            fps=fps,
            fade_sec=float(spec.get("fade_sec", 0.45)),
            grain_strength=float(spec.get("grain_strength", 3.8)),
            vignette_strength=float(spec.get("vignette_strength", 0.34)),
        )
    else:
        raise ValueError(f"Unknown template: {template_name}")

    result = {"status": "rendered", "template": template_name, "output_mp4": output_mp4}
    if run_qc:
        result["qc"] = qc_check.inspect_video(output_mp4, out_dir=intermediate_dir)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a Taif MP4 video from a JSON spec.")
    parser.add_argument("spec", help="Path to project JSON file")
    parser.add_argument("--no-qc", action="store_true", help="Skip automated ffprobe/contact-sheet QC")
    args = parser.parse_args()
    res = build(args.spec, run_qc=not args.no_qc)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    if not args.no_qc and not res.get("qc", {}).get("passed", False):
        sys.exit(2)


if __name__ == "__main__":
    main()

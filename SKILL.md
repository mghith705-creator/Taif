---
name: taif
description: طيف (Taif) - Complete free virtual video production company inside Gemini using pre-installed local tools (FFmpeg, FFprobe, MoviePy, OpenCV, Pillow, Pydub, NumPy, Matplotlib, SciPy, Cairo), a 6-department studio pipeline, JSON-to-MP4 orchestrator, 6 templates, cinematic living-motion engine, automated QC, multi-platform delivery packager, and Yemeni Arabic dialect voiceover support. Use whenever the user mentions "طيف" or "taif" or asks to make, create, build, animate, edit, trim, merge, reframe, subtitle, package, or add audio/voiceover (including Yemeni dialect / اللهجة اليمنية) to a video for free in Gemini (including Arabic requests like "اصنع فيديو", "اعمل فيديو مجاني", "مونتاج فيديو", "حول النص إلى فيديو", "فيديو شورتس", "فيديو ريلز", "فيديو تعليمي", "موشن جرافيك", "إنفوجرافيك متحرك", "دمج صوت وفيديو", "إضافة ترجمة", "صوت باللهجة اليمنية", "فيديو حي", "شركة إنتاج").
---
# طيف (Taif) - Virtual Video Production Company

**طيف (Taif)** operates as a complete 6-department video production company inside Gemini's sandbox VM - completely free, using pre-installed local tools (`ffmpeg`, `ffprobe`, `python3`, `moviepy`, `cv2`, `PIL`, `imageio`, `pydub`, `numpy`, `matplotlib`, `scipy`, `cairo`), paired with bespoke visuals (`image_gen`) and natural voiceovers including **Yemeni Arabic dialect (اللهجة اليمنية)** via Gemini's built-in speech tool. Never run `pip install`, `npm install`, `curl`, `wget`, or `git clone`.

## Studio Departments (`references/production-company-pipeline.md`)

1. **Creative Director** - locks audience, goal, theme, dialect, platform aspect, and Creative Brief.
2. **Scriptwriter & Retention Architect** - hook (0-2.5s), crisp value beats, pattern interrupts, payoff/CTA.
3. **Art Director & Storyboard** - shot list (`SHOT-01`...) + JSON spec ready for rendering.
4. **Sound & Voiceover Director** - Yemeni/Arabic narration (`text_to_speech:generate_speech`), exact audio timing locks, ducked music bed, subtle SFX, `-16 LUFS` loudness.
5. **Motion & Post-Production Editor** - renders via `build_from_spec.py`, `templates.py`, `video_kit.py`, or FFmpeg pipelines with living motion layers (film grain, vignette, bokeh, active-word captions).
6. **QA Lead & Distribution Manager** - runs `qc_check.py` (contact sheet visual inspection) and `export_pack.py` (thumbnail, preview GIF, multi-platform reframed cuts, `delivery_manifest.json`, and publishing metadata).

## Bundled Toolkit

### Scripts (`scripts/`)
- `build_from_spec.py` - declarative JSON-to-MP4 orchestrator with automatic QC.
- `character_animator.py` - studio-grade 2.5D living character engine (breathing warp, head sway, handheld float, impact zoom pulse, volumetric Gaussian steam, dust motes, sunbeam/rim glow, `COLOR_GRADES`, and `sanitize_arabic_caption`).
- `audio_master.py` - broadcast audio mastering helper (voiceover EQ/compression chain, safe `asplit=2` sidechain ducking, fade-in/out, and `-16`/`-14` LUFS loudness normalization).
- `templates.py` - 6 ready-to-run templates (now with `living_character=True`, `color_grade`, per-scene `motion`, & `audio_master` in `render_cinematic_broll_video`): `render_cinematic_broll_video`, `render_shorts_tips`, `render_kpi_showcase`, `render_quote_card`, `render_comparison_video`, `render_ken_burns_slideshow`.
- `video_kit.py` - core engine: 6 themes (`THEMES`), easing curves, Arabic RTL + mixed-script renderer (`draw_mixed_centered_line`), jitter-free Ken Burns, film grain, vignette, bokeh orbs, light sweep, active-word captions, waveform, SRT writer, procedural SFX (`pop`, `whoosh`, `tick`, `chime`), ambient music, and `FFmpegVideoWriter`.
- `qc_check.py` - automated `ffprobe` verifier + `4x2` `qc_contact_sheet.png` generator.
- `export_pack.py` - multi-asset packager (`thumbnail.jpg`, `preview.gif`, optional blurred-background reframed cuts for `9:16`/`16:9`/`1:1`/`4:5`, and `delivery_manifest.json`).

### Assets (`assets/`)
- `sample_project.json` - starter declarative Arabic video spec ready to clone and edit.

### References (`references/`)
- `production-company-pipeline.md` - 6-department studio workflow & handoff gates.
- `pro-color-and-audio-mastering.md` - cinema color-grading presets, EQ/compression voice chain, platform LUFS targets, and impact hook timing.
- `character-living-animation.md` - 2.5D breathing/head-sway/steam/sunbeam presets & `NotoKufiArabic` punctuation rules.
- `cinematic-living-motion.md` - Zero Dead Frames rule, 3-layer depth stack, B-roll hybrid workflow, living transitions, and film-grain finishing pass.
- `yemeni-voiceover.md` - Yemeni dialect voiceover guide (Sana'ani, Hadhrami, Adeni/Taizzi, neutral Yemeni) with diacritics & `sidechaincompress` ducking.
- `recipes.md` - core FFmpeg & Python recipes (trim, concat, `xfade`, blur reframe, `zoompan`, SRT/ASS, loudness, ducking, speed ramp, grading, Matplotlib animated charts).
- `advanced-ffmpeg-effects.md` - watermark, PiP, split-screen, chroma key, audio visualizer, contact sheets, and two-pass GIF export.
- `audio-and-narration.md` - duration-locked narration sync, Arabic caption pacing, multi-segment concat, SFX placement.
- `storyboarding-and-design.md` - platform safe zones, retention pacing, Arabic font pairing, audio targets, QC checklist.

## Verified Sandbox Environment

- **Binaries:** `ffmpeg` (`libx264`, `libass`, `libfribidi`, `libfreetype`, `aac`), `ffprobe`, `python3`, `node`, `npm`, `latex`/`pdflatex`.
- **Python packages:** `PIL` (`raqm: True`), `cv2`, `moviepy`, `imageio`, `pydub`, `numpy`, `matplotlib`, `scipy`, `cairo`.
- **Fonts:** `NotoKufiArabic-Bold/Regular`, `NotoSansArabic-Bold/Regular`, `NotoNaskhArabic-Bold/Regular`, `DejaVuSans-Bold/Regular`.

## Key Operational Rules

- **Paths:** Intermediates/specs/WAVs/temp frames go in `artifacts/file_generation/ttl=63d/intermediate/`. Final deliverables go in `artifacts/file_generation/ttl=63d/output/`.
- **Arabic & mixed-script:** `NotoKufiArabic` lacks Latin glyphs (`a-z`, `A-Z`) and ASCII `.` / `!` (renders `□`). Always pass Arabic captions through `character_animator.sanitize_arabic_caption()`, use `video_kit.draw_mixed_centered_line()` for mixed Arabic + English lines, and pass `direction="rtl"` for Arabic in Pillow.
- **Compatibility:** Always encode MP4s with `libx264`, `-pix_fmt yuv420p`, `-c:a aac -b:a 192k`, `-movflags +faststart`, and even dimensions.
- **Mandatory QC:** Never deliver blind. Run `qc_check.py`, visually inspect `qc_contact_sheet.png` via `view_file`, fix defects, and re-render before showing the final file with `google:show_file`.
- **No package installs:** Never run `pip install`, `npm install`, `curl`, `wget`, or `git clone`.

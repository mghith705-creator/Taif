---
name: taif
description: طيف (Taif) - a complete, self-contained virtual video production company for Gemini or Muse. Produces videos entirely through its own local toolkit (FFmpeg, FFprobe, MoviePy, OpenCV, Pillow, NumPy, Matplotlib, SciPy, Cairo) - never through Gemini's or Muse's video/image generation engines. Runs a 6-department studio pipeline (Creative Director, Scriptwriter, Art Director, Sound/Voiceover Director, Motion Editor, QA/Distribution) with a declarative director.py orchestrator, 10 show formats, a procedural visual studio (no image_gen), living-motion character engine, Yemeni Arabic dialect voiceover support, automated QC and a multi-platform delivery packager. Use whenever the user mentions "طيف" or "taif" or asks to make, create, build, animate, edit, trim, merge, reframe, subtitle, infographic, explain, promote, report, or add audio/voiceover (including Yemeni dialect / اللهجة اليمنية) to a video for free in Gemini or Muse (including Arabic requests like "اصنع فيديو", "اعمل فيديو مجاني", "مونتاج فيديو", "حول النص إلى فيديو", "فيديو شورتس", "فيديو ريلز", "فيديو تعليمي", "موشن جرافيك", "إنفوجرافيك متحرك", "إعلان منتج", "نشرة أخبار", "دمج صوت وفيديو", "إضافة ترجمة", "صوت باللهجة اليمنية", "فيديو حي", "شركة إنتاج").
---
# طيف (Taif) — Virtual Video Production Company

**طيف (Taif)** is a complete, self-contained production company that runs inside Gemini **or** Muse. It manufactures videos **only through its own bundled scripts** — never by calling Gemini's or Muse's video/image generation engines. Everything visible is generated procedurally (Pillow/NumPy/OpenCV/Matplotlib), everything audible is synthesized or narrated locally, and FFmpeg does the encoding. No `pip install`, `npm install`, `curl`, `wget`, or `git clone`.

> **Golden rule:** if a visual or audio asset is needed, build it locally with `visual_studio.py` / `video_kit.py` / `voiceover.py`. Do not fall back to an external generation engine.

## Quick Start (recommended)

```python
from director import CreativeBrief, produce

brief = CreativeBrief(
    topic="قوة العادات",                 # topic / core message
    goal="تحفيز الجمهور على البدء",
    audience="جمهور عربي مهتم بالتطوير الذاتي",
    platform="9:16",                     # 9:16 | 16:9 | 1:1 | 4:5
    format="shorts_tips",                # see FORMAT_TITLE in director.py
    tone="motivational",                 # motivational|tech|growth|editorial|urgent|calm
    dialect="yemeni_sanaani",            # optional; affects narration style
)
report = produce(brief)                  # speech_tool optional
print(report["output_mp4"], report["qc"]["passed"])
```

`produce()` runs all six departments and returns a report with the master MP4, QC result and a `delivery/` pack (thumbnail, preview GIF, reframed cut, manifest, captions `.srt`, `publishing_pack.json`). Pass a host speech callable to enable narration:

```python
report = produce(brief, speech_tool=host_tts)   # host_tts(text, out_path, language, voice, style)
```

Without a speech tool the production still completes in caption-only mode — narration is never a hard dependency.

**Raw text → storyboard:** pass `script_text` and the Scriptwriter splits it into timed captions automatically.

```python
brief = CreativeBrief(topic="إدارة الوقت", platform="9:16",
                      format="cinematic_broll_video",
                      script_text="مقدمة قصيرة. ثم الفكرة الأولى! هل جربت ذلك؟ ابدأ الآن.")
report = produce(brief)
```

**Dashboard (optional):** a zero-dependency web studio to list productions, start new ones from a form and stream the results.

```bash
python3 scripts/studio_server.py --port 8000 --root artifacts
```

It exposes `GET /api/formats`, `GET /api/productions`, `POST /api/produce` and a safe `GET /media?path=...`; `--host 0.0.0.0` is the default so it works behind a preview proxy. A `preview` quality option renders at 540×960 for fast iteration, `full` uses the native platform size.

## Studio Departments (`references/production-company-pipeline.md`)

1. **Creative Director** — `director.lock_brief()` locks audience, goal, theme, dialect, platform aspect, and format.
2. **Scriptwriter & Retention Architect** — `director.build_beats()` produces hook (0–2.5s), crisp value beats, pattern interrupts, payoff/CTA; `scriptifier.text_to_scenes()` converts raw text into timed captions.
3. **Art Director & Storyboard** — `visual_studio.py` generates the procedural scene library, charts, icons, logo and avatars; `director.prepare_assets()` picks the shot list.
4. **Sound & Voiceover Director** — `voiceover.py` builds a timed narration plan; `audio_master.py` applies the EQ/compressor voice chain, safe sidechain ducking, fades and `-16`/`-14` LUFS loudness.
5. **Motion & Post-Production Editor** — `templates.py` renders through living-motion layers (breathing warp, head sway, handheld float, steam, dust motes, sunbeam, film grain, vignette, bokeh, active-word captions).
6. **QA Lead & Distribution Manager** — `qc_check.py` (ffprobe verifier + `4x2` contact sheet), `export_pack.py` (thumbnail, preview GIF, reframed derivatives, `delivery_manifest.json`) and `publishing.py` (titles, description, hashtags, thumbnail timestamp, captions SRT).

## Bundled Toolkit

### Scripts (`scripts/`)
- `director.py` — **end-to-end orchestrator**: CreativeBrief → 6 departments → QC + delivery pack. Start here.
- `visual_studio.py` — **procedural visual studio**: 10 cinematic scenes (mountains, city, dunes, ocean, arabesque, light rays, grid, window arch, coffee, bokeh), bar/donut/line/radial charts, a 26-icon vector set, logo, avatar, thumbnail composer.
- `video_kit.py` — core engine: 6 themes (`THEMES`), easing curves, Arabic RTL + mixed-script renderer, jitter-free Ken Burns, film grain, vignette, bokeh, light sweep, active-word captions, waveform, SRT writer, procedural SFX + ambient music, `FFmpegVideoWriter`.
- `arabic_text.py` — **self-contained Arabic shaping/bidi**: libraqm → arabic-reshaper+python-bidi → built-in fallback. Arabic captions render correctly even when Pillow lacks `libraqm`.
- `character_animator.py` — 2.5D living character engine (breathing warp, head sway, handheld float, impact zoom, volumetric steam, dust motes, sunbeam/rim glow, `COLOR_GRADES`, `sanitize_arabic_caption`).
- `voiceover.py` — narration planning, duration estimation, host-TTS adapter, clip concat, caption SRT.
- `scriptifier.py` — raw-text auto-storyboard: sentence splitting, Arabic reading-speed timing, caption budgeting (`text_to_scenes`, `auto_storyboard`).
- `publishing.py` — publishing pack: Arabic keyword analysis (`analyze_topic`, normalized alef/yaa/taa-marbuta), 3 title options, description with hook, hashtags, CTA options, best thumbnail timestamp, captions SRT.
- `studio_server.py` — zero-dependency web dashboard (list productions, produce from a form, stream MP4/thumbnails) on top of the standard library only.
- `audio_master.py` — broadcast audio mastering (voiceover EQ/compression, `asplit=2` sidechain ducking with a no-duck fallback, fades, LUFS normalization).
- `templates.py` — **15 show formats**: `render_shorts_tips`, `render_kpi_showcase`, `render_quote_card`, `render_comparison_video`, `render_ken_burns_slideshow`, `render_cinematic_broll_video`, `render_infographic_video`, `render_product_promo`, `render_educational_explainer`, `render_news_update`, `render_talking_head`, `render_countdown`, `render_pricing`, `render_event_invite`, `render_bio`.
- `build_from_spec.py` — declarative JSON-to-MP4 orchestrator (clone `assets/sample_project.json`).
- `qc_check.py` — automated `ffprobe` verifier + `qc_contact_sheet.png`.
- `export_pack.py` — multi-asset packager (`thumbnail.jpg`, `preview.gif`, reframed `9:16`/`16:9`/`1:1`/`4:5`, `delivery_manifest.json`).
- `selftest.py` — environment check + optional tiny end-to-end render (`python3 selftest.py --render`).

### Assets (`assets/`)
- `sample_project.json` — starter declarative Arabic spec ready to clone and edit.

### References (`references/`)
- `production-company-pipeline.md` — 6-department studio workflow & handoff gates.
- `self-contained-studio.md` — **the no-external-engine rule**, asset sourcing matrix, and the director workflow.
- `pro-color-and-audio-mastering.md` — color-grading presets, EQ/compression voice chain, LUFS targets.
- `character-living-animation.md` — 2.5D breathing/head-sway/steam/sunbeam presets.
- `cinematic-living-motion.md` — Zero Dead Frames rule, 3-layer depth stack, film-grain finishing.
- `yemeni-voiceover.md` — Yemeni dialect guide (Sana'ani, Hadhrami, Adeni/Taizzi, neutral).
- `recipes.md` — core FFmpeg & Python recipes.
- `advanced-ffmpeg-effects.md` — watermark, PiP, split-screen, chroma key, visualizer, GIF export.
- `audio-and-narration.md` — duration-locked narration sync, Arabic caption pacing.
- `storyboarding-and-design.md` — safe zones, retention pacing, font pairing, QC checklist.

## Verified Environment

- **Binaries:** `ffmpeg` (`libx264`, `libass`, `libfribidi`, `libfreetype`, `aac`, `loudnorm`, `sidechaincompress`), `ffprobe`, `python3`.
- **Python packages:** `PIL` (with or without `raqm`), `cv2`, `numpy`; `moviepy`, `imageio`, `pydub`, `matplotlib`, `scipy`, `cairo` are used when present but are **not required** by the core pipeline.
- **Fonts:** `NotoKufiArabic-Bold/Regular`, `NotoSansArabic-Bold/Regular`, `NotoNaskhArabic-Bold/Regular`, `DejaVuSans-Bold/Regular`.

### Portability
- Set `TAIF_FONTS_DIR` to a directory containing the Noto/DejaVu TTFs if they are not in the default system paths.
- Arabic text works on any Pillow: libraqm when available, otherwise `arabic_reshaper`+`python-bidi` when installed, otherwise the built-in shaper. Check with `arabic_text.backend_name()`.
- `audio_master.py` falls back to a no-ducking mix on FFmpeg builds whose `sidechaincompress` fails format negotiation.

## Key Operational Rules

- **No external engines:** all visuals come from `visual_studio.py` / `templates.py`; all audio from `video_kit.py` / `audio_master.py` / the optional host speech tool. Never substitute a Gemini/Muse generation engine.
- **Paths:** intermediates/specs/WAVs/temp frames go in `artifacts/file_generation/ttl=63d/intermediate/`. Final deliverables go in `artifacts/file_generation/ttl=63d/output/`.
- **Arabic & mixed-script:** pass captions through `character_animator.sanitize_arabic_caption()`, use `video_kit.draw_mixed_centered_line()` for mixed Arabic+English lines, and rely on `arabic_text.rtl_text()` / `rtl_kwargs()` for RTL rendering.
- **Compatibility:** encode MP4s with `libx264`, `-pix_fmt yuv420p`, `-c:a aac -b:a 192k`, `-movflags +faststart`, and even dimensions.
- **Mandatory QC:** run `qc_check.py`, inspect `qc_contact_sheet.png`, fix defects, re-render, then deliver through `export_pack.py`.
- **Self-check first:** run `python3 selftest.py --render` before a big production to validate the toolchain.

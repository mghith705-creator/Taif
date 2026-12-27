# طيف (Taif) — Virtual Video Production Company

A complete, **self-contained** video production studio that runs inside Gemini or
Muse. Taif manufactures videos **only with its own local scripts** — it never
uses the host's video/image generation engine.

```
CreativeBrief  →  director.produce()  →  QC + delivery pack
     │
     └─ 6 departments: Creative Director · Scriptwriter · Art Director ·
        Sound/Voiceover Director · Motion Editor · QA & Distribution
```

## Everything is local

| Layer | Tool |
| --- | --- |
| Scenes, charts, icons, logo, avatar | `scripts/visual_studio.py` |
| Rendering engine, themes, Ken Burns, Arabic RTL | `scripts/video_kit.py` |
| Arabic shaping without libraqm | `scripts/arabic_text.py` |
| 2.5D living characters | `scripts/character_animator.py` |
| 10 show formats | `scripts/templates.py` |
| Narration plan + host TTS adapter | `scripts/voiceover.py` |
| Raw text → timed storyboard | `scripts/scriptifier.py` |
| Publishing pack (titles/description/hashtags) | `scripts/publishing.py` |
| Web studio dashboard (zero dependencies) | `scripts/studio_server.py` |
| Audio mastering + ducking | `scripts/audio_master.py` |
| End-to-end orchestrator | `scripts/director.py` |
| QC + contact sheet | `scripts/qc_check.py` |
| Delivery pack (thumb/GIF/reframe/manifest) | `scripts/export_pack.py` |
| Environment check | `scripts/selftest.py` |

## Quick start

```bash
python3 scripts/selftest.py --render     # verify the toolchain + tiny render
```

```python
from director import CreativeBrief, produce

report = produce(CreativeBrief(
    topic="قوة العادات",
    goal="تحفيز الجمهور على البدء",
    platform="9:16",
    format="shorts_tips",
    tone="motivational",
))

print(report["output_mp4"])        # master MP4
print(report["qc"]["passed"])      # True when QC passes
print(report["delivery"]["assets"])
```

With narration (optional host speech tool):

```python
report = produce(brief, speech_tool=host_tts)
# host_tts(text, out_path, language="ar-YE", voice="Kore", style="...") -> path
```

## Show formats

`shorts_tips` · `educational_explainer` · `infographic_video` · `product_promo` ·
`news_update` · `kpi_showcase` · `quote_card` · `comparison_video` ·
`cinematic_broll_video` · `ken_burns_slideshow` · `talking_head` · `countdown` ·
`pricing` · `event_invite` · `bio`

## Web dashboard

```bash
python3 scripts/studio_server.py --port 8000 --root artifacts
```

Lists every production, streams the rendered MP4/thumbnails, and produces new
videos from a small Arabic form (topic, format, platform, tone, quality).  Uses
only the standard library and binds `0.0.0.0` for preview proxies.

Raw text → scenes:

```python
from director import CreativeBrief, produce
report = produce(CreativeBrief(topic="إدارة الوقت", format="cinematic_broll_video",
                              script_text="مقدمة. الفكرة الأولى! هل جربت ذلك؟"))
```

## Requirements

`ffmpeg` + `ffprobe` (libx264, aac, loudnorm, libass), `python3` with `Pillow`,
`numpy` and `opencv-python`. Arabic text works with or without `libraqm`. Set
`TAIF_FONTS_DIR` if the Noto Arabic fonts are not installed in the default
system paths.

See [`SKILL.md`](SKILL.md) for the full skill manifest and
[`references/`](references/) for the craft guides.

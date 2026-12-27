# The Self-Contained Studio (لا محركات خارجية)

**طيف (Taif)** is designed to run inside Gemini **or** Muse while owning its entire
production stack. The skill must never delegate the actual video-making to the
host's video/image generation engine. The host agent's job is to fill a
`CreativeBrief`; the skill's job is to manufacture the video.

## The Rule

| Need | Do this | Never do this |
| --- | --- | --- |
| Backgrounds / B-roll stills | `visual_studio.generate_scene()` | ask an image engine |
| Charts / infographics | `visual_studio.chart_*()` | ask an image engine |
| Icons / logo / avatar | `visual_studio.icon/render_logo/render_avatar` | ask an image engine |
| Character motion | `character_animator.LivingSceneAnimator` | ask a video engine |
| Music / SFX | `video_kit.build_ambient_audio()` / `synth_sfx()` | download audio |
| Voiceover | `voiceover.generate_voiceover()` with the optional host speech tool | fake speech with beeps |
| Encoding / reframing / GIF | `FFmpegVideoWriter`, `export_pack.py` | host-native renderer |

If a brief asks for a photoreal scene the procedural studio cannot express, the
Art Director approximates it with the closest themed scene (`mountains`, `city`,
`dunes`, `ocean`, `arabesque`, `window_arch`, `coffee`, `bokeh`, `light_rays`,
`grid_tech`) plus typography, color grade and living motion — the output still
looks intentional and cinematic.

## Director Workflow

```
CreativeBrief
   │
   ├─ 1 lock_brief()            audience, goal, theme, dialect, platform, format
   ├─ 2 build_beats()           hook → value beats → payoff/CTA
   ├─ 3 prepare_assets()        procedural scenes + charts + icons
   ├─ 4 prepare_voiceover()     narration plan (+ optional host TTS) → timing lock
   ├─ 5 _render()               templates.render_* → H.264/AAC MP4
   └─ 6 qc_check + export_pack  contact sheet + delivery pack + manifest
```

`produce(brief, speech_tool=None)` executes all six steps and returns a report
dict. `speech_tool` is a callable with the protocol
`speech_tool(text, out_path, language, voice, style) -> path`. When it is
omitted, the video is rendered with captions + procedural music (caption-only
mode) and the production still completes.

**Dashboard:** `python3 scripts/studio_server.py --port 8000 --root artifacts`
serves a small web studio (list/produce/stream) with the standard library only;
use `quality="preview"` for 540×960 drafts and `quality="full"` for delivery.

## Show Formats

| Format | Best for | Template |
| --- | --- | --- |
| `shorts_tips` | listicles, quick tips | `render_shorts_tips` |
| `educational_explainer` | how-to, courses | `render_educational_explainer` |
| `infographic_video` | data storytelling | `render_infographic_video` |
| `product_promo` | launches, apps, offers | `render_product_promo` |
| `news_update` | announcements | `render_news_update` |
| `kpi_showcase` | metrics / reports | `render_kpi_showcase` |
| `quote_card` | motivational quotes | `render_quote_card` |
| `comparison_video` | before/after, A/B | `render_comparison_video` |
| `cinematic_broll_video` | flagship living video | `render_cinematic_broll_video` |
| `ken_burns_slideshow` | photo/AI-visual reels | `render_ken_burns_slideshow` |
| `talking_head` | interviews / speaker captions | `render_talking_head` |
| `countdown` | launches / teasers | `render_countdown` |
| `pricing` | plans / offers | `render_pricing` |
| `event_invite` | events / webinars | `render_event_invite` |
| `bio` | personal cards / social bios | `render_bio` |

**Raw text in:** set `brief.script_text` (or call `scriptifier.text_to_scenes(text)`)
and the Scriptwriter auto-splits it into timed captions with Arabic reading-speed
estimates.

**Publishing pack out:** every `produce()` writes `delivery/publishing_pack.json`
(titles, description, hashtags, thumbnail timestamp) and `delivery/captions.srt`
via `publishing.py`.

## Asset Sourcing Matrix

1. **User-supplied files** (`brief.images`) always win — use them first.
2. Otherwise generate procedurally with `visual_studio`.
3. Keep everything in `intermediate/`; only the delivery pack is published.

## Failure Handling

- Missing `libraqm` → `arabic_text` falls back automatically.
- `sidechaincompress` failure → `audio_master` falls back to a no-ducking mix.
- Missing host speech tool → caption-only mode.
- Missing optional Python package (moviepy/matplotlib/...) → the core pipeline
  never imports it; charts are drawn with Pillow and audio with the stdlib
  `wave` module.

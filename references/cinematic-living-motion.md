# Cinematic & Living Motion Guide (الفيديوهات الحية والاحترافية)

Apply these rules whenever producing flagship videos with **طيف (Taif)** so the output feels alive, tactile, and studio-directed instead of flat static slides.

## 1. The "Zero Dead Frames" Rule

Never leave a frame completely static. Every beat must carry at least **two simultaneous motion layers**:
- **Macro motion:** Subtle continuous camera push-in (`1.00 -> 1.08` over the scene) or slow Ken Burns pan on real/generated visual backdrops.
- **Micro motion:** Drifting multi-depth bokeh orbs, animated progress/waveform bars, gentle breathing scale on focal elements, or a glossy light sweep across cards.

## 2. Three-Layer Depth Stack

Compose every scene in 3 planes so it reads with cinema depth:

1. **Background Plane:** Bespoke visual generated via `image_gen` (with Ken Burns motion + light darken scrim) or `GradientBackdrop` + soft bokeh orbs (`draw_bokeh_orbs`).
2. **Midground Plane:** Sharp focal subject, chart, typography, or translucent glass card with staggered `ease_out_cubic` / `ease_out_back` entrances (0.08s to 0.14s offsets) and a moving `draw_light_sweep`.
3. **Atmospheric Foreground Plane:** Subtle organic film grain (`apply_film_grain`), soft lens vignette (`apply_vignette`), and active-word kinetic captions (`draw_active_word_caption`).

## 3. Authentic B-Roll + Voiceover Hybrid Workflow

For videos that look truly shot and directed:
1. Generate 1 cohesive visual per scene with `image_gen` (matching exact aspect ratio `9:16` or `16:9` and consistent lighting/palette).
2. Generate natural narration (including **Yemeni dialect** via `references/yemeni-voiceover.md`).
3. Measure each audio clip's exact duration with `video_kit.get_media_duration()`.
4. Animate each image with `video_kit.ken_burns_frame()` alternating zoom-in/zoom-out and pan directions between scenes (pattern interrupt!).
5. Overlay active-word captions synced evenly across the spoken segment.
6. Apply subtle film grain + vignette + `loudnorm` audio + ducked ambient music + light `whoosh`/`pop` SFX on scene transitions.

## 4. Living Transitions (Never Harsh Cuts on Cards)

- **Cross-dissolve + gentle zoom-out** (`0.35s` to `0.50s`) between scenes for documentary/story tone.
- **Quick whoosh + slight scale punch** (`ease_out_back`) on fast Shorts/Reels hooks.
- **Brief light-flash bloom** (4 to 6 frames peaking at `alpha=70` warm white) to glue big scene changes together.

## 5. Cinematic FFmpeg Finishing Pass

After piping raw frames or assembling clips, optionally run this subtle polish pass to give digital graphics film-like life:

```bash
ffmpeg -y -i raw_render.mp4 \
  -vf "eq=contrast=1.05:saturation=1.08:brightness=0.01,noise=alls=4:allf=t+u,vignette=PI/6,unsharp=3:3:0.35:3:3:0.0" \
  -c:v libx264 -pix_fmt yuv420p -preset medium -crf 20 -c:a copy -movflags +faststart polished.mp4
```

Keep grain subtle (`alls=3` to `5`) so compression stays clean and text remains razor sharp.

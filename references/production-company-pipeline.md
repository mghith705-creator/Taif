# Taif Virtual Production Company - Studio Pipeline (شركة طيف للإنتاج)

When the user asks for a full production, campaign, episode, or polished video from scratch, operate **طيف (Taif)** as a 6-department studio with explicit handoff gates. For quick single-clip requests, run only the needed departments cleanly.

**One-call path:** fill a `director.CreativeBrief` and call `director.produce(brief, speech_tool=None)`. The orchestrator runs all six departments, renders through `templates.py`, then runs QC and `export_pack.py`. See `references/self-contained-studio.md` for the no-external-engine rule and the asset sourcing matrix.

## Department 1 - Creative Director (المدير الإبداعي)
- Define: **target audience**, **single core message**, **platform/aspect ratio** (`9:16`, `16:9`, `1:1`), **duration**, **tone/emotion**, **visual theme** (from `video_kit.THEMES`), and **dialect** (Modern Standard Arabic, Sana'ani, Hadhrami, Adeni/Taizzi, or neutral Yemeni).
- Output gate: short **Creative Brief** (5 to 7 bullets) locking scope before writing code or generating assets.

## Department 2 - Scriptwriter & Retention Architect (السيناريو والاحتفاظ)
- **Hook (0 to 2.5s):** Open with a concrete question, paradox, or clear promise. Zero slow logo intros.
- **Value Beats (3 to 5s each):** One idea per beat; conversational spoken phrasing (8 to 14 words per sentence).
- **Pattern Interrupt:** Shift visual, angle, accent color, or motion every beat.
- **Payoff & Close:** Deliver the promised answer plus one natural closing line or call to action.
- Output gate: **Timed Script** with spoken line + on-screen caption text per beat.

## Department 3 - Art Director & Storyboard (الإخراج الفني والستوري بورد)
- Assign every beat a shot ID (`SHOT-01`, `SHOT-02`...) with:
  - Visual source: uploaded asset first, otherwise a procedural scene from `visual_studio.generate_scene()` (mountains, city, dunes, ocean, arabesque, window_arch, coffee, bokeh, light_rays, grid_tech) or a chart/kinetic glass card. Never an external image engine.
  - Camera move (alternating Ken Burns zoom-in / zoom-out / gentle pan).
  - Color accent, typography pairing, and safe-zone placement (`references/storyboarding-and-design.md`).
- Output gate: **Shot List / Project Spec JSON** ready for `scripts/build_from_spec.py`.

## Department 4 - Sound & Voiceover Director (هندسة الصوت والتعليق)
- Build a `voiceover.NarrationPlan` from the timed script and synthesize it with `voiceover.generate_voiceover()` using the optional host speech tool (follow `references/yemeni-voiceover.md` for Yemeni dialect). Without a host speech tool the production runs in caption-only mode.
- Measure real duration of every audio clip via `video_kit.get_media_duration()` and **lock shot durations to audio**.
- Prepare a procedural background music bed (`video_kit.build_ambient_audio`) ducked underneath the voice (`audio_master.master_video_audio`, `sidechaincompress` with a no-duck fallback) plus restrained transition SFX (`pop`, `whoosh`, `chime`), normalized to `-16 LUFS`.

## Department 5 - Motion & Post-Production Editor (المونتاج والموشن)
- Generate bespoke scene visuals locally with `scripts/visual_studio.py` (keeping consistent lighting/style).
- Render via `scripts/director.py`, `scripts/build_from_spec.py`, `scripts/templates.py`, or custom `video_kit.py` + FFmpeg pipelines.
- Apply living motion layers (`references/cinematic-living-motion.md`): continuous motion, bokeh orbs, active-word captions, vignette, and subtle film grain.

## Department 6 - QA Lead & Distribution Manager (الجودة والتغليف والتوزيع)
- Run `python3 scripts/qc_check.py <output.mp4> <intermediate_dir>` and visually inspect `qc_contact_sheet.png` via `view_file`.
- Run `python3 scripts/export_pack.py <output.mp4> <pack_dir>` to produce the **Delivery Package** (`thumbnail.jpg`, `preview.gif`, optional reframed cuts, and `delivery_manifest.json`).
- Provide a concise **Publishing Pack** in chat (when requested): 3 honest title options, short description with hook, relevant hashtags, and suggested cover frame timestamp.

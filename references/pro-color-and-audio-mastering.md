# Pro Color Grading & Audio Mastering (`character_animator.py` & `audio_master.py`)

## Color-Grading Presets (`COLOR_GRADES`)

Pass `color_grade="<preset>"` to `LivingSceneAnimator` (or `render_cinematic_broll_video`) for cohesive, studio-matched imagery:

- `yemen_golden` — warm amber highlights, rich golden coffee/mountain tones (`sat=1.12`, `contrast=1.06`).
- `teal_orange` — modern cinema contrast with subtle cool shadows & warm skin tones (`sat=1.10`, `contrast=1.08`).
- `vintage_heritage` — lifted warm shadows & softer saturation for historical/documentary storytelling (`sat=0.88`, `contrast=0.98`).
- `crisp_modern` — punchy high-clarity balance for educational/tech Reels (`sat=1.14`, `contrast=1.10`).
- `none` — preserves original image colors untouched.

## Broadcast Audio Mastering (`scripts/audio_master.py`)

Always prefer `master_video_audio()` over raw `amix`:
- **Voiceover clarity chain (`voice_eq=True`):** `highpass=80Hz` (removes low rumble) + gentle `3.5kHz` presence boost (`+2.5dB`) + soft `acompressor` (`3:1`) for warm studio narration.
- **Safe sidechain ducking:** splits voiceover with `asplit=2[vo1][vo2]` so FFmpeg never throws a reused-stream error.
- **Platform Loudness Targets (`target_lufs`):**
  - TikTok / Instagram Reels / YouTube Shorts: `-16.0` LUFS (`TP=-1.5`)
  - Long-form YouTube: `-14.0` LUFS (`TP=-1.5`)
  - Podcast / calm narration: `-18.0` LUFS

## Impact Hook Timing (`impact_times`)

Pass scene hook timestamps (e.g. `impact_times=[0.0, 2.2]`) to `LivingSceneAnimator.render_frame()` for a subtle damped zoom punch synced to the opening hook or scene reveal.

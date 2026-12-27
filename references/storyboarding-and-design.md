# Storyboarding, Safe Zones & Editorial Design Guide

Apply these craft rules whenever creating videos with `free-video-maker` so outputs look intentionally directed instead of generic templates.

## 1. Platform Specs & Safe Zones

| Format | Dimensions | FPS | Safe Horizontal Margin | Safe Vertical Area (No UI Overlap) |
| --- | --- | --- | --- | --- |
| Shorts / Reels / TikTok (9:16) | `1080x1920` | `30` | `72px` left/right | `y=180` to `y=1600` |
| YouTube / Explainer (16:9) | `1920x1080` | `30` | `96px` left/right | `y=90` to `y=980` |
| Instagram Feed (4:5) | `1080x1350` | `30` | `72px` left/right | `y=110` to `y=1240` |
| Square Social (1:1) | `1080x1080` | `30` | `72px` left/right | `y=90` to `y=990` |

Always avoid putting subtitles or critical logos in the bottom `220px` or far-right `130px` of 9:16 videos (platform buttons and caption overlays sit there).

## 2. Retention & Pacing Architecture (Short-Form)

1. **Hook (0.0 to 2.5s):** Lead with a crisp visual change, bold numeric promise, or specific question. No slow logo intros before the hook.
2. **Value Beats (3 to 5s each):** One clear idea per beat. Change accent color, visual framing, or focal element at every beat (pattern interrupt).
3. **Micro-Motion:** Keep the frame subtly alive (drifting glow orbs, floating particles, progress bars, waveform pulse, gentle zoom).
4. **Payoff & Close (last 2 to 3s):** Deliver a crisp conclusion or single actionable next step.

## 3. Arabic Typography & Pairing

- **Headlines / Hooks:** `NotoKufiArabic-Bold` (72px to 104px on 1080px width). Bold, geometric, ultra-legible on mobile.
- **Body / Subtitles:** `NotoSansArabic-Regular` / `Bold` (40px to 48px) or `NotoKufiArabic-Regular`.
- **Documentary / Literary:** `NotoNaskhArabic-Bold` / `Regular`.
- **Mixed Arabic + English:** Always render mixed lines via `video_kit.draw_mixed_centered_line()` so Latin words use `DejaVuSans` instead of producing tofu boxes (`□`).
- **Word budget:** Keep on-screen text to 6 to 12 words per scene for Reels/Shorts. Prefer 2 balanced lines over 1 cramped line.

## 4. Audio Engineering Checklist

- Match final loudness around `-16 LUFS` for stereo web playback (`loudnorm=I=-16:TP=-1.5:LRA=11`).
- Keep background music `-16 dB` to `-20 dB` underneath voiceover (or use `sidechaincompress` ducking).
- Always fade audio in (`0.3s+`) and out (`0.6s+`) to prevent harsh start/end clicks.
- Use procedural SFX (`pop`, `chime`, `whoosh`) sparingly on key transitions.

## 5. Pre-Delivery Visual QC Checklist

- [ ] `ffprobe` confirms `h264`, `yuv420p`, even dimensions, `30/1` fps, valid `aac` audio stream (if expected).
- [ ] Duration matches target (and never cuts off narration early).
- [ ] Every extracted key frame inspected via `view_file`.
- [ ] Zero missing glyphs (`□`), zero disconnected or reversed Arabic letters.
- [ ] Text stays cleanly inside safe zones with crisp contrast against background.

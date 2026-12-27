# Audio, Voiceover Narration & Arabic Subtitles Guide

Use this reference whenever building narrated videos, syncing multi-scene pacing to real speech, or layering music and sound effects locally.

## 1. Duration-Locked Narration Workflow

Never guess scene duration when narration exists. Follow this exact order:

1. Measure each voiceover clip's exact duration using `video_kit.get_media_duration(path)`.
2. Build a timeline list with slight breathing room (`+0.25s` to `+0.50s` padding per scene if desired).
3. Render visuals to match those exact durations.
4. Generate synchronized `.srt` captions from the same timeline timestamps using `video_kit.write_srt()`.
5. Mix narration + quiet background music + subtle fades using FFmpeg.

## 2. Arabic Subtitle Pacing Rules

- Keep captions at **1 to 2 short lines** per cue (roughly 30 to 42 Arabic characters per line for 16:9, and 22 to 32 characters for 9:16).
- Aim for **12 to 16 characters per second** reading speed.
- Keep captions inside the safe zone (`MarginV=160` to `260` on `1080x1920`).
- Use `Noto Sans Arabic` or `Noto Kufi Arabic` in FFmpeg `subtitles=` / `ass=` filters (`libfribidi` and `libass` are verified installed).

## 3. Mixing Narration + Music + SFX

### Replace video audio with voiceover + soft music bed

```bash
ffmpeg -y -i video.mp4 -i voiceover.wav -stream_loop -1 -i music.wav \
  -filter_complex "[2:a]volume=0.14,afade=t=in:st=0:d=0.5[m];[1:a][m]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart final.mp4
```

### Concatenate multiple voiceover segments with 0.35s silence gap

```bash
ffmpeg -y -i seg1.wav -i seg2.wav -f lavfi -t 0.35 -i anullsrc=r=44100:cl=stereo \
  -filter_complex "[0:a][2:a][1:a]concat=n=3:v=0:a=1[a]" \
  -map "[a]" narration_full.wav
```

## 4. Placing Procedural SFX at Exact Timestamps

Use `video_kit.synth_sfx(kind)` (`"pop"`, `"whoosh"`, `"tick"`, `"chime"`) inside Python to layer short cues directly onto your NumPy audio array before writing WAV:

```python
import numpy as np
from video_kit import synth_sfx

def overlay_sfx(bed: np.ndarray, kind: str, at_sec: float, sr: int = 44100, gain: float = 0.22):
    sfx = synth_sfx(kind, sample_rate=sr, gain=gain)
    idx = int(at_sec * sr)
    end = min(len(bed), idx + len(sfx))
    if end > idx:
        bed[idx:end] += sfx[:end - idx]
```

# Free Video Maker - FFmpeg & Python Recipes

Copy-paste recipes verified against FFmpeg 5.1+ in Gemini's sandbox VM. Always finish final exports with `-c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart`.

## 1. Trim, Split & Concatenate

### Precise trim (re-encode for frame accuracy)

```bash
ffmpeg -y -ss 00:00:05 -i input.mp4 -t 00:00:15 -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart trimmed.mp4
```

### Fast lossless trim (keyframe aligned)

```bash
ffmpeg -y -ss 00:00:05 -i input.mp4 -t 00:00:15 -c copy trimmed.mp4
```

### Concatenate same-spec clips

Create `list.txt`:

```text
file 'clip1.mp4'
file 'clip2.mp4'
```

Run:

```bash
ffmpeg -y -f concat -safe 0 -i list.txt -c copy merged.mp4
```

### Concatenate mixed-spec clips with crossfade (`xfade` + `acrossfade`)

For two clips where `clip1.mp4` is 5s long and fade is 0.5s (`offset = 5.0 - 0.5 = 4.5`):

```bash
ffmpeg -y -i clip1.mp4 -i clip2.mp4 \
  -filter_complex "[0:v][1:v]xfade=transition=fade:duration=0.5:offset=4.5,format=yuv420p[v];[0:a][1:a]acrossfade=d=0.5[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -c:a aac -b:a 192k -movflags +faststart out.mp4
```

## 2. Reframe 16:9 Landscape to 9:16 Vertical (Blurred Background)

Keeps full foreground content centered with a sleek blurred version behind it:

```bash
ffmpeg -y -i landscape.mp4 \
  -vf "split[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg2];[fg]scale=1080:-2[fg2];[bg2][fg2]overlay=(W-w)/2:(H-h)/2" \
  -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart vertical.mp4
```

## 3. Ken Burns Pan/Zoom on Still Image

Smooth 5-second slow zoom-in to `1080x1920` at `30 fps` (150 frames):

```bash
ffmpeg -y -loop 1 -i image.png \
  -vf "scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,zoompan=z='min(zoom+0.0012,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=150:s=1080x1920:fps=30,format=yuv420p" \
  -t 5 -c:v libx264 -preset medium -crf 21 -movflags +faststart ken_burns.mp4
```

## 4. Subtitles & Captions (SRT / ASS)

### Burn SRT captions with clean styling

```bash
ffmpeg -y -i input.mp4 \
  -vf "subtitles=captions.srt:force_style='FontName=Noto Sans Arabic,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=3,Outline=2,Alignment=2,MarginV=120'" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -movflags +faststart captioned.mp4
```

### Generate SRT quickly from a Python list

```python
def fmt_ts(sec: float) -> str:
    ms = int(round((sec - int(sec)) * 1000))
    s = int(sec) % 60
    m = (int(sec) // 60) % 60
    h = int(sec) // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def write_srt(items, path):
    # items: list of (start_sec, end_sec, text)
    with open(path, "w", encoding="utf-8") as f:
        for idx, (s, e, txt) in enumerate(items, 1):
            f.write(f"{idx}\n{fmt_ts(s)} --> {fmt_ts(e)}\n{txt}\n\n")
```

## 5. Audio Mixing, Ducking & Loudness Normalization

### Loop quiet music under voiceover with fades

```bash
ffmpeg -y -i video.mp4 -stream_loop -1 -i music.mp3 \
  -filter_complex "[1:a]volume=0.14,afade=t=in:st=0:d=0.6,afade=t=out:st=11:d=1.0[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart mixed.mp4
```

### Dynamic sidechain ducking (music automatically dips when narrator speaks)

```bash
ffmpeg -y -i voiceover.wav -stream_loop -1 -i music.mp3 \
  -filter_complex "[1:a]volume=0.30[m];[m][0:a]sidechaincompress=threshold=0.03:ratio=8:attack=120:release=450[ducked];[0:a][ducked]amix=inputs=2:duration=first[a]" \
  -map "[a]" -c:a aac -b:a 192k ducked_mix.m4a
```

## 6. Speed Changes & Color Grading

### 1.5x faster video and pitch-preserved audio

```bash
ffmpeg -y -i input.mp4 \
  -filter_complex "[0:v]setpts=PTS/1.5[v];[0:a]atempo=1.5[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart fast.mp4
```

### Subtle cinematic contrast + vignette

```bash
ffmpeg -y -i input.mp4 \
  -vf "eq=contrast=1.06:brightness=0.01:saturation=1.10,vignette=PI/6" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -movflags +faststart graded.mp4
```

## 7. Animated Matplotlib Chart Piped to FFmpeg

```python
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from video_kit import FFmpegVideoWriter, ease_out_cubic

W, H, FPS, DUR = 1080, 1920, 30, 6.0
labels = ["A", "B", "C", "D"]
targets = [45, 72, 91, 64]

with FFmpegVideoWriter("chart.mp4", W, H, FPS) as writer:
    total = int(FPS * DUR)
    for i in range(total):
        p = ease_out_cubic(min(1.0, i / (FPS * 2.5)))
        fig, ax = plt.subplots(figsize=(W / 100, H / 100), dpi=100)
        fig.patch.set_facecolor("#0b1020")
        ax.set_facecolor("#0b1020")
        ax.bar(labels, [v * p for v in targets], color=["#38bdf8", "#34d399", "#a78bfa", "#fbbf24"])
        ax.set_ylim(0, 105)
        ax.tick_params(colors="white", labelsize=22)
        for spine in ax.spines.values():
            spine.set_visible(False)
        fig.canvas.draw()
        rgb = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy()
        plt.close(fig)
        writer.write_rgb(rgb)
```

# Advanced FFmpeg Post-Production Recipes

Copy-paste filters for compositing, repurposing, visualizers, green-screen removal, contact sheets, and GIF/WebP exports.

## 1. Logo / Watermark Overlay (Top-Left with Padding)

```bash
ffmpeg -y -i input.mp4 -i logo.png \
  -filter_complex "[1:v]scale=160:-1[lg];[0:v][lg]overlay=40:40" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -movflags +faststart watermarked.mp4
```

## 2. Picture-in-Picture (PiP)

Place a smaller reaction/camera clip in the bottom-right corner with `36px` margin:

```bash
ffmpeg -y -i main.mp4 -i pip.mp4 \
  -filter_complex "[1:v]scale=320:-1[p];[0:v][p]overlay=W-w-36:H-h-36" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -shortest -movflags +faststart pip_out.mp4
```

## 3. Split-Screen Comparison (2-Up Side by Side)

```bash
ffmpeg -y -i left.mp4 -i right.mp4 \
  -filter_complex "[0:v]scale=960:1080:force_original_aspect_ratio=increase,crop=960:1080[l];[1:v]scale=960:1080:force_original_aspect_ratio=increase,crop=960:1080[r];[l][r]hstack=inputs=2" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -shortest -movflags +faststart split_screen.mp4
```

## 4. Green-Screen / Chroma Key Replacement

```bash
ffmpeg -y -i background.mp4 -i greenscreen.mp4 \
  -filter_complex "[1:v]chromakey=0x00FF00:0.18:0.08[fg];[0:v][fg]overlay=(W-w)/2:(H-h)/2" \
  -c:v libx264 -pix_fmt yuv420p -c:a copy -shortest -movflags +faststart keyed.mp4
```

## 5. Audio Waveform Visualizer Video (from Audio Only)

```bash
ffmpeg -y -i audio.wav \
  -filter_complex "[0:a]showwaves=s=1080x360:mode=line:colors=#38bdf8,format=yuv420p[sw];color=c=#0a0e1c:s=1080x1920[bg];[bg][sw]overlay=(W-w)/2:(H-h)/2" \
  -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart visualizer.mp4
```

## 6. Rapid QC Contact Sheet (4x2 Grid Thumbnail)

Inspect an entire video in a single image using `view_file`:

```bash
ffmpeg -y -i video.mp4 -vf "fps=1/2,scale=360:-1,tile=4x2" -frames:v 1 contact_sheet.png
```

## 7. High-Quality Animated GIF Export (Two-Pass Palette)

```bash
ffmpeg -y -i input.mp4 -vf "fps=12,scale=540:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" output.gif
```

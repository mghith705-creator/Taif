"""Broadcast-grade audio mastering & sidechain ducking helper for طيف (Taif).

Uses pre-installed FFmpeg filters to turn raw narration + ambient music
into warm, clear, loudness-normalized audio ready for Reels, Shorts & YouTube:
  - Voiceover EQ chain (80Hz highpass, gentle 3.5kHz presence boost, soft compressor)
  - Safe `asplit=2` sidechain ducking (prevents reused-stream filtergraph errors)
  - Smooth fade-in / fade-out on music bed
  - Broadcast loudness normalization (`-16 LUFS` mobile / `-14 LUFS` YouTube)
"""

from __future__ import annotations

import subprocess
from typing import Optional


def master_video_audio(
    video_in: str,
    voiceover_wav: str,
    music_wav: str,
    output_mp4: str,
    music_volume: float = 0.16,
    duck_ratio: float = 8.0,
    target_lufs: float = -16.0,
    voice_eq: bool = True,
    fade_in_sec: float = 0.4,
    fade_out_sec: Optional[float] = None,
    total_dur: Optional[float] = None,
) -> str:
    """Mux silent video + mastered voiceover + ducked music into final MP4."""
    if voice_eq:
        vo_chain = (
            "aresample=44100,aformat=channel_layouts=stereo,"
            "highpass=f=80,"
            "equalizer=f=3500:t=q:w=1.2:g=2.5,"
            "acompressor=threshold=-18dB:ratio=3:attack=15:release=180,"
            "asplit=2[vo1][vo2]"
        )
    else:
        vo_chain = "aresample=44100,aformat=channel_layouts=stereo,asplit=2[vo1][vo2]"

    bg_parts = [
        "aformat=channel_layouts=stereo",
        f"volume={music_volume}",
        f"afade=t=in:st=0:d={fade_in_sec}",
    ]
    if fade_out_sec and total_dur and total_dur > fade_out_sec:
        bg_parts.append(f"afade=t=out:st={total_dur - fade_out_sec:.2f}:d={fade_out_sec}")
    bg_chain = ",".join(bg_parts)

    fg = (
        f"[1:a]{vo_chain};"
        f"[2:a]{bg_chain}[bg];"
        f"[bg][vo1]sidechaincompress=threshold=0.03:ratio={duck_ratio}:attack=120:release=450[ducked];"
        f"[vo2][ducked]amix=inputs=2:duration=first,"
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11[a]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", video_in,
        "-i", voiceover_wav,
        "-stream_loop", "-1", "-i", music_wav,
        "-filter_complex", fg,
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        output_mp4,
    ]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        # Some FFmpeg builds fail sidechaincompress format negotiation.
        # Fall back to a clear voiceover + quiet music bed (no ducking) so a
        # production is never blocked by the audio filter graph.
        vo_only = (
            "aresample=44100,aformat=channel_layouts=stereo,"
            "highpass=f=80,"
            "equalizer=f=3500:t=q:w=1.2:g=2.5,"
            "acompressor=threshold=-18dB:ratio=3:attack=15:release=180"
        )
        fg_fb = (
            f"[1:a]{vo_only}[vo];"
            f"[2:a]{bg_chain}[bg];"
            f"[vo][bg]amix=inputs=2:duration=first,"
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11[a]"
        )
        cmd_fb = [
            "ffmpeg", "-y",
            "-i", video_in,
            "-i", voiceover_wav,
            "-stream_loop", "-1", "-i", music_wav,
            "-filter_complex", fg_fb,
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            output_mp4,
        ]
        subprocess.check_call(cmd_fb)
    return output_mp4

"""Narration planning, timing and host-speech adapter for طيف (Taif).

The skill never *requires* an external speech engine.  ``generate_voiceover``
accepts an optional host ``speech_tool`` callable; when it is omitted the
production simply runs in caption-only mode with procedural music.

Host speech tool protocol (any callable)::

    speech_tool(text=..., out_path=..., language="ar-YE",
                voice="...", style="...") -> str

It must write an audio file to ``out_path`` and return that path (or raise).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from video_kit import get_media_duration, write_srt

# Average spoken Arabic reading speed used for duration estimation.
_DEFAULT_CHARS_PER_SEC = 12.5


@dataclass
class NarrationSegment:
    index: int
    text: str
    target_duration: float = 0.0
    audio_path: Optional[str] = None
    actual_duration: float = 0.0

    def as_tuple(self) -> Tuple[float, float, str]:
        start = 0.0
        return (start, start + (self.actual_duration or self.target_duration), self.text)


@dataclass
class NarrationPlan:
    segments: List[NarrationSegment] = field(default_factory=list)
    dialect: str = "yemeni_neutral"
    language: str = "ar-YE"
    voice: str = "Kore"
    style: str = "Natural, warm Yemeni Arabic accent, clear diction, moderate pace."
    speech_tool: Optional[Callable] = None
    caption_only: bool = True

    @property
    def total_duration(self) -> float:
        return sum(s.actual_duration or s.target_duration for s in self.segments)


def estimate_duration(text: str, chars_per_sec: float = _DEFAULT_CHARS_PER_SEC) -> float:
    """Estimate spoken duration (seconds) for an Arabic line."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return 0.0
    # Count Arabic letters + Latin words; punctuation adds a small pause.
    chars = len(cleaned)
    pause = 0.25 * cleaned.count("،") + 0.35 * cleaned.count(".") + 0.3 * cleaned.count("؟")
    return max(1.2, chars / max(4.0, chars_per_sec) + pause)


def build_narration_plan(
    texts: Sequence[str],
    dialect: str = "yemeni_neutral",
    language: str = "ar-YE",
    voice: str = "Kore",
    style: Optional[str] = None,
    speech_tool: Optional[Callable] = None,
    min_duration: float = 2.4,
    padding: float = 0.35,
) -> NarrationPlan:
    """Turn a list of spoken lines into a timed narration plan."""
    plan = NarrationPlan(dialect=dialect, language=language, voice=voice, speech_tool=speech_tool)
    if style:
        plan.style = style
    plan.caption_only = speech_tool is None
    for i, text in enumerate(texts):
        est = estimate_duration(text) + padding
        plan.segments.append(
            NarrationSegment(index=i, text=text.strip(), target_duration=max(min_duration, est))
        )
    return plan


def generate_voiceover(
    plan: NarrationPlan,
    out_dir: str,
    speech_tool: Optional[Callable] = None,
    file_prefix: str = "vo",
) -> List[str]:
    """Render each narration segment to audio when a speech tool is available.

    Returns the list of generated audio paths (empty in caption-only mode).
    """
    tool = speech_tool or plan.speech_tool
    if tool is None:
        plan.caption_only = True
        return []
    os.makedirs(out_dir, exist_ok=True)
    paths: List[str] = []
    for seg in plan.segments:
        if not seg.text:
            continue
        out_path = os.path.join(out_dir, f"{file_prefix}_{seg.index + 1:02d}.wav")
        try:
            result = tool(
                text=seg.text,
                out_path=out_path,
                language=plan.language,
                voice=plan.voice,
                style=plan.style,
            )
            path = result if isinstance(result, str) and result else out_path
            if os.path.exists(path):
                seg.audio_path = path
                try:
                    seg.actual_duration = get_media_duration(path)
                except Exception:
                    seg.actual_duration = seg.target_duration
                paths.append(path)
        except Exception:
            # A missing/failed TTS must never break the production.
            continue
    plan.caption_only = not paths
    return paths


def concat_narration(paths: Sequence[str], out_path: str, gap_sec: float = 0.15) -> str:
    """Concatenate narration clips with small silent gaps using FFmpeg."""
    import subprocess
    import tempfile
    import wave

    if not paths:
        raise ValueError("No narration clips to concatenate")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    try:
        for p in paths:
            tmp.write(f"file '{os.path.abspath(p)}'\n")
        tmp.close()
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", tmp.name,
                "-c", "copy", out_path, "-loglevel", "error",
            ]
        )
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    return out_path


def write_narration_srt(plan: NarrationPlan, out_path: str, start_offset: float = 0.0) -> str:
    """Write an SRT from the narration plan, honouring real clip durations."""
    cursor = start_offset
    segments = []
    for seg in plan.segments:
        dur = seg.actual_duration or seg.target_duration
        if dur <= 0:
            continue
        segments.append((cursor, cursor + dur, seg.text))
        cursor += dur
    return write_srt(segments, out_path)


def align_scene_durations(plan: NarrationPlan, scene_durations: Sequence[float]) -> List[float]:
    """Return scene durations locked to the narration (or the originals)."""
    if plan.caption_only or not plan.segments:
        return [float(d) for d in scene_durations]
    aligned = []
    for i, seg in enumerate(plan.segments):
        if i < len(scene_durations):
            aligned.append(max(float(scene_durations[i]), seg.actual_duration or seg.target_duration))
        else:
            aligned.append(seg.actual_duration or seg.target_duration)
    return aligned

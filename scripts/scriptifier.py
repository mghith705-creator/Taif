"""Raw-text auto-storyboard for طيف (Taif).

Turns an article, script, or loose notes into timed scenes/beats that feed
straight into a `CreativeBrief`.  Completely local: sentence splitting,
Arabic-aware reading-speed estimation, and caption-length budgeting.

Example
-------
>>> from scriptifier import text_to_scenes
>>> scenes = text_to_scenes("السطر الأول. السطر الثاني! سؤال؟", max_scenes=4)
>>> scenes[0]["caption"]
'السطر الأول.'
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

from voiceover import estimate_duration

# Sentence boundaries: Latin + Arabic punctuation and newlines.
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?؟…])\s+|\n+")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


def split_sentences(text: str) -> List[str]:
    """Split raw text into sentences, dropping empties and trimming."""
    if not text:
        return []
    parts = _SENT_SPLIT_RE.split(text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if _ARABIC_RE.match(c)) / len(letters)


def _shorten(text: str, max_words: int = 7) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + "…"


def group_into_beats(
    sentences: Sequence[str],
    min_sec: float = 3.0,
    max_sec: float = 6.0,
    max_chars: int = 110,
) -> List[str]:
    """Group consecutive sentences into beats that fit a readable caption."""
    groups: List[str] = []
    current: List[str] = []
    for sent in sentences:
        candidate = " ".join(current + [sent])
        dur = estimate_duration(candidate)
        if current and (len(candidate) > max_chars or dur > max_sec):
            groups.append(" ".join(current))
            current = [sent]
        else:
            current.append(sent)
    if current:
        groups.append(" ".join(current))
    # Merge beats that are too short into the next one.
    merged: List[str] = []
    for g in groups:
        if merged and estimate_duration(merged[-1]) < min_sec:
            merged[-1] = f"{merged[-1]} {g}"
        else:
            merged.append(g)
    return merged


def text_to_scenes(
    text: str,
    max_scenes: int = 8,
    min_sec: float = 3.0,
    max_sec: float = 6.0,
    max_chars: int = 110,
    min_per_scene: float = 2.6,
) -> List[Dict]:
    """Convert raw text into a list of scene dicts with captions + durations."""
    sentences = split_sentences(text)
    if not sentences:
        return []
    beats = group_into_beats(sentences, min_sec=min_sec, max_sec=max_sec, max_chars=max_chars)
    beats = beats[:max_scenes]
    scenes: List[Dict] = []
    for i, beat in enumerate(beats):
        dur = max(min_per_scene, estimate_duration(beat) + 0.2)
        scenes.append({
            "index": i,
            "title": _shorten(beat, 7),
            "caption": beat,
            "duration": round(dur, 2),
        })
    return scenes


def text_to_brief(text: str, format: str = "cinematic_broll_video", **kwargs) -> "CreativeBrief":
    """Build a ready-to-produce brief from raw text (needs director imported)."""
    from director import CreativeBrief

    scenes = text_to_scenes(text)
    captions = [s["caption"] for s in scenes]
    durations = [s["duration"] for s in scenes]
    topic = scenes[0]["title"] if scenes else (text[:40] or "نص")
    return CreativeBrief(
        topic=topic,
        captions=captions,
        durations=durations,
        format=format,
        **kwargs,
    )


def auto_storyboard(text: str, **kwargs) -> Dict:
    """Return a full storyboard dict (scenes + narration + totals)."""
    scenes = text_to_scenes(text, **kwargs)
    total = sum(s["duration"] for s in scenes)
    return {
        "scenes": scenes,
        "narration": [s["caption"] for s in scenes],
        "scene_count": len(scenes),
        "total_duration": round(total, 2),
        "arabic_ratio": round(arabic_ratio(text), 2),
    }

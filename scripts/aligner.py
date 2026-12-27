"""Precise caption alignment from real audio (no more estimated timings).

``voiceover.estimate_duration`` guesses how long a line will take.  When a
voice clip actually exists, this module reads it: FFmpeg's ``silencedetect``
finds the true speech spans, each line is locked to its span, and the words
inside the line are distributed proportionally to their length with small
inter-word gaps.  The result is an SRT (and a word-level JSON) whose timing
matches the audio instead of approximating it.

If the audio is missing, or the number of detected spans does not match the
number of lines, a proportional fallback keeps every caption inside the real
total duration — never overlapping and never running past the clip.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from video_kit import write_srt

_WORD_RE = re.compile(r"[^\s،؛؟!?.,]+")


@dataclass
class CaptionWord:
    text: str
    start: float
    end: float
    line_index: int = 0


@dataclass
class CaptionLine:
    index: int
    text: str
    start: float
    end: float
    words: List[CaptionWord] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


def detect_speech_segments(audio_path: str, noise_db: float = -34.0,
                           min_silence: float = 0.22) -> List[Tuple[float, float]]:
    """Return [(speech_start, speech_end), ...] detected from the real audio."""
    if not os.path.exists(audio_path):
        return []
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", audio_path,
             "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
             "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    err = proc.stderr or ""
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", err)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", err)]
    total = 0.0
    try:
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", audio_path], text=True,
        )
        total = float(probe.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        total = 0.0

    segments: List[Tuple[float, float]] = []
    cursor = 0.0
    for i, s in enumerate(starts):
        if s > cursor:
            segments.append((cursor, s))
        cursor = ends[i] if i < len(ends) and ends[i] > cursor else s
    if total and cursor < total - 0.05:
        segments.append((cursor, total))
    # merge tiny fragments and drop anything too short to be speech
    merged: List[Tuple[float, float]] = []
    for s, e in segments:
        if e - s < 0.12:
            continue
        if merged and s - merged[-1][1] < min_silence * 0.75:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged


def audio_duration(audio_path: str) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", audio_path], text=True,
        )
        return float(out.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def split_words(text: str) -> List[str]:
    return _WORD_RE.findall(text or "")


def _distribute_words(text: str, start: float, end: float,
                      line_index: int, gap: float = 0.05,
                      min_word: float = 0.14) -> List[CaptionWord]:
    """Place a line's words inside [start, end] proportional to word length."""
    words = split_words(text)
    if not words:
        return []
    span = max(0.0, end - start)
    if span <= 0:
        return []
    gaps = gap * max(0, len(words) - 1)
    usable = max(0.0, span - gaps)
    weights = [max(1.0, float(len(w))) for w in words]
    total_w = sum(weights) or 1.0
    out: List[CaptionWord] = []
    cursor = start
    for i, w in enumerate(words):
        dur = max(min_word, usable * (weights[i] / total_w))
        dur = min(dur, span - (cursor - start))
        if dur <= 0:
            break
        out.append(CaptionWord(text=w, start=cursor, end=cursor + dur, line_index=line_index))
        cursor += dur + (gap if i < len(words) - 1 else 0.0)
    return out


def align_lines(texts: Sequence[str], audio_path: str,
                start_offset: float = 0.0, gap: float = 0.05,
                noise_db: float = -34.0, min_silence: float = 0.22,
                fallback_min: float = 1.6) -> List[CaptionLine]:
    """Lock each caption line to the real speech spans of the audio."""
    lines = [t.strip() for t in texts]
    total = audio_duration(audio_path)
    if total <= 0:
        return _proportional(lines, fallback_min, gap)

    spans = detect_speech_segments(audio_path, noise_db=noise_db, min_silence=min_silence)
    if not spans:
        return _proportional(lines, fallback_min, gap, total=total)

    # Trim spans so they stay inside the clip.
    spans = [(max(0.0, s), min(total, e)) for s, e in spans if min(total, e) > max(0.0, s)]

    if len(spans) == len(lines):
        pairs = list(zip(lines, spans))
    elif len(spans) > len(lines):
        # Merge the closest spans until counts match.
        pairs = _merge_spans(lines, spans)
    else:
        # Fewer spans than lines: stretch the short lines proportionally.
        pairs = _stretch_spans(lines, spans)

    result: List[CaptionLine] = []
    for i, (text, (s, e)) in enumerate(pairs):
        s = max(0.0, s + start_offset)
        e = max(s + 0.2, e + start_offset)
        words = _distribute_words(text, s, e, i, gap=gap)
        result.append(CaptionLine(index=i, text=text, start=s, end=e, words=words))
    return result


def _merge_spans(lines: Sequence[str], spans: Sequence[Tuple[float, float]]
                 ) -> List[Tuple[str, Tuple[float, float]]]:
    spans = list(spans)
    while len(spans) > len(lines):
        # merge the pair with the smallest gap
        best_i, best_gap = 0, float("inf")
        for i in range(len(spans) - 1):
            g = spans[i + 1][0] - spans[i][1]
            if g < best_gap:
                best_gap, best_i = g, i
        spans[best_i] = (spans[best_i][0], spans[best_i + 1][1])
        del spans[best_i + 1]
    return list(zip(lines, spans))


def _stretch_spans(lines: Sequence[str], spans: Sequence[Tuple[float, float]]
                   ) -> List[Tuple[str, Tuple[float, float]]]:
    """Assign lines to spans, splitting spans that carry several lines."""
    pairs: List[Tuple[str, Tuple[float, float]]] = []
    li = 0
    for (s, e) in spans:
        remaining = len(lines) - li
        remaining_spans = len(spans) - spans.index((s, e))
        take = 1 if remaining <= remaining_spans else max(1, round(remaining / max(1, remaining_spans)))
        take = min(take, remaining)
        span_len = (e - s) / take
        for k in range(take):
            pairs.append((lines[li], (s + k * span_len, s + (k + 1) * span_len)))
            li += 1
    while li < len(lines):
        end = pairs[-1][1][1] if pairs else 0.0
        pairs.append((lines[li], (end, end + 1.5)))
        li += 1
    return pairs


def _proportional(texts: Sequence[str], fallback_min: float, gap: float,
                  total: Optional[float] = None) -> List[CaptionLine]:
    if total and total > 0:
        per = total / max(1, len(texts))
        spans = [(i * per, (i + 1) * per) for i in range(len(texts))]
    else:
        spans = [(0.0, 0.0)] * len(texts)
        cursor = 0.0
        for i, t in enumerate(texts):
            d = max(fallback_min, len(t) / 12.5 + 0.4)
            spans[i] = (cursor, cursor + d)
            cursor += d + 0.15
    out: List[CaptionLine] = []
    for i, (text, (s, e)) in enumerate(zip(texts, spans)):
        words = _distribute_words(text, s, e, i, gap=gap)
        out.append(CaptionLine(index=i, text=text, start=s, end=e, words=words))
    return out


def lines_to_srt_segments(lines: Sequence[CaptionLine]) -> List[Tuple[float, float, str]]:
    return [(ln.start, ln.end, ln.text) for ln in lines]


def words_to_srt_segments(lines: Sequence[CaptionLine]) -> List[Tuple[float, float, str]]:
    segs: List[Tuple[float, float, str]] = []
    for ln in lines:
        if ln.words:
            for w in ln.words:
                segs.append((w.start, w.end, w.text))
        else:
            segs.append((ln.start, ln.end, ln.text))
    return segs


def write_aligned_srt(lines: Sequence[CaptionLine], out_path: str,
                      word_level: bool = False) -> str:
    segs = words_to_srt_segments(lines) if word_level else lines_to_srt_segments(lines)
    return write_srt(segs, out_path)


def align_to_audio(texts: Sequence[str], audio_path: str, out_srt: str,
                   word_level: bool = False, **kwargs) -> Dict[str, object]:
    """Convenience: detect real speech spans, align captions, write the SRT."""
    lines = align_lines(texts, audio_path, **kwargs)
    write_aligned_srt(lines, out_srt, word_level=word_level)
    return {
        "srt": out_srt,
        "lines": [
            {
                "index": ln.index, "text": ln.text,
                "start": round(ln.start, 3), "end": round(ln.end, 3),
                "words": [
                    {"text": w.text, "start": round(w.start, 3), "end": round(w.end, 3)}
                    for w in ln.words
                ],
            }
            for ln in lines
        ],
    }


def save_alignment_json(lines: Sequence[CaptionLine], out_path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    payload = [
        {
            "index": ln.index, "text": ln.text,
            "start": round(ln.start, 3), "end": round(ln.end, 3),
            "words": [
                {"text": w.text, "start": round(w.start, 3), "end": round(w.end, 3)}
                for w in ln.words
            ],
        }
        for ln in lines
    ]
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return out_path

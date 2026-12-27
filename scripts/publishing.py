"""Publishing pack generator for طيف (Taif) — Department 6 deliverable.

Produces the non-video assets creators actually need to post: title options,
a description with a hook, hashtags, the best thumbnail timestamp and a caption
file.  All text is generated locally from the brief; nothing is downloaded.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional, Sequence

from video_kit import write_srt
from voiceover import estimate_duration

HASHTAG_STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "أن", "إن", "ما", "لا", "لم", "لن",
    "هذا", "هذه", "ذلك", "التي", "الذي", "كان", "يكون", "مع", "أو", "ثم",
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
}


def _clean_tag(word: str) -> str:
    return re.sub(r"[^\w\u0600-\u06FF]", "", word)


def extract_keywords(text: str, max_keywords: int = 6) -> List[str]:
    """Pick the most frequent meaningful words as hashtags."""
    words = re.findall(r"[\w\u0600-\u06FF]+", (text or "").lower())
    counts: Dict[str, int] = {}
    for w in words:
        if len(w) < 3 or w in HASHTAG_STOPWORDS:
            continue
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:max_keywords]]


def generate_titles(topic: str, goal: str = "", audience: str = "") -> List[str]:
    """Three honest title options (short, medium, curiosity)."""
    t = (topic or "موضوعك").strip()
    g = (goal or "تعلّم شيئاً جديداً").strip()
    audience = (audience or "").strip()
    titles = [
        f"{t} في دقائق — كل ما تحتاجه",
        f"كيف تحقق {g}؟ | {t}",
    ]
    if audience:
        titles.append(f"{t} — دليل {audience} العملي")
    else:
        titles.append(f"سرّ {t} الذي لا يخبرك به أحد")
    return titles


def generate_description(
    topic: str,
    goal: str = "",
    bullets: Sequence[str] = (),
    cta: str = "شاركنا رأيك في التعليقات",
    hashtags: Sequence[str] = (),
) -> str:
    t = (topic or "هذا الفيديو").strip()
    g = (goal or "تقديم قيمة واضحة").strip()
    lines = [f"هل تريد {g}؟", f"في هذا الفيديو نتناول: {t}.", ]
    for b in list(bullets)[:4]:
        lines.append(f"• {b}")
    lines.append("")
    lines.append(cta + ".")
    if hashtags:
        lines.append("")
        lines.append(" ".join(f"#{h}" for h in hashtags[:8]))
    return "\n".join(lines)


def generate_hashtags(topic: str, extra: Sequence[str] = (), max_tags: int = 10) -> List[str]:
    base = ["طيف", "صناعة_المحتوى", "فيديو"]
    for tag in extra:
        c = _clean_tag(tag)
        if c and c not in base:
            base.append(c)
    for kw in extract_keywords(topic):
        c = _clean_tag(kw)
        if c and c not in base:
            base.append(c)
    # de-duplicate preserving order, then cap
    seen, out = set(), []
    for t in base:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:max_tags]


def best_thumbnail_time(duration: float, scene_durations: Sequence[float] = (), prefer: float = 1.5) -> float:
    """Pick a safe thumbnail timestamp (avoids black fade-in/out frames)."""
    dur = max(0.0, float(duration))
    if dur <= 0.2:
        return 0.0
    margin = min(0.5, dur * 0.08)
    t = prefer
    if scene_durations:
        # prefer the start of the second scene if it exists (usually the hero)
        second = float(scene_durations[0]) if len(scene_durations) > 1 else 0.0
        if margin <= second <= dur - margin:
            t = second
    return round(min(max(t, margin), max(margin, dur - margin)), 2)


def build_publishing_pack(
    topic: str,
    goal: str = "",
    audience: str = "",
    bullets: Sequence[str] = (),
    cta: str = "شاركنا رأيك في التعليقات",
    duration: float = 0.0,
    scene_durations: Sequence[float] = (),
    extra_hashtags: Sequence[str] = (),
) -> Dict:
    hashtags = generate_hashtags(topic, extra=extra_hashtags)
    return {
        "titles": generate_titles(topic, goal, audience),
        "description": generate_description(topic, goal, bullets, cta, hashtags),
        "hashtags": hashtags,
        "thumbnail_at": best_thumbnail_time(duration, scene_durations),
        "caption_srt": None,
    }


def write_publishing_pack(
    out_dir: str,
    topic: str,
    captions: Sequence[str] = (),
    scene_durations: Sequence[float] = (),
    **kwargs,
) -> Dict:
    """Write `publishing_pack.json` (+ optional captions.srt) and return it."""
    os.makedirs(out_dir, exist_ok=True)
    duration = float(sum(scene_durations)) if scene_durations else float(kwargs.get("duration", 0.0))
    pack = build_publishing_pack(
        topic=topic,
        duration=duration,
        scene_durations=scene_durations,
        **kwargs,
    )
    if captions:
        cursor = 0.0
        segs = []
        for i, cap in enumerate(captions):
            dur = float(scene_durations[i]) if i < len(scene_durations) else estimate_duration(cap) + 0.2
            segs.append((cursor, cursor + dur, cap))
            cursor += dur
        srt_path = os.path.join(out_dir, "captions.srt")
        write_srt(segs, srt_path)
        pack["caption_srt"] = srt_path
    path = os.path.join(out_dir, "publishing_pack.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(pack, f, indent=2, ensure_ascii=False)
    pack["publishing_json"] = path
    return pack

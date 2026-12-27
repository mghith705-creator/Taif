"""Publishing pack generator for طيف (Taif) — Department 6 deliverable.

Produces the non-video assets creators actually need to post: title options,
a description with a hook, hashtags, the best thumbnail timestamp and a caption
file.  All text is generated locally from the brief; nothing is downloaded.

Arabic keyword analysis normalizes alef/yaa/taa-marbuta and strips diacritics so
"العادات" and "عادَة" and "عادات" all match.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

from video_kit import write_srt
from voiceover import estimate_duration

HASHTAG_STOPWORDS = {
    # Arabic
    "في", "من", "على", "إلى", "عن", "أن", "إن", "ما", "لا", "لم", "لن",
    "هذا", "هذه", "ذلك", "التي", "الذي", "كان", "يكون", "مع", "أو", "ثم",
    "قد", "هو", "هي", "هم", "بعد", "قبل", "عند", "كل", "بين", "حتى", "اذا",
    # English
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "with", "your", "you", "how", "why", "what", "best", "this", "that",
}

_DIACRITICS_RE = re.compile(r"[\u0617-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E8\u06EA-\u06ED]")


def normalize_arabic(text: str) -> str:
    """Normalize Arabic for matching: strip diacritics, unify letter forms."""
    if not text:
        return ""
    t = _DIACRITICS_RE.sub("", text)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return t.lower()


def _clean_tag(word: str) -> str:
    return re.sub(r"[^\w\u0600-\u06FF]", "", word)


def extract_keywords(text: str, max_keywords: int = 8) -> List[Tuple[str, int]]:
    """Return (keyword, weight) sorted by frequency then importance.

    Keywords keep their original spelling for display; matching is normalized.
    """
    raw_words = re.findall(r"[\w\u0600-\u06FF]+", text or "")
    counts: Dict[str, Tuple[str, int]] = {}
    for w in raw_words:
        norm = normalize_arabic(w)
        if len(norm) < 3 or norm in HASHTAG_STOPWORDS:
            continue
        prev = counts.get(norm)
        if prev is None:
            counts[norm] = (w, 1)
        else:
            counts[norm] = (prev[0], prev[1] + 1)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1][1], kv[0]))
    return [(word, weight) for _, (word, weight) in ranked[:max_keywords]]


def analyze_topic(topic: str, goal: str = "", audience: str = "", text: str = "") -> Dict:
    """Full local analysis: keywords, titles, hashtags, hook and CTA options."""
    keywords = extract_keywords(" ".join([topic, goal, audience, text]))
    return {
        "keywords": [k for k, _ in keywords],
        "keyword_weights": {k: w for k, w in keywords},
        "titles": generate_titles(topic, goal, audience),
        "hashtags": generate_hashtags(topic, extra=[k for k, _ in keywords]),
        "hook": generate_hook(topic, goal, audience),
        "cta_options": generate_cta_options(),
    }


def generate_hook(topic: str, goal: str = "", audience: str = "") -> str:
    t = (topic or "هذا الموضوع").strip()
    g = (goal or "تعلّم شيئاً جديداً").strip()
    if audience:
        return f"هل تريد {g}؟ هذا الدليل موجّه إلى {audience}."
    return f"هل تريد {g}؟ إليك ما تحتاجه عن {t}."


def generate_cta_options() -> List[str]:
    return [
        "شاهد الفيديو كاملاً وشاركنا رأيك في التعليقات",
        "احفظ الفيديو وعُد إليه لاحقاً",
        "شارك الفيديو مع من يحتاجه",
        "تابعنا للمزيد من الحلقات",
    ]


def generate_titles(topic: str, goal: str = "", audience: str = "") -> List[str]:
    """Three varied title options (how-to, curiosity, audience-specific)."""
    t = (topic or "موضوعك").strip()
    g = (goal or "تعلّم شيئاً جديداً").strip()
    a = (audience or "").strip()
    norm_t = normalize_arabic(t)

    options: List[str] = []
    if a:
        options.append(f"{t} — دليل {a} العملي")
    options.append(f"{t} في دقائق — كل ما تحتاجه")
    if g:
        options.append(f"كيف تحقق {g}؟ | {t}")
    if "ليس" not in norm_t and "سر" not in norm_t:
        options.append(f"سرّ {t} الذي لا يخبرك به أحد")
    options.append(f"كل ما تريد معرفته عن {t}")
    options.append(f"{t}: بداية صحيحة من الصفر")

    # de-duplicate while preserving order
    seen, out = set(), []
    for opt in options:
        if opt not in seen:
            seen.add(opt)
            out.append(opt)
    return out[:3]


def generate_hashtags(topic: str, extra: Sequence[str] = (), max_tags: int = 12) -> List[str]:
    """Mix of brand, English camel-case and Arabic topic tags."""
    base: List[str] = []
    for tag in ("طيف", "Taif", "صناعة_المحتوى", "فيديو"):
        base.append(tag)
    for tag in extra:
        c = _clean_tag(tag)
        if c and c not in base:
            base.append(c)
    for kw, _ in extract_keywords(topic):
        c = _clean_tag(kw)
        if c and c not in base:
            base.append(c)
    seen, out = set(), []
    for t in base:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:max_tags]


def generate_description(
    topic: str,
    goal: str = "",
    bullets: Sequence[str] = (),
    cta: str = "شاركنا رأيك في التعليقات",
    hashtags: Sequence[str] = (),
) -> str:
    t = (topic or "هذا الفيديو").strip()
    g = (goal or "تقديم قيمة واضحة").strip()
    lines = [generate_hook(t, g), f"في هذا الفيديو نتناول: {t}."]
    for b in list(bullets)[:4]:
        lines.append(f"• {b}")
    lines.append("")
    lines.append(cta + ".")
    if hashtags:
        lines.append("")
        lines.append(" ".join(f"#{h}" for h in hashtags[:10]))
    return "\n".join(lines)


def best_thumbnail_time(duration: float, scene_durations: Sequence[float] = (), prefer: float = 1.5) -> float:
    """Pick a safe thumbnail timestamp (avoids black fade-in/out frames)."""
    dur = max(0.0, float(duration))
    if dur <= 0.2:
        return 0.0
    margin = min(0.5, dur * 0.08)
    t = prefer
    if scene_durations:
        second = float(scene_durations[0]) if len(scene_durations) > 1 else 0.0
        if margin <= second <= dur - margin:
            t = second
    return round(min(max(t, margin), max(margin, dur - margin)), 2)


def build_publishing_pack(
    topic: str,
    goal: str = "",
    audience: str = "",
    bullets: Sequence[str] = (),
    cta: str = "",
    duration: float = 0.0,
    scene_durations: Sequence[float] = (),
    extra_hashtags: Sequence[str] = (),
) -> Dict:
    cta = cta or generate_cta_options()[0]
    hashtags = generate_hashtags(topic, extra=extra_hashtags)
    analysis = analyze_topic(topic, goal, audience)
    return {
        "titles": generate_titles(topic, goal, audience),
        "description": generate_description(topic, goal, bullets, cta, hashtags),
        "hashtags": hashtags,
        "keywords": analysis["keywords"],
        "hook": analysis["hook"],
        "cta_options": analysis["cta_options"],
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

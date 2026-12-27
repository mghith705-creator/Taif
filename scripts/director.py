"""طيف (Taif) virtual production company — end-to-end director.

Runs the whole six-department studio locally, with **no external video or
image engine**: the host agent (Gemini, Muse, ...) only fills a CreativeBrief
and receives a finished, QC-checked delivery pack.

Pipeline
--------
1. Creative Director  -> ``lock_brief`` (audience, goal, theme, dialect, format)
2. Scriptwriter       -> ``build_beats`` (hook, value beats, payoff/CTA)
3. Art Director       -> procedural scene library + charts + icons
4. Sound Director     -> narration plan (optional host TTS) + procedural music
5. Motion Editor      -> render through ``templates`` (JSON-to-MP4)
6. QA + Distribution  -> ``qc_check`` + ``export_pack``

Example
-------
>>> from director import CreativeBrief, produce
>>> brief = CreativeBrief(topic="قوة العادات", goal="تحفيز الجمهور على البدء",
...                       platform="9:16", format="shorts_tips")
>>> report = produce(brief, speech_tool=my_host_tts)   # speech_tool optional
>>> report["output_mp4"]
'artifacts/.../output/taif_short.mp4'
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import visual_studio as vs
from video_kit import THEMES, backend_name
from voiceover import build_narration_plan, generate_voiceover

# ---------------------------------------------------------------------------
# Platforms, tones, formats
# ---------------------------------------------------------------------------

PLATFORM_PRESETS: Dict[str, Tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}

TONE_THEMES: Dict[str, str] = {
    "motivational": "royal_gold",
    "tech": "midnight_tech",
    "growth": "emerald_growth",
    "education": "emerald_growth",
    "editorial": "warm_editorial",
    "warm": "warm_editorial",
    "urgent": "crimson_alert",
    "news": "crimson_alert",
    "calm": "ocean_calm",
}

FORMAT_TITLE: Dict[str, str] = {
    "shorts_tips": "قائمة نصائح قصيرة",
    "kpi_showcase": "عرض أرقام وإحصائيات",
    "quote_card": "بطاقة اقتباس",
    "comparison_video": "مقارنة قبل / بعد",
    "ken_burns_slideshow": "عرض شرائح سينمائي",
    "cinematic_broll_video": "فيديو سينمائي حي",
    "infographic_video": "إنفوجرافيك متحرك",
    "product_promo": "إعلان منتج",
    "educational_explainer": "شرح تعليمي",
    "news_update": "نشرة أخبار",
    "talking_head": "مقابلة / حديث مع شخصية",
    "countdown": "عدّ تنازلي",
    "pricing": "عرض سعر / باقة",
    "event_invite": "دعوة فعالية",
    "bio": "سيرة ذاتية / بطاقة تعريف",
    "animated_map": "خريطة متحركة",
    "historical_timeline": "خط زمني تاريخي",
}

# ---------------------------------------------------------------------------
# Fallback script banks (the host agent normally supplies explicit content)
# ---------------------------------------------------------------------------

DEFAULT_TIPS: List[Dict] = [
    {"title": "ابدأ برسالة واحدة", "subtitle": "لا تحمّل المشاهد عشر أفكار"},
    {"title": "الوعي بالجمهور", "subtitle": "اكتب وكأنك تخاطب صديقاً واحداً"},
    {"title": "الوتيرة أولاً", "subtitle": "قص كل ثانية لا تضيف معنى"},
    {"title": "الصوت نصف التجربة", "subtitle": "موسيقى هادئة وتعليق واضح"},
    {"title": "النهاية بفعل", "subtitle": "اختم بدعوة واضحة للخطوة التالية"},
    {"title": "أعد المشاهدة", "subtitle": "راجع العمل قبل النشر دائماً"},
]

DEFAULT_STEPS: List[Dict] = [
    {"title": "حدّد الهدف", "body": "ما الشيء الواحد الذي يجب أن يتذكره المشاهد؟"},
    {"title": "اكتب السيناريو", "body": "جملة واحدة لكل فكرة، وبلغة محادثة."},
    {"title": "جهّز المشاهد", "body": "صورة أو مخطط أو بطاقة لكل نقطة."},
    {"title": "المونتاج والإيقاع", "body": "قص سريع في البداية ثم إيقاع مريح."},
    {"title": "فقّحص وانشر", "body": "شاهد النسخة النهائية بعين المتلقي."},
]

DEFAULT_SECTIONS: List[Dict] = [
    {"icon": "bulb", "heading": "الفكرة", "body": "رسالة واضحة ومجرّدة من التعقيد", "stat_value": "1", "stat_label": "فكرة واحدة"},
    {"icon": "chart", "heading": "الأرقام", "body": "الأرقام تروي القصة أسرع من الكلمات", "stat_value": "80%", "stat_label": "من التركيز"},
    {"icon": "clock", "heading": "الوقت", "body": "الثواني الأولى هي الأهم في المشاهدة", "stat_value": "3", "stat_label": "ثوانٍ للجذب"},
    {"icon": "rocket", "heading": "الإطلاق", "body": "انشر وقس النتيجة وكرر التحسين", "stat_value": "24/7", "stat_label": "توفر"},
]

DEFAULT_BULLETS: List[str] = [
    "المهارة أصبحت متاحة للجميع وبشكل مجاني",
    "الجودة تعتمد على الإيقاع لا على الأدوات",
    "التعليق الصوتي باللهجة المحلية يرفع التفاعل",
    "الفحص البصري قبل النشر يصنع الفرق",
]

DEFAULT_FEATURES: List[str] = [
    "سهل الاستخدام دون خبرة تقنية",
    "بدون علامات مائية أو تكلفة",
    "يدعم العربية واللهجة اليمنية",
    "يصدّر بجودة عالية لكل المنصات",
]

DIALECT_VOICE: Dict[str, str] = {
    "yemeni_sanaani": ("Kore", "Natural, warm Sana'ani Yemeni Arabic accent, clear diction, moderate pace."),
    "yemeni_hadhrami": ("Puck", "Natural, warm Hadhrami Yemeni Arabic accent, storyteller tone, moderate pace."),
    "yemeni_adeni": ("Charon", "Natural, friendly Adeni / Taizzi Yemeni Arabic accent, conversational pace."),
    "yemeni_neutral": ("Kore", "Natural, warm Yemeni Arabic accent, clear diction, moderate pace."),
    "msa": ("Kore", "Clear Modern Standard Arabic, neutral accent, moderate pace."),
    "arabic": ("Kore", "Natural Arabic narration, clear diction, moderate pace."),
}


# ---------------------------------------------------------------------------
# Creative brief
# ---------------------------------------------------------------------------


@dataclass
class CreativeBrief:
    """Everything the studio needs to produce one video."""

    topic: str = ""
    goal: str = ""
    audience: str = ""
    platform: str = "9:16"
    format: str = "shorts_tips"
    duration: float = 0.0
    tone: str = "motivational"
    theme: str = ""
    dialect: str = "yemeni_neutral"
    language: str = "ar-YE"
    voice: str = ""
    style: str = ""
    footer_text: str = "صُنع مجاناً عبر طيف"
    color_grade: str = "none"
    output_dir: str = ""
    output_name: str = "taif_production.mp4"
    width: int = 0
    height: int = 0

    # Explicit content (optional — otherwise the script banks are used)
    beats: List[Dict] = field(default_factory=list)
    images: List[str] = field(default_factory=list)
    captions: List[str] = field(default_factory=list)
    hook: str = ""
    steps: List[Dict] = field(default_factory=list)
    recap: str = ""
    sections: List[Dict] = field(default_factory=list)
    product_name: str = ""
    tagline: str = ""
    features: List[str] = field(default_factory=list)
    cta: str = ""
    quote_text: str = ""
    author: str = ""
    kpis: List[Dict] = field(default_factory=list)
    title: str = ""
    headline: str = ""
    bullets: List[str] = field(default_factory=list)
    source: str = ""
    left_label: str = ""
    left_points: List[str] = field(default_factory=list)
    right_label: str = ""
    right_points: List[str] = field(default_factory=list)
    lines: List[Dict] = field(default_factory=list)
    script_text: str = ""
    countdown_target: str = ""
    countdown_start: int = 5
    plan_name: str = ""
    price: str = ""
    currency: str = ""
    badge: str = ""
    event_name: str = ""
    event_date: str = ""
    event_location: str = ""
    event_speaker: str = ""
    bio_lines: List[str] = field(default_factory=list)
    handles: List[str] = field(default_factory=list)

    # Scene timing overrides
    durations: List[float] = field(default_factory=list)

    # Round-4 upgrades: procedural music/SFX, cinematic transitions,
    # multi-voice shaping, and the historical formats.
    music_mood: str = ""                    # epic|calm|mystery|celebration|heritage|tension
    music_maqam: str = ""                   # hijaz|nahawand|ajam|kurd|rast|saba|bayati
    music_iqaa: str = ""                    # dokom|samai|makansem|masmodi|dahek|wahda
    scene_beds: List[str] = field(default_factory=list)  # wind|gallop|market|door|...
    transition_style: str = ""              # cinematic|energetic|minimal
    use_voice_bank: bool = False
    map_events: List[Dict] = field(default_factory=list)       # {name,x,y,year}
    timeline_events: List[Dict] = field(default_factory=list)  # {year,title,desc}
    map_theme: str = "parchment"            # parchment|midnight
    subtitle: str = ""

    @property
    def safe_platform(self) -> str:
        return self.platform if self.platform in PLATFORM_PRESETS else "9:16"


def lock_brief(brief: CreativeBrief) -> CreativeBrief:
    """Department 1 — Creative Director: fill defaults and validate scope."""
    if not brief.topic and not brief.title and not brief.headline:
        brief.topic = "صناعة المحتوى"
    if not brief.goal:
        brief.goal = "تقديم قيمة واضحة وموجزة للجمهور"
    if not brief.audience:
        brief.audience = "جمهور عربي مهتم بالمحتوى المرئي"
    brief.platform = brief.safe_platform
    if not brief.theme:
        brief.theme = TONE_THEMES.get(brief.tone, "royal_gold")
    if brief.theme not in THEMES:
        brief.theme = "royal_gold"
    if brief.format not in FORMAT_TITLE:
        brief.format = "shorts_tips"
    if not brief.voice or not brief.style:
        voice, style = DIALECT_VOICE.get(brief.dialect, DIALECT_VOICE["yemeni_neutral"])
        brief.voice = brief.voice or voice
        brief.style = brief.style or style
    if not brief.output_dir:
        brief.output_dir = os.path.join("artifacts", "file_generation", "ttl=63d")
    return brief


# ---------------------------------------------------------------------------
# Department 2 — Scriptwriter & Retention Architect
# ---------------------------------------------------------------------------


def _as_list(items: Sequence, n: Optional[int] = None) -> List:
    out = list(items) if items else []
    if n is not None:
        out = (out + [{}] * n)[:n] if out else out
    return out


def build_beats(brief: CreativeBrief) -> List[Dict]:
    """Return one dict per scene/beat, ready for the chosen template."""
    fmt = brief.format
    topic = brief.topic or brief.title or brief.headline or "موضوعك"

    # Raw-text auto-storyboard: fill captions/durations when nothing explicit
    # was supplied for a caption-driven format.
    if brief.script_text and not (brief.beats or brief.captions or brief.lines or brief.sections or brief.steps):
        try:
            from scriptifier import text_to_scenes

            auto_scenes = text_to_scenes(brief.script_text)
            if auto_scenes:
                brief.captions = [s["caption"] for s in auto_scenes]
                brief.durations = [s["duration"] for s in auto_scenes]
                topic = topic if brief.topic else auto_scenes[0]["title"]
        except Exception:
            pass

    if fmt == "talking_head":
        return [{"lines": brief.lines or [{"text": topic, "speaker": "المتحدث"}]}]

    if fmt == "countdown":
        return [{"target_label": brief.countdown_target or topic, "start": int(brief.countdown_start or 5)}]

    if fmt == "pricing":
        return [{
            "plan_name": brief.plan_name or topic,
            "price": brief.price or "99",
            "currency": brief.currency or "ر.س",
            "features": list(brief.features or DEFAULT_FEATURES),
            "cta": brief.cta or "اشترك الآن",
            "badge": brief.badge or "الأكثر شيوعاً",
        }]

    if fmt == "event_invite":
        return [{
            "event_name": brief.event_name or topic,
            "date_text": brief.event_date or "قريباً",
            "location": brief.event_location or "عبر الإنترنت",
            "speaker": brief.event_speaker or "",
            "cta": brief.cta or "سجّل الآن",
        }]

    if fmt == "bio":
        return [{
            "name": topic,
            "role": brief.tagline or brief.goal or "",
            "lines": list(brief.bio_lines or brief.bullets or ["سطر تعريفي عنك"]),
            "handles": list(brief.handles or ["@taif"]),
        }]

    if fmt == "shorts_tips":
        tips = brief.beats or DEFAULT_TIPS
        n = 4
        scenes = [{
            "badge": "فكرة سريعة",
            "title": topic,
            "subtitle": f"{min(n, len(tips))} نصائح عملية",
            "duration": 3.0,
            "is_hero": True,
        }]
        for i, tip in enumerate(tips[:n], 1):
            if isinstance(tip, dict):
                scenes.append({"badge": f"{i:02d}", "title": tip.get("title", ""),
                               "subtitle": tip.get("subtitle", ""), "duration": 3.0})
            else:
                scenes.append({"badge": f"{i:02d}", "title": str(tip), "subtitle": "", "duration": 3.0})
        return scenes

    if fmt == "educational_explainer":
        steps = brief.steps or [s for s in DEFAULT_STEPS]
        return [{"hook": brief.hook or f"كيف تتقن {topic} بخطوات بسيطة؟", "steps": steps,
                 "recap": brief.recap or "الخلاصة: ابدأ اليوم بخطوة واحدة"}]

    if fmt == "infographic_video":
        sections = brief.sections or DEFAULT_SECTIONS
        return [{"title": brief.title or topic, "sections": sections}]

    if fmt == "product_promo":
        return [{
            "product_name": brief.product_name or topic,
            "tagline": brief.tagline or brief.goal,
            "features": list(brief.features or DEFAULT_FEATURES),
            "cta": brief.cta or "جرّبه الآن مجاناً",
        }]

    if fmt == "news_update":
        return [{
            "headline": brief.headline or topic,
            "bullets": list(brief.bullets or DEFAULT_BULLETS),
            "source": brief.source,
        }]

    if fmt == "quote_card":
        return [{"quote_text": brief.quote_text or topic, "author": brief.author or ""}]

    if fmt == "kpi_showcase":
        kpis = brief.kpis or [
            {"label": "مشاهدة", "value": 12800, "suffix": "+"},
            {"label": "تفاعل", "value": 94, "suffix": "%"},
            {"label": "نمو", "value": 3.2, "suffix": "x", "decimals": 1},
        ]
        return [{"kpis": kpis}]

    if fmt == "comparison_video":
        return [{
            "title": brief.title or topic,
            "left_label": brief.left_label or "قبل",
            "left_points": list(brief.left_points or ["بطء في التنفيذ", "أدوات مدفوعة"]),
            "right_label": brief.right_label or "بعد",
            "right_points": list(brief.right_points or ["سرعة وجودة", "كل شيء مجاني"]),
        }]

    if fmt in ("ken_burns_slideshow", "cinematic_broll_video"):
        caps = brief.captions or [f"المشهد {i + 1}" for i in range(4)]
        durs = list(brief.durations) or [3.6] * len(caps)
        return [{"caption": c, "duration": float(durs[i] if i < len(durs) else 3.6)} for i, c in enumerate(caps)]

    if fmt == "animated_map":
        events = brief.map_events or [
            {"name": "البداية", "x": 0.25, "y": 0.40, "year": ""},
            {"name": "المحطة الثانية", "x": 0.55, "y": 0.55, "year": ""},
            {"name": "الوجهة", "x": 0.40, "y": 0.72, "year": ""},
        ]
        return [{"events": events, "title": brief.title or topic, "subtitle": brief.subtitle}]

    if fmt == "historical_timeline":
        events = brief.timeline_events or [
            {"year": "1900", "title": "البداية", "desc": ""},
            {"year": "1950", "title": "التحول الكبير", "desc": ""},
            {"year": "2000", "title": "الحاضر", "desc": ""},
        ]
        return [{"events": events, "title": brief.title or topic, "subtitle": brief.subtitle}]

    return [{"title": topic, "duration": 4.0}]


def scene_count(brief: CreativeBrief, beats: List[Dict]) -> int:
    """Number of rendered scenes (beats may bundle several scenes)."""
    fmt = brief.format
    try:
        if fmt == "shorts_tips":
            return len(beats)
        if fmt == "educational_explainer":
            return 1 + len(beats[0]["steps"]) + 1
        if fmt == "infographic_video":
            return 1 + len(beats[0]["sections"])
        if fmt == "product_promo":
            return 1 + len(beats[0]["features"]) + 1
        if fmt == "news_update":
            return 1 + len(beats[0]["bullets"])
        if fmt == "kpi_showcase":
            return len(beats[0]["kpis"])
        if fmt == "talking_head":
            return len(beats[0]["lines"])
        if fmt == "countdown":
            return int(brief.countdown_start or 5) + 2
        if fmt == "pricing":
            return 1 + len(beats[0]["features"]) + 1
        if fmt == "event_invite":
            return 5
        if fmt == "bio":
            return 1 + len(beats[0]["lines"]) + 1
        if fmt in ("ken_burns_slideshow", "cinematic_broll_video"):
            return len(beats)
        if fmt in ("animated_map", "historical_timeline"):
            return len(beats[0].get("events", [])) or 1
    except Exception:
        pass
    return max(1, len(beats))


def narration_texts(brief: CreativeBrief, beats: List[Dict]) -> List[str]:
    """Department 4 helper — spoken line per scene (for TTS and captions)."""
    if brief.format == "shorts_tips":
        lines = []
        for sc in beats:
            t = sc.get("title", "")
            sub = sc.get("subtitle", "")
            lines.append(f"{t}. {sub}" if sub else t)
        return lines
    if brief.format == "educational_explainer":
        b = beats[0]
        lines = [b["hook"]]
        for st in b["steps"]:
            lines.append(f"{st.get('title', '')}. {st.get('body', '')}")
        lines.append(b["recap"])
        return lines
    if brief.format == "infographic_video":
        b = beats[0]
        lines = [b["title"]]
        for sec in b["sections"]:
            lines.append(f"{sec.get('heading', '')}. {sec.get('body', '')}")
        return lines
    if brief.format == "product_promo":
        b = beats[0]
        lines = [f"{b['product_name']}. {b['tagline']}"]
        lines += list(b["features"])
        lines.append(b["cta"])
        return lines
    if brief.format == "news_update":
        b = beats[0]
        lines = [f"عاجل: {b['headline']}"] + list(b["bullets"])
        return lines
    if brief.format == "quote_card":
        b = beats[0]
        return [b["quote_text"] + (f" — {b['author']}" if b["author"] else "")]
    if brief.format == "kpi_showcase":
        return [f"{k.get('label', '')}: {k.get('value', '')}{k.get('suffix', '')}" for k in beats[0]["kpis"]]
    if brief.format == "comparison_video":
        b = beats[0]
        return [b["title"], b["left_label"], *b["left_points"], b["right_label"], *b["right_points"]]
    if brief.format in ("ken_burns_slideshow", "cinematic_broll_video"):
        return [sc.get("caption", "") for sc in beats]
    if brief.format == "talking_head":
        return [ln.get("text", "") for ln in (brief.lines or [])]
    if brief.format == "countdown":
        return [f"العد التنازلي بدأ: {brief.countdown_target or brief.topic or 'الانطلاق'}"]
    if brief.format == "pricing":
        b = beats[0]
        return [f"{b['plan_name']} بسعر {b['price']} {b['currency']}"] + list(b["features"]) + [b["cta"]]
    if brief.format == "event_invite":
        b = beats[0]
        return [f"دعوة: {b['event_name']}", f"التاريخ: {b['date_text']}", f"المكان: {b['location']}", b["cta"]]
    if brief.format == "bio":
        b = beats[0]
        return [f"{b['name']}. {b['role']}"] + list(b["lines"]) + ["تابعني: " + "، ".join(b["handles"])]
    if brief.format == "animated_map":
        return [f"{e.get('name', '')} {e.get('year', '')}".strip() for e in beats[0]["events"]]
    if brief.format == "historical_timeline":
        return [f"{e.get('year', '')}: {e.get('title', '')}. {e.get('desc', '')}".strip()
                for e in beats[0]["events"]]
    return [brief.topic or "طيف"]


# ---------------------------------------------------------------------------
# Department 3 — Art Director (procedural assets)
# ---------------------------------------------------------------------------


def _chart_from_spec(spec: Dict, theme_name: str) -> Optional[object]:
    kind = str(spec.get("kind", "")).lower()
    try:
        if kind == "donut":
            return vs.chart_donut(spec.get("parts", []), theme_name=theme_name,
                                  center_label=spec.get("center_label", ""), center_value=spec.get("center_value", ""))
        if kind == "bar":
            return vs.chart_bar(spec.get("data", []), theme_name=theme_name, title=spec.get("title", ""),
                                horizontal=bool(spec.get("horizontal", False)))
        if kind == "line":
            return vs.chart_line(spec.get("points", []), theme_name=theme_name, title=spec.get("title", ""),
                                 labels=spec.get("labels", []))
        if kind == "radial":
            return vs.chart_radial(float(spec.get("ratio", 0.5)), theme_name=theme_name,
                                   value_text=spec.get("value_text", ""), label=spec.get("label", ""))
    except Exception:
        return None
    return None


def _dimensions(brief: CreativeBrief) -> Tuple[int, int]:
    """Render dimensions: brief override or platform preset."""
    w, h = PLATFORM_PRESETS[brief.safe_platform]
    return (int(brief.width) if brief.width else w, int(brief.height) if brief.height else h)


def prepare_assets(brief: CreativeBrief, inter_dir: str, theme_name: str) -> Dict:
    """Generate the procedural scene library and any chart images."""
    os.makedirs(inter_dir, exist_ok=True)
    scenes_dir = os.path.join(inter_dir, "scenes")
    assets: Dict = {"scenes": [], "charts": {}}
    dw, dh = _dimensions(brief)

    if brief.images:
        assets["scenes"] = list(brief.images)
    elif brief.format in ("ken_burns_slideshow", "cinematic_broll_video"):
        assets["scenes"] = vs.generate_scene_library(
            scenes_dir, theme_name=theme_name, grade=brief.color_grade,
            width=dw, height=dh,
            seed=abs(hash(brief.topic)) % 1000,
        )
    else:
        # A subtle themed backdrop is still useful for thumbnails/branding.
        assets["scenes"] = vs.generate_scene_library(
            scenes_dir, theme_name=theme_name, grade=brief.color_grade, seed=7,
            width=dw, height=dh,
        )[:2]

    # Resolve chart specs inside infographic sections.
    if brief.format == "infographic_video":
        for i, sec in enumerate(brief.sections or []):
            if isinstance(sec.get("chart"), dict):
                img = _chart_from_spec(sec["chart"], theme_name)
                if img is not None:
                    path = os.path.join(inter_dir, f"chart_{i + 1}.png")
                    img.save(path)
                    assets["charts"][i] = path
    return assets


# ---------------------------------------------------------------------------
# Department 4 — Sound & Voiceover Director
# ---------------------------------------------------------------------------


def prepare_voiceover(
    brief: CreativeBrief,
    texts: Sequence[str],
    inter_dir: str,
    speech_tool: Optional[Callable],
    scene_durations: Sequence[float],
) -> Tuple[Optional[str], List[float]]:
    """Build the narration plan, optionally synthesize it, return (wav, durations)."""
    plan = build_narration_plan(
        texts,
        dialect=brief.dialect,
        language=brief.language,
        voice=brief.voice,
        style=brief.style,
        speech_tool=speech_tool,
    )
    wav_path: Optional[str] = None
    durations = [float(d) for d in scene_durations]
    if speech_tool is not None:
        vo_dir = os.path.join(inter_dir, "voiceover")
        clips = generate_voiceover(plan, vo_dir, speech_tool=speech_tool)
        if clips and brief.use_voice_bank and brief.voice:
            # Reshape every clip into the chosen character's register/timbre.
            try:
                import voice_bank

                profile = voice_bank.resolve_voice(brief.voice)
                shaped = []
                for c in clips:
                    out_c = c.replace(".wav", "_bank.wav")
                    shaped.append(voice_bank.apply_profile(c, profile, out_c))
                clips = shaped
            except Exception:
                pass
        if clips:
            wav_path = os.path.join(inter_dir, "narration.wav")
            try:
                from voiceover import concat_narration

                concat_narration(clips, wav_path)
            except Exception:
                wav_path = clips[0]
            # Lock visuals to the real narration timing (+ small padding).
            for i, seg in enumerate(plan.segments):
                if i < len(durations):
                    durations[i] = max(durations[i], (seg.actual_duration or seg.target_duration) + 0.25)
    return wav_path, durations


# ---------------------------------------------------------------------------
# Departments 5 & 6 — Motion Editor + QA + Distribution
# ---------------------------------------------------------------------------


def _render(
    brief: CreativeBrief,
    beats: List[Dict],
    assets: Dict,
    voiceover_wav: Optional[str],
    out_mp4: str,
    inter_dir: str,
    durations: Sequence[float],
) -> str:
    import templates

    w, h = _dimensions(brief)
    fps = 30
    theme = brief.theme
    footer = brief.footer_text
    fmt = brief.format
    scenes = assets.get("scenes", [])

    if fmt == "shorts_tips":
        for i, sc in enumerate(beats):
            if i < len(durations):
                sc["duration"] = durations[i]
        return templates.render_shorts_tips(beats, out_mp4, inter_dir, theme_name=theme,
                                            width=w, height=h, fps=fps, footer_text=footer,
                                            voiceover_wav=voiceover_wav)

    if fmt == "kpi_showcase":
        sec = max(durations) if durations else 3.2
        return templates.render_kpi_showcase(beats[0]["kpis"], out_mp4, inter_dir, theme_name=theme,
                                             sec_per_kpi=sec, width=w, height=h, fps=fps, footer_text=footer,
                                             voiceover_wav=voiceover_wav)

    if fmt == "quote_card":
        dur = sum(durations) if durations else 8.0
        b = beats[0]
        return templates.render_quote_card(b["quote_text"], b.get("author", ""), out_mp4, inter_dir,
                                           duration=dur, theme_name=theme, width=w, height=h, fps=fps,
                                           footer_text=footer, voiceover_wav=voiceover_wav)

    if fmt == "comparison_video":
        dur = sum(durations) if durations else 9.0
        b = beats[0]
        return templates.render_comparison_video(b["title"], b["left_label"], b["left_points"],
                                                 b["right_label"], b["right_points"], out_mp4, inter_dir,
                                                 duration=dur, theme_name=theme, width=w, height=h, fps=fps,
                                                 footer_text=footer, voiceover_wav=voiceover_wav)

    if fmt == "ken_burns_slideshow":
        caps = [sc.get("caption", "") for sc in beats]
        for i, sc in enumerate(beats):
            if i < len(durations):
                sc["duration"] = durations[i]
        sec = max(durations) if durations else 4.0
        return templates.render_ken_burns_slideshow(scenes, caps, out_mp4, inter_dir,
                                                    sec_per_slide=sec, fade_sec=0.5,
                                                    width=w, height=h, fps=fps)

    if fmt == "cinematic_broll_video":
        for i, sc in enumerate(beats):
            if i < len(durations):
                sc["duration"] = durations[i]
        scene_dicts = [dict(image_path=p, caption=beats[i].get("caption", ""), duration=beats[i].get("duration", 3.6))
                       for i, p in enumerate(scenes[: len(beats)])]
        return templates.render_cinematic_broll_video(scene_dicts, out_mp4, inter_dir,
                                                      voiceover_wav=voiceover_wav, theme_name=theme,
                                                      width=w, height=h, fps=fps,
                                                      grain_strength=3.8, vignette_strength=0.34,
                                                      color_grade=brief.color_grade)

    if fmt == "infographic_video":
        b = beats[0]
        sections = []
        for i, sec in enumerate(b["sections"]):
            item = dict(sec)
            if i in assets.get("charts", {}):
                item["chart"] = assets["charts"][i]
            sections.append(item)
        sec_dur = max(durations) if durations else 3.6
        return templates.render_infographic_video(b["title"], sections, out_mp4, inter_dir,
                                                 theme_name=theme, width=w, height=h, fps=fps,
                                                 footer_text=footer, voiceover_wav=voiceover_wav,
                                                 sec_per_section=sec_dur)

    if fmt == "product_promo":
        b = beats[0]
        feat_dur = (max(durations[1:-1]) if len(durations) > 2 else 2.6) if durations else 2.6
        return templates.render_product_promo(b["product_name"], b["tagline"], b["features"], b["cta"],
                                              out_mp4, inter_dir, product_image=None, theme_name=theme,
                                              width=w, height=h, fps=fps, footer_text=footer,
                                              voiceover_wav=voiceover_wav, sec_per_feature=feat_dur)

    if fmt == "educational_explainer":
        b = beats[0]
        step_dur = (max(durations[1:-1]) if len(durations) > 2 else 3.6) if durations else 3.6
        return templates.render_educational_explainer(b["hook"], b["steps"], out_mp4, inter_dir,
                                                      theme_name=theme, width=w, height=h, fps=fps,
                                                      footer_text=footer, voiceover_wav=voiceover_wav,
                                                      sec_per_step=step_dur, recap=b["recap"])

    if fmt == "news_update":
        b = beats[0]
        bullet_dur = (max(durations[1:]) if len(durations) > 1 else 3.0) if durations else 3.0
        return templates.render_news_update(b["headline"], b["bullets"], out_mp4, inter_dir,
                                           source=b["source"], theme_name=theme, width=w, height=h, fps=fps,
                                           footer_text=footer, voiceover_wav=voiceover_wav,
                                           sec_per_bullet=bullet_dur)

    if fmt == "talking_head":
        return templates.render_talking_head(
            beats[0]["lines"], out_mp4, inter_dir,
            theme_name=theme, width=w, height=h, fps=fps,
            footer_text=footer, voiceover_wav=voiceover_wav,
        )

    if fmt == "countdown":
        b = beats[0]
        return templates.render_countdown(
            b["target_label"], out_mp4, inter_dir, theme_name=theme,
            width=w, height=h, fps=fps, footer_text=footer,
            voiceover_wav=voiceover_wav, start=int(b["start"]),
        )

    if fmt == "pricing":
        b = beats[0]
        return templates.render_pricing(
            b["plan_name"], b["price"], b["currency"], b["features"], b["cta"],
            out_mp4, inter_dir, theme_name=theme, width=w, height=h, fps=fps,
            footer_text=footer, voiceover_wav=voiceover_wav, badge=b["badge"],
        )

    if fmt == "event_invite":
        b = beats[0]
        return templates.render_event_invite(
            b["event_name"], b["date_text"], b["location"], b["speaker"], b["cta"],
            out_mp4, inter_dir, theme_name=theme, width=w, height=h, fps=fps,
            footer_text=footer, voiceover_wav=voiceover_wav,
        )

    if fmt == "bio":
        b = beats[0]
        return templates.render_bio(
            b["name"], b["role"], b["lines"], b["handles"],
            out_mp4, inter_dir, theme_name=theme, width=w, height=h, fps=fps,
            footer_text=footer, voiceover_wav=voiceover_wav,
        )

    if fmt == "animated_map":
        import history_studio

        b = beats[0]
        dur = sum(durations) if durations else float(brief.duration or 12.0)
        report = history_studio.render_animated_map(
            b["events"], out_mp4, width=w, height=h, duration=dur, fps=24,
            theme=brief.map_theme or "parchment",
            title=b.get("title") or brief.title or brief.topic or "خريطة الرحلة",
            subtitle=b.get("subtitle") or brief.subtitle or None,
            audio_path=voiceover_wav if voiceover_wav else None,
            with_audio=bool(voiceover_wav),
        )
        return report["path"]

    if fmt == "historical_timeline":
        import history_studio

        b = beats[0]
        dur = sum(durations) if durations else float(brief.duration or 14.0)
        report = history_studio.render_historical_timeline(
            b["events"], out_mp4, width=w, height=h, duration=dur, fps=24,
            theme=brief.theme if brief.theme in history_studio.THEMES else "midnight_tech",
            title=b.get("title") or brief.title or brief.topic or "الخط الزمني",
            subtitle=b.get("subtitle") or brief.subtitle or None,
            audio_path=voiceover_wav if voiceover_wav else None,
            with_audio=bool(voiceover_wav),
        )
        return report["path"]

    raise ValueError(f"Unsupported format: {fmt}")


def _apply_transitions(out_mp4: str, style: str) -> Optional[Dict]:
    """Post-pass: cinematic xfade transitions at detected scene cuts."""
    import editing
    import transitions

    cuts = editing.detect_scenes(out_mp4)
    if len(cuts) < 2:
        return {"skipped": True, "reason": "single_scene", "cuts": len(cuts)}
    kinds = [transitions.transition_for_beat(i, len(cuts), style)
             for i in range(len(cuts) - 1)]
    tmp = out_mp4 + ".xfade.mp4"
    res = transitions.apply_xfade_chain(out_mp4, tmp, cuts, kinds=kinds, style=style)
    if res.get("skipped"):
        return res
    os.replace(tmp, out_mp4)
    res["kinds"] = kinds
    return res


def _mux_music_only(out_mp4: str, music_wav: str) -> str:
    """Add the music bed to a caption-only render (no narration clip)."""
    import subprocess

    import editing

    tmp = out_mp4 + ".music.mp4"
    if editing._has_audio(out_mp4):
        cmd = ["ffmpeg", "-y", "-i", out_mp4,
               "-stream_loop", "-1", "-i", music_wav,
               "-filter_complex",
               "[0:a]volume=0.9[base];[1:a]volume=0.55[mus];"
               "[base][mus]amix=inputs=2:duration=first:normalize=0[a]",
               "-map", "0:v", "-map", "[a]", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "160k", "-shortest", tmp]
        mode = "mixed_under_existing"
    else:
        cmd = ["ffmpeg", "-y", "-i", out_mp4,
               "-stream_loop", "-1", "-i", music_wav,
               "-map", "0:v", "-map", "1:a", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "160k", "-shortest", tmp]
        mode = "music_only"
    try:
        subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.replace(tmp, out_mp4)
        return mode
    except subprocess.CalledProcessError:
        return "failed"


def _apply_music_bed(brief: CreativeBrief, out_mp4: str, inter_dir: str,
                     voiceover_wav: Optional[str], total_dur: float) -> Optional[Dict]:
    """Compose the maqam music mood + scene SFX beds and mix the final audio."""
    if not (brief.music_mood or brief.scene_beds):
        return None
    import numpy as np

    import sfx_library

    dur = total_dur if total_dur > 0 else 10.0
    parts = []
    if brief.music_mood:
        parts.append(sfx_library.compose_music(
            brief.music_mood, dur,
            maqam=brief.music_maqam or None, iqaa=brief.music_iqaa or None).astype(np.float32))
    if brief.scene_beds:
        parts.append(sfx_library.build_scene_bed(list(brief.scene_beds), dur).astype(np.float32))
    if not parts:
        return None
    mix = parts[0].copy()
    for p in parts[1:]:
        n = min(len(mix), len(p))
        mix[:n] += p[:n]
    peak = float(np.abs(mix).max()) if mix.size else 0.0
    if peak > 0.9:
        mix *= 0.9 / peak
    music_wav = os.path.join(inter_dir, "music_bed.wav")
    sfx_library.write_wav(music_wav, mix)
    info: Dict = {"music_wav": music_wav, "mood": brief.music_mood,
                  "maqam": brief.music_maqam, "iqaa": brief.music_iqaa,
                  "scene_beds": list(brief.scene_beds), "duration_sec": round(dur, 2)}
    if voiceover_wav:
        from audio_master import master_video_audio

        tmp = out_mp4 + ".mastered.mp4"
        master_video_audio(out_mp4, voiceover_wav, music_wav, tmp)
        os.replace(tmp, out_mp4)
        info["mixed_with"] = "voiceover_ducked_music"
    else:
        info["mixed_with"] = _mux_music_only(out_mp4, music_wav)
    return info


def produce(brief: CreativeBrief, speech_tool: Optional[Callable] = None) -> Dict:
    """Run the full six-department production and return a report."""
    brief = lock_brief(brief)
    out_dir = os.path.abspath(brief.output_dir)
    inter_dir = os.path.join(out_dir, "intermediate")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(inter_dir, exist_ok=True)
    out_mp4 = os.path.join(out_dir, brief.output_name)

    # 2 — script
    beats = build_beats(brief)
    texts = [t for t in narration_texts(brief, beats) if t]

    # base durations from beats
    base_durs: List[float] = []
    if brief.format == "shorts_tips":
        base_durs = [float(sc.get("duration", 3.0)) for sc in beats]
    elif brief.format in ("ken_burns_slideshow", "cinematic_broll_video"):
        base_durs = [float(sc.get("duration", 3.6)) for sc in beats]
    elif brief.format == "kpi_showcase":
        base_durs = [3.2] * len(beats[0]["kpis"])
    elif brief.format == "quote_card":
        base_durs = [8.0]
    elif brief.format == "comparison_video":
        base_durs = [9.0]
    elif brief.format == "infographic_video":
        base_durs = [3.6] * (len(beats[0]["sections"]) + 1)
    elif brief.format == "product_promo":
        base_durs = [2.8] + [2.6] * len(beats[0]["features"]) + [2.8]
    elif brief.format == "educational_explainer":
        base_durs = [3.0] + [3.6] * len(beats[0]["steps"]) + [2.8]
    elif brief.format == "news_update":
        base_durs = [3.2] + [3.0] * len(beats[0]["bullets"])
    elif brief.format == "talking_head":
        base_durs = [float(ln.get("duration", 3.4)) for ln in beats[0]["lines"]]
    elif brief.format == "countdown":
        base_durs = [1.0] * (int(brief.countdown_start or 5) + 1) + [2.2]
    elif brief.format == "pricing":
        base_durs = [2.8] + [1.5] * len(beats[0]["features"]) + [2.6]
    elif brief.format == "event_invite":
        base_durs = [2.6] * 4 + [2.8]
    elif brief.format == "bio":
        base_durs = [3.0] + [2.8] * len(beats[0]["lines"]) + [3.0]
    elif brief.format in ("animated_map", "historical_timeline"):
        base_durs = [float(brief.duration or (12.0 if brief.format == "animated_map" else 14.0))]
    else:
        base_durs = [4.0]

    if brief.durations:
        for i, d in enumerate(brief.durations):
            if i < len(base_durs):
                base_durs[i] = float(d)

    # 3 — art
    assets = prepare_assets(brief, inter_dir, brief.theme)

    # 4 — sound
    voiceover_wav, durations = prepare_voiceover(brief, texts, inter_dir, speech_tool, base_durs)

    # 5 — motion
    _render(brief, beats, assets, voiceover_wav, out_mp4, inter_dir, durations)

    # 5b — cinematic transitions over detected cuts (optional; never blocks)
    transition_info = None
    if brief.transition_style:
        try:
            transition_info = _apply_transitions(out_mp4, brief.transition_style)
        except Exception:
            transition_info = None

    # 5c — procedural music mood + scene SFX beds (sfx_library; never blocks)
    music_info = None
    try:
        music_info = _apply_music_bed(brief, out_mp4, inter_dir, voiceover_wav,
                                      float(sum(durations)) if durations else 0.0)
    except Exception:
        music_info = None

    # 6 — QA + distribution
    import qc_check
    import export_pack

    qc = qc_check.inspect_video(out_mp4, out_dir=inter_dir, texts=texts)
    pack_dir = os.path.join(out_dir, "delivery")
    pack = export_pack.export_delivery_pack(out_mp4, pack_dir, reframe_to=brief.safe_platform)

    # 6b — lock captions onto the real speech timing (aligner)
    alignment_info = None
    if voiceover_wav and texts:
        try:
            import aligner

            os.makedirs(pack_dir, exist_ok=True)
            aligned_srt = os.path.join(pack_dir, "captions.srt")
            alignment_info = aligner.align_to_audio(texts, voiceover_wav, aligned_srt)
            alignment_info["captions_srt"] = aligned_srt
        except Exception:
            alignment_info = None

    # Department 6 (cont.) — publishing metadata pack.
    pub = None
    try:
        import publishing

        pub_bullets = [b.get("title", b) if isinstance(b, dict) else b for b in (brief.beats or [])]
        if not pub_bullets:
            pub_bullets = list(brief.bullets)
        pub = publishing.write_publishing_pack(
            pack_dir,
            topic=brief.topic or brief.title or brief.headline,
            goal=brief.goal,
            audience=brief.audience,
            bullets=pub_bullets,
            captions=texts,
            scene_durations=durations,
            extra_hashtags=[brief.topic] if brief.topic else [],
        )
        pack["publishing_pack"] = pub.get("publishing_json")
    except Exception:
        pub = None

    report = {
        "studio": "Taif (طيف) Productions",
        "status": "delivered" if qc.get("passed") else "rendered_with_qc_issues",
        "brief": {k: v for k, v in asdict(brief).items() if k not in ("beats",)},
        "format": brief.format,
        "format_title": FORMAT_TITLE.get(brief.format, brief.format),
        "theme": brief.theme,
        "arabic_backend": backend_name(),
        "scenes": scene_count(brief, beats),
        "narration": "tts" if voiceover_wav else "caption_only",
        "voiceover_wav": voiceover_wav,
        "output_mp4": out_mp4,
        "qc": qc,
        "delivery": {k: v for k, v in pack.items() if k != "qc_checks"},
        "publishing": pub,
        "assets": assets,
        "transitions": transition_info,
        "music": music_info,
        "caption_alignment": alignment_info,
    }
    report_path = os.path.join(out_dir, "production_report.json")
    try:
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        report["report_json"] = report_path
    except Exception:
        pass
    return report


def produce_from_text(text: str, speech_tool: Optional[Callable] = None, **kwargs) -> Dict:
    """Convenience: build a brief from a free-text topic and produce it."""
    brief = CreativeBrief(topic=text, **kwargs)
    return produce(brief, speech_tool=speech_tool)


def available_formats() -> List[str]:
    return sorted(FORMAT_TITLE.keys())

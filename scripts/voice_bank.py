"""Multi-voice bank & per-character voice casting for طيف (Taif).

The studio ships one optional host speech engine; this module makes that
single voice *behave* like a cast.  A ``VoiceProfile`` describes a character
(diction, register, pace, warmth, energy) and ``apply_profile`` reshapes a
rendered clip with FFmpeg so narrators, heroes, elders, children and
announcers are audibly distinct even from the same base voice.

Profiles can also drive a host ``speech_tool``: ``voice`` and ``style``
arguments are derived from the profile, so any engine that accepts them
(e.g. a Piper or cloud TTS) receives a character-appropriate instruction.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

DEFAULT_SR = 44100


@dataclass
class VoiceProfile:
    key: str
    label_ar: str
    role: str = "narrator"
    voice: str = "Kore"
    rate: float = 1.0            # speech tempo multiplier
    pitch_semitones: float = 0.0  # register shift
    energy: float = 1.0           # loudness / presence
    warmth: float = 0.5           # low-mid emphasis
    breathiness: float = 0.2      # high-frequency air
    style: str = "Natural, warm Yemeni Arabic accent, clear diction, moderate pace."
    dialect: str = "yemeni_neutral"
    tempo_stretch: float = 1.0    # extra duration stretch

    def as_dict(self) -> Dict[str, object]:
        return asdict(self)

    def to_engine_args(self) -> Dict[str, str]:
        """Translate the profile into host speech-engine arguments."""
        return {
            "voice": self.voice,
            "style": self.style,
            "language": "ar-YE" if "yemeni" in self.dialect else "ar",
            "rate": f"{self.rate:.2f}",
            "pitch": f"{self.pitch_semitones:+.1f}",
            "energy": f"{self.energy:.2f}",
        }


VOICE_BANK: Dict[str, VoiceProfile] = {
    "narrator": VoiceProfile(
        key="narrator", label_ar="الراوي", role="narrator", voice="Kore",
        rate=1.0, pitch_semitones=0.0, energy=1.0, warmth=0.55, breathiness=0.18,
        style="Natural, warm Yemeni Arabic narrator; clear diction, measured pace, authoritative yet friendly.",
    ),
    "narrator_epic": VoiceProfile(
        key="narrator_epic", label_ar="الراوي الملحمي", role="narrator",
        voice="Kore", rate=0.94, pitch_semitones=-1.5, energy=1.05, warmth=0.7, breathiness=0.12,
        style="Cinematic epic narrator; deep, resonant, deliberate, with dramatic pauses.",
        dialect="yemeni_neutral",
    ),
    "hero": VoiceProfile(
        key="hero", label_ar="البطل", role="character", voice="Kore",
        rate=1.04, pitch_semitones=-0.5, energy=1.1, warmth=0.5, breathiness=0.15,
        style="Young determined protagonist; confident, warm, slightly breathless with energy.",
    ),
    "elder": VoiceProfile(
        key="elder", label_ar="الكبير/الحكيم", role="character", voice="Kore",
        rate=0.86, pitch_semitones=-3.0, energy=0.92, warmth=0.8, breathiness=0.3,
        style="Elderly wise figure; slow, gravelly, heavy with memory, long pauses.",
    ),
    "child": VoiceProfile(
        key="child", label_ar="طفل", role="character", voice="Kore",
        rate=1.12, pitch_semitones=6.0, energy=1.05, warmth=0.35, breathiness=0.4,
        style="Child; bright, quick, curious, slightly higher register.",
    ),
    "heroine": VoiceProfile(
        key="heroine", label_ar="البطلة", role="character", voice="Kore",
        rate=1.0, pitch_semitones=2.5, energy=1.0, warmth=0.6, breathiness=0.3,
        style="Young woman lead; clear, warm, expressive, measured.",
    ),
    "villain": VoiceProfile(
        key="villain", label_ar="الخصم", role="character", voice="Kore",
        rate=0.92, pitch_semitones=-4.5, energy=0.95, warmth=0.45, breathiness=0.25,
        style="Antagonist; low, controlled, cold, menacing calm.",
    ),
    "announcer": VoiceProfile(
        key="announcer", label_ar="المعلن", role="announcer", voice="Kore",
        rate=1.14, pitch_semitones=1.0, energy=1.15, warmth=0.4, breathiness=0.15,
        style="Commercial announcer; punchy, bright, upbeat, fast.",
    ),
    "mystic": VoiceProfile(
        key="mystic", label_ar="الغامض", role="character", voice="Kore",
        rate=0.88, pitch_semitones=-2.0, energy=0.85, warmth=0.65, breathiness=0.5,
        style="Mysterious voice; hushed, echoing, hovering between whisper and speech.",
    ),
    "crowd_voice": VoiceProfile(
        key="crowd_voice", label_ar="صوت الجمهور", role="crowd", voice="Kore",
        rate=1.05, pitch_semitones=0.5, energy=0.9, warmth=0.5, breathiness=0.35,
        style="Group voice; overlapping, distant, reverberant.",
    ),
}

VOICE_LABELS_AR: Dict[str, str] = {k: v.label_ar for k, v in VOICE_BANK.items()}


def resolve_voice(key: str) -> VoiceProfile:
    """Return a profile by key, falling back to the neutral narrator."""
    if key in VOICE_BANK:
        return VOICE_BANK[key]
    # tolerate Arabic labels or partial matches
    for k, v in VOICE_BANK.items():
        if v.label_ar == key or k.startswith(str(key).lower()):
            return v
    return VOICE_BANK["narrator"]


def apply_profile(audio_in: str, profile: VoiceProfile, out_path: str,
                  sr: int = DEFAULT_SR) -> str:
    """Reshape a rendered voice clip so it sounds like the profile's character.

    Uses only FFmpeg filters: asetrate/aresample/atempo for register, equalizer
    for warmth/breath, acompressor+dynaudnorm for energy, volume for level.
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    ratio = 2.0 ** (profile.pitch_semitones / 12.0)
    tempo = max(0.25, min(4.0, 1.0 / ratio * profile.tempo_stretch))
    low = 200.0 + 400.0 * profile.warmth
    high = 4000.0 + 3000.0 * profile.breathiness
    gain_db = 20.0 * math.log10(max(0.2, profile.energy))
    af = (
        f"asetrate={sr}*{ratio:.6f},aresample={sr},atempo={tempo:.6f},"
        f"equalizer=f={low:.0f}:t=h:width=120:g={profile.warmth * 4:.1f},"
        f"equalizer=f={high:.0f}:t=h:width=1800:g={profile.breathiness * 6:.1f},"
        f"acompressor=threshold=-20dB:ratio=2.5:attack=12:release=160,"
        f"dynaudnorm=f=150:g=7,Volume={gain_db:.1f}dB"
    )
    subprocess.check_call([
        "ffmpeg", "-y", "-i", audio_in, "-af", af,
        "-ar", str(sr), "-ac", "2", out_path, "-loglevel", "error",
    ])
    return out_path


def render_voice(text: str, profile: VoiceProfile, out_path: str,
                 speech_tool: Optional[Callable] = None,
                 sr: int = DEFAULT_SR) -> Optional[str]:
    """Render one line as a character voice; returns the clip path or None.

    With no host speech engine the studio cannot invent speech, so this returns
    None (caption-only mode) rather than fabricating audio.
    """
    if speech_tool is None:
        return None
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    raw_path = out_path + ".raw.wav"
    args = profile.to_engine_args()
    result = speech_tool(
        text=text, out_path=raw_path,
        language=args["language"], voice=args["voice"], style=args["style"],
        rate=float(args["rate"]), pitch=float(args["pitch"]),
    )
    raw = result if isinstance(result, str) and result and os.path.exists(result) else raw_path
    if not os.path.exists(raw):
        return None
    apply_profile(raw, profile, out_path, sr=sr)
    try:
        if os.path.abspath(raw) != os.path.abspath(out_path):
            os.remove(raw)
    except OSError:
        pass
    return out_path


def render_cast(lines: Sequence[Tuple[str, str]], out_dir: str,
                speech_tool: Optional[Callable] = None,
                default_role: str = "narrator",
                file_prefix: str = "cast",
                sr: int = DEFAULT_SR) -> List[Dict[str, object]]:
    """Render a script of (text, voice_key) pairs into per-character clips.

    Returns a list of dicts with text, role, voice_key and audio path (or None).
    """
    os.makedirs(out_dir, exist_ok=True)
    rendered: List[Dict[str, object]] = []
    for i, item in enumerate(lines):
        if isinstance(item, str):
            text, role = item, default_role
        else:
            text, role = item[0], (item[1] if len(item) > 1 else default_role)
        profile = resolve_voice(role)
        out_path = os.path.join(out_dir, f"{file_prefix}_{i + 1:02d}.wav")
        audio = render_voice(text, profile, out_path, speech_tool=speech_tool, sr=sr)
        rendered.append({
            "index": i, "text": text, "role": role,
            "label_ar": profile.label_ar, "voice_key": profile.key,
            "audio": audio,
        })
    return rendered


def save_cast_manifest(rendered: Sequence[Dict[str, object]], out_path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(list(rendered), f, ensure_ascii=False, indent=2)
    return out_path


def describe_bank() -> Dict[str, str]:
    """Compact Arabic description of every voice in the bank."""
    return {k: f"{v.label_ar} — {v.role}" for k, v in VOICE_BANK.items()}

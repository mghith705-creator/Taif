"""Procedural sound-effects & music library for طيف (Taif).

Everything here is synthesized from scratch with NumPy — no external audio
engine, no network calls, no copyrighted material.  Two families:

1. Scene effects (``synthesize_sfx``) for cinematic ambience:
   wind, thunder, rain, ocean, gallop (horses), footsteps, door, market,
   sword/metal, crowd, drone, campfire, market-bustle, birds, call-to-prayer.

2. Music beds (``compose_music``) built from Arabic maqam scales and
   percussion cycles (dokom, samai, makansem, masmodi, dahek) with a
   synthesized oud-ish lead, dumbek and riq, so an "epic" or "calm" or
   "mystery" bed can be requested by mood.

All functions return float32 mono waveforms normalised to roughly [-1, 1];
``write_wav`` persists them as 16-bit stereo WAV.
"""

from __future__ import annotations

import math
import os
import wave
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

DEFAULT_SR = 44100


# ---------------------------------------------------------------------------
# DSP primitives (SciPy-free)
# ---------------------------------------------------------------------------

def _noise(n: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(0.0, 1.0, n).astype(np.float32)


def _one_pole_lowpass(x: np.ndarray, cutoff_hz: float, sr: int = DEFAULT_SR) -> np.ndarray:
    """Causal one-pole low-pass filter (cheap, stable)."""
    dt = 1.0 / sr
    rc = 1.0 / (2.0 * math.pi * max(1.0, cutoff_hz))
    alpha = dt / (rc + dt)
    out = np.empty_like(x, dtype=np.float32)
    acc = 0.0
    a = float(alpha)
    for i in range(len(x)):
        acc += a * (float(x[i]) - acc)
        out[i] = acc
    return out


def _one_pole_highpass(x: np.ndarray, cutoff_hz: float, sr: int = DEFAULT_SR) -> np.ndarray:
    """High-pass derived from the low-pass complement."""
    return x - _one_pole_lowpass(x, cutoff_hz, sr)


def _bandpass(x: np.ndarray, lo: float, hi: float, sr: int = DEFAULT_SR) -> np.ndarray:
    return _one_pole_highpass(_one_pole_lowpass(x, hi, sr), lo, sr)


def _envelope(n: int, sr: int, attack: float, release: float) -> np.ndarray:
    env = np.ones(n, dtype=np.float32)
    a = max(1, int(attack * sr))
    r = max(1, int(release * sr))
    if a < n:
        env[:a] = np.linspace(0.0, 1.0, a)
    if r < n:
        env[-r:] *= np.linspace(1.0, 0.0, r)
    return env


def _normalize(sig: np.ndarray, peak: float = 0.85) -> np.ndarray:
    p = float(np.max(np.abs(sig))) if len(sig) else 0.0
    if p > 1e-9:
        sig = sig / p * peak
    return sig.astype(np.float32)


def write_wav(path: str, audio: np.ndarray, sr: int = DEFAULT_SR) -> str:
    """Write a mono float waveform to a 16-bit stereo WAV file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    x = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(stereo.tobytes())
    return path


def mix_layers(layers: Sequence[Tuple[np.ndarray, float]], target_len: int) -> np.ndarray:
    """Mix (wave, gain) layers of differing lengths into one buffer."""
    out = np.zeros(target_len, dtype=np.float32)
    for wave_arr, gain in layers:
        n = min(len(wave_arr), target_len)
        if n <= 0:
            continue
        out[:n] += np.asarray(wave_arr[:n], dtype=np.float32) * float(gain)
    return out


# ---------------------------------------------------------------------------
# Scene sound effects
# ---------------------------------------------------------------------------

def sfx_wind(duration: float = 4.0, sr: int = DEFAULT_SR, seed: int = 1,
             strength: float = 1.0, gusts: int = 3) -> np.ndarray:
    """Howling wind: band-passed noise with slow gusting amplitude."""
    n = int(duration * sr)
    x = _noise(n, seed)
    x = _bandpass(x, 180.0, 900.0, sr)
    t = np.linspace(0.0, duration, n, endpoint=False)
    gust = np.zeros(n, dtype=np.float32)
    for g in range(gusts):
        c = (g + 0.7) / (gusts + 0.4) * duration
        w = duration / (gusts + 1.2)
        gust += np.exp(-((t - c) ** 2) / (2.0 * w * w))
    gust = 0.35 + 0.65 * gust / max(1e-6, float(np.max(gust)))
    sig = x * gust * _envelope(n, sr, 0.6, 1.2)
    return _normalize(sig, 0.5 * strength)


def sfx_thunder(duration: float = 3.0, sr: int = DEFAULT_SR, seed: int = 2,
                delay: float = 0.05) -> np.ndarray:
    """Distant thunder: low rumble with a sharp initial crack."""
    n = int(duration * sr)
    x = _noise(n, seed)
    crack = _one_pole_lowpass(x, 220.0, sr) * np.exp(-np.linspace(0, 6.0, n))
    rumble = _one_pole_lowpass(x, 70.0, sr)
    t = np.linspace(0.0, duration, n, endpoint=False)
    env = np.exp(-t * 1.1) + 0.5 * np.exp(-((t - 0.9) ** 2) / 0.6)
    sig = (crack * 0.9 + rumble * env)
    off = int(delay * sr)
    if off > 0:
        sig = np.concatenate([np.zeros(off, dtype=np.float32), sig[: n - off]])
    return _normalize(sig, 0.8)


def sfx_rain(duration: float = 4.0, sr: int = DEFAULT_SR, seed: int = 3) -> np.ndarray:
    """Steady rain: high-passed noise plus sparse droplet ticks."""
    n = int(duration * sr)
    x = _noise(n, seed)
    body = _one_pole_highpass(x, 1400.0, sr) * 0.6
    rng = np.random.default_rng(seed + 99)
    drops = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 22)):
        i = int(rng.integers(0, n))
        if i + 900 < n:
            seg = np.sin(2 * np.pi * 2400 * np.linspace(0, 900 / sr, 900)) * np.exp(-np.linspace(0, 9, 900))
            drops[i:i + 900] += seg * 0.18
    sig = body + drops
    return _normalize(sig * _envelope(n, sr, 0.3, 0.8), 0.5)


def sfx_ocean(duration: float = 5.0, sr: int = DEFAULT_SR, seed: int = 4) -> np.ndarray:
    """Waves: low noise modulated by a slow swell envelope."""
    n = int(duration * sr)
    x = _noise(n, seed)
    x = _one_pole_lowpass(x, 480.0, sr)
    t = np.linspace(0.0, duration, n, endpoint=False)
    swell = 0.5 + 0.5 * np.sin(2 * math.pi * 0.14 * t - math.pi / 2)
    swell = np.clip(swell, 0.0, 1.0) ** 1.6
    foam = _one_pole_highpass(x, 900.0, sr) * (swell * 0.35)
    sig = x * swell + foam
    return _normalize(sig * _envelope(n, sr, 1.0, 1.5), 0.6)


def sfx_gallop(duration: float = 3.0, sr: int = DEFAULT_SR, seed: int = 5,
               tempo: float = 1.6) -> np.ndarray:
    """Horse gallop: tripletted low thuds (da-da-DUM)."""
    n = int(duration * sr)
    out = np.zeros(n, dtype=np.float32)
    step = int(sr / max(0.5, tempo))
    rng = np.random.default_rng(seed)
    i = int(0.25 * sr)
    while i < n - 4000:
        for k, (dt, amp) in enumerate([(0.0, 0.85), (0.11, 0.6), (0.24, 1.0)]):
            s = i + int(dt * sr)
            if s + 3000 >= n:
                break
            lt = np.linspace(0, 0.16, 3000, endpoint=False)
            thud = np.sin(2 * math.pi * 82 * lt) * np.exp(-lt * 26) * amp
            thud += _one_pole_lowpass(_noise(3000, seed + k + i % 7), 300, sr) * 0.25 * amp
            out[s:s + 3000] += thud * (0.9 + 0.2 * rng.random())
        i += step
    return _normalize(out * _envelope(n, sr, 0.05, 0.4), 0.8)


def sfx_footsteps(duration: float = 2.4, sr: int = DEFAULT_SR, seed: int = 6,
                  tempo: float = 0.55, surface: str = "stone") -> np.ndarray:
    """Walking footsteps on stone/sand."""
    n = int(duration * sr)
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(seed)
    step = int(sr * tempo)
    i = int(0.1 * sr)
    fc = 1200.0 if surface == "stone" else 700.0
    while i < n - 2500:
        lt = np.linspace(0, 0.13, 2500, endpoint=False)
        th = np.sin(2 * np.pi * 140 * lt) * np.exp(-lt * 45)
        th += _bandpass(_noise(2500, seed + i % 13), 200, fc, sr) * 0.5 * np.exp(-lt * 55)
        out[i:i + 2500] += th * (0.8 + 0.3 * rng.random())
        i += step + int(rng.integers(-400, 400))
    return _normalize(out * _envelope(n, sr, 0.02, 0.3), 0.55)


def sfx_door(duration: float = 1.4, sr: int = DEFAULT_SR, seed: int = 7) -> np.ndarray:
    """Heavy wooden door: creak sweep + latch clack."""
    n = int(duration * sr)
    lt = np.linspace(0.0, duration, n, endpoint=False)
    creak = np.sin(2 * np.pi * (180 + 120 * np.sin(2 * math.pi * 1.3 * lt)) * lt)
    creak *= np.exp(-lt * 2.2) * (lt < 0.75)
    knock = np.zeros(n, dtype=np.float32)
    for st in (0.95, 1.15):
        s = int(st * sr)
        if s + 2000 < n:
            seg = np.sin(2 * np.pi * 220 * np.linspace(0, 0.09, 2000)) * np.exp(-np.linspace(0, 8, 2000))
            knock[s:s + 2000] += seg
    sig = creak * 0.35 + knock * 0.8
    return _normalize(sig, 0.7)


def sfx_market(duration: float = 5.0, sr: int = DEFAULT_SR, seed: int = 8) -> np.ndarray:
    """Souq bustle: murmuring crowd + random calls + hooves + metal."""
    n = int(duration * sr)
    rng = np.random.default_rng(seed)
    x = _noise(n, seed)
    murmur = _bandpass(x, 220, 1100, sr) * 0.5
    t = np.linspace(0.0, duration, n, endpoint=False)
    murmur *= (0.6 + 0.4 * np.sin(2 * math.pi * 0.2 * t))
    calls = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 1.4)):
        s = int(rng.integers(0, n - 12000))
        f0 = rng.uniform(180, 420)
        lt = np.linspace(0, 0.28, 12000, endpoint=False)
        v = np.sin(2 * np.pi * f0 * lt + 2 * np.sin(2 * np.pi * 9 * lt)) * np.exp(-lt * 6)
        calls[s:s + 12000] += v * 0.12
    clank = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 3)):
        s = int(rng.integers(0, n - 4000))
        lt = np.linspace(0, 0.1, 4000, endpoint=False)
        clank[s:s + 4000] += np.sin(2 * np.pi * rng.uniform(2200, 5200) * lt) * np.exp(-lt * 60) * 0.15
    sig = murmur + calls + clank
    return _normalize(sig * _envelope(n, sr, 0.8, 1.2), 0.55)


def sfx_sword(duration: float = 1.6, sr: int = DEFAULT_SR, seed: int = 9) -> np.ndarray:
    """Sword draw / clash: metallic ring + whoosh."""
    n = int(duration * sr)
    rng = np.random.default_rng(seed)
    lt = np.linspace(0.0, duration, n, endpoint=False)
    ring = np.zeros(n, dtype=np.float32)
    for f in (1180, 1760, 2350, 3210):
        ring += np.sin(2 * np.pi * f * lt) * np.exp(-lt * 5.5) * 0.22
    whoosh = _bandpass(_noise(n, seed), 900, 4200, sr) * np.exp(-((lt - 0.25) ** 2) / 0.02) * 0.5
    clash = np.zeros(n, dtype=np.float32)
    s = int(0.62 * sr)
    if s + 12000 < n:
        seg = lt[:12000] * 0
        seg = (np.sin(2 * np.pi * 2100 * seg) + np.sin(2 * np.pi * 3400 * seg)) * np.exp(-seg * 14)
        clash[s:s + 12000] += seg * 0.5
    sig = ring + whoosh + clash
    return _normalize(sig, 0.7)


def sfx_crowd(duration: float = 4.0, sr: int = DEFAULT_SR, seed: int = 10,
              cheer: float = 0.0) -> np.ndarray:
    """Crowd murmur, optionally swelling into a cheer."""
    n = int(duration * sr)
    x = _noise(n, seed)
    body = _bandpass(x, 260, 1500, sr) * 0.55
    t = np.linspace(0.0, duration, n, endpoint=False)
    swell = 1.0 + cheer * np.exp(-((t - duration * 0.62) ** 2) / (duration * 0.18) ** 2)
    rng = np.random.default_rng(seed + 5)
    voices = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 30)):
        s = int(rng.integers(0, n - 9000))
        f0 = rng.uniform(140, 520)
        lt = np.linspace(0, 0.2, 9000, endpoint=False)
        v = np.sin(2 * np.pi * f0 * lt) * np.exp(-lt * 4)
        voices[s:s + 9000] += v * 0.06
    sig = (body + voices) * swell
    return _normalize(sig * _envelope(n, sr, 0.5, 1.0), 0.5)


def sfx_drone(duration: float = 4.0, sr: int = DEFAULT_SR, seed: int = 11,
              root_hz: float = 55.0, tension: float = 1.0) -> np.ndarray:
    """Suspense drone: detuned low oscillators + slow shimmer."""
    n = int(duration * sr)
    lt = np.linspace(0.0, duration, n, endpoint=False)
    sig = np.zeros(n, dtype=np.float32)
    for k, amp in ((1.0, 0.5), (1.005, 0.35), (1.5, 0.22), (2.0, 0.12)):
        sig += amp * np.sin(2 * math.pi * root_hz * k * lt)
    shimmer = _one_pole_highpass(_noise(n, seed), 3000, sr) * 0.12 * (0.5 + 0.5 * np.sin(2 * math.pi * 0.3 * lt))
    sig = sig * (0.7 + 0.5 * tension) + shimmer * tension
    return _normalize(sig * _envelope(n, sr, 1.2, 1.6), 0.55)


def sfx_birds(duration: float = 3.0, sr: int = DEFAULT_SR, seed: int = 12) -> np.ndarray:
    """Morning birds: chirp bursts with pitch sweeps."""
    n = int(duration * sr)
    rng = np.random.default_rng(seed)
    out = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 7)):
        s = int(rng.integers(0, n - 8000))
        f0 = rng.uniform(2200, 5200)
        lt = np.linspace(0, 0.16, 8000, endpoint=False)
        chirp = np.sin(2 * np.pi * (f0 + 900 * np.sin(2 * np.pi * 14 * lt)) * lt) * np.exp(-lt * 12)
        out[s:s + 8000] += chirp * rng.uniform(0.08, 0.2)
    return _normalize(out * _envelope(n, sr, 0.2, 0.8), 0.35)


def sfx_campfire(duration: float = 4.0, sr: int = DEFAULT_SR, seed: int = 13) -> np.ndarray:
    """Crackling campfire: low rumble + random pops."""
    n = int(duration * sr)
    rng = np.random.default_rng(seed)
    body = _one_pole_lowpass(_noise(n, seed), 400, sr) * 0.4
    pops = np.zeros(n, dtype=np.float32)
    for _ in range(int(duration * 18)):
        s = int(rng.integers(0, n - 2000))
        lt = np.linspace(0, 0.05, 2000, endpoint=False)
        pops[s:s + 2000] += np.sin(2 * np.pi * rng.uniform(800, 2600) * lt) * np.exp(-lt * 90) * 0.4
    return _normalize((body + pops) * _envelope(n, sr, 0.7, 1.2), 0.5)


SFX_KINDS: Dict[str, str] = {
    "wind": "رياح / صحراء",
    "thunder": "رعد",
    "rain": "مطر",
    "ocean": "بحر وأمواج",
    "gallop": "خيول (عدو)",
    "footsteps": "خطوات",
    "door": "باب خشبي",
    "market": "ضجيج سوق",
    "sword": "سيف ومعدن",
    "crowd": "جمهور/هتاف",
    "drone": "تشويق منخفض",
    "birds": "عصافير",
    "campfire": "نار مشتعلة",
}


def synthesize_sfx(kind: str, duration: float = 2.0, sr: int = DEFAULT_SR,
                   seed: int = 0, gain: float = 0.6, **params) -> np.ndarray:
    """Generate one scene effect by name; unknown kinds fall back to a soft whoosh."""
    table = {
        "wind": sfx_wind,
        "thunder": sfx_thunder,
        "rain": sfx_rain,
        "ocean": sfx_ocean,
        "gallop": sfx_gallop,
        "footsteps": sfx_footsteps,
        "door": sfx_door,
        "market": sfx_market,
        "sword": sfx_sword,
        "crowd": sfx_crowd,
        "drone": sfx_drone,
        "birds": sfx_birds,
        "campfire": sfx_campfire,
    }
    fn = table.get(kind)
    if fn is None:
        n = int(duration * sr)
        sig = _bandpass(_noise(n, seed), 300, 2600, sr) * np.sin(math.pi * np.linspace(0, 1, n)) ** 2
        return _normalize(sig, gain)
    try:
        sig = fn(duration=duration, sr=sr, seed=seed, **params)
    except TypeError:
        sig = fn(duration=duration, sr=sr, seed=seed)
    return _normalize(sig, gain)


def build_scene_bed(kinds: Sequence[str], duration: float, sr: int = DEFAULT_SR,
                    seed: int = 42, gains: Optional[Sequence[float]] = None) -> np.ndarray:
    """Stack several effects into one ambience bed for a scene."""
    gains = list(gains or [0.5] * len(kinds))
    layers = []
    for i, kind in enumerate(kinds):
        layers.append((synthesize_sfx(kind, duration=duration, sr=sr, seed=seed + i * 17), gains[i % len(gains)]))
    return _normalize(mix_layers(layers, int(duration * sr)), 0.7)


# ---------------------------------------------------------------------------
# Music: maqam scales + percussion cycles
# ---------------------------------------------------------------------------

# Semitone offsets from the tonic (approximate; fine for procedural beds).
MAQAM_SCALES: Dict[str, List[int]] = {
    "hijaz": [0, 1, 4, 5, 7, 8, 11],
    "nahawand": [0, 2, 3, 5, 7, 8, 10],
    "ajam": [0, 2, 4, 5, 7, 9, 11],
    "kurd": [0, 1, 4, 5, 7, 8, 11],
    "rast": [0, 2, 3, 5, 7, 9, 10],
    "saba": [0, 1, 4, 5, 6, 8, 10],
    "bayati": [0, 1, 4, 5, 7, 8, 10],
}

# Percussion cycles expressed as (dum, tek, rest) triples per subdivision.
# 1 = dum (low), 2 = tek (high), 0 = rest.
IQAA_CYCLES: Dict[str, List[int]] = {
    "dokom": [1, 0, 2, 0, 1, 0, 2, 0],
    "samai": [1, 0, 0, 2, 0, 2, 0, 0],
    "makansem": [1, 0, 2, 0, 1, 0, 0, 2, 0, 0, 2, 0],
    "masmodi": [1, 0, 2, 0, 2, 0, 1, 0],
    "dahek": [1, 0, 0, 0, 2, 0, 1, 0],
    "wahda": [1, 0, 0, 0, 0, 0, 0, 0],
}

MOODS: Dict[str, Dict[str, object]] = {
    "epic": {
        "maqam": "hijaz", "iqaa": "dokom", "tempo": 118.0, "root": 55.0,
        "lead_amp": 0.30, "dum_amp": 0.55, "brightness": 0.75, "swell": 1.0,
    },
    "calm": {
        "maqam": "nahawand", "iqaa": "wahda", "tempo": 72.0, "root": 65.41,
        "lead_amp": 0.22, "dum_amp": 0.20, "brightness": 0.30, "swell": 0.35,
    },
    "mystery": {
        "maqam": "saba", "iqaa": "masmodi", "tempo": 84.0, "root": 49.0,
        "lead_amp": 0.20, "dum_amp": 0.30, "brightness": 0.22, "swell": 0.5,
    },
    "celebration": {
        "maqam": "ajam", "iqaa": "samai", "tempo": 132.0, "root": 58.27,
        "lead_amp": 0.28, "dum_amp": 0.45, "brightness": 0.85, "swell": 0.8,
    },
    "heritage": {
        "maqam": "rast", "iqaa": "makansem", "tempo": 96.0, "root": 55.0,
        "lead_amp": 0.26, "dum_amp": 0.40, "brightness": 0.55, "swell": 0.6,
    },
    "tension": {
        "maqam": "kurd", "iqaa": "dahek", "tempo": 100.0, "root": 46.25,
        "lead_amp": 0.24, "dum_amp": 0.42, "brightness": 0.45, "swell": 0.7,
    },
}


def _freq_from_degree(root_hz: float, scale: Sequence[int], degree: int, octave: int = 0) -> float:
    idx = degree % len(scale)
    oct_shift = degree // len(scale) + octave
    semis = scale[idx] + 12 * oct_shift
    return root_hz * (2.0 ** (semis / 12.0))


def _pluck(lt: np.ndarray, freq: float, amp: float, brightness: float) -> np.ndarray:
    """Synthesized oud-ish plucked tone: saw-ish partials through a one-pole low-pass."""
    raw = np.zeros_like(lt)
    for k in range(1, 7):
        raw += (1.0 / k) * np.sin(2 * math.pi * freq * k * lt)
    cutoff = 500.0 + 4000.0 * max(0.0, min(1.0, brightness))
    raw = _one_pole_lowpass(raw, cutoff)
    env = np.exp(-lt * 3.2)
    return raw * env * amp


def _dum(lt: np.ndarray, amp: float) -> np.ndarray:
    return (np.sin(2 * math.pi * 84 * lt) * np.exp(-lt * 18.0)
            + 0.4 * np.sin(2 * math.pi * 150 * lt) * np.exp(-lt * 22.0)) * amp


def _tek(lt: np.ndarray, amp: float, sr: int) -> np.ndarray:
    noise = _noise(len(lt), seed=int(lt[0] * 1000) % 9999)
    return _one_pole_highpass(noise, 2600, sr) * np.exp(-lt * 60.0) * amp


def compose_music(style: str = "epic", duration: float = 10.0, sr: int = DEFAULT_SR,
                  seed: int = 42, maqam: Optional[str] = None, iqaa: Optional[str] = None,
                  tempo: Optional[float] = None, root_hz: Optional[float] = None,
                  with_lead: bool = True, with_percussion: bool = True,
                  with_pad: bool = True) -> np.ndarray:
    """Compose a procedural music bed in an Arabic maqam with a percussion cycle.

    ``style`` picks one of the MOODS presets; individual parameters override it.
    """
    cfg = dict(MOODS.get(style, MOODS["epic"]))
    if maqam:
        cfg["maqam"] = maqam
    if iqaa:
        cfg["iqaa"] = iqaa
    if tempo:
        cfg["tempo"] = float(tempo)
    if root_hz:
        cfg["root"] = float(root_hz)

    scale = MAQAM_SCALES.get(str(cfg["maqam"]), MAQAM_SCALES["hijaz"])
    cycle = IQAA_CYCLES.get(str(cfg["iqaa"]), IQAA_CYCLES["dokom"])
    bpm = float(cfg["tempo"])
    root = float(cfg["root"])
    lead_amp = float(cfg["lead_amp"])
    dum_amp = float(cfg["dum_amp"])
    brightness = float(cfg["brightness"])
    swell = float(cfg["swell"])

    n = int(duration * sr)
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(seed)

    sub = 60.0 / bpm / 2.0  # eighth-note subdivision
    n_sub = max(1, int(duration / sub))

    # --- melodic line: random walk on the maqam, 2 notes per cycle-ish ---
    if with_lead:
        cursor = 0
        degree = 3
        phrase = 0
        while cursor < n_sub:
            step_dur = sub * (2 if rng.random() < 0.35 else 1)
            degree += int(rng.integers(-3, 4))
            degree = int(np.clip(degree, 0, len(scale) + 6))
            freq = _freq_from_degree(root * 2.0, scale, degree)
            s = int(cursor * sub * sr)
            ln = min(int(step_dur * sr), n - s)
            if ln <= 0:
                break
            lt = np.linspace(0, ln / sr, ln, endpoint=False)
            out[s:s + ln] += _pluck(lt, freq, lead_amp * (0.7 + 0.3 * rng.random()), brightness)
            # occasional octave answer
            if rng.random() < 0.25:
                s2 = s + ln
                ln2 = min(int(step_dur * sr), n - s2)
                if ln2 > 0:
                    lt2 = np.linspace(0, ln2 / sr, ln2, endpoint=False)
                    out[s2:s2 + ln2] += _pluck(lt2, freq * 2, lead_amp * 0.4, brightness)
            cursor += max(1, int(round(step_dur / sub)))
            phrase += 1

    # --- percussion: dum/tek cycle ---
    if with_percussion:
        cursor = 0
        i = 0
        while cursor < n:
            hit = cycle[i % len(cycle)]
            if hit == 1:
                ln = min(int(0.28 * sr), n - cursor)
                lt = np.linspace(0, ln / sr, ln, endpoint=False)
                out[cursor:cursor + ln] += _dum(lt, dum_amp)
            elif hit == 2:
                ln = min(int(0.08 * sr), n - cursor)
                lt = np.linspace(0, ln / sr, ln, endpoint=False)
                out[cursor:cursor + ln] += _tek(lt, dum_amp * 0.5, sr)
            cursor += int(sub * sr)
            i += 1

    # --- pad: sustained tonic + fifth for warmth ---
    if with_pad:
        t = np.linspace(0.0, duration, n, endpoint=False)
        pad = np.zeros(n, dtype=np.float32)
        for mult, amp in ((1.0, 0.10), (1.5, 0.07), (2.0, 0.05)):
            pad += amp * np.sin(2 * math.pi * root * mult * t)
        pad *= (0.6 + 0.4 * np.sin(2 * math.pi * 0.08 * t))
        out += pad

    # --- slow cinematic swell ---
    t = np.linspace(0.0, duration, n, endpoint=False)
    out *= (0.75 + 0.45 * swell * (0.5 + 0.5 * np.sin(2 * math.pi * t / max(2.0, duration))))
    out *= _envelope(n, sr, 0.8, 1.5)
    return _normalize(out, 0.72)


def compose_music_wav(path: str, **kwargs) -> str:
    return write_wav(path, compose_music(**kwargs))


def scene_bed_wav(path: str, kinds: Sequence[str], duration: float,
                  sr: int = DEFAULT_SR, seed: int = 42) -> str:
    return write_wav(path, build_scene_bed(kinds, duration, sr=sr, seed=seed))

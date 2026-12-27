"""Self-contained Arabic text shaping and bidi for طيف (Taif).

Arabic captions must render correctly even when the host Pillow build lacks
``libraqm`` (common in alternative sandboxes such as Muse).  This module picks
the best available stack at import time:

1. ``libraqm`` (Pillow with raqm) -> let Pillow do shaping + bidi natively.
2. ``arabic_reshaper`` + ``python-bidi`` (if pre-installed).
3. A built-in shaping/bidi fallback with zero third-party dependencies.

Public API::

    rtl_text("مرحبا")   -> text ready to draw left-to-right
    rtl_kwargs("rtl")   -> {"direction": "rtl"} only when raqm exists
    RAQM_OK             -> bool
    backend_name()      -> active backend name for QC logs
"""

from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

try:
    from PIL import features as _pil_features

    RAQM_OK: bool = bool(_pil_features.check("raqm"))
except Exception:  # pragma: no cover
    RAQM_OK = False

# --- Optional backend #2 -----------------------------------------------------
try:
    import arabic_reshaper as _reshaper
    from bidi.algorithm import get_display as _get_display

    _EXTERNAL_OK = True
except Exception:  # pragma: no cover
    _reshaper = None  # type: ignore[assignment]
    _get_display = None  # type: ignore[assignment]
    _EXTERNAL_OK = False


# --- Built-in fallback tables ------------------------------------------------
# (isolated, final, initial, medial) Arabic Presentation Forms.
_FORMS: Dict[int, Tuple[int, Optional[int], Optional[int], Optional[int]]] = {
    0x0621: (0xFE80, None, None, None),  # hamza
    0x0622: (0xFE81, 0xFE82, None, None),  # alef madda
    0x0623: (0xFE83, 0xFE84, None, None),  # alef hamza above
    0x0624: (0xFE85, 0xFE86, None, None),  # waw hamza
    0x0625: (0xFE87, 0xFE88, None, None),  # alef hamza below
    0x0626: (0xFE89, 0xFE8A, 0xFE8B, 0xFE8C),  # yeh hamza
    0x0627: (0xFE8D, 0xFE8E, None, None),  # alef
    0x0628: (0xFE8F, 0xFE90, 0xFE91, 0xFE92),  # beh
    0x0629: (0xFE93, 0xFE94, None, None),  # teh marbuta
    0x062A: (0xFE95, 0xFE96, 0xFE97, 0xFE98),  # teh
    0x062B: (0xFE99, 0xFE9A, 0xFE9B, 0xFE9C),  # theh
    0x062C: (0xFE9D, 0xFE9E, 0xFE9F, 0xFEA0),  # jeem
    0x062D: (0xFEA1, 0xFEA2, 0xFEA3, 0xFEA4),  # hah
    0x062E: (0xFEA5, 0xFEA6, 0xFEA7, 0xFEA8),  # khah
    0x062F: (0xFEA9, 0xFEAA, None, None),  # dal
    0x0630: (0xFEAB, 0xFEAC, None, None),  # thal
    0x0631: (0xFEAD, 0xFEAE, None, None),  # reh
    0x0632: (0xFEAF, 0xFEB0, None, None),  # zain
    0x0633: (0xFEB1, 0xFEB2, 0xFEB3, 0xFEB4),  # seen
    0x0634: (0xFEB5, 0xFEB6, 0xFEB7, 0xFEB8),  # sheen
    0x0635: (0xFEB9, 0xFEBA, 0xFEBB, 0xFEBC),  # sad
    0x0636: (0xFEBD, 0xFEBE, 0xFEBF, 0xFEC0),  # dad
    0x0637: (0xFEC1, 0xFEC2, 0xFEC3, 0xFEC4),  # tah
    0x0638: (0xFEC5, 0xFEC6, 0xFEC7, 0xFEC8),  # zah
    0x0639: (0xFEC9, 0xFECA, 0xFECB, 0xFECC),  # ain
    0x063A: (0xFECD, 0xFECE, 0xFECF, 0xFED0),  # ghain
    0x0640: (0x0640, 0x0640, 0x0640, 0x0640),  # tatweel (dual joining)
    0x0641: (0xFED1, 0xFED2, 0xFED3, 0xFED4),  # feh
    0x0642: (0xFED5, 0xFED6, 0xFED7, 0xFED8),  # qaf
    0x0643: (0xFED9, 0xFEDA, 0xFEDB, 0xFEDC),  # kaf
    0x0644: (0xFEDD, 0xFEDE, 0xFEDF, 0xFEE0),  # lam
    0x0645: (0xFEE1, 0xFEE2, 0xFEE3, 0xFEE4),  # meem
    0x0646: (0xFEE5, 0xFEE6, 0xFEE7, 0xFEE8),  # noon
    0x0647: (0xFEE9, 0xFEEA, 0xFEEB, 0xFEEC),  # heh
    0x0648: (0xFEED, 0xFEEE, None, None),  # waw
    0x0649: (0xFEEF, 0xFEF0, None, None),  # alef maksura
    0x064A: (0xFEF1, 0xFEF2, 0xFEF3, 0xFEF4),  # yeh
    0x0671: (0xFB50, 0xFB51, None, None),  # alef wasla
    0x0679: (0xFB66, 0xFB67, 0xFB68, 0xFB69),  # tteh
    0x067A: (0xFB5C, 0xFB5D, 0xFB5E, 0xFB5F),  # tteheh
    0x067B: (0xFB54, 0xFB55, 0xFB56, 0xFB57),  # beh with three dots
    0x067E: (0xFB56, 0xFB57, 0xFB58, 0xFB59),  # peh
    0x067F: (0xFB62, 0xFB63, 0xFB64, 0xFB65),  # teh with three dots
    0x0686: (0xFB7A, 0xFB7B, 0xFB7C, 0xFB7D),  # tcheh
    0x0688: (0xFB88, 0xFB89, None, None),  # ddal
    0x0691: (0xFB8C, 0xFB8D, None, None),  # rreh
    0x0698: (0xFB8A, 0xFB8B, None, None),  # jeh
    0x06A9: (0xFB8E, 0xFB8F, 0xFB90, 0xFB91),  # keheh
    0x06AF: (0xFB92, 0xFB93, 0xFB94, 0xFB95),  # gaf
    0x06CC: (0xFBFC, 0xFBFD, 0xFBFE, 0xFBFF),  # farsi yeh
}

_LAM = 0x0644
_LAM_ALEF_LIGATURES: Dict[int, Tuple[int, int]] = {
    0x0627: (0xFEF5, 0xFEF6),  # lam + alef
    0x0623: (0xFEF7, 0xFEF8),  # lam + alef hamza above
    0x0625: (0xFEF9, 0xFEFA),  # lam + alef hamza below
    0x0622: (0xFEFB, 0xFEFC),  # lam + alef madda
}

_ARABIC_RUN_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")
_DIACRITIC_RANGES = (
    (0x064B, 0x065F),
    (0x0670, 0x0670),
    (0x06D6, 0x06DC),
    (0x06DF, 0x06E8),
    (0x06EA, 0x06ED),
    (0x08D3, 0x08E1),
)


def _is_diacritic(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _DIACRITIC_RANGES)


def _is_dual_joining(cp: int) -> bool:
    forms = _FORMS.get(cp)
    return bool(forms and forms[2] is not None and forms[3] is not None)


def _builtin_shape_run(run: str) -> str:
    """Contextually shape one run of Arabic characters (logical order in)."""
    cps = [ord(c) for c in run]
    out: list = []
    i = 0
    while i < len(cps):
        cp = cps[i]
        # Lam-alef ligature (mandatory in Arabic typography).
        if cp == _LAM and i + 1 < len(cps) and cps[i + 1] in _LAM_ALEF_LIGATURES:
            prev_dual = i > 0 and _is_dual_joining(cps[i - 1]) and not _is_diacritic(cps[i - 1])
            iso, fin = _LAM_ALEF_LIGATURES[cps[i + 1]]
            out.append(fin if prev_dual else iso)
            i += 2
            continue
        out.append(cp)
        i += 1

    shaped: list = []
    for idx, cp in enumerate(out):
        forms = _FORMS.get(cp)
        if forms is None or _is_diacritic(cp):
            shaped.append(cp)
            continue
        iso, fin, ini, med = forms
        prev_join = idx > 0 and _is_dual_joining(out[idx - 1]) and not _is_diacritic(out[idx - 1])
        # Look ahead to the next non-diacritic letter for forward joining.
        next_join = False
        for nxt in out[idx + 1:]:
            if _is_diacritic(nxt):
                continue
            next_join = _is_dual_joining(nxt)
            break
        if ini is None:  # right-joining only (alef, dal, waw, ...)
            shaped.append(fin if (prev_join and fin is not None) else iso)
        elif prev_join and next_join and med is not None:
            shaped.append(med)
        elif prev_join and fin is not None:
            shaped.append(fin)
        elif next_join and ini is not None:
            shaped.append(ini)
        else:
            shaped.append(iso)
    return "".join(chr(c) for c in shaped)


def _builtin_visual(text: str) -> str:
    """Simplified bidi for RTL-base text with embedded Latin/digits."""
    runs: list = []
    pos = 0
    for match in _ARABIC_RUN_RE.finditer(text):
        if match.start() > pos:
            runs.append((False, text[pos:match.start()]))
        runs.append((True, match.group()))
        pos = match.end()
    if pos < len(text):
        runs.append((False, text[pos:]))

    pieces: list = []
    for is_rtl, seg in reversed(runs):
        pieces.append(_builtin_shape_run(seg)[::-1] if is_rtl else seg)
    return "".join(pieces)


def _external_visual(text: str) -> str:
    return _get_display(_reshaper.reshape(text))


def rtl_text(text: str) -> str:
    """Return text ready to draw right-to-left with the available stack."""
    if not text:
        return text
    if RAQM_OK:
        return text
    if _EXTERNAL_OK:
        try:
            return _external_visual(text)
        except Exception:  # pragma: no cover - fall through to built-in
            pass
    return _builtin_visual(text)


def rtl_kwargs(direction: Optional[str] = "rtl") -> Dict[str, str]:
    """Pillow keyword args for RTL text (empty when shaping is pre-applied)."""
    if RAQM_OK and direction:
        return {"direction": direction}
    return {}


def backend_name() -> str:
    """Human-readable name of the active shaping backend (for QC logs)."""
    if RAQM_OK:
        return "libraqm"
    if _EXTERNAL_OK:
        return "arabic-reshaper+python-bidi"
    return "built-in-fallback"

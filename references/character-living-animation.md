# Character & Scene Living Animation (`scripts/character_animator.py`)

Use `LivingSceneAnimator` whenever a **طيف (Taif)** video features a character illustration, portrait, or atmospheric still scene and you want organic, free, local living motion without relying on paid video-generation APIs.

## Motion Layers

1. **Torso Breathing (`breathing`):** Localized Gaussian-masked sinusoidal expansion via `cv2.remap`, keeping background architecture and edges completely stable.
   - Default preset for centered 3D/portrait character:
     `{"cx": 0.50, "cy": 0.56, "rx": 0.22, "ry": 0.16, "amp_px": 5.5, "freq_hz": 0.36}`
2. **Subtle Head / Upper-Body Sway (`head_sway`):** Gentle rotational sway around a neck/shoulder pivot with smooth upward bias.
   - Default preset: `{"cx": 0.50, "cy": 0.44, "radius": 0.24, "deg": 1.35, "freq_hz": 0.24}`
3. **Handheld Gimbal Float (`handheld_px`):** Micro Lissajous drift layered over smooth Ken Burns zoom/pan.
4. **Atmospheric Steam / Aroma Wisps (`steam_points`):** Normalized `(x, y)` emitter points (e.g., `[(0.34, 0.72)]` above a steaming coffee cup or brass dallah spout).
5. **Warm Sunlit Dust Motes (`dust_motes=True`) & Sunbeam Shimmer (`sunbeam_strength=0.65`):** Brings qamariya windows, cafes, forests, and rooftops to life.
6. **Arabic Caption Sanitizer (`sanitize_arabic_caption`):** Automatically strips/replaces punctuation missing in `NotoKufiArabic` (`.` / `..` / `...` / `!`) so `□□` tofu boxes never appear.

## Quick Python Example

```python
from PIL import Image
from character_animator import LivingSceneAnimator, sanitize_arabic_caption

img = Image.open("scene.jpg")
anim = LivingSceneAnimator(img, width=1080, height=1920, seed=42)

frame = anim.render_frame(
    t=1.2,
    duration=6.0,
    zoom_start=1.00,
    zoom_end=1.07,
    breathing={"cx": 0.50, "cy": 0.56, "rx": 0.22, "ry": 0.16, "amp_px": 5.5, "freq_hz": 0.36},
    head_sway={"cx": 0.50, "cy": 0.44, "radius": 0.24, "deg": 1.35, "freq_hz": 0.24},
    steam_points=[(0.36, 0.74)],
    dust_motes=True,
    sunbeam_strength=0.65,
)
```

## Scene Presets

- **Indoor Majlis / Cafe / Coffee Pouring:** `breathing` on, `head_sway` gentle (`1.2°`), `steam_points` above cup/spout, `sunbeam_strength=0.6`, `dust_motes=True`.
- **Outdoor Mountain / Rooftop Golden Hour:** `breathing` on, `head_sway` gentle (`1.0°`), `handheld_px=5.5`, `sunbeam_strength=0.8`, `dust_motes=True`.
- **Presenter / Talking Portrait:** `breathing` mild (`amp_px=4.0`), `head_sway` (`deg=1.6`), `steam_points=None`, `dust_motes=False`.

## Verified Rule: NotoKufiArabic Punctuation

`NotoKufiArabic-Bold.ttf` renders Arabic `؟` and `،` natively, but **does not contain** ASCII `.` or `!` (which render as tofu boxes). Always pass Arabic caption text through `sanitize_arabic_caption()` before rendering.

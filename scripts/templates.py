"""Ready-to-run parameterized video templates for طيف (Taif), built on video_kit.py.

Templates included:
  - render_shorts_tips: Vertical tips/listicle Short with glass cards & chimes.
  - render_ken_burns_slideshow: Smooth photo/AI-visual slideshow with crossfades.
  - render_kpi_showcase: Animated KPI / statistics video with eased counters.
  - render_quote_card: Cinematic quote video with kinetic word-by-word reveal.
  - render_comparison_video: Stacked A vs. B / Before vs. After comparison Short.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageOps, ImageFont

from video_kit import (
    FFmpegVideoWriter,
    GradientBackdrop,
    RGB,
    RGBA,
    THEMES,
    build_ambient_audio,
    clamp01,
    draw_centered_multiline,
    draw_glass_card,
    draw_mixed_centered_line,
    draw_particles,
    draw_progress_bars,
    draw_waveform,
    ease_out_back,
    ease_out_cubic,
    format_counter,
    ken_burns_frame,
    load_font,
    make_particles,
    reveal_words,
    rtl_kwargs,
    rtl_text,
    scene_envelope,
)


def _draw_footer(d: ImageDraw.ImageDraw, width: int, height: int, footer_text: str, f_ar, f_en) -> None:
    if not footer_text:
        return
    fy = height - 150
    d.rounded_rectangle(
        (width / 2 - 260, fy - 34, width / 2 + 260, fy + 34),
        radius=34,
        fill=(255, 255, 255, 24),
        outline=(255, 255, 255, 55),
        width=2,
    )
    draw_mixed_centered_line(d, footer_text, f_ar, f_en, width / 2, fy, fill=(226, 232, 240, 215))


def render_shorts_tips(
    scenes: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "midnight_tech",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    show_waveform: bool = True,
    voiceover_wav: Optional[str] = None,
) -> str:
    """Render a vertical listicle/tips Short with glass cards, chimes, and mixed-script footer."""
    theme = THEMES.get(theme_name, THEMES["midnight_tech"])
    scene_durs = [float(s.get("duration", 3.0)) for s in scenes]
    total_dur = sum(scene_durs)
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "shorts", total_dur, scene_durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(28, seed=42)

    font_hero = load_font("kufi_bold", 96)
    font_title = load_font("kufi_bold", 76)
    font_sub = load_font("kufi_reg", 44)
    font_badge = load_font("kufi_bold", 38)
    font_num = load_font("latin_bold", 54)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    starts: List[float] = []
    acc = 0.0
    for d_sec in scene_durs:
        starts.append(acc)
        acc += d_sec

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si = len(scenes) - 1
            for i in range(len(scenes)):
                if t < starts[i] + scene_durs[i]:
                    si = i
                    break
            local_t = t - starts[si]
            sd = scene_durs[si]
            sc = scenes[si]
            accent = sc.get("accent", theme["accent"])
            accent2 = sc.get("accent2", theme["accent2"])

            base = backdrop.render(t, accent, accent2).convert("RGBA")
            overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(overlay)

            draw_particles(d, particles, t, width, height)
            draw_progress_bars(d, width, si, len(scenes), local_t / sd, accent)

            enter_p, exit_p, vis = scene_envelope(local_t, sd)
            badge_p = ease_out_cubic(local_t / 0.45) * exit_p
            title_p = ease_out_cubic((local_t - 0.10) / 0.50) * exit_p
            sub_p = ease_out_cubic((local_t - 0.22) / 0.55) * exit_p

            y_shift = int((1.0 - enter_p) * 34)
            draw_glass_card(d, (72, 540 + y_shift, width - 72, 1380 + y_shift), accent, visibility=vis)

            badge_y = 680 + int((1.0 - badge_p) * 26)
            badge_txt = sc.get("badge", "")
            if sc.get("is_hero", False):
                bb = d.textbbox((0, 0), rtl_text(badge_txt), font=font_badge, **rtl_kwargs())
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                pw, ph = bw + 80, bh + 38
                d.rounded_rectangle(
                    (width / 2 - pw / 2, badge_y - ph / 2, width / 2 + pw / 2, badge_y + ph / 2),
                    radius=ph / 2,
                    fill=(accent[0], accent[1], accent[2], int(55 * badge_p)),
                    outline=(accent[0], accent[1], accent[2], int(225 * badge_p)),
                    width=2,
                )
                d.text((width / 2 - bw / 2, badge_y - bh / 2 - bb[1]), rtl_text(badge_txt), font=font_badge, fill=(255, 255, 255, int(255 * badge_p)), **rtl_kwargs())
            else:
                rc = 66
                d.ellipse(
                    (width / 2 - rc, badge_y - rc, width / 2 + rc, badge_y + rc),
                    fill=(accent[0], accent[1], accent[2], int(55 * badge_p)),
                    outline=(accent[0], accent[1], accent[2], int(245 * badge_p)),
                    width=4,
                )
                bb = d.textbbox((0, 0), badge_txt, font=font_num)
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                d.text((width / 2 - bw / 2, badge_y - bh / 2 - bb[1]), badge_txt, font=font_num, fill=(255, 255, 255, int(255 * badge_p)))

            half_l = int(120 * title_p)
            if half_l > 2:
                d.rounded_rectangle((width / 2 - half_l, 808, width / 2 + half_l, 816), radius=4, fill=(accent[0], accent[1], accent[2], int(235 * title_p)))

            fnt = font_hero if sc.get("is_hero", False) else font_title
            draw_centered_multiline(d, sc.get("title", ""), fnt, width / 2, 965 + int((1.0 - title_p) * 34), fill=(theme["text"][0], theme["text"][1], theme["text"][2], int(255 * title_p)), line_gap=26)
            draw_centered_multiline(d, sc.get("subtitle", ""), font_sub, width / 2, 1190 + int((1.0 - sub_p) * 28), fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * sub_p)), line_gap=20)

            if show_waveform:
                draw_waveform(d, width / 2, 1525, t, accent, num_bars=22, max_h=54, alpha=145)
            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, overlay))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_kpi_showcase(
    kpis: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "royal_gold",
    sec_per_kpi: float = 3.2,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
) -> str:
    """Render an animated KPI statistics Short with eased counters and progress bars.

    Each kpi dict:
      - label (str): Arabic title above/below the number
      - value (float): target numeric value
      - suffix (str, optional): e.g. '%', '+', 'M'
      - prefix (str, optional): e.g. '$'
      - decimals (int, optional): default 0
      - note (str, optional): short explanatory subtitle
      - bar_ratio (float, optional): 0.0 to 1.0 fill bar underneath
    """
    theme = THEMES.get(theme_name, THEMES["royal_gold"])
    total_dur = len(kpis) * sec_per_kpi
    audio_path, music_wav, raw_mp4 = _audio_plan(
        intermediate_dir, "kpi", total_dur, [sec_per_kpi] * len(kpis), voiceover_wav
    )
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=99)

    font_num = load_font("latin_bold", 150)
    font_label = load_font("kufi_bold", 64)
    font_note = load_font("sans_ar_reg", 44)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si = min(int(t // sec_per_kpi), len(kpis) - 1)
            local_t = t - si * sec_per_kpi
            k = kpis[si]
            accent = k.get("accent", theme["accent"])
            accent2 = k.get("accent2", theme["accent2"])

            base = backdrop.render(t, accent, accent2).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)

            draw_particles(d, particles, t, width, height)
            draw_progress_bars(d, width, si, len(kpis), local_t / sec_per_kpi, accent)

            enter_p, exit_p, vis = scene_envelope(local_t, sec_per_kpi)
            count_p = min(1.0, local_t / (sec_per_kpi * 0.58))

            draw_glass_card(d, (72, 560, width - 72, 1340), accent, visibility=vis)

            num_str = format_counter(
                float(k.get("value", 0)),
                count_p,
                decimals=int(k.get("decimals", 0)),
                prefix=k.get("prefix", ""),
                suffix=k.get("suffix", ""),
            )
            draw_centered_multiline(
                d, num_str, font_num, width / 2, 835, fill=(accent[0], accent[1], accent[2], int(255 * vis)), direction=None
            )
            draw_centered_multiline(
                d, k.get("label", ""), font_label, width / 2, 1025 + int((1.0 - enter_p) * 20), fill=(255, 255, 255, int(255 * vis))
            )

            ratio = float(k.get("bar_ratio", 0.0))
            if ratio > 0:
                bx0, bx1, by = 150, width - 150, 1135
                d.rounded_rectangle((bx0, by, bx1, by + 18), radius=9, fill=(255, 255, 255, int(55 * vis)))
                fill_x = bx0 + (bx1 - bx0) * min(1.0, ratio) * ease_out_cubic(count_p)
                if fill_x > bx0 + 8:
                    d.rounded_rectangle((bx0, by, fill_x, by + 18), radius=9, fill=(accent[0], accent[1], accent[2], int(245 * vis)))

            if k.get("note"):
                draw_centered_multiline(
                    d, k["note"], font_note, width / 2, 1235, fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(230 * vis))
                )

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_quote_card(
    quote_text: str,
    author: str,
    output_mp4: str,
    intermediate_dir: str,
    duration: float = 8.0,
    theme_name: str = "ocean_calm",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
) -> str:
    """Render a cinematic quote video with kinetic word-by-word reveal."""
    theme = THEMES.get(theme_name, THEMES["ocean_calm"])
    audio_path, music_wav, raw_mp4 = _audio_plan(
        intermediate_dir, "quote", duration, [duration / 2, duration / 2], voiceover_wav
    )
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(32, seed=11)

    font_mark = load_font("latin_bold", 160)
    font_quote = load_font("naskh_bold", 64)
    font_author = load_font("kufi_reg", 40)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(duration * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            enter_p, exit_p, vis = scene_envelope(t, duration, fade_in=0.6, fade_out=0.6)
            reveal_p = min(1.0, max(0.0, (t - 0.35) / (duration * 0.55)))
            shown = reveal_words(quote_text, reveal_p)

            base = backdrop.render(t, theme["accent"], theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)

            draw_particles(d, particles, t, width, height)
            draw_glass_card(d, (72, 520, width - 72, 1380), theme["accent"], visibility=vis)

            d.text((width / 2 - 42, 570), "“", font=font_mark, fill=(theme["accent"][0], theme["accent"][1], theme["accent"][2], int(150 * vis)))
            draw_centered_multiline(d, shown, font_quote, width / 2, 950, fill=(theme["text"][0], theme["text"][1], theme["text"][2], int(255 * vis)), line_gap=28)

            auth_p = ease_out_back(max(0.0, (t - duration * 0.58) / 0.55)) * exit_p
            if auth_p > 0.02 and author:
                draw_centered_multiline(
                    d, f"— {author}", font_author, width / 2, 1255, fill=(theme["accent"][0], theme["accent"][1], theme["accent"][2], int(240 * min(1.0, auth_p)))
                )

            draw_waveform(d, width / 2, 1520, t, theme["accent"], num_bars=20, max_h=48, alpha=130)
            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, duration)


def render_comparison_video(
    title: str,
    left_label: str,
    left_points: Sequence[str],
    right_label: str,
    right_points: Sequence[str],
    output_mp4: str,
    intermediate_dir: str,
    duration: float = 9.0,
    theme_name: str = "emerald_growth",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
) -> str:
    """Render a vertical stacked comparison Short (e.g. Before vs. After)."""
    theme = THEMES.get(theme_name, THEMES["emerald_growth"])
    audio_path, music_wav, raw_mp4 = _audio_plan(
        intermediate_dir, "compare", duration, [duration / 3] * 3, voiceover_wav
    )
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(22, seed=21)

    font_title = load_font("kufi_bold", 70)
    font_hdr = load_font("kufi_bold", 46)
    font_pt = load_font("sans_ar_reg", 38)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    red: RGB = (248, 113, 113)
    green: RGB = (52, 211, 153)

    total_frames = int(round(duration * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            _, exit_p, vis = scene_envelope(t, duration, fade_in=0.45, fade_out=0.5)
            top_p = ease_out_cubic(max(0.0, (t - 0.35) / 0.55)) * exit_p
            bot_p = ease_out_cubic(max(0.0, (t - 1.8) / 0.55)) * exit_p

            base = backdrop.render(t, theme["accent"], theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)

            draw_particles(d, particles, t, width, height)
            draw_centered_multiline(d, title, font_title, width / 2, 285, fill=(255, 255, 255, int(255 * vis)), line_gap=20)

            # Top card (e.g. Before / Option A)
            if top_p > 0.01:
                sy = int((1.0 - top_p) * 35)
                draw_glass_card(d, (72, 430 + sy, width - 72, 920 + sy), red, visibility=top_p)
                draw_centered_multiline(d, left_label, font_hdr, width / 2, 515 + sy, fill=(red[0], red[1], red[2], int(255 * top_p)))
                draw_centered_multiline(d, "\n".join(left_points), font_pt, width / 2, 720 + sy, fill=(240, 240, 245, int(235 * top_p)), line_gap=28)

            # Bottom card (e.g. After / Option B)
            if bot_p > 0.01:
                sy = int((1.0 - bot_p) * 35)
                draw_glass_card(d, (72, 990 + sy, width - 72, 1480 + sy), green, visibility=bot_p)
                draw_centered_multiline(d, right_label, font_hdr, width / 2, 1075 + sy, fill=(green[0], green[1], green[2], int(255 * bot_p)))
                draw_centered_multiline(d, "\n".join(right_points), font_pt, width / 2, 1280 + sy, fill=(240, 240, 245, int(235 * bot_p)), line_gap=28)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, duration)


def render_ken_burns_slideshow(
    image_paths: Sequence[str],
    captions: Sequence[str],
    output_mp4: str,
    intermediate_dir: str,
    sec_per_slide: float = 4.0,
    fade_sec: float = 0.5,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> str:
    """Render a smooth Ken Burns slideshow from images with bottom caption pills."""
    loaded = [Image.open(p).convert("RGB") for p in image_paths]
    total_dur = len(loaded) * sec_per_slide
    audio_wav = os.path.join(intermediate_dir, "taif_slideshow_audio.wav")
    build_ambient_audio(audio_wav, total_dur, scene_durations=[sec_per_slide] * len(loaded))

    font_cap = load_font("sans_ar_bold", 44)
    total_frames = int(round(total_dur * fps))

    with FFmpegVideoWriter(output_mp4, width, height, fps=fps, audio_path=audio_wav) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si = min(int(t // sec_per_slide), len(loaded) - 1)
            local_t = t - si * sec_per_slide
            prog = local_t / sec_per_slide
            pan_dir = 0.45 if si % 2 == 0 else -0.45
            frame = ken_burns_frame(loaded[si], prog, width, height, zoom_start=1.0, zoom_end=1.15, pan_x=pan_dir)

            if si < len(loaded) - 1 and local_t > sec_per_slide - fade_sec:
                blend_p = (local_t - (sec_per_slide - fade_sec)) / fade_sec
                nxt = ken_burns_frame(loaded[si + 1], 0.0, width, height, zoom_start=1.0, zoom_end=1.15, pan_x=-pan_dir)
                frame = Image.blend(frame, nxt, blend_p)

            cap = captions[si] if si < len(captions) else ""
            if cap:
                rgba = frame.convert("RGBA")
                ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                d = ImageDraw.Draw(ov)
                d.rounded_rectangle((72, height - 420, width - 72, height - 220), radius=34, fill=(8, 12, 24, 175), outline=(255, 255, 255, 80), width=2)
                draw_centered_multiline(d, cap, font_cap, width / 2, height - 320, fill=(255, 255, 255, 245), line_gap=18)
                frame = Image.alpha_composite(rgba, ov).convert("RGB")
            writer.write_image(frame)
    return output_mp4


def render_cinematic_broll_video(
    scenes: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    voiceover_wav: str | None = None,
    theme_name: str = "ocean_calm",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    fade_sec: float = 0.45,
    grain_strength: float = 3.8,
    vignette_strength: float = 0.34,
    living_character: bool = False,
    color_grade: str = "none",
) -> str:
    """Flagship living-video renderer combining B-roll imagery, Ken Burns, bokeh,
    active-word kinetic captions, film grain, vignette, and ducked audio.

    Each scene dict:
      - image_path (str): path to scene image
      - caption (str): short Arabic spoken line for active-word highlighting
      - duration (float): exact scene duration in seconds (lock to audio!)
    """
    from video_kit import (
        apply_film_grain,
        apply_vignette,
        draw_active_word_caption,
        draw_bokeh_orbs,
        make_bokeh_orbs,
    )
    from character_animator import LivingSceneAnimator, sanitize_arabic_caption
    import subprocess

    theme = THEMES.get(theme_name, THEMES["ocean_calm"])
    accent = theme["accent"]
    loaded = [Image.open(s["image_path"]).convert("RGB") for s in scenes]
    animators = [
        LivingSceneAnimator(im, width=width, height=height, seed=42 + idx * 17, color_grade=color_grade)
        if (living_character or s.get("motion"))
        else None
        for idx, (im, s) in enumerate(zip(loaded, scenes))
    ]
    durs = [float(s.get("duration", 3.5)) for s in scenes]
    total_dur = sum(durs)

    starts: List[float] = []
    acc = 0.0
    for d_sec in durs:
        starts.append(acc)
        acc += d_sec

    music_wav = os.path.join(intermediate_dir, "taif_broll_music.wav")
    build_ambient_audio(music_wav, total_dur, scene_durations=durs, volume=0.55)

    # Render silent visual track first if voiceover is provided (then duck+mux)
    raw_mp4 = os.path.join(intermediate_dir, "taif_broll_raw.mp4") if voiceover_wav else output_mp4
    audio_for_pipe = None if voiceover_wav else music_wav

    font_cap = load_font("kufi_bold", 42)
    orbs = make_bokeh_orbs(10, seed=77)
    total_frames = int(round(total_dur * fps))

    with FFmpegVideoWriter(raw_mp4, width, height, fps=fps, audio_path=audio_for_pipe) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si = len(scenes) - 1
            for i in range(len(scenes)):
                if t < starts[i] + durs[i]:
                    si = i
                    break
            sd = durs[si]
            local_t = t - starts[si]
            prog = local_t / max(0.01, sd)

            # Alternate zoom/pan for organic living rhythm
            z_start, z_end = (1.0, 1.10) if si % 2 == 0 else (1.10, 1.02)
            pan_x = 0.42 if si % 2 == 0 else -0.42
            if animators[si] is not None:
                mcfg = scenes[si].get("motion") or {}
                frame = animators[si].render_frame(
                    local_t,
                    sd,
                    zoom_start=z_start,
                    zoom_end=z_end,
                    pan_x=pan_x,
                    breathing=mcfg.get("breathing", {"cx": 0.50, "cy": 0.56, "rx": 0.22, "ry": 0.16, "amp_px": 5.5, "freq_hz": 0.36}),
                    head_sway=mcfg.get("head_sway", {"cx": 0.50, "cy": 0.44, "radius": 0.24, "deg": 1.3, "freq_hz": 0.24}),
                    handheld_px=mcfg.get("handheld_px", 4.5),
                    steam_points=mcfg.get("steam_points"),
                    dust_motes=mcfg.get("dust_motes", True),
                    sunbeam_strength=mcfg.get("sunbeam_strength", 0.45),
                )
            else:
                frame = ken_burns_frame(loaded[si], prog, width, height, zoom_start=z_start, zoom_end=z_end, pan_x=pan_x)

            # Soft cross-dissolve near end of scene
            if si < len(scenes) - 1 and local_t > sd - fade_sec:
                blend_p = (local_t - (sd - fade_sec)) / fade_sec
                nz_s, nz_e = (1.0, 1.10) if (si + 1) % 2 == 0 else (1.10, 1.02)
                if animators[si + 1] is not None:
                    mcfg_n = scenes[si + 1].get("motion") or {}
                    nxt = animators[si + 1].render_frame(
                        0.0,
                        durs[si + 1],
                        zoom_start=nz_s,
                        zoom_end=nz_e,
                        pan_x=-pan_x,
                        breathing=mcfg_n.get("breathing", {"cx": 0.50, "cy": 0.56, "rx": 0.22, "ry": 0.16, "amp_px": 5.5, "freq_hz": 0.36}),
                        head_sway=mcfg_n.get("head_sway", {"cx": 0.50, "cy": 0.44, "radius": 0.24, "deg": 1.3, "freq_hz": 0.24}),
                        handheld_px=mcfg_n.get("handheld_px", 4.5),
                        steam_points=mcfg_n.get("steam_points"),
                        dust_motes=mcfg_n.get("dust_motes", True),
                        sunbeam_strength=mcfg_n.get("sunbeam_strength", 0.45),
                    )
                else:
                    nxt = ken_burns_frame(loaded[si + 1], 0.0, width, height, zoom_start=nz_s, zoom_end=nz_e, pan_x=-pan_x)
                frame = Image.blend(frame, nxt, blend_p)

            # Scrim + atmospheric bokeh + active-word captions
            rgba = frame.convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)

            # Gentle bottom gradient scrim for crisp caption readability
            for row in range(int(height * 0.58), height, 8):
                frac = max(0.0, min(1.0, (row - height * 0.58) / (height * 0.42)))
                a = int(175 * (frac ** 1.3))
                d.rectangle((0, row, width, row + 8), fill=(6, 10, 20, a))

            draw_bokeh_orbs(d, orbs, t, width, height, accent)
            draw_progress_bars(d, width, si, len(scenes), prog, accent)

            cap_text = sanitize_arabic_caption(scenes[si].get("caption", "").strip())
            if cap_text:
                words = cap_text.split()
                active_idx = min(len(words) - 1, int(prog * len(words)))
                draw_active_word_caption(
                    d,
                    words,
                    active_idx,
                    font_cap,
                    width / 2,
                    height - 340,
                    active_color=(accent[0], accent[1], accent[2], 255),
                    normal_color=(255, 255, 255, 238),
                )

            out_img = Image.alpha_composite(rgba, ov).convert("RGB")
            if vignette_strength > 0:
                out_img = apply_vignette(out_img, strength=vignette_strength)
            if grain_strength > 0:
                out_img = apply_film_grain(out_img, strength=grain_strength, seed=fi)
            writer.write_image(out_img)

    if voiceover_wav:
        from audio_master import master_video_audio
        master_video_audio(
            video_in=raw_mp4,
            voiceover_wav=voiceover_wav,
            music_wav=music_wav,
            output_mp4=output_mp4,
            total_dur=total_dur,
            fade_out_sec=0.8,
        )
    return output_mp4


# ---------------------------------------------------------------------------
# Additional show formats: infographic / product promo / educational / news
# ---------------------------------------------------------------------------


def _fit_cover(img: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(img.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)


def _rounded_mask(size: Tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def _paste_cover(canvas: Image.Image, img: Image.Image, box: Tuple[int, int, int, int], radius: int = 28) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return
    canvas.paste(_fit_cover(img, w, h), (x0, y0), _rounded_mask((w, h), radius))


def _draw_right(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    x_right: float,
    y: float,
    fill: RGBA,
    line_gap: int = 18,
) -> None:
    """Right-aligned (RTL) multi-line text helper."""
    for ln in text.split("\n"):
        drawn = rtl_text(ln)
        bb = draw.textbbox((0, 0), drawn, font=font, **rtl_kwargs())
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((x_right - w, y - bb[1]), drawn, font=font, fill=fill, **rtl_kwargs())
        y += h + line_gap


def _audio_plan(
    intermediate_dir: str,
    tag: str,
    total_dur: float,
    scene_durs: Sequence[float],
    voiceover_wav: Optional[str],
):
    music_wav = os.path.join(intermediate_dir, f"taif_{tag}_music.wav")
    build_ambient_audio(music_wav, total_dur, scene_durations=list(scene_durs))
    if voiceover_wav:
        return None, music_wav, os.path.join(intermediate_dir, f"taif_{tag}_raw.mp4")
    return music_wav, music_wav, None


def _finish_audio(
    raw_mp4: Optional[str],
    output_mp4: str,
    music_wav: str,
    voiceover_wav: Optional[str],
    total_dur: float,
) -> str:
    if voiceover_wav and raw_mp4:
        from audio_master import master_video_audio

        master_video_audio(
            video_in=raw_mp4,
            voiceover_wav=voiceover_wav,
            music_wav=music_wav,
            output_mp4=output_mp4,
            total_dur=total_dur,
            fade_out_sec=0.8,
        )
    return output_mp4


def _scene_index(t: float, starts: Sequence[float], durs: Sequence[float]) -> Tuple[int, float, float]:
    si = len(durs) - 1
    for i in range(len(durs)):
        if t < starts[i] + durs[i]:
            si = i
            break
    return si, t - starts[si], durs[si]


def render_infographic_video(
    title: str,
    sections: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "midnight_tech",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    intro_sec: float = 1.8,
    sec_per_section: float = 3.6,
) -> str:
    """Infographic Short: title intro + sequential icon/chart sections."""
    from visual_studio import icon as vs_icon

    theme = THEMES.get(theme_name, THEMES["midnight_tech"])
    n = len(sections)
    durs = [intro_sec] + [sec_per_section] * n
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "infographic", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=31)

    font_title = load_font("kufi_bold", 86)
    font_kicker = load_font("kufi_bold", 40)
    font_head = load_font("kufi_bold", 56)
    font_body = load_font("sans_ar_reg", 42)
    font_stat = load_font("latin_bold", 100)
    font_stat_label = load_font("kufi_bold", 38)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            accent = theme["accent"]

            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si == 0:
                p = ease_out_cubic(local_t / 0.6) * exit_p
                d.rounded_rectangle((width / 2 - 250, 470, width / 2 + 250, 556), radius=43,
                                    fill=(accent[0], accent[1], accent[2], int(60 * p)),
                                    outline=(accent[0], accent[1], accent[2], int(220 * p)), width=3)
                draw_centered_multiline(d, "إنفوجرافيك", font_kicker, width / 2, 513 + int((1 - p) * 18),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=8)
                draw_centered_multiline(d, title, font_title, width / 2, 820 + int((1 - p) * 40),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=24)
            else:
                sec = sections[si - 1]
                card_y = 380
                draw_glass_card(d, (64, card_y, width - 64, 1560), accent, visibility=vis)
                # icon medallion
                ic = sec.get("icon", "star")
                icon_img = vs_icon(ic, 150, (255, 255, 255), theme_name)
                ix, iy = width - 210, 585
                d.ellipse((ix - 82, iy - 82, ix + 82, iy + 82), fill=(accent[0], accent[1], accent[2], int(70 * vis)),
                          outline=(accent[0], accent[1], accent[2], int(230 * vis)), width=4)
                ov.alpha_composite(icon_img, (int(ix - 75), int(iy - 75)))
                # heading + body (right aligned)
                head = rtl_text(sec.get("heading", ""))
                draw_centered_multiline(d, head, font_head, width / 2, 760 + int((1 - enter_p) * 22),
                                        fill=(255, 255, 255, int(255 * vis)), line_gap=14)
                body = sec.get("body", "")
                if body:
                    draw_centered_multiline(d, body, font_body, width / 2, 900 + int((1 - enter_p) * 26),
                                            fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * vis)),
                                            line_gap=18)
                chart = sec.get("chart")
                stat_value = sec.get("stat_value")
                if chart is not None:
                    paste_box = (150, 1000, width - 150, 1460)
                    _paste_cover(ov, chart.convert("RGB") if hasattr(chart, "convert") else Image.open(chart),
                                 paste_box, radius=30)
                elif stat_value:
                    draw_centered_multiline(d, str(stat_value), font_stat, width / 2, 1180,
                                            fill=(accent[0], accent[1], accent[2], int(255 * vis)), line_gap=8)
                    if sec.get("stat_label"):
                        draw_centered_multiline(d, sec["stat_label"], font_stat_label, width / 2, 1300,
                                                fill=(255, 255, 255, int(225 * vis)), line_gap=8)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_product_promo(
    product_name: str,
    tagline: str,
    features: Sequence[str],
    cta: str,
    output_mp4: str,
    intermediate_dir: str,
    product_image: Optional[Image.Image] = None,
    theme_name: str = "royal_gold",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    hero_sec: float = 2.8,
    sec_per_feature: float = 2.6,
    cta_sec: float = 2.8,
) -> str:
    """Product promo Short: hero shot, feature bullets, closing CTA."""
    from visual_studio import icon as vs_icon

    theme = THEMES.get(theme_name, THEMES["royal_gold"])
    n = len(features)
    durs = [hero_sec] + [sec_per_feature] * n + [cta_sec]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "promo", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    if product_image is None:
        product_image = GradientBackdrop(900, 1200, theme["bg_bot"], theme["bg_top"]).render(0.0, theme["accent"], theme["accent2"])
        badge = vs_icon("gem", 420, theme["accent"], theme_name)
        product_image = product_image.convert("RGBA")
        product_image.alpha_composite(badge, (240, 380))
        product_image = product_image.convert("RGB")

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(22, seed=55)
    font_name = load_font("kufi_bold", 92)
    font_tag = load_font("kufi_reg", 46)
    font_feat = load_font("kufi_bold", 52)
    font_cta = load_font("kufi_bold", 62)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            accent = theme["accent"]

            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            # Hero product shot with living Ken Burns
            zoom = 1.0 + 0.08 * ease_out_cubic(local_t / sd)
            hero = _fit_cover(product_image, width, int(height * 0.56))
            hw = int(hero.width * zoom)
            hh = int(hero.height * zoom)
            hero = hero.resize((hw, hh), Image.Resampling.LANCZOS)
            left = (width - hw) // 2
            top = 210 + int((height * 0.56 - hh) / 2)
            base.paste(hero, (left, top))

            if si == 0:
                p = ease_out_cubic(local_t / 0.5) * exit_p
                draw_centered_multiline(d, product_name, font_name, width / 2, 1010 + int((1 - p) * 30),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=16)
                draw_centered_multiline(d, tagline, font_tag, width / 2, 1140 + int((1 - p) * 24),
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * p)), line_gap=12)
            elif si <= n:
                feat = features[si - 1]
                p = ease_out_back(max(0.0, (local_t - 0.15) / 0.5)) * exit_p
                sy = int((1 - p) * 30)
                draw_glass_card(d, (72, 900 + sy, width - 72, 1350 + sy), accent, visibility=vis)
                d.ellipse((width / 2 - 58, 950 + sy, width / 2 + 58, 1066 + sy),
                          fill=(accent[0], accent[1], accent[2], int(70 * p)),
                          outline=(accent[0], accent[1], accent[2], int(235 * p)), width=4)
                d.line((width / 2 - 22, 1008 + sy, width / 2 - 4, 1028 + sy, width / 2 + 26, 988 + sy),
                       fill=(255, 255, 255, int(255 * p)), width=10, joint="curve")
                draw_centered_multiline(d, feat, font_feat, width / 2, 1180 + sy + int((1 - p) * 20),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=16)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)
            else:
                p = ease_out_back(max(0.0, (local_t - 0.1) / 0.5)) * exit_p
                bw, bh = 760, 190
                d.rounded_rectangle((width / 2 - bw / 2, 1010, width / 2 + bw / 2, 1010 + bh), radius=40,
                                    fill=(accent[0], accent[1], accent[2], int(235 * p)))
                draw_centered_multiline(d, cta, font_cta, width / 2, 1010 + bh / 2 + int((1 - p) * 20),
                                        fill=(12, 16, 30, int(255 * p)), line_gap=12)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_educational_explainer(
    hook: str,
    steps: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "emerald_growth",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    hook_sec: float = 3.0,
    sec_per_step: float = 3.6,
    recap_sec: float = 2.8,
    recap: str = "",
) -> str:
    """Explainer Short: hook question, numbered steps, recap."""
    theme = THEMES.get(theme_name, THEMES["emerald_growth"])
    n = len(steps)
    durs = [hook_sec] + [sec_per_step] * n + [recap_sec]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "explainer", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=77)
    font_hook = load_font("kufi_bold", 78)
    font_num = load_font("latin_bold", 96)
    font_title = load_font("kufi_bold", 60)
    font_body = load_font("sans_ar_reg", 44)
    font_recap = load_font("kufi_bold", 54)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            accent = theme["accent"]

            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si == 0:
                p = ease_out_cubic(local_t / 0.6) * exit_p
                d.rounded_rectangle((width / 2 - 190, 500, width / 2 + 190, 580), radius=40,
                                    fill=(accent[0], accent[1], accent[2], int(60 * p)),
                                    outline=(accent[0], accent[1], accent[2], int(220 * p)), width=3)
                draw_centered_multiline(d, "هل تعلم؟", font_title, width / 2, 540 + int((1 - p) * 18),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=8)
                draw_centered_multiline(d, hook, font_hook, width / 2, 900 + int((1 - p) * 36),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=24)
            elif si <= n:
                step = steps[si - 1]
                draw_glass_card(d, (72, 470, width - 72, 1480), accent, visibility=vis)
                p = ease_out_back(max(0.0, (local_t - 0.1) / 0.5)) * exit_p
                d.ellipse((width / 2 - 84, 560, width / 2 + 84, 728),
                          fill=(accent[0], accent[1], accent[2], int(70 * p)),
                          outline=(accent[0], accent[1], accent[2], int(235 * p)), width=5)
                draw_centered_multiline(d, f"{si:02d}", font_num, width / 2, 644 + int((1 - p) * 20),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=4)
                draw_centered_multiline(d, step.get("title", ""), font_title, width / 2, 880 + int((1 - enter_p) * 24),
                                        fill=(255, 255, 255, int(255 * vis)), line_gap=14)
                draw_centered_multiline(d, step.get("body", ""), font_body, width / 2, 1060 + int((1 - enter_p) * 28),
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * vis)),
                                        line_gap=20)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)
            else:
                p = ease_out_cubic(local_t / 0.5) * exit_p
                draw_glass_card(d, (72, 520, width - 72, 1420), accent, visibility=vis)
                draw_centered_multiline(d, recap or "الخلاصة: ابدأ اليوم", font_recap, width / 2, 900,
                                        fill=(255, 255, 255, int(255 * p)), line_gap=22)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_news_update(
    headline: str,
    bullets: Sequence[str],
    output_mp4: str,
    intermediate_dir: str,
    source: str = "",
    ticker_text: str = "",
    theme_name: str = "crimson_alert",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    headline_sec: float = 3.2,
    sec_per_bullet: float = 3.0,
) -> str:
    """News update Short: breaking headline, bullet points, scrolling ticker."""
    theme = THEMES.get(theme_name, THEMES["crimson_alert"])
    n = len(bullets)
    durs = [headline_sec] + [sec_per_bullet] * n
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "news", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(20, seed=91)
    font_badge = load_font("kufi_bold", 46)
    font_head = load_font("kufi_bold", 74)
    font_bullet = load_font("kufi_bold", 52)
    font_tick = load_font("kufi_bold", 38)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    ticker = ticker_text or source or "عاجل"

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            accent = theme["accent"]

            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si == 0:
                p = ease_out_cubic(local_t / 0.45) * exit_p
                bw, bh = 260, 92
                d.rounded_rectangle((width / 2 - bw / 2, 430, width / 2 + bw / 2, 430 + bh), radius=20,
                                    fill=(accent[0], accent[1], accent[2], int(235 * p)))
                draw_centered_multiline(d, "عاجل", font_badge, width / 2, 430 + bh / 2 + int((1 - p) * 14),
                                        fill=(12, 16, 30, int(255 * p)), line_gap=6)
                draw_centered_multiline(d, headline, font_head, width / 2, 880 + int((1 - p) * 34),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=24)
            else:
                bullet = bullets[si - 1]
                draw_glass_card(d, (72, 520, width - 72, 1420), accent, visibility=vis)
                p = ease_out_back(max(0.0, (local_t - 0.12) / 0.5)) * exit_p
                d.ellipse((width / 2 - 26, 640, width / 2 + 26, 692), fill=(accent[0], accent[1], accent[2], int(235 * p)))
                draw_centered_multiline(d, bullet, font_bullet, width / 2, 900 + int((1 - enter_p) * 26),
                                        fill=(255, 255, 255, int(255 * vis)), line_gap=22)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)

            # scrolling lower-third ticker
            tick_txt = rtl_text(ticker)
            tb = d.textbbox((0, 0), tick_txt, font=font_tick, **rtl_kwargs())
            tw = tb[2] - tb[0]
            ty = height - 260
            d.rounded_rectangle((40, ty - 16, width - 40, ty + 64), radius=24, fill=(8, 12, 24, 200))
            scroll = (t * 120) % max(1, tw + width)
            d.text((width - scroll, ty), tick_txt, font=font_tick, fill=(255, 255, 255, 220), **rtl_kwargs())

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_talking_head(
    lines: Sequence[Dict],
    output_mp4: str,
    intermediate_dir: str,
    avatar_image: Optional[Image.Image] = None,
    theme_name: str = "midnight_tech",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    sec_per_line: float = 3.4,
) -> str:
    """Interview / talking-head Short: avatar + active-word captions per line.

    Each line dict: ``{"text": "...", "speaker": "...", "duration": 3.4}``.
    """
    from video_kit import draw_active_word_caption
    from visual_studio import render_avatar

    theme = THEMES.get(theme_name, THEMES["midnight_tech"])
    accent = theme["accent"]
    n = len(lines)
    if n == 0:
        raise ValueError("render_talking_head needs at least one line")

    durs = [float(ln.get("duration", sec_per_line)) if isinstance(ln, dict) else sec_per_line for ln in lines]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "talking", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    speakers: List[str] = []
    for ln in lines:
        sp = ln.get("speaker", "") if isinstance(ln, dict) else ""
        if sp and sp not in speakers:
            speakers.append(sp)
    avatars: Dict[str, Image.Image] = {}
    for i, sp in enumerate(speakers[:3]):
        avatars[sp] = render_avatar(sp, theme_name=theme_name, size=460, seed=10 + i * 7)
    fallback_name = speakers[0] if speakers else "متحدث"
    fallback_avatar = avatar_image or render_avatar(fallback_name, theme_name=theme_name, size=460, seed=5)

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(22, seed=63)
    font_cap = load_font("kufi_bold", 50)
    font_spk = load_font("kufi_bold", 38)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    avatar_size = int(width * 0.42)
    mask = _rounded_mask((avatar_size, avatar_size), int(avatar_size / 2))

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.35, fade_out=0.25)
            line = lines[si]
            text = line.get("text", "") if isinstance(line, dict) else str(line)
            speaker = line.get("speaker", "") if isinstance(line, dict) else ""
            avatar = avatars.get(speaker, fallback_avatar)

            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            ax = int(width / 2 - avatar_size / 2)
            ay = int(height * 0.20)
            av = avatar.convert("RGBA").resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)
            av.putalpha(mask)
            ring_pad = 10
            d.ellipse((ax - ring_pad, ay - ring_pad, ax + avatar_size + ring_pad, ay + avatar_size + ring_pad),
                      outline=(accent[0], accent[1], accent[2], int(220 * vis)), width=8)
            ov.alpha_composite(av, (ax, ay))

            if speaker:
                sp_txt = rtl_text(speaker)
                bb = d.textbbox((0, 0), sp_txt, font=font_spk, **rtl_kwargs())
                sw, sh = bb[2] - bb[0], bb[3] - bb[1]
                bw, bh = sw + 56, sh + 30
                by = ay + avatar_size + 34
                d.rounded_rectangle((width / 2 - bw / 2, by, width / 2 + bw / 2, by + bh), radius=bh / 2,
                                    fill=(accent[0], accent[1], accent[2], int(60 * vis)),
                                    outline=(accent[0], accent[1], accent[2], int(220 * vis)), width=3)
                d.text((width / 2 - sw / 2, by + (bh - sh) / 2 - bb[1]), sp_txt, font=font_spk,
                       fill=(255, 255, 255, int(255 * vis)), **rtl_kwargs())

            words = text.split()
            if words:
                prog = clamp01(local_t / max(0.01, sd))
                active_idx = min(len(words) - 1, int(prog * len(words)))
                draw_active_word_caption(
                    d, words, active_idx, font_cap, width / 2, height * 0.70,
                    active_color=(accent[0], accent[1], accent[2], 255),
                    normal_color=(255, 255, 255, 240),
                )
            draw_progress_bars(d, width, si, n, local_t / sd, accent, y=84, height=10)
            draw_waveform(d, width / 2, height * 0.86, t, accent, num_bars=22, max_h=46, alpha=150)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_countdown(
    target_label: str,
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "crimson_alert",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    start: int = 5,
    end: int = 0,
    sec_per_step: float = 1.0,
    reveal_label: str = "انطلق!",
    reveal_sec: float = 2.2,
) -> str:
    """Countdown Short: big pulsing numbers, then a payoff reveal."""
    theme = THEMES.get(theme_name, THEMES["crimson_alert"])
    accent = theme["accent"]
    steps = list(range(start, end - 1, -1)) if start >= end else list(range(start, end + 1))
    durs = [float(sec_per_step)] * len(steps) + [float(reveal_sec)]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "countdown", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(30, seed=101)
    font_num = load_font("latin_bold", 360)
    font_label = load_font("kufi_bold", 62)
    font_target = load_font("kufi_bold", 52)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.25, fade_out=0.2)
            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si < len(steps):
                num = steps[si]
                pulse = 1.0 + 0.16 * (1.0 - clamp01(local_t / max(0.01, sd)))
                size = int(360 * pulse)
                fnt = load_font("latin_bold", size)
                draw_centered_multiline(d, str(num), fnt, width / 2, height * 0.46,
                                        fill=(accent[0], accent[1], accent[2], int(255 * vis)), line_gap=0)
                # progress ring
                cx, cy, r = width / 2, height * 0.46, width * 0.30
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 50), width=22)
                d.arc((cx - r, cy - r, cx + r, cy + r), start=-90, end=-90 + 360 * clamp01(local_t / max(0.01, sd)),
                      fill=(accent[0], accent[1], accent[2], 255), width=22)
                draw_centered_multiline(d, target_label, font_target, width / 2, height * 0.78,
                                        fill=(255, 255, 255, int(255 * vis)), line_gap=12)
            else:
                p = ease_out_back(min(1.0, local_t / 0.6)) * exit_p
                draw_glass_card(d, (90, height * 0.30, width - 90, height * 0.62), accent, visibility=vis)
                draw_centered_multiline(d, reveal_label, font_label, width / 2, height * 0.46 + int((1 - p) * 30),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=16)
                draw_centered_multiline(d, target_label, font_target, width / 2, height * 0.72,
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * vis)), line_gap=12)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_pricing(
    plan_name: str,
    price: str,
    currency: str,
    features: Sequence[str],
    cta: str,
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "royal_gold",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    badge: str = "الأكثر شيوعاً",
    intro_sec: float = 2.8,
    sec_per_feature: float = 1.5,
    cta_sec: float = 2.6,
) -> str:
    """Pricing / plan Short: plan intro, feature list, CTA."""
    from visual_studio import icon as vs_icon

    theme = THEMES.get(theme_name, THEMES["royal_gold"])
    accent = theme["accent"]
    n = len(features)
    durs = [intro_sec] + [sec_per_feature] * n + [cta_sec]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "pricing", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=111)
    font_plan = load_font("kufi_bold", 64)
    font_price = load_font("latin_bold", 150)
    font_cur = load_font("kufi_bold", 48)
    font_feat = load_font("kufi_bold", 50)
    font_cta = load_font("kufi_bold", 60)
    font_badge = load_font("kufi_bold", 36)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.35, fade_out=0.25)
            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si == 0:
                p = ease_out_cubic(local_t / 0.55) * exit_p
                draw_glass_card(d, (72, 430, width - 72, 1420), accent, visibility=vis)
                if badge:
                    bb = d.textbbox((0, 0), rtl_text(badge), font=font_badge, **rtl_kwargs())
                    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                    d.rounded_rectangle((width / 2 - (bw + 48) / 2, 510, width / 2 + (bw + 48) / 2, 510 + bh + 32),
                                        radius=(bh + 32) / 2, fill=(accent[0], accent[1], accent[2], int(220 * p)))
                    d.text((width / 2 - bw / 2, 510 + 16 - bb[1]), rtl_text(badge), font=font_badge,
                           fill=(12, 16, 30, int(255 * p)), **rtl_kwargs())
                draw_centered_multiline(d, plan_name, font_plan, width / 2, 700 + int((1 - p) * 24),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=12)
                draw_centered_multiline(d, price, font_price, width / 2, 940 + int((1 - p) * 28),
                                        fill=(accent[0], accent[1], accent[2], int(255 * p)), line_gap=4)
                draw_centered_multiline(d, currency, font_cur, width / 2, 1120,
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(230 * p)), line_gap=8)
            elif si <= n:
                feat = features[si - 1]
                p = ease_out_back(max(0.0, (local_t - 0.1) / 0.45)) * exit_p
                sy = int((1 - p) * 30)
                draw_glass_card(d, (72, 520 + sy, width - 72, 1300 + sy), accent, visibility=vis)
                d.ellipse((width / 2 - 52, 610 + sy, width / 2 + 52, 714 + sy),
                          fill=(accent[0], accent[1], accent[2], int(70 * p)),
                          outline=(accent[0], accent[1], accent[2], int(235 * p)), width=4)
                d.line((width / 2 - 20, 662 + sy, width / 2 - 4, 680 + sy, width / 2 + 22, 642 + sy),
                       fill=(255, 255, 255, int(255 * p)), width=9, joint="curve")
                draw_centered_multiline(d, feat, font_feat, width / 2, 900 + sy + int((1 - p) * 18),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=16)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)
            else:
                p = ease_out_back(max(0.0, (local_t - 0.1) / 0.5)) * exit_p
                bw, bh = 780, 190
                d.rounded_rectangle((width / 2 - bw / 2, 1000, width / 2 + bw / 2, 1000 + bh), radius=40,
                                    fill=(accent[0], accent[1], accent[2], int(235 * p)))
                draw_centered_multiline(d, cta, font_cta, width / 2, 1000 + bh / 2 + int((1 - p) * 18),
                                        fill=(12, 16, 30, int(255 * p)), line_gap=10)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_event_invite(
    event_name: str,
    date_text: str,
    location: str,
    speaker: str,
    cta: str,
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "midnight_tech",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    sec_per_scene: float = 2.6,
) -> str:
    """Event invite Short: hero, date/location, speaker, RSVP."""
    from visual_studio import icon as vs_icon

    theme = THEMES.get(theme_name, THEMES["midnight_tech"])
    accent = theme["accent"]
    scenes = [
        {"icon": "star", "label": event_name, "big": True},
        {"icon": "calendar", "label": date_text},
        {"icon": "globe", "label": location},
        {"icon": "user", "label": speaker},
    ]
    n = len(scenes)
    durs = [sec_per_scene] * n + [2.8]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "event", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(26, seed=121)
    font_label = load_font("kufi_bold", 64)
    font_big = load_font("kufi_bold", 78)
    font_cta = load_font("kufi_bold", 62)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            if si < n:
                sc = scenes[si]
                p = ease_out_back(max(0.0, (local_t - 0.12) / 0.5)) * exit_p
                sy = int((1 - p) * 28)
                draw_glass_card(d, (72, 470 + sy, width - 72, 1330 + sy), accent, visibility=vis)
                icon_img = vs_icon(sc["icon"], 150, (255, 255, 255), theme_name)
                ix, iy = width / 2, 680 + sy
                d.ellipse((ix - 82, iy - 82, ix + 82, iy + 82), fill=(accent[0], accent[1], accent[2], int(70 * p)),
                          outline=(accent[0], accent[1], accent[2], int(230 * p)), width=4)
                ov.alpha_composite(icon_img, (int(ix - 75), int(iy - 75)))
                fnt = font_big if sc.get("big") else font_label
                draw_centered_multiline(d, sc["label"], fnt, width / 2, 1030 + sy + int((1 - p) * 22),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=18)
                draw_progress_bars(d, width, si, n, local_t / sd, accent, y=1660, height=10)
            else:
                p = ease_out_back(max(0.0, (local_t - 0.1) / 0.5)) * exit_p
                bw, bh = 760, 190
                d.rounded_rectangle((width / 2 - bw / 2, 960, width / 2 + bw / 2, 960 + bh), radius=40,
                                    fill=(accent[0], accent[1], accent[2], int(235 * p)))
                draw_centered_multiline(d, cta, font_cta, width / 2, 960 + bh / 2 + int((1 - p) * 18),
                                        fill=(12, 16, 30, int(255 * p)), line_gap=10)

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)


def render_bio(
    name: str,
    role: str,
    lines: Sequence[str],
    handles: Sequence[str],
    output_mp4: str,
    intermediate_dir: str,
    theme_name: str = "warm_editorial",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    footer_text: str = "صُنع مجاناً عبر طيف",
    voiceover_wav: Optional[str] = None,
    avatar_image: Optional[Image.Image] = None,
    intro_sec: float = 3.0,
    sec_per_line: float = 2.8,
    handles_sec: float = 3.0,
) -> str:
    """Social bio / personal card Short: identity, highlights, handles."""
    from visual_studio import render_avatar

    theme = THEMES.get(theme_name, THEMES["warm_editorial"])
    accent = theme["accent"]
    n = len(lines)
    durs = [intro_sec] + [sec_per_line] * n + [handles_sec]
    starts: List[float] = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d
    total_dur = acc
    audio_path, music_wav, raw_mp4 = _audio_plan(intermediate_dir, "bio", total_dur, durs, voiceover_wav)
    out_mp4 = raw_mp4 or output_mp4

    avatar = avatar_image or render_avatar(name, theme_name=theme_name, size=460, seed=17)
    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=131)
    font_name = load_font("kufi_bold", 96)
    font_role = load_font("kufi_reg", 50)
    font_line = load_font("kufi_bold", 54)
    font_handle = load_font("latin_bold", 44)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    avatar_size = int(width * 0.42)
    mask = _rounded_mask((avatar_size, avatar_size), int(avatar_size / 2))

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(out_mp4, width, height, fps=fps, audio_path=audio_path) as writer:
        for fi in range(total_frames):
            t = fi / fps
            si, local_t, sd = _scene_index(t, starts, durs)
            enter_p, exit_p, vis = scene_envelope(local_t, sd, fade_in=0.4, fade_out=0.3)
            base = backdrop.render(t, accent, theme["accent2"]).convert("RGBA")
            ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            draw_particles(d, particles, t, width, height)

            ax = int(width / 2 - avatar_size / 2)
            ay = int(height * 0.12)
            av = avatar.convert("RGBA").resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)
            av.putalpha(mask)
            d.ellipse((ax - 10, ay - 10, ax + avatar_size + 10, ay + avatar_size + 10),
                      outline=(accent[0], accent[1], accent[2], int(210 * vis)), width=8)
            ov.alpha_composite(av, (ax, ay))

            if si == 0:
                p = ease_out_cubic(local_t / 0.55) * exit_p
                draw_centered_multiline(d, name, font_name, width / 2, 1120 + int((1 - p) * 28),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=12)
                draw_centered_multiline(d, role, font_role, width / 2, 1260 + int((1 - p) * 22),
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * p)), line_gap=10)
            elif si <= n:
                line = lines[si - 1]
                p = ease_out_back(max(0.0, (local_t - 0.12) / 0.5)) * exit_p
                draw_glass_card(d, (72, 800, width - 72, 1400), accent, visibility=vis)
                draw_centered_multiline(d, line, font_line, width / 2, 1100 + int((1 - p) * 26),
                                        fill=(255, 255, 255, int(255 * p)), line_gap=18)
                draw_progress_bars(d, width, si - 1, n, local_t / sd, accent, y=1660, height=10)
            else:
                p = ease_out_back(max(0.0, (local_t - 0.12) / 0.5)) * exit_p
                draw_centered_multiline(d, "تابعني", font_role, width / 2, 900,
                                        fill=(theme["muted"][0], theme["muted"][1], theme["muted"][2], int(235 * p)), line_gap=8)
                y = 1050
                for h in handles[:4]:
                    draw_centered_multiline(d, h, font_handle, width / 2, y + int((1 - p) * 16),
                                            fill=(accent[0], accent[1], accent[2], int(255 * p)), line_gap=8)
                    y += 90

            _draw_footer(d, width, height, footer_text, font_footer_ar, font_footer_en)
            writer.write_image(Image.alpha_composite(base, ov))
    return _finish_audio(raw_mp4, output_mp4, music_wav, voiceover_wav, total_dur)

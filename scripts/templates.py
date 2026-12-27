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
from typing import Dict, List, Sequence, Tuple

from PIL import Image, ImageDraw

from video_kit import (
    FFmpegVideoWriter,
    GradientBackdrop,
    RGB,
    THEMES,
    build_ambient_audio,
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
) -> str:
    """Render a vertical listicle/tips Short with glass cards, chimes, and mixed-script footer."""
    theme = THEMES.get(theme_name, THEMES["midnight_tech"])
    scene_durs = [float(s.get("duration", 3.0)) for s in scenes]
    total_dur = sum(scene_durs)
    audio_wav = os.path.join(intermediate_dir, "taif_shorts_audio.wav")
    build_ambient_audio(audio_wav, total_dur, scene_durations=scene_durs)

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
    with FFmpegVideoWriter(output_mp4, width, height, fps=fps, audio_path=audio_wav) as writer:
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
                bb = d.textbbox((0, 0), badge_txt, font=font_badge, direction="rtl")
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                pw, ph = bw + 80, bh + 38
                d.rounded_rectangle(
                    (width / 2 - pw / 2, badge_y - ph / 2, width / 2 + pw / 2, badge_y + ph / 2),
                    radius=ph / 2,
                    fill=(accent[0], accent[1], accent[2], int(55 * badge_p)),
                    outline=(accent[0], accent[1], accent[2], int(225 * badge_p)),
                    width=2,
                )
                d.text((width / 2 - bw / 2, badge_y - bh / 2 - bb[1]), badge_txt, font=font_badge, fill=(255, 255, 255, int(255 * badge_p)), direction="rtl")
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
    return output_mp4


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
    audio_wav = os.path.join(intermediate_dir, "taif_kpi_audio.wav")
    build_ambient_audio(audio_wav, total_dur, scene_durations=[sec_per_kpi] * len(kpis))

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(24, seed=99)

    font_num = load_font("latin_bold", 150)
    font_label = load_font("kufi_bold", 64)
    font_note = load_font("sans_ar_reg", 44)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(total_dur * fps))
    with FFmpegVideoWriter(output_mp4, width, height, fps=fps, audio_path=audio_wav) as writer:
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
    return output_mp4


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
) -> str:
    """Render a cinematic quote video with kinetic word-by-word reveal."""
    theme = THEMES.get(theme_name, THEMES["ocean_calm"])
    audio_wav = os.path.join(intermediate_dir, "taif_quote_audio.wav")
    build_ambient_audio(audio_wav, duration, scene_durations=[duration / 2, duration / 2])

    backdrop = GradientBackdrop(width, height, theme["bg_top"], theme["bg_bot"])
    particles = make_particles(32, seed=11)

    font_mark = load_font("latin_bold", 160)
    font_quote = load_font("naskh_bold", 64)
    font_author = load_font("kufi_reg", 40)
    font_footer_ar = load_font("kufi_reg", 30)
    font_footer_en = load_font("latin_reg", 28)

    total_frames = int(round(duration * fps))
    with FFmpegVideoWriter(output_mp4, width, height, fps=fps, audio_path=audio_wav) as writer:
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
    return output_mp4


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
) -> str:
    """Render a vertical stacked comparison Short (e.g. Before vs. After)."""
    theme = THEMES.get(theme_name, THEMES["emerald_growth"])
    audio_wav = os.path.join(intermediate_dir, "taif_compare_audio.wav")
    build_ambient_audio(audio_wav, duration, scene_durations=[duration / 3] * 3)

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
    with FFmpegVideoWriter(output_mp4, width, height, fps=fps, audio_path=audio_wav) as writer:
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
    return output_mp4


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

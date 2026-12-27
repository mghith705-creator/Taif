# Yemeni Dialect Voiceover Guide (الصوت باللهجة اليمنية)

Use Gemini's built-in `text_to_speech:generate_speech` tool (loaded via `system:speech-generate`) to add natural spoken Yemeni Arabic narration or two-speaker dialogue directly into **طيف (Taif)** videos. Never fake speech with tones or beeps.

## 1. Tool Configuration

Call `text_to_speech:generate_speech` with:
- `script`: Plain prose written naturally in the requested Yemeni dialect (no Markdown, bullets, headings, or untagged stage directions). Spell numbers, dates, and symbols as spoken words.
- `language_code`: `"ar-YE"` (if a specific runtime rejects `"ar-YE"`, fall back to `"ar"` or `"ar-SA"` while keeping the Yemeni dialect wording and `style` instruction).
- `style`: Explicitly describe the Yemeni accent, warmth, emotion, and pace. Example:
  - Storytelling: `"Natural, warm Yemeni Arabic accent (Sana'ani / Hadhrami / Adeni as requested), engaging storyteller tone, clear diction, moderate pace."`
  - Fast Shorts/Reels: `"Energetic, friendly Yemeni Arabic accent, crisp upbeat pace, clear hook delivery."`
- `voice`: Choose a single narrator (`Kore`, `Puck`, `Zephyr`, `Charon`, `Aoede`, `Fenrir`, `Leda`, `Orus`), **or** pass `speakers` for a 2-speaker Yemeni dialogue.
- `file_name`: Distinct name per scene/segment (e.g. `scene_01_ye`, `scene_02_ye`).

Use inline vocal cues sparingly where natural: `<short pause>`, `<laugh>`, `<sigh>`.

## 2. Writing Authentic Yemeni Scripts (مع التشكيل الخفيف)

To avoid the narrator drifting into stiff Modern Standard Arabic (الفصحى):
- Write actual Yemeni vocabulary and phrasing matching the user's preferred variety:
  - **عامية يمنية قريبة للجميع:** كلمات مفهومة وطبيعية مثل: `شل`، `دحين` / `الآن`، `ايش`، `كيفك`، `يا خوي`، `تمام`، `بسرعة`، `يالله نبدأ`.
  - **صنعاني:** `ذلحين`، `أوبه`، `يا أخي`، `مليح`، `هاكذا`، `شاقولك`.
  - **حضرمي:** `ذلحين`/`دحين`، `با-` للمستقبل (`باقولك`، `باتشوف`)، `واجد`، `زين`، `يا خوي`.
  - **عدني/تعزي:** `ذلحين`، `ايش`، `قوي`، `كدا`، `بجد`، `يلا بينا`.
- Add light diacritics (تشكيل خفيف) on ambiguous Yemeni words so the voice model pronounces them right (e.g., `أُوبَه`, `ذَلْحِين`, `شَاقُولَّك`, `بَاتْشُوف`).
- Use short spoken sentences (8 to 14 words) separated by commas or `<short pause>` for natural breathing.

## 3. Syncing Yemeni Audio into a Taif Video

1. Generate one WAV per scene (or one cohesive clip for short 15-60s Shorts). Note the returned `file_name` and `duration_seconds`.
2. Verify the exact WAV duration via `video_kit.get_media_duration(wav_path)` (output is `24 kHz mono WAV`).
3. Lock each video scene's duration to its audio clip (`audio_dur + 0.25s` breathing room).
4. Normalize and convert narration to `44.1 kHz stereo` while mixing quiet ambient music underneath (`sidechaincompress` ducking):

```bash
ffmpeg -y -i rendered_video.mp4 -i yemeni_vo.wav -stream_loop -1 -i ambient_music.wav \
  -filter_complex "[1:a]aresample=44100,aformat=channel_layouts=stereo[vo];[2:a]volume=0.14,afade=t=in:st=0:d=0.5[bg];[bg][vo]sidechaincompress=threshold=0.03:ratio=8:attack=120:release=450[ducked];[vo][ducked]amix=inputs=2:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart final_yemeni.mp4
```

5. Generate synchronized Arabic `.srt` captions (or on-screen kinetic text) using the exact measured timings, then verify frames and audio stream with `ffprobe` and `view_file` before presenting via `google:show_file`.

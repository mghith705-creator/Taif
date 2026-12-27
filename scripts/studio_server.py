#!/usr/bin/env python3
"""طيف (Taif) Studio Dashboard — a tiny zero-dependency web UI.

Run:
    python3 scripts/studio_server.py [--port 8000] [--root artifacts]

Then open the printed URL.  The dashboard lists every production that has a
`production_report.json`, lets you start a new one from a form, and streams the
rendered MP4 / thumbnails / publishing pack.

Only the Python standard library is used.  Media is served from `--root` with
path-traversal protection.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

ROOT = os.path.abspath(os.path.join(os.path.dirname(SCRIPT_DIR), "artifacts"))
PORT = 8000

HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>طيف — استوديو الإنتاج</title>
<style>
  :root { --bg:#0b1020; --card:#141b33; --accent:#38bdf8; --accent2:#6366f1; --text:#e8eefc; --muted:#93a4c8; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Noto Kufi Arabic","Noto Sans Arabic",system-ui,sans-serif; background:var(--bg); color:var(--text); }
  header { padding:22px 28px; background:linear-gradient(135deg,#0b1020,#131a36); border-bottom:1px solid #1f2a4a; display:flex; align-items:center; gap:14px; }
  header h1 { font-size:24px; margin:0; }
  header .logo { width:44px; height:44px; border-radius:12px; background:linear-gradient(135deg,var(--accent),var(--accent2)); display:flex; align-items:center; justify-content:center; font-weight:700; color:#06101f; }
  main { display:grid; grid-template-columns: 360px 1fr; gap:20px; padding:20px; align-items:start; }
  .panel { background:var(--card); border:1px solid #1f2a4a; border-radius:16px; padding:18px; }
  .panel h2 { margin:0 0 14px; font-size:17px; }
  label { display:block; font-size:13px; color:var(--muted); margin:10px 0 5px; }
  input, select, textarea { width:100%; padding:9px 11px; border-radius:10px; border:1px solid #2a3a63; background:#0e1530; color:var(--text); font-family:inherit; font-size:14px; }
  textarea { min-height:70px; resize:vertical; }
  button { margin-top:14px; width:100%; padding:12px; border:0; border-radius:12px; background:linear-gradient(135deg,var(--accent),var(--accent2)); color:#06101f; font-weight:700; font-size:15px; cursor:pointer; font-family:inherit; }
  button:disabled { opacity:.55; cursor:wait; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(320px,1fr)); gap:16px; }
  .card { background:var(--card); border:1px solid #1f2a4a; border-radius:16px; overflow:hidden; }
  .card img { width:100%; height:180px; object-fit:cover; background:#0e1530; }
  .card video { width:100%; max-height:280px; background:#000; }
  .card .body { padding:12px 14px; }
  .card .title { font-weight:700; font-size:15px; margin-bottom:4px; }
  .meta { color:var(--muted); font-size:12px; display:flex; gap:10px; flex-wrap:wrap; margin-bottom:8px; }
  .badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; background:#0e1530; border:1px solid #2a3a63; }
  .badge.ok { color:#4ade80; border-color:#1f7a4d; }
  .badge.warn { color:#fbbf24; border-color:#8a6a1f; }
  .titles { font-size:12px; color:var(--muted); margin-top:8px; line-height:1.7; }
  .empty { color:var(--muted); padding:30px; text-align:center; }
  #status { margin-top:10px; font-size:13px; color:var(--muted); min-height:18px; }
  .row { display:flex; gap:10px; }
  .row > div { flex:1; }
</style>
</head>
<body>
<header>
  <div class="logo">ط</div>
  <div>
    <h1>طيف — استوديو الإنتاج</h1>
    <div style="color:var(--muted);font-size:13px">شركة إنتاج افتراضية متكاملة · كل شيء يُصنع محلياً</div>
  </div>
</header>
<main>
  <section class="panel">
    <h2>إنتاج جديد</h2>
    <label>الموضوع / الرسالة</label>
    <textarea id="topic" placeholder="مثال: قوة العادات">قوة العادات</textarea>
    <label>الهدف</label>
    <input id="goal" value="تحفيز الجمهور على البدء">
    <label>الجمهور</label>
    <input id="audience" value="جمهور عربي مهتم بالتطوير الذاتي">
    <div class="row">
      <div>
        <label>التنسيق</label>
        <select id="format"></select>
      </div>
      <div>
        <label>المنصة</label>
        <select id="platform">
          <option>9:16</option><option>16:9</option><option>1:1</option><option>4:5</option>
        </select>
      </div>
    </div>
    <div class="row">
      <div>
        <label>الطابع</label>
        <select id="tone">
          <option value="motivational">تحفيزي</option><option value="tech">تقني</option>
          <option value="growth">نمو/تعليمي</option><option value="editorial">تحريري</option>
          <option value="urgent">عاجل</option><option value="calm">هادئ</option>
        </select>
      </div>
      <div>
        <label>الجودة</label>
        <select id="quality">
          <option value="preview">معاينة 540×960 (أسرع)</option>
          <option value="full">كاملة 1080×1920</option>
        </select>
      </div>
    </div>
    <label>نص خام (اختياري — يحوّل لمشاهد تلقائياً)</label>
    <textarea id="script_text" placeholder="اتركه فارغاً لاستخدام المحتوى الافتراضي"></textarea>
    <button id="produce">أنتج الفيديو</button>
    <div id="status"></div>
  </section>

  <section>
    <h2 style="margin:6px 4px 14px;font-size:17px">الإنتاجات</h2>
    <div id="list" class="grid"><div class="empty">جارٍ التحميل…</div></div>
  </section>
</main>
<script>
const $ = (id) => document.getElementById(id);
let FORMATS = [];
async function boot() {
  try {
    const r = await fetch('/api/formats'); const d = await r.json();
    FORMATS = d.formats || [];
    $('format').innerHTML = FORMATS.map(f => `<option value="${f}">${d.titles[f] || f}</option>`).join('');
  } catch (e) { $('format').innerHTML = '<option value="shorts_tips">shorts_tips</option>'; }
  load();
}
async function load() {
  const list = $('list');
  try {
    const d = await fetch('/api/productions').then(r => r.json());
    if (!d.productions.length) { list.innerHTML = '<div class="empty">لا توجد إنتاجات بعد — ابدأ أول فيديو.</div>'; return; }
    list.innerHTML = d.productions.map(p => card(p)).join('');
  } catch (e) { list.innerHTML = '<div class="empty">تعذر التحميل: ' + e + '</div>'; }
}
function media(name) { return '/media?path=' + encodeURIComponent(name); }
function card(p) {
  const r = p.report || {};
  const qc = r.qc || {};
  const pub = r.publishing || {};
  const thumb = p.thumb ? `<img src="${media(p.thumb)}" loading="lazy">` : '';
  const video = p.video ? `<video src="${media(p.video)}" controls muted preload="none"></video>` : '';
  const titles = (pub.titles || []).slice(0,2).map(t => `<div>• ${t}</div>`).join('');
  return `<div class="card">
    ${thumb}${video}
    <div class="body">
      <div class="title">${r.format_title || r.format || p.dir}</div>
      <div class="meta">
        <span class="badge ${qc.passed ? 'ok' : 'warn'}">${qc.passed ? 'QC ✓' : 'QC!'}</span>
        <span class="badge">${qc.duration_sec || '?'}ث</span>
        <span class="badge">${r.theme || ''}</span>
        <span class="badge">${r.narration === 'tts' ? 'تعليق صوتي' : 'بدون تعليق'}</span>
      </div>
      ${titles ? `<div class="titles">${titles}</div>` : ''}
    </div>
  </div>`;
}
$('produce').addEventListener('click', async () => {
  const btn = $('produce'); btn.disabled = true;
  $('status').textContent = 'جارٍ الإنتاج… قد يستغرق من ٣٠ إلى ١٢٠ ثانية.';
  try {
    const body = {
      topic: $('topic').value, goal: $('goal').value, audience: $('audience').value,
      format: $('format').value, platform: $('platform').value, tone: $('tone').value,
      quality: $('quality').value, script_text: $('script_text').value,
    };
    const d = await fetch('/api/produce', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)}).then(r => r.json());
    if (d.error) { $('status').textContent = 'فشل: ' + d.error; }
    else { $('status').textContent = 'تم الإنتاج: ' + d.output_mp4 + ' (QC=' + (d.qc && d.qc.passed) + ')'; await load(); }
  } catch (e) { $('status').textContent = 'فشل: ' + e; }
  btn.disabled = false;
});
boot();
</script>
</body>
</html>
"""


def _safe_media_path(root: str, rel: str) -> Optional[str]:
    if not rel:
        return None
    base = os.path.abspath(root)
    path = os.path.abspath(os.path.join(base, rel))
    if not (path == base or path.startswith(base + os.sep)):
        return None
    return path if os.path.isfile(path) else None


def _scan_productions(root: str) -> List[Dict]:
    out: List[Dict] = []
    if not os.path.isdir(root):
        return out
    for dirpath, _dirnames, filenames in os.walk(root):
        if "production_report.json" not in filenames:
            continue
        try:
            with open(os.path.join(dirpath, "production_report.json"), "r", encoding="utf-8") as f:
                report = json.load(f)
        except Exception:
            continue
        rel = os.path.relpath(dirpath, root)
        thumb = None
        delivery = os.path.join(dirpath, "delivery")
        if os.path.isdir(delivery):
            t = os.path.join(delivery, "thumbnail.jpg")
            if os.path.isfile(t):
                thumb = os.path.relpath(t, root)
        video = report.get("output_mp4")
        if video and os.path.isfile(video):
            try:
                video = os.path.relpath(video, root)
            except ValueError:
                pass
        out.append({"dir": rel, "report": report, "thumb": thumb, "video": video})
    out.sort(key=lambda p: p["dir"], reverse=True)
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "TaifStudio/1.0"
    root: str = ROOT

    def log_message(self, fmt, *args):  # quieter logs
        sys.stderr.write("[studio] " + (fmt % args) + "\n")

    # -- helpers ----------------------------------------------------------
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    # -- routes -----------------------------------------------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            return self._send(200, HTML.encode("utf-8"), "text/html; charset=utf-8")
        if parsed.path == "/api/formats":
            import director
            return self._json(200, {"formats": director.available_formats(), "titles": director.FORMAT_TITLE})
        if parsed.path == "/api/productions":
            return self._json(200, {"productions": _scan_productions(self.root), "root": self.root})
        if parsed.path == "/media":
            qs = parse_qs(parsed.query)
            rel = qs.get("path", [""])[0]
            path = _safe_media_path(self.root, rel)
            if not path:
                return self._json(404, {"error": "not found"})
            ctype = self._ctype(path)
            try:
                with open(path, "rb") as f:
                    return self._send(200, f.read(), ctype)
            except Exception:
                return self._json(500, {"error": "read failed"})
        return self._json(404, {"error": "unknown route"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/produce":
            return self._json(404, {"error": "unknown route"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            return self._json(400, {"error": "invalid json"})
        try:
            report = self._produce(payload)
            return self._json(200, report)
        except Exception as e:
            return self._json(500, {"error": f"{type(e).__name__}: {e}"})

    def _produce(self, payload: Dict) -> Dict:
        import director

        os.makedirs(self.root, exist_ok=True)
        topic = (payload.get("topic") or "إنتاج طيف").strip()
        fmt = payload.get("format") or "shorts_tips"
        platform = payload.get("platform") or "9:16"
        tone = payload.get("tone") or "motivational"
        quality = payload.get("quality") or "preview"
        slug = "".join(c if c.isalnum() else "_" for c in topic)[:30] or "taif"
        out_dir = os.path.join(self.root, slug)

        kwargs = dict(
            topic=topic,
            goal=payload.get("goal", ""),
            audience=payload.get("audience", ""),
            platform=platform,
            format=fmt,
            tone=tone,
            output_dir=out_dir,
            output_name="production.mp4",
        )
        if payload.get("script_text"):
            kwargs["script_text"] = payload["script_text"]
        if quality == "preview":
            w, h = director.PLATFORM_PRESETS.get(platform, (1080, 1920))
            kwargs["width"] = int(w * 0.5)
            kwargs["height"] = int(h * 0.5)
        return director.produce(director.CreativeBrief(**kwargs))

    def _ctype(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        return {
            ".mp4": "video/mp4",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".srt": "application/x-subrip; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".wav": "audio/wav",
        }.get(ext, "application/octet-stream")


def main() -> int:
    global ROOT, PORT
    parser = argparse.ArgumentParser(description="Taif studio dashboard")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", PORT)))
    parser.add_argument("--root", default=os.environ.get("TAIF_ARTIFACTS_ROOT", ROOT))
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    ROOT = os.path.abspath(args.root)
    PORT = args.port
    Handler.root = ROOT
    os.makedirs(ROOT, exist_ok=True)

    httpd = ThreadingHTTPServer((args.host, PORT), Handler)
    print(f"طيف studio dashboard -> http://0.0.0.0:{PORT}  (artifacts: {ROOT})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

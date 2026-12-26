"""Zero-dependency local interactive Web Studio for ZVE10-CreatorOS."""

from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

from .lut_lab import get_signature_looks
from .prompter import estimate_scroll_speed_px_per_sec, slice_script
from .safezone import ASPECT_PRESETS
from .usb_guard import detect_connected_zve10


def build_studio_html() -> str:
    looks = get_signature_looks()
    look_cards = "\n".join(
        f"""
        <div class="card">
          <div class="row"><strong>{html.escape(lk.name)}</strong><span class="tag">{html.escape(lk.short_name)}</span></div>
          <p class="muted">{html.escape(lk.description)}</p>
          <div class="meta">Roll-off: {lk.highlight_rolloff:.2f} · Skin Guard: {"ON" if lk.skin_guard else "OFF"}</div>
        </div>
        """
        for lk in looks
    )
    sz_pills = " ".join(f"<span class='tag'>{html.escape(k)}</span>" for k in ASPECT_PRESETS)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>ZVE10-CreatorOS Local Studio</title>
<style>
  body {{ background:#0d1117; color:#e6edf3; font-family:ui-sans-serif,system-ui,sans-serif; margin:0; padding:28px; }}
  .wrap {{ max-width:1100px; margin:0 auto; }}
  h1 {{ margin:0 0 6px; }} .muted {{ color:#8b949e; font-size:13px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin-top:14px; }}
  .panel {{ background:#161b22; border:1px solid #30363d; border-radius:12px; padding:18px; margin-bottom:20px; }}
  .card {{ background:#0d1117; border:1px solid #30363d; border-radius:10px; padding:12px; }}
  .row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
  .tag {{ background:#1f2937; color:#ffaa00; border:1px solid #374151; border-radius:999px; padding:2px 9px; font-size:11px; font-weight:700; }}
  .meta {{ font-size:11px; color:#58a6ff; margin-top:6px; }}
  textarea {{ width:100%; min-height:110px; background:#0d1117; color:#e6edf3; border:1px solid #30363d; border-radius:8px; padding:10px; box-sizing:border-box; }}
  button {{ background:#ffaa00; color:#111; border:0; border-radius:8px; padding:8px 16px; font-weight:700; cursor:pointer; margin-top:8px; }}
  pre {{ background:#090d14; border:1px solid #30363d; border-radius:8px; padding:12px; font-size:12px; color:#7ee787; overflow:auto; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>ZVE10-CreatorOS Studio</h1>
  <p class="muted">Flip-Screen Teleprompter · Dual Histogram + Level HUD · 9:16 Safe Zones · Highlight-Safe Film Lab · Read-Only USB Doctor</p>

  <div class="panel">
    <h2>1. Live USB Hardware Doctor (Read-Only)</h2>
    <button onclick="checkUsb()">Scan Connected ZV-E10</button>
    <pre id="usbOut">Click "Scan Connected ZV-E10" to inspect VID_054C / libusbk readiness.</pre>
  </div>

  <div class="panel">
    <h2>2. Flip-Screen Teleprompter Script Slicer</h2>
    <textarea id="scriptIn">吃灰的一代索尼 ZV-E10 别卖！今天教你把翻转屏直接变成免费提词器。
---
9:16 抖音安全区直接叠在屏幕上，点赞栏和字幕区一目了然，再也不怕挡脸！
---
左下实时直方图、右下电子水平仪同屏显示，录影键一按自动滚词。</textarea>
    <button onclick="sliceNow()">Preview Camera HUD Slides</button>
    <pre id="slideOut">Click "Preview Camera HUD Slides" to slice into 640x480 flip-screen cues.</pre>
  </div>

  <div class="panel">
    <h2>3. 9:16 Social Safe-Zone & Cinema Aspect Overlays</h2>
    <div>{sz_pills}</div>
  </div>

  <div class="panel">
    <h2>4. 12 Highlight-Safe Pro Film Recipes (.zplook + .cube)</h2>
    <div class="grid">{look_cards}</div>
  </div>
</div>
<script>
async function checkUsb() {{
  const r = await fetch('/api/doctor');
  document.getElementById('usbOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
async function sliceNow() {{
  const text = document.getElementById('scriptIn').value;
  const r = await fetch('/api/prompter', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text}})}});
  document.getElementById('slideOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, build_studio_html().encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/doctor":
            data = json.dumps(detect_connected_zve10().to_dict(), ensure_ascii=False, indent=2)
            self._send(200, data.encode("utf-8"), "application/json; charset=utf-8")
            return
        if path == "/api/looks":
            data = json.dumps(
                [
                    {
                        "look_id": lk.look_id,
                        "name": lk.name,
                        "short_name": lk.short_name,
                        "highlight_rolloff": lk.highlight_rolloff,
                        "skin_guard": lk.skin_guard,
                        "description": lk.description,
                    }
                    for lk in get_signature_looks()
                ],
                ensure_ascii=False,
                indent=2,
            )
            self._send(200, data.encode("utf-8"), "application/json; charset=utf-8")
            return
        self._send(404, b'{"error":"not_found"}', "application/json")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/prompter":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            plan = slice_script(
                str(payload.get("text", "")),
                title=str(payload.get("title", "Studio Script")),
                wpm=int(payload.get("wpm", 210)),
            )
            resp = {
                "title": plan.title,
                "slide_count": len(plan.slides),
                "total_seconds": plan.total_seconds,
                "recommended_scroll_px_per_sec": estimate_scroll_speed_px_per_sec(plan.wpm),
                "slides": [
                    {"index": s.index, "est_seconds": s.est_seconds, "lines": s.lines}
                    for s in plan.slides
                ],
            }
            self._send(
                200,
                json.dumps(resp, ensure_ascii=False, indent=2).encode("utf-8"),
                "application/json; charset=utf-8",
            )
            return
        self._send(404, b'{"error":"not_found"}', "application/json")

    def log_message(self, format: str, *args: object) -> None:
        return


def serve_studio(host: str = "127.0.0.1", port: int = 8765) -> None:
    srv = HTTPServer((host, port), StudioHandler)
    print(f"ZVE10-CreatorOS Studio running at http://{host}:{port} (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

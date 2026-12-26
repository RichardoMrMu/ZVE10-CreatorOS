"""Zero-dependency local interactive Visual Web Studio v2 for ZVE10-CreatorOS."""

from __future__ import annotations

import base64
import html
import json
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .exposure_lab import SONY_ZVE10_PP_RECIPES, render_grade_comparison_png
from .formats import build_zplook_bundle
from .lut_lab import get_signature_looks
from .prompter import compile_prompter_zppose, estimate_scroll_speed_px_per_sec, slice_script
from .safezone import ASPECT_PRESETS
from .sd_sync import detect_sony_sd_cards
from .simulator import render_lcd_simulation
from .usb_guard import detect_connected_zve10

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]


def build_studio_html() -> str:
    looks = get_signature_looks()
    look_options = "\n".join(
        f'<option value="{html.escape(lk.look_id)}">{html.escape(lk.name)} [{html.escape(lk.short_name)}]</option>'
        for lk in looks
    )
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
    pp_cards = "\n".join(
        f"""
        <div class="card">
          <div class="row"><strong>{html.escape(pp.name)}</strong><span class="tag">ISO {pp.base_iso}</span></div>
          <p class="muted">{html.escape(pp.best_for)}</p>
          <div class="meta">Gamma: {html.escape(pp.gamma)} · EV: {html.escape(pp.exposure_target)} · Zebra: {html.escape(pp.zebra_ire)}</div>
        </div>
        """
        for pp in SONY_ZVE10_PP_RECIPES
    )
    sz_pills = " ".join(f"<span class='tag'>{html.escape(k)}</span>" for k in ASPECT_PRESETS)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>ZVE10-CreatorOS Visual Studio v2</title>
<style>
  body {{ background:#0d1117; color:#e6edf3; font-family:ui-sans-serif,system-ui,sans-serif; margin:0; padding:24px; }}
  .wrap {{ max-width:1180px; margin:0 auto; }}
  h1 {{ margin:0 0 6px; }} .muted {{ color:#8b949e; font-size:13px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin-top:14px; }}
  .two {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; align-items:start; }}
  @media (max-width:900px) {{ .two {{ grid-template-columns:1fr; }} }}
  .panel {{ background:#161b22; border:1px solid #30363d; border-radius:12px; padding:18px; margin-bottom:20px; }}
  .card {{ background:#0d1117; border:1px solid #30363d; border-radius:10px; padding:12px; }}
  .row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }}
  .tag {{ background:#1f2937; color:#ffaa00; border:1px solid #374151; border-radius:999px; padding:2px 9px; font-size:11px; font-weight:700; }}
  .meta {{ font-size:11px; color:#58a6ff; margin-top:6px; }}
  textarea, select, input[type=number] {{ background:#0d1117; color:#e6edf3; border:1px solid #30363d; border-radius:8px; padding:8px 10px; box-sizing:border-box; }}
  textarea {{ width:100%; min-height:110px; }}
  button {{ background:#ffaa00; color:#111; border:0; border-radius:8px; padding:8px 14px; font-weight:700; cursor:pointer; margin:8px 6px 0 0; }}
  button.sec {{ background:#21262d; color:#e6edf3; border:1px solid #30363d; }}
  pre {{ background:#090d14; border:1px solid #30363d; border-radius:8px; padding:12px; font-size:12px; color:#7ee787; overflow:auto; max-height:240px; }}
  img.preview {{ width:100%; border-radius:10px; border:1px solid #30363d; background:#090d14; display:block; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>ZVE10-CreatorOS Visual Studio v2</h1>
  <p class="muted">Live 640×480 Flip-Screen HUD Simulator · Real Photo Grading + False-Color IRE · 14 Highlight-Safe Film/Log Looks · Safe SD Sync · 8ms USB Doctor</p>

  <div class="panel">
    <h2>1. Live Hardware &amp; Sony SD Card Doctor (Read-Only)</h2>
    <button onclick="checkUsb()">Scan USB ZV-E10 (8ms)</button>
    <button class="sec" onclick="checkSd()">Detect Mounted Sony SD Cards</button>
    <a href="/api/download/zplook"><button class="sec">Download CREATOR_PRO_14.zplook</button></a>
    <pre id="usbOut">Click "Scan USB ZV-E10" or "Detect Mounted Sony SD Cards" (100% read-only).</pre>
  </div>

  <div class="panel">
    <h2>2. Live 640×480 Flip-Screen Teleprompter &amp; Dual-HUD Simulator</h2>
    <div class="two">
      <div>
        <textarea id="scriptIn">欢迎来到 ZVE10-CreatorOS：翻转屏自带提词器，口播眼神紧贴镜头轴线！
---
9:16 抖音与小红书安全区直接叠在屏幕上，点赞栏和底部字幕区一目了然。
---
左下实时直方图、右下电子水平仪同屏显示，14 款高光安全胶片与 Log 配方一键直出。</textarea>
        <div class="row" style="margin-top:8px;">
          <select id="hudLook">{look_options}</select>
          <label class="muted">Roll° <input id="hudRoll" type="number" step="0.5" value="0.4" style="width:72px;" /></label>
          <label class="muted"><input id="hudFlip" type="checkbox" /> 180° Flip</label>
        </div>
        <button onclick="renderLcd()">Render Live 640×480 LCD</button>
        <button class="sec" onclick="downloadPrompter()">Download PROMPTER.zppose</button>
        <pre id="slideOut">Slide timing &amp; pacing will appear here.</pre>
      </div>
      <div>
        <img id="lcdImg" class="preview" alt="Click Render Live 640x480 LCD" />
      </div>
    </div>
  </div>

  <div class="panel">
    <h2>3. Real Photo Grading + Broadcast False-Color IRE Analyzer</h2>
    <div class="row">
      <input type="file" id="photoFile" accept="image/*" />
      <select id="gradeLook">{look_options}</select>
      <button onclick="gradePhoto()">Grade &amp; Analyze IRE</button>
    </div>
    <p class="muted">Drop any real ZV-E10 JPG/PNG frame to compare Original vs Graded Look vs Broadcast False-Color IRE (Pink=Skin 52-62 IRE, Red=Clip &gt;96 IRE).</p>
    <img id="gradeImg" class="preview" style="margin-top:10px; display:none;" alt="Graded comparison" />
    <pre id="gradeOut">Upload a photo and click "Grade &amp; Analyze IRE".</pre>
  </div>

  <div class="panel">
    <h2>4. Sony ZV-E10 Picture Profile Cheat Sheets (PP7 S-Log2 · PP8 S-Log3 · PP10 HLG3)</h2>
    <div class="grid">{pp_cards}</div>
  </div>

  <div class="panel">
    <h2>5. 9:16 Social Safe Zones &amp; 14 Highlight-Safe Film/Log Recipes</h2>
    <div style="margin-bottom:10px;">{sz_pills}</div>
    <div class="grid">{look_cards}</div>
  </div>
</div>
<script>
async function checkUsb() {{
  const r = await fetch('/api/doctor');
  document.getElementById('usbOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
async function checkSd() {{
  const r = await fetch('/api/sd-cards');
  document.getElementById('usbOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
async function renderLcd() {{
  const text = document.getElementById('scriptIn').value;
  const look_id = document.getElementById('hudLook').value;
  const roll_deg = parseFloat(document.getElementById('hudRoll').value || '0');
  const flip_180 = document.getElementById('hudFlip').checked;
  const r1 = await fetch('/api/prompter', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text}})}});
  document.getElementById('slideOut').textContent = JSON.stringify(await r1.json(), null, 2);
  const r2 = await fetch('/api/preview.png', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text, look_id, roll_deg, flip_180}})}});
  if (r2.ok) {{
    const blob = await r2.blob();
    document.getElementById('lcdImg').src = URL.createObjectURL(blob);
  }}
}}
async function downloadPrompter() {{
  const text = document.getElementById('scriptIn').value;
  const r = await fetch('/api/download/prompter', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text}})}});
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'PROMPTER.zppose';
  a.click();
}}
async function gradePhoto() {{
  const f = document.getElementById('photoFile').files[0];
  if (!f) {{ document.getElementById('gradeOut').textContent = 'Select a JPG/PNG image first.'; return; }}
  const buf = await f.arrayBuffer();
  const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
  const look_id = document.getElementById('gradeLook').value;
  const r = await fetch('/api/grade-preview', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{image_b64: b64, look_id}})}});
  const data = await r.json();
  if (data.comparison_png_b64) {{
    const img = document.getElementById('gradeImg');
    img.src = 'data:image/png;base64,' + data.comparison_png_b64;
    img.style.display = 'block';
  }}
  delete data.comparison_png_b64;
  document.getElementById('gradeOut').textContent = JSON.stringify(data, null, 2);
}}
window.addEventListener('DOMContentLoaded', () => {{
  checkUsb();
  renderLcd();
}});
</script>
</body>
</html>
"""


def _find_look(look_id: str | None) -> Any:
    looks = get_signature_looks()
    if look_id:
        for lk in looks:
            if lk.look_id == look_id:
                return lk
    return looks[0]


class StudioHandler(BaseHTTPRequestHandler):
    def _send(
        self, code: int, body: bytes, ctype: str, extra_headers: dict[str, str] | None = None
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, build_studio_html().encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/doctor":
            data = json.dumps(detect_connected_zve10().to_dict(), ensure_ascii=False, indent=2)
            self._send(200, data.encode("utf-8"), "application/json; charset=utf-8")
            return
        if path == "/api/sd-cards":
            cards = [c.to_dict() for c in detect_sony_sd_cards()]
            data = json.dumps({"sd_cards": cards}, ensure_ascii=False, indent=2)
            self._send(200, data.encode("utf-8"), "application/json; charset=utf-8")
            return
        if path == "/api/pp-guide":
            data = json.dumps(
                [p.to_dict() for p in SONY_ZVE10_PP_RECIPES], ensure_ascii=False, indent=2
            )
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
        if path == "/api/download/zplook":
            raw = build_zplook_bundle(get_signature_looks())
            self._send(
                200,
                raw,
                "application/octet-stream",
                {"Content-Disposition": 'attachment; filename="CREATOR_PRO_14.zplook"'},
            )
            return
        self._send(404, b'{"error":"not_found"}', "application/json")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/prompter":
            payload = self._read_json()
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
        if path == "/api/preview.png":
            payload = self._read_json()
            plan = slice_script(str(payload.get("text", "")))
            spec = _find_look(payload.get("look_id"))
            with tempfile.TemporaryDirectory() as td:
                out_png = Path(td) / "lcd.png"
                render_lcd_simulation(
                    out_png,
                    prompter_lines=plan.slides[0].lines if plan.slides else [""],
                    slide_idx=1,
                    total_slides=max(1, len(plan.slides)),
                    look_name=f"{spec.short_name} ({spec.highlight_rolloff:.2f})",
                    roll_deg=float(payload.get("roll_deg", 0.0)),
                    flip_180=bool(payload.get("flip_180", False)),
                )
                self._send(200, out_png.read_bytes(), "image/png")
            return
        if path == "/api/download/prompter":
            payload = self._read_json()
            plan = slice_script(str(payload.get("text", "")))
            raw = compile_prompter_zppose(plan, include_9x16_safezone=True)
            self._send(
                200,
                raw,
                "application/octet-stream",
                {"Content-Disposition": 'attachment; filename="PROMPTER.zppose"'},
            )
            return
        if path == "/api/grade-preview":
            if Image is None:
                self._send(500, b'{"error":"pillow_not_installed"}', "application/json")
                return
            payload = self._read_json()
            raw_img = base64.b64decode(payload["image_b64"])
            img = Image.open(BytesIO(raw_img))
            spec = _find_look(payload.get("look_id"))
            png_bytes, rep_orig, rep_graded = render_grade_comparison_png(img, spec)
            resp = {
                "look_id": spec.look_id,
                "look_name": spec.name,
                "original_exposure": rep_orig.to_dict(),
                "graded_exposure": rep_graded.to_dict(),
                "comparison_png_b64": base64.b64encode(png_bytes).decode("ascii"),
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
    print(f"ZVE10-CreatorOS Studio v2 running at http://{host}:{port} (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

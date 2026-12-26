"""Zero-dependency local interactive Visual Studio v3 for ZVE10-CreatorOS v1.0.

A 6-tab dark pro-cinema local web workbench (bilingual ZH/EN, zero Node/npm deps):
  1. Scene Wizard + 8ms Read-Only USB Doctor + Safe SD Card Auto-Sync
  2. 20-Look Real-Time Color Lab + Interactive Split-Screen Curtain + Custom Slider Designer
     + Reference Photo Auto-Color Match + False-Color IRE / Zebra 95% / RGB Parade
  3. Flip-Screen Teleprompter + Live Browser Rehearsal Player + SRT / DaVinci EDL Export
  4. Pose & Composition Line-Art .zppose Studio (with 9:16 Safe Zones)
  5. Binary X-Ray Inspector (.zplook SVG curves & .zppose previews) + Sony M01.XML Sidecar Lab
  6. ZV-E10 PP7/PP8/PP10 Exposure Guide + 180° Shutter Rule Calculator
"""

from __future__ import annotations

import base64
import html
import json
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .exposure_lab import (
    CREATOR_SCENE_WIZARDS,
    SONY_ZVE10_PP_RECIPES,
    analyze_exposure,
    apply_look_to_image,
    render_false_color_ire,
    render_grade_comparison_png,
    render_rgb_parade_png,
    render_zebra_overlay,
)
from .formats import CAT_CUSTOM, OverlayFrame, build_zplook_bundle, build_zppose_bundle
from .lut_lab import (
    build_custom_look,
    export_look_to_cube,
    get_signature_looks,
    match_reference_photo_to_look,
)
from .post_studio import (
    export_davinci_csv_markers,
    export_edl_markers,
    inspect_zplook_binary,
    inspect_zppose_binary,
    parse_sony_sidecar_xml,
)
from .prompter import (
    compile_prompter_zppose,
    estimate_scroll_speed_px_per_sec,
    export_prompter_srt,
    export_prompter_txt,
    slice_script,
)
from .safezone import (
    ASPECT_PRESETS,
    build_creator_safezone_zppose,
    extract_photo_lineart_pixels,
    render_lineart_preview_png,
)
from .sd_sync import build_sd_pack, detect_sony_sd_cards, sync_pack_to_sd
from .simulator import render_lcd_simulation
from .usb_guard import detect_connected_zve10

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]

_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<NonRealTimeMeta xmlns="urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.00">
  <Duration value="1800"/>
  <CreationDate value="2026-12-26T16:30:00+08:00"/>
  <Device manufacturer="Sony" modelName="ILCE-ZV-E10" serialNo="0012345"/>
  <VideoFormat>
    <VideoFrame videoCodec="AVC_3840_2160_HP@L51" captureFps="29.97p" formatFps="29.97p"/>
    <VideoLayout pixel="3840" numOfVerticalLine="2160" aspectRatio="16:9"/>
  </VideoFormat>
  <LtcChangeTable tcFps="30">
    <LtcChange frameCount="0" value="01000000" status="increment"/>
  </LtcChangeTable>
  <AcquisitionRecord>
    <Group name="CameraUnitMetadataSet">
      <Item name="CaptureGammaEquation" value="rec709-xvycc"/>
      <Item name="CaptureColorPrimaries" value="rec709"/>
      <Item name="AutoExposureMode" value="Manual"/>
    </Group>
  </AcquisitionRecord>
</NonRealTimeMeta>
"""


def _samples_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "examples" / "samples"


def _load_sample_image(sample_key: str) -> Any:
    if Image is None:
        raise RuntimeError("Pillow is required for imaging features.")
    sdir = _samples_dir()
    mapping = {
        "portrait": sdir / "cafe_vlog_portrait.jpg",
        "street": sdir / "tokyo_golden_street.jpg",
    }
    p = mapping.get(sample_key)
    if p and p.exists():
        return Image.open(p).convert("RGB")
    # Fallback synthetic high-dynamic-range gradient if running outside repo checkout
    img = Image.new("RGB", (640, 360), (96, 110, 128))
    return img


def _find_look(look_id: str | None) -> Any:
    looks = get_signature_looks()
    if look_id:
        for lk in looks:
            if lk.look_id == look_id:
                return lk
    return looks[0]


def _look_from_payload(payload: dict[str, Any]) -> Any:
    if payload.get("custom"):
        c = payload["custom"]
        return build_custom_look(
            name=str(c.get("name", "My Custom Look")),
            short_name=str(c.get("short_name", "CUST1")),
            contrast=float(c.get("contrast", 0.15)),
            highlight_rolloff=float(c.get("highlight_rolloff", 0.40)),
            shadow_lift=float(c.get("shadow_lift", 0.08)),
            gamma=float(c.get("gamma", 1.0)),
            warmth=float(c.get("warmth", 0.0)),
            tint=float(c.get("tint", 0.0)),
            saturation=float(c.get("saturation", 1.0)),
            skin_guard=bool(c.get("skin_guard", True)),
        )
    return _find_look(payload.get("look_id"))


def _image_from_payload(payload: dict[str, Any], *, max_w: int = 960) -> Any:
    if Image is None:
        raise RuntimeError("Pillow is required.")
    if payload.get("image_b64"):
        raw_img = base64.b64decode(payload["image_b64"])
        img = Image.open(BytesIO(raw_img)).convert("RGB")
    else:
        img = _load_sample_image(str(payload.get("sample", "portrait")))
    if img.width > max_w:
        scale = max_w / img.width
        img = img.resize((max_w, max(120, int(round(img.height * scale)))))
    return img


def _png_b64(img: Any) -> str:
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build_studio_html() -> str:
    looks = get_signature_looks()
    look_options = "\n".join(
        f'<option value="{html.escape(lk.look_id)}">{html.escape(lk.name)} [{html.escape(lk.short_name)}]</option>'
        for lk in looks
    )
    sz_options = "\n".join(
        f'<option value="{html.escape(k)}"{" selected" if k == "9x16_douyin" else ""}>{html.escape(label)}</option>'
        for k, (_, label) in ASPECT_PRESETS.items()
    )
    scenes_json = json.dumps([s.to_dict() for s in CREATOR_SCENE_WIZARDS], ensure_ascii=False)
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
    look_cards = "\n".join(
        f"""
        <div class="card look-card" onclick="pickLook('{html.escape(lk.look_id)}')">
          <div class="row"><strong>{html.escape(lk.name)}</strong><span class="tag">{html.escape(lk.short_name)}</span></div>
          <p class="muted">{html.escape(lk.description)}</p>
          <div class="meta">Roll-off {lk.highlight_rolloff:.2f} · Skin Guard {"ON" if lk.skin_guard else "OFF"}</div>
        </div>
        """
        for lk in looks
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>ZVE10-CreatorOS Visual Studio v3</title>
<style>
  :root {{
    --bg:#090d14; --panel:#111724; --card:#0d131f; --border:#243047;
    --accent:#ffaa00; --accent2:#38bdf8; --green:#4ade80; --text:#f1f5f9; --muted:#94a3b8;
  }}
  * {{ box-sizing:border-box; }}
  body {{ background:var(--bg); color:var(--text); font-family:"Microsoft YaHei UI",ui-sans-serif,system-ui,sans-serif; margin:0; padding:0; }}
  .topbar {{
    position:sticky; top:0; z-index:40; background:rgba(9,13,20,.94); backdrop-filter:blur(10px);
    border-bottom:1px solid var(--border); padding:14px 24px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
  }}
  .brand {{ display:flex; align-items:center; gap:12px; }}
  .brand-pill {{ background:var(--accent); color:#111; font-weight:800; padding:4px 10px; border-radius:8px; font-size:12px; }}
  .brand h1 {{ margin:0; font-size:20px; letter-spacing:.3px; }}
  .wrap {{ max-width:1280px; margin:0 auto; padding:20px 24px 60px; }}
  .tabs {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:18px; }}
  .tab {{
    background:var(--panel); color:var(--muted); border:1px solid var(--border); border-radius:10px;
    padding:9px 15px; font-weight:700; font-size:13px; cursor:pointer; transition:.15s;
  }}
  .tab:hover {{ border-color:var(--accent); color:var(--text); }}
  .tab.active {{ background:var(--accent); color:#111; border-color:var(--accent); }}
  .pane {{ display:none; }} .pane.active {{ display:block; }}
  .panel {{ background:var(--panel); border:1px solid var(--border); border-radius:14px; padding:18px; margin-bottom:18px; }}
  .panel h2 {{ margin:0 0 10px; font-size:17px; display:flex; align-items:center; gap:8px; }}
  .two {{ display:grid; grid-template-columns:1.15fr 1fr; gap:18px; align-items:start; }}
  .two-eq {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; align-items:start; }}
  @media (max-width:960px) {{ .two, .two-eq {{ grid-template-columns:1fr; }} }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:12px; margin-top:12px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:11px; padding:12px; transition:.15s; }}
  .look-card {{ cursor:pointer; }} .look-card:hover {{ border-color:var(--accent); transform:translateY(-1px); }}
  .scene-card {{ cursor:pointer; }} .scene-card:hover, .scene-card.selected {{ border-color:var(--accent); background:#172033; }}
  .row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }}
  .tag {{ background:#1e293b; color:var(--accent); border:1px solid #334155; border-radius:999px; padding:2px 9px; font-size:11px; font-weight:700; }}
  .tag-ok {{ color:var(--green); border-color:#166534; }}
  .muted {{ color:var(--muted); font-size:13px; line-height:1.5; }}
  .meta {{ font-size:11.5px; color:var(--accent2); margin-top:6px; }}
  textarea, select, input[type=text], input[type=number] {{
    background:var(--card); color:var(--text); border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:13px;
  }}
  textarea {{ width:100%; min-height:105px; font-family:inherit; }}
  button {{
    background:var(--accent); color:#111; border:0; border-radius:8px; padding:8px 14px; font-weight:700; font-size:13px; cursor:pointer;
  }}
  button.sec {{ background:#1e293b; color:var(--text); border:1px solid var(--border); }}
  button.sec:hover {{ border-color:var(--accent2); }}
  pre {{
    background:#070a10; border:1px solid var(--border); border-radius:10px; padding:12px; font-size:12px; color:#86efac;
    overflow:auto; max-height:240px; margin:10px 0 0;
  }}
  img.preview {{ width:100%; border-radius:10px; border:1px solid var(--border); background:#070a10; display:block; }}
  /* Interactive Before/After Curtain */
  .ba-wrap {{ position:relative; width:100%; overflow:hidden; border-radius:12px; border:1px solid var(--border); background:#070a10; user-select:none; }}
  .ba-wrap img {{ width:100%; display:block; pointer-events:none; }}
  .ba-top {{ position:absolute; inset:0; overflow:hidden; clip-path:inset(0 50% 0 0); }}
  .ba-line {{ position:absolute; top:0; bottom:0; left:50%; width:3px; background:var(--accent); pointer-events:none; box-shadow:0 0 10px rgba(255,170,0,.8); }}
  .ba-badge {{ position:absolute; top:10px; padding:4px 10px; border-radius:8px; font-size:12px; font-weight:700; background:rgba(9,13,20,.82); border:1px solid var(--border); }}
  .ba-left {{ left:10px; color:var(--accent); }} .ba-right {{ right:10px; color:var(--green); }}
  .slider-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:10px; }}
  .srow {{ background:var(--card); border:1px solid var(--border); border-radius:8px; padding:8px 10px; }}
  .srow label {{ display:flex; justify-content:space-between; font-size:12px; color:var(--muted); margin-bottom:4px; }}
  .srow input[type=range] {{ width:100%; accent-color:var(--accent); }}
  /* Browser Rehearsal Teleprompter */
  .rehearsal-box {{
    background:#05070b; border:2px solid var(--accent); border-radius:12px; height:170px; overflow:hidden; position:relative;
    display:flex; align-items:flex-start; justify-content:center; padding:18px;
  }}
  .rehearsal-box.mirrored {{ transform:scaleX(-1); }}
  .rehearsal-inner {{ width:100%; text-align:center; font-size:24px; font-weight:700; line-height:1.65; color:#fff; will-change:transform; }}
  .eyeline {{ position:absolute; left:0; right:0; top:48px; height:2px; background:rgba(255,170,0,.35); pointer-events:none; }}
  svg.curve {{ width:100%; height:130px; background:#070a10; border:1px solid var(--border); border-radius:8px; }}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <span class="brand-pill">v1.0 STUDIO</span>
    <div>
      <h1>ZVE10-CreatorOS Visual Studio v3</h1>
      <div class="muted" id="subTitle">零门槛索尼 ZV-E10 全链路创作工作台 · 20款胶片/Log · 伪色IRE · 提词器+SRT · 构图线稿 · 二进制透视</div>
    </div>
  </div>
  <div class="row">
    <a href="/api/download/zplook"><button>⬇ CREATOR_PRO_20.zplook</button></a>
    <a href="/api/download/safezones"><button class="sec">⬇ SAFEZONES.zppose</button></a>
    <button class="sec" onclick="toggleLang()" id="langBtn">EN / 中文</button>
  </div>
</div>

<div class="wrap">
  <div class="tabs">
    <button class="tab active" onclick="openTab('tab1', this)">🎬 1. 场景向导 &amp; 硬件自检</button>
    <button class="tab" onclick="openTab('tab2', this)">🎨 2. 20款调色 &amp; 自定义Look</button>
    <button class="tab" onclick="openTab('tab3', this)">📜 3. 提词器 + SRT + 排练</button>
    <button class="tab" onclick="openTab('tab4', this)">📐 4. 构图线稿 .zppose</button>
    <button class="tab" onclick="openTab('tab5', this)">🔬 5. 二进制透视 &amp; M01.XML</button>
    <button class="tab" onclick="openTab('tab6', this)">📖 6. ZV-E10 PP &amp; 180°快门</button>
  </div>

  <!-- TAB 1: SCENE WIZARD & USB/SD DOCTOR -->
  <div id="tab1" class="pane active">
    <div class="panel">
      <h2>🎬 拍摄场景一键机身配置向导（点击场景获取全套参数）</h2>
      <div class="grid" id="sceneGrid"></div>
      <div id="sceneDetail" class="card" style="margin-top:14px; border-color:var(--accent);"></div>
    </div>
    <div class="two-eq">
      <div class="panel">
        <h2>🔌 实机 USB 只读自检（Win32 SetupAPI · 绝不触碰闪存）</h2>
        <div class="row">
          <button onclick="checkUsb()">立即检测 Sony ZV-E10</button>
          <button class="sec" onclick="checkSd()">检测已挂载 SD 卡</button>
        </div>
        <pre id="usbOut">正在执行只读自检...</pre>
      </div>
      <div class="panel">
        <h2>💾 安全 SD 卡一键同步（自动备份 + SHA-256 校验）</h2>
        <p class="muted">同步前先自动把旧版 ZPLOOK/ZPPOSE/PROMPTER 备份至 <code>.zve10_creator_backup/</code>，绝不碰 <code>DCIM/PRIVATE</code>。</p>
        <div class="row">
          <input type="text" id="sdDriveIn" placeholder="例如 G:\\" style="flex:1;" />
          <button class="sec" onclick="syncSd(true)">Dry-Run 预演</button>
          <button onclick="syncSd(false)">安全写入 (--apply)</button>
        </div>
        <pre id="sdOut">检测到 SD 卡盘符后可先 Dry-Run 预演，再安全写入。</pre>
      </div>
    </div>
  </div>

  <!-- TAB 2: INTERACTIVE COLOR LAB & CUSTOM LOOK DESIGNER -->
  <div id="tab2" class="pane">
    <div class="two">
      <div class="panel">
        <h2>🎨 实时交互调色对比（拖动滑块 / 切换 IRE · 斑马纹 · RGB 波形）</h2>
        <div class="row" style="margin-bottom:10px;">
          <button class="sec" onclick="useSample('portrait')">☕ 窗边口播样片</button>
          <button class="sec" onclick="useSample('street')">🌇 东京街景样片</button>
          <input type="file" id="photoFile" accept="image/*" onchange="onUploadPhoto()" />
        </div>
        <div class="ba-wrap" id="baWrap">
          <img id="imgRight" alt="Original" />
          <div class="ba-top" id="baTop"><img id="imgLeft" alt="Graded" /></div>
          <div class="ba-line" id="baLine"></div>
          <div class="ba-badge ba-left" id="baLeftLbl">Graded Look</div>
          <div class="ba-badge ba-right">原图 Neutral</div>
        </div>
        <div class="srow" style="margin-top:10px;">
          <label><span>← 拖动分屏对比幕布 →</span><strong id="splitVal">55%</strong></label>
          <input type="range" id="splitRange" min="0" max="100" value="55" oninput="setSplit(this.value)" />
        </div>
        <div class="row" style="margin-top:10px;">
          <button class="sec" onclick="setViewMode('graded')">✨ 调色直出</button>
          <button class="sec" onclick="setViewMode('false_color')">🌈 广播伪色 IRE</button>
          <button class="sec" onclick="setViewMode('zebra_hi')">🦓 95%+ 高光斑马纹</button>
          <button class="sec" onclick="setViewMode('zebra_skin')">🩷 52-62 IRE 肤色斑马纹</button>
        </div>
        <img id="paradeImg" class="preview" style="margin-top:10px;" alt="RGB Parade Waveform" />
        <pre id="gradeOut">正在加载真实样片...</pre>
      </div>

      <div class="panel">
        <h2>🎛️ 预设切换 &amp; 自定义滑块 Look 设计器（零代码出 .zplook / .cube）</h2>
        <div class="row">
          <select id="gradeLook" style="flex:1;" onchange="renderColorLab(false)">{look_options}</select>
          <button onclick="renderColorLab(false)">应用预设</button>
        </div>
        <hr style="border-color:var(--border); margin:14px 0;" />
        <div class="row">
          <input type="text" id="custName" value="My Cinema Look" style="flex:1;" />
          <input type="text" id="custShort" value="MYLUK" style="width:90px;" maxlength="7" />
          <label class="muted"><input type="checkbox" id="custSkin" checked onchange="renderColorLab(true)" /> 肤色护盾</label>
        </div>
        <div class="slider-grid">
          <div class="srow"><label><span>对比度 Contrast</span><span id="vContrast">0.18</span></label><input type="range" id="sContrast" min="-0.30" max="0.45" step="0.02" value="0.18" oninput="onSlider()" /></div>
          <div class="srow"><label><span>高光软肩 Roll-Off</span><span id="vRolloff">0.45</span></label><input type="range" id="sRolloff" min="0.00" max="1.00" step="0.02" value="0.45" oninput="onSlider()" /></div>
          <div class="srow"><label><span>暗部抬升 Shadow Lift</span><span id="vLift">0.08</span></label><input type="range" id="sLift" min="0.00" max="0.35" step="0.01" value="0.08" oninput="onSlider()" /></div>
          <div class="srow"><label><span>伽马 Gamma</span><span id="vGamma">1.00</span></label><input type="range" id="sGamma" min="0.75" max="1.35" step="0.02" value="1.00" oninput="onSlider()" /></div>
          <div class="srow"><label><span>冷暖 Warmth</span><span id="vWarmth">0.04</span></label><input type="range" id="sWarmth" min="-0.20" max="0.20" step="0.01" value="0.04" oninput="onSlider()" /></div>
          <div class="srow"><label><span>饱和度 Saturation</span><span id="vSat">1.00</span></label><input type="range" id="sSat" min="0.00" max="1.40" step="0.05" value="1.00" oninput="onSlider()" /></div>
        </div>
        <div class="row" style="margin-top:12px;">
          <button onclick="renderColorLab(true)">预览自定义配方</button>
          <button class="sec" onclick="downloadCustom('zplook')">⬇ 导出 .zplook</button>
          <button class="sec" onclick="downloadCustom('cube')">⬇ 导出 .cube</button>
        </div>
        <hr style="border-color:var(--border); margin:14px 0;" />
        <h3 style="margin:0 0 6px; font-size:14px;">🧲 以图仿色（上传电影截图/参考图自动提取配方）</h3>
        <div class="row">
          <input type="file" id="refFile" accept="image/*" />
          <button class="sec" onclick="matchReference()">提取并应用到当前样片</button>
        </div>
      </div>
    </div>
    <div class="panel">
      <h2>🎞️ 全部 20 套内置高光安全配方（点击即刻试色）</h2>
      <div class="grid">{look_cards}</div>
    </div>
  </div>

  <!-- TAB 3: TELEPROMPTER + SRT + LIVE REHEARSAL -->
  <div id="tab3" class="pane">
    <div class="two">
      <div class="panel">
        <h2>📜 口播稿智能切分 · 同源导出 4 种格式</h2>
        <textarea id="scriptIn">欢迎来到 ZVE10-CreatorOS：翻转屏自带提词器，口播眼神紧贴镜头！
---
9:16 抖音与小红书安全区直接叠在屏幕上，点赞栏和底部字幕一目了然。
---
左下实时直方图、右下电子水平仪同屏显示，20 款高光安全胶片一键直出。</textarea>
        <div class="row" style="margin-top:10px;">
          <select id="hudLook">{look_options}</select>
          <label class="muted">语速 WPM <input id="hudWpm" type="number" value="210" min="100" max="360" style="width:74px;" /></label>
          <label class="muted">水平° <input id="hudRoll" type="number" step="0.2" value="0.2" style="width:68px;" /></label>
          <label class="muted"><input id="hudFlip" type="checkbox" /> 180°翻转</label>
        </div>
        <div class="row" style="margin-top:10px;">
          <button onclick="renderLcd()">刷新 640×480 模拟屏</button>
          <button class="sec" onclick="dlPrompter('zppose','PROMPTER.zppose')">⬇ PROMPTER.zppose</button>
          <button class="sec" onclick="dlPrompter('srt','subtitles.srt')">⬇ 剪映/PR .srt 字幕</button>
          <button class="sec" onclick="dlPrompter('edl','markers.edl')">⬇ DaVinci .edl 标记</button>
        </div>
        <pre id="slideOut">切片节奏将在此显示。</pre>
      </div>
      <div class="panel">
        <h2>📺 640×480 真实底图 LCD 模拟器 + 浏览器排练滚词</h2>
        <img id="lcdImg" class="preview" alt="Live 640x480 LCD" />
        <div style="margin-top:14px;">
          <div class="row" style="margin-bottom:8px;">
            <strong>🎙️ 浏览器实时提词排练（按空格启停）</strong>
            <div class="row">
              <button onclick="toggleRehearsal()" id="rehBtn">▶ 开始滚词</button>
              <button class="sec" onclick="resetRehearsal()">↺ 重置</button>
              <button class="sec" onclick="toggleMirror()">🪞 镜像</button>
            </div>
          </div>
          <div class="rehearsal-box" id="rehBox">
            <div class="eyeline"></div>
            <div class="rehearsal-inner" id="rehInner"></div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- TAB 4: POSE LINE-ART & SAFE-ZONE STUDIO -->
  <div id="tab4" class="pane">
    <div class="two">
      <div class="panel">
        <h2>📐 构图线稿 .zppose 实时工坊</h2>
        <p class="muted">上传任意人像姿势或产品构图参考图，实时提取 640×480 2-bit RLE 透明线稿并叠加 9:16 社交安全区。</p>
        <div class="row" style="margin-bottom:10px;">
          <button class="sec" onclick="usePoseSample('portrait')">☕ 人像构图样例</button>
          <button class="sec" onclick="usePoseSample('street')">🌇 街景构图样例</button>
          <input type="file" id="poseFile" accept="image/*" onchange="onUploadPose()" />
        </div>
        <div class="srow">
          <label><span>线条提取灵敏度阈值 (越低线条越密)</span><strong id="vEdge">42</strong></label>
          <input type="range" id="sEdge" min="15" max="90" value="42" oninput="document.getElementById('vEdge').textContent=this.value; renderPose()" />
        </div>
        <div class="row" style="margin-top:10px;">
          <select id="posePreset" onchange="renderPose()" style="flex:1;">
            <option value="">不叠加画幅安全区</option>
            {sz_options}
          </select>
          <label class="muted"><input type="checkbox" id="poseFlip" onchange="renderPose()" /> 180°翻转</label>
        </div>
        <div class="row" style="margin-top:12px;">
          <button onclick="renderPose()">刷新 640×480 线稿</button>
          <button class="sec" onclick="downloadPose()">⬇ 导出 CUSTOM_POSE.zppose</button>
        </div>
      </div>
      <div class="panel">
        <h2>🖼️ 实时 640×480 线稿预览（白=主线 · 橙=安全区）</h2>
        <img id="poseImg" class="preview" alt="Pose lineart preview" />
      </div>
    </div>
  </div>

  <!-- TAB 5: BINARY X-RAY & SONY M01.XML SIDECAR LAB -->
  <div id="tab5" class="pane">
    <div class="two-eq">
      <div class="panel">
        <h2>🔬 .zplook / .zppose 二进制透视仪（CRC32 + 96点曲线校验）</h2>
        <div class="row" style="margin-bottom:10px;">
          <input type="file" id="binFile" accept=".zplook,.zppose" onchange="inspectBinaryFile()" />
          <button onclick="inspectBuiltinZplook()">透视内置 20 款 .zplook</button>
        </div>
        <div id="curveWrap" style="margin-bottom:10px;"></div>
        <pre id="binOut">点击按钮或拖入任意 .zplook / .zppose 文件即时校验 CRC32 与色温矩阵。</pre>
      </div>
      <div class="panel">
        <h2>🎞️ 索尼 ZV-E10 M01.XML 旁挂元数据解析</h2>
        <div class="row" style="margin-bottom:10px;">
          <input type="file" id="xmlFile" accept=".xml,.XML,.json" onchange="parseSidecarFile()" />
          <button onclick="loadSampleXml()">加载 ZV-E10 示例 M01.XML</button>
        </div>
        <pre id="xmlOut">上传索尼机身生成的 C0001M01.XML 即可解析编码、帧率、Gamma、时间码等元信息。</pre>
      </div>
    </div>
  </div>

  <!-- TAB 6: ZV-E10 PP GUIDE & 180 SHUTTER CALCULATOR -->
  <div id="tab6" class="pane">
    <div class="panel">
      <h2>⏱️ 180° 快门法则 &amp; 帧率速算器</h2>
      <div class="row">
        <label class="muted">视频帧率 FPS:
          <select id="fpsSel" onchange="calcShutter()">
            <option value="24">24p (电影感)</option>
            <option value="25">25p (PAL)</option>
            <option value="30" selected>30p (口播/Vlog)</option>
            <option value="60">60p (流畅/2x慢动作)</option>
            <option value="120">120p (4x/5x慢动作)</option>
          </select>
        </label>
        <div id="shutterRes" class="tag tag-ok" style="font-size:14px; padding:6px 14px;">推荐快门: 1/60s · 户外强光建议搭配 VND 2-5 档减光镜</div>
      </div>
    </div>
    <div class="panel">
      <h2>📖 Sony ZV-E10 8-bit 图像配置文件速查（PP7 · PP8 · PP10 · 口播直出）</h2>
      <div class="grid">{pp_cards}</div>
    </div>
  </div>
</div>

<script>
const SCENES = {scenes_json};
let curLang = 'zh';
let curSample = 'portrait';
let curPhotoB64 = null;
let curViewMode = 'graded';
let curCustomMode = false;
let curPoseSample = 'portrait';
let curPoseB64 = null;
let rehTimer = null;
let rehY = 120;

function openTab(id, btn) {{
  document.querySelectorAll('.pane').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  if (btn) btn.classList.add('active');
  if (id === 'tab2' && !document.getElementById('imgRight').src) renderColorLab(false);
  if (id === 'tab4' && !document.getElementById('poseImg').src) renderPose();
  if (id === 'tab5' && !document.getElementById('curveWrap').innerHTML) {{
    inspectBuiltinZplook();
    loadSampleXml();
  }}
}}

function toggleLang() {{
  curLang = curLang === 'zh' ? 'en' : 'zh';
  document.getElementById('subTitle').textContent = curLang === 'zh'
    ? '零门槛索尼 ZV-E10 全链路创作工作台 · 20款胶片/Log · 伪色IRE · 提词器+SRT · 构图线稿 · 二进制透视'
    : 'All-in-One Sony ZV-E10 Creator Workbench · 20 Film/Log Looks · False-Color IRE · Teleprompter+SRT · Pose Line-Art · Binary X-Ray';
  renderScenes(0);
}}

function renderScenes(selIdx) {{
  const grid = document.getElementById('sceneGrid');
  grid.innerHTML = SCENES.map((s, i) => `
    <div class="card scene-card ${{i===selIdx?'selected':''}}" onclick="renderScenes(${{i}})">
      <div class="row"><strong>${{curLang==='zh'?s.title_zh:s.title_en}}</strong><span class="tag">${{s.recommended_look_id.slice(0,8)}}</span></div>
      <div class="meta">${{s.mode}} · ${{s.shutter}}</div>
    </div>
  `).join('');
  const s = SCENES[selIdx];
  document.getElementById('sceneDetail').innerHTML = `
    <div class="row">
      <strong style="font-size:16px; color:var(--accent);">${{curLang==='zh'?s.title_zh:s.title_en}}</strong>
      <button onclick="jumpLook('${{s.recommended_look_id}}')">🎨 去调色工坊试看推荐配方</button>
    </div>
    <div class="grid" style="margin-top:10px;">
      <div class="card"><div class="muted">模式 &amp; 快门</div><strong>${{s.mode}}<br/>${{s.shutter}}</strong></div>
      <div class="card"><div class="muted">光圈 &amp; ISO</div><strong>${{s.aperture}}<br/>${{s.iso}}</strong></div>
      <div class="card"><div class="muted">图像配置文件 (PP)</div><strong>${{s.picture_profile}}</strong></div>
      <div class="card"><div class="muted">白平衡 &amp; 斑马纹</div><strong>${{s.white_balance}}<br/>Zebra: ${{s.zebra}}</strong></div>
      <div class="card"><div class="muted">对焦 &amp; 安全区</div><strong>${{s.focus_mode}}<br/>SafeZone: ${{s.safezone_preset}}</strong></div>
    </div>
    <p style="margin:12px 0 0; color:var(--green); font-size:13px;">💡 ${{curLang==='zh'?s.pro_tip_zh:s.pro_tip_en}}</p>
  `;
}}

function jumpLook(lookId) {{
  document.getElementById('gradeLook').value = lookId;
  openTab('tab2', document.querySelectorAll('.tab')[1]);
  renderColorLab(false);
}}
function pickLook(lookId) {{
  document.getElementById('gradeLook').value = lookId;
  renderColorLab(false);
  window.scrollTo({{top:0, behavior:'smooth'}});
}}

async function checkUsb() {{
  const r = await fetch('/api/doctor');
  document.getElementById('usbOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
async function checkSd() {{
  const r = await fetch('/api/sd-cards');
  const d = await r.json();
  document.getElementById('usbOut').textContent = JSON.stringify(d, null, 2);
  if (d.sd_cards && d.sd_cards.length > 0) {{
    document.getElementById('sdDriveIn').value = d.sd_cards[0].mount_path;
  }}
}}
async function syncSd(dryRun) {{
  const sd_root = document.getElementById('sdDriveIn').value.trim();
  if (!sd_root) {{ document.getElementById('sdOut').textContent = '请先输入或检测 SD 卡盘符（例如 G:\\\\）'; return; }}
  const r = await fetch('/api/sd-sync', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root, dry_run: dryRun, script: document.getElementById('scriptIn').value}})
  }});
  document.getElementById('sdOut').textContent = JSON.stringify(await r.json(), null, 2);
}}

function setSplit(v) {{
  document.getElementById('splitVal').textContent = v + '%';
  document.getElementById('baTop').style.clipPath = `inset(0 ${{100-v}}% 0 0)`;
  document.getElementById('baLine').style.left = v + '%';
}}
function useSample(k) {{ curSample = k; curPhotoB64 = null; renderColorLab(curCustomMode); }}
async function onUploadPhoto() {{
  const f = document.getElementById('photoFile').files[0];
  if (!f) return;
  const buf = await f.arrayBuffer();
  curPhotoB64 = arrayBufToB64(buf);
  renderColorLab(curCustomMode);
}}
function setViewMode(m) {{ curViewMode = m; renderColorLab(curCustomMode); }}
function readCustomSpec() {{
  return {{
    name: document.getElementById('custName').value || 'My Custom Look',
    short_name: document.getElementById('custShort').value || 'CUST1',
    contrast: parseFloat(document.getElementById('sContrast').value),
    highlight_rolloff: parseFloat(document.getElementById('sRolloff').value),
    shadow_lift: parseFloat(document.getElementById('sLift').value),
    gamma: parseFloat(document.getElementById('sGamma').value),
    warmth: parseFloat(document.getElementById('sWarmth').value),
    saturation: parseFloat(document.getElementById('sSat').value),
    skin_guard: document.getElementById('custSkin').checked,
  }};
}}
let sliderTimer = null;
function onSlider() {{
  document.getElementById('vContrast').textContent = document.getElementById('sContrast').value;
  document.getElementById('vRolloff').textContent = document.getElementById('sRolloff').value;
  document.getElementById('vLift').textContent = document.getElementById('sLift').value;
  document.getElementById('vGamma').textContent = document.getElementById('sGamma').value;
  document.getElementById('vWarmth').textContent = document.getElementById('sWarmth').value;
  document.getElementById('vSat').textContent = document.getElementById('sSat').value;
  clearTimeout(sliderTimer);
  sliderTimer = setTimeout(() => renderColorLab(true), 120);
}}

async function renderColorLab(useCustom) {{
  curCustomMode = useCustom;
  const payload = {{
    sample: curSample,
    image_b64: curPhotoB64,
    look_id: document.getElementById('gradeLook').value,
    mode: curViewMode,
    custom: useCustom ? readCustomSpec() : null,
  }};
  const r = await fetch('/api/color-lab', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(payload)
  }});
  const d = await r.json();
  if (d.orig_png_b64) document.getElementById('imgRight').src = 'data:image/png;base64,' + d.orig_png_b64;
  if (d.view_png_b64) document.getElementById('imgLeft').src = 'data:image/png;base64,' + d.view_png_b64;
  if (d.parade_png_b64) document.getElementById('paradeImg').src = 'data:image/png;base64,' + d.parade_png_b64;
  document.getElementById('baLeftLbl').textContent = d.view_label || d.look_name;
  delete d.orig_png_b64; delete d.view_png_b64; delete d.parade_png_b64;
  document.getElementById('gradeOut').textContent = JSON.stringify(d, null, 2);
}}

async function downloadCustom(fmt) {{
  const r = await fetch('/api/custom-look/export', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{format: fmt, custom: readCustomSpec()}})
  }});
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = fmt === 'cube' ? 'MY_CUSTOM_LOOK.cube' : 'MY_CUSTOM_LOOK.zplook';
  a.click();
}}

async function matchReference() {{
  const f = document.getElementById('refFile').files[0];
  if (!f) {{ alert('请先选择一张电影截图或参考图'); return; }}
  const ref_b64 = arrayBufToB64(await f.arrayBuffer());
  const r = await fetch('/api/reference-match', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{ref_b64, sample: curSample, image_b64: curPhotoB64, mode: curViewMode}})
  }});
  const d = await r.json();
  if (d.orig_png_b64) document.getElementById('imgRight').src = 'data:image/png;base64,' + d.orig_png_b64;
  if (d.view_png_b64) document.getElementById('imgLeft').src = 'data:image/png;base64,' + d.view_png_b64;
  if (d.parade_png_b64) document.getElementById('paradeImg').src = 'data:image/png;base64,' + d.parade_png_b64;
  document.getElementById('baLeftLbl').textContent = '以图仿色 · Reference Match';
  delete d.orig_png_b64; delete d.view_png_b64; delete d.parade_png_b64;
  document.getElementById('gradeOut').textContent = JSON.stringify(d, null, 2);
}}

async function renderLcd() {{
  const text = document.getElementById('scriptIn').value;
  const wpm = parseInt(document.getElementById('hudWpm').value || '210', 10);
  const look_id = document.getElementById('hudLook').value;
  const roll_deg = parseFloat(document.getElementById('hudRoll').value || '0');
  const flip_180 = document.getElementById('hudFlip').checked;
  const r1 = await fetch('/api/prompter', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text, wpm}})}});
  const plan = await r1.json();
  document.getElementById('slideOut').textContent = JSON.stringify(plan, null, 2);
  document.getElementById('rehInner').innerHTML = plan.slides.map(s => `<div style="margin-bottom:22px;">${{s.lines.join('<br/>')}}</div>`).join('');
  resetRehearsal();
  const r2 = await fetch('/api/preview.png', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text, wpm, look_id, roll_deg, flip_180, use_photo:true}})}});
  if (r2.ok) document.getElementById('lcdImg').src = URL.createObjectURL(await r2.blob());
}}

async function dlPrompter(kind, filename) {{
  const text = document.getElementById('scriptIn').value;
  const wpm = parseInt(document.getElementById('hudWpm').value || '210', 10);
  const r = await fetch('/api/download/prompter-' + kind, {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text, wpm}})
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = filename;
  a.click();
}}

function toggleRehearsal() {{
  const btn = document.getElementById('rehBtn');
  if (rehTimer) {{ clearInterval(rehTimer); rehTimer = null; btn.textContent = '▶ 继续滚词'; return; }}
  btn.textContent = '⏸ 暂停滚词';
  rehTimer = setInterval(() => {{
    rehY -= 1.2;
    document.getElementById('rehInner').style.transform = `translateY(${{rehY}}px)`;
  }}, 33);
}}
function resetRehearsal() {{
  if (rehTimer) {{ clearInterval(rehTimer); rehTimer = null; document.getElementById('rehBtn').textContent = '▶ 开始滚词'; }}
  rehY = 40;
  document.getElementById('rehInner').style.transform = `translateY(${{rehY}}px)`;
}}
function toggleMirror() {{ document.getElementById('rehBox').classList.toggle('mirrored'); }}

function usePoseSample(k) {{ curPoseSample = k; curPoseB64 = null; renderPose(); }}
async function onUploadPose() {{
  const f = document.getElementById('poseFile').files[0];
  if (!f) return;
  curPoseB64 = arrayBufToB64(await f.arrayBuffer());
  renderPose();
}}
async function renderPose() {{
  const payload = {{
    sample: curPoseSample, image_b64: curPoseB64,
    edge_threshold: parseInt(document.getElementById('sEdge').value, 10),
    overlay_preset: document.getElementById('posePreset').value || null,
    flip_180: document.getElementById('poseFlip').checked,
  }};
  const r = await fetch('/api/pose-preview', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(payload)
  }});
  if (r.ok) document.getElementById('poseImg').src = URL.createObjectURL(await r.blob());
}}
async function downloadPose() {{
  const payload = {{
    sample: curPoseSample, image_b64: curPoseB64,
    edge_threshold: parseInt(document.getElementById('sEdge').value, 10),
    overlay_preset: document.getElementById('posePreset').value || null,
  }};
  const r = await fetch('/api/pose-download', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(payload)
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = 'CUSTOM_POSE.zppose';
  a.click();
}}

function renderCurveSvg(look) {{
  const pts = look.curve_24.map((v, i) => `${{(i/23*300+10).toFixed(1)}},${{(115-v*100).toFixed(1)}}`).join(' ');
  return `<div class="card"><div class="row"><strong>${{look.name}} [${{look.short_name}}]</strong><span class="tag tag-ok">CRC32 OK · Ceiling ${{look.highlight_ceiling}} · SkinSafe ${{look.skin_safe_red?'ON':'RAW'}}</span></div>
    <svg class="curve" viewBox="0 0 320 125">
      <line x1="10" y1="115" x2="310" y2="15" stroke="#334155" stroke-dasharray="4" />
      <polyline fill="none" stroke="#ffaa00" stroke-width="2.5" points="${{pts}}" />
    </svg></div>`;
}}

async function inspectBuiltinZplook() {{
  const r = await fetch('/api/inspect/builtin-zplook');
  const d = await r.json();
  if (d.looks && d.looks.length) {{
    document.getElementById('curveWrap').innerHTML = renderCurveSvg(d.looks[2]) + '<div style="height:8px"></div>' + renderCurveSvg(d.looks[3]);
  }}
  document.getElementById('binOut').textContent = JSON.stringify(d, null, 2);
}}
async function inspectBinaryFile() {{
  const f = document.getElementById('binFile').files[0];
  if (!f) return;
  const b64 = arrayBufToB64(await f.arrayBuffer());
  const r = await fetch('/api/inspect/binary', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{filename: f.name, data_b64: b64}})
  }});
  const d = await r.json();
  if (d.looks && d.looks.length) document.getElementById('curveWrap').innerHTML = renderCurveSvg(d.looks[0]);
  else document.getElementById('curveWrap').innerHTML = '';
  document.getElementById('binOut').textContent = JSON.stringify(d, null, 2);
}}

async function loadSampleXml() {{
  const r = await fetch('/api/sidecar/sample');
  document.getElementById('xmlOut').textContent = JSON.stringify(await r.json(), null, 2);
}}
async function parseSidecarFile() {{
  const f = document.getElementById('xmlFile').files[0];
  if (!f) return;
  const text = await f.text();
  const r = await fetch('/api/sidecar/parse', {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{text}})
  }});
  document.getElementById('xmlOut').textContent = JSON.stringify(await r.json(), null, 2);
}}

function calcShutter() {{
  const fps = parseInt(document.getElementById('fpsSel').value, 10);
  const s = fps * 2;
  document.getElementById('shutterRes').textContent = `推荐 180° 快门: 1/${{s}}s · 户外强光建议搭配 VND 2-5 档减光镜`;
}}

function arrayBufToB64(buf) {{
  const bytes = new Uint8Array(buf);
  let bin = '';
  for (let i = 0; i < bytes.length; i += 8192) {{
    bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
  }}
  return btoa(bin);
}}

window.addEventListener('DOMContentLoaded', () => {{
  renderScenes(0);
  checkUsb();
  renderLcd();
  setSplit(55);
  const qp = new URLSearchParams(window.location.search);
  const reqTab = qp.get('tab');
  const reqLook = qp.get('look');
  const reqMode = qp.get('mode');
  if (reqLook) document.getElementById('gradeLook').value = reqLook;
  if (reqMode) curViewMode = reqMode;
  if (reqTab && document.getElementById(reqTab)) {{
    const idx = parseInt(reqTab.replace('tab', ''), 10) - 1;
    const btns = document.querySelectorAll('.tab');
    openTab(reqTab, btns[idx] || btns[0]);
  }}
}});
</script>
</body>
</html>
"""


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

    def _send_json(self, code: int, obj: Any) -> None:
        data = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        self._send(code, data, "application/json; charset=utf-8")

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
            self._send_json(200, detect_connected_zve10().to_dict())
            return
        if path == "/api/sd-cards":
            self._send_json(200, {"sd_cards": [c.to_dict() for c in detect_sony_sd_cards()]})
            return
        if path == "/api/scenes":
            self._send_json(200, [s.to_dict() for s in CREATOR_SCENE_WIZARDS])
            return
        if path == "/api/pp-guide":
            self._send_json(200, [p.to_dict() for p in SONY_ZVE10_PP_RECIPES])
            return
        if path == "/api/looks":
            self._send_json(
                200,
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
            )
            return
        if path == "/api/download/zplook":
            raw = build_zplook_bundle(get_signature_looks())
            self._send(
                200,
                raw,
                "application/octet-stream",
                {"Content-Disposition": 'attachment; filename="CREATOR_PRO_20.zplook"'},
            )
            return
        if path == "/api/download/safezones":
            raw = build_creator_safezone_zppose()
            self._send(
                200,
                raw,
                "application/octet-stream",
                {"Content-Disposition": 'attachment; filename="SAFEZONES.zppose"'},
            )
            return
        if path == "/api/inspect/builtin-zplook":
            raw = build_zplook_bundle(get_signature_looks())
            self._send_json(200, inspect_zplook_binary(raw))
            return
        if path == "/api/sidecar/sample":
            self._send_json(200, parse_sony_sidecar_xml(_SAMPLE_XML))
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        payload = self._read_json()

        if path == "/api/prompter":
            plan = slice_script(
                str(payload.get("text", "")),
                title=str(payload.get("title", "Studio Script")),
                wpm=int(payload.get("wpm", 210)),
            )
            self._send_json(
                200,
                {
                    "title": plan.title,
                    "slide_count": len(plan.slides),
                    "total_seconds": plan.total_seconds,
                    "recommended_scroll_px_per_sec": estimate_scroll_speed_px_per_sec(plan.wpm),
                    "slides": [
                        {"index": s.index, "est_seconds": s.est_seconds, "lines": s.lines}
                        for s in plan.slides
                    ],
                },
            )
            return

        if path == "/api/preview.png":
            plan = slice_script(
                str(payload.get("text", "")),
                wpm=int(payload.get("wpm", 210)),
            )
            spec = _find_look(payload.get("look_id"))
            bg = _load_sample_image("portrait") if payload.get("use_photo") else None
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
                    background_image=bg,
                    look_spec=spec if bg is not None else None,
                )
                self._send(200, out_png.read_bytes(), "image/png")
            return

        if path in (
            "/api/download/prompter",
            "/api/download/prompter-zppose",
            "/api/download/prompter-srt",
            "/api/download/prompter-edl",
            "/api/download/prompter-txt",
            "/api/download/prompter-csv",
        ):
            plan = slice_script(
                str(payload.get("text", "")),
                wpm=int(payload.get("wpm", 210)),
            )
            if path.endswith("-srt"):
                self._send(
                    200,
                    export_prompter_srt(plan).encode("utf-8"),
                    "text/plain; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="subtitles.srt"'},
                )
            elif path.endswith("-edl"):
                self._send(
                    200,
                    export_edl_markers(plan).encode("utf-8"),
                    "text/plain; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="markers.edl"'},
                )
            elif path.endswith("-csv"):
                self._send(
                    200,
                    export_davinci_csv_markers(plan).encode("utf-8"),
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="markers.csv"'},
                )
            elif path.endswith("-txt"):
                self._send(
                    200,
                    export_prompter_txt(plan).encode("utf-8"),
                    "text/plain; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="PROMPTER.txt"'},
                )
            else:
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
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload)
            spec = _look_from_payload(payload)
            png_bytes, rep_orig, rep_graded = render_grade_comparison_png(img, spec)
            self._send_json(
                200,
                {
                    "look_id": spec.look_id,
                    "look_name": spec.name,
                    "original_exposure": rep_orig.to_dict(),
                    "graded_exposure": rep_graded.to_dict(),
                    "comparison_png_b64": base64.b64encode(png_bytes).decode("ascii"),
                },
            )
            return

        if path == "/api/color-lab":
            if Image is None:
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload, max_w=760)
            spec = _look_from_payload(payload)
            t0 = time.perf_counter()
            graded = apply_look_to_image(img, spec)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            mode = str(payload.get("mode", "graded"))
            if mode == "false_color":
                view_img = render_false_color_ire(graded)
                lbl = f"False-Color IRE ({spec.short_name})"
            elif mode == "zebra_hi":
                view_img = render_zebra_overlay(graded, threshold_ire=95.0, skin_band=False)
                lbl = f"Zebra 95%+ ({spec.short_name})"
            elif mode == "zebra_skin":
                view_img = render_zebra_overlay(graded, threshold_ire=95.0, skin_band=True)
                lbl = f"Zebra Skin 52-62 IRE ({spec.short_name})"
            else:
                view_img = graded
                lbl = f"{spec.name} [{spec.short_name}]"
            rep_orig = analyze_exposure(img)
            rep_graded = analyze_exposure(graded)
            parade_bytes = render_rgb_parade_png(graded)
            self._send_json(
                200,
                {
                    "look_id": spec.look_id,
                    "look_name": spec.name,
                    "view_label": lbl,
                    "grade_ms": elapsed_ms,
                    "original_clip_pct": rep_orig.clipped_highlight_pct,
                    "graded_exposure": rep_graded.to_dict(),
                    "orig_png_b64": _png_b64(img),
                    "view_png_b64": _png_b64(view_img),
                    "parade_png_b64": base64.b64encode(parade_bytes).decode("ascii"),
                },
            )
            return

        if path == "/api/custom-look/export":
            spec = _look_from_payload({"custom": payload.get("custom", {})})
            fmt = str(payload.get("format", "zplook"))
            if fmt == "cube":
                with tempfile.TemporaryDirectory() as td:
                    out_p = export_look_to_cube(spec, Path(td) / "custom.cube", size=17)
                    self._send(
                        200,
                        out_p.read_bytes(),
                        "text/plain; charset=utf-8",
                        {"Content-Disposition": 'attachment; filename="MY_CUSTOM_LOOK.cube"'},
                    )
            else:
                raw = build_zplook_bundle([spec])
                self._send(
                    200,
                    raw,
                    "application/octet-stream",
                    {"Content-Disposition": 'attachment; filename="MY_CUSTOM_LOOK.zplook"'},
                )
            return

        if path == "/api/reference-match":
            if Image is None:
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            with tempfile.TemporaryDirectory() as td:
                ref_p = Path(td) / "ref.png"
                ref_p.write_bytes(base64.b64decode(payload["ref_b64"]))
                spec = match_reference_photo_to_look(ref_p)
            img = _image_from_payload(payload, max_w=760)
            graded = apply_look_to_image(img, spec)
            parade_bytes = render_rgb_parade_png(graded)
            self._send_json(
                200,
                {
                    "matched_look": spec.name,
                    "mat3x3": list(spec.mat3x3),
                    "graded_exposure": analyze_exposure(graded).to_dict(),
                    "orig_png_b64": _png_b64(img),
                    "view_png_b64": _png_b64(graded),
                    "parade_png_b64": base64.b64encode(parade_bytes).decode("ascii"),
                },
            )
            return

        if path in ("/api/pose-preview", "/api/pose-download"):
            if Image is None:
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload, max_w=640)
            pix = extract_photo_lineart_pixels(
                img,
                edge_threshold=int(payload.get("edge_threshold", 42)),
                overlay_preset=payload.get("overlay_preset"),
            )
            if path.endswith("preview"):
                png = render_lineart_preview_png(pix, flip_180=bool(payload.get("flip_180", False)))
                self._send(200, png, "image/png")
            else:
                bundle = build_zppose_bundle(
                    [OverlayFrame(name="CUSTOM_POSE", pixels=pix, category=CAT_CUSTOM)]
                )
                self._send(
                    200,
                    bundle,
                    "application/octet-stream",
                    {"Content-Disposition": 'attachment; filename="CUSTOM_POSE.zppose"'},
                )
            return

        if path == "/api/inspect/binary":
            raw = base64.b64decode(payload["data_b64"])
            fname = str(payload.get("filename", "")).lower()
            try:
                if fname.endswith(".zplook") or raw[:8] == b"ZPLOOK01":
                    self._send_json(200, inspect_zplook_binary(raw))
                else:
                    self._send_json(200, inspect_zppose_binary(raw, max_previews=2))
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/sidecar/parse":
            try:
                self._send_json(200, parse_sony_sidecar_xml(str(payload.get("text", ""))))
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/sd-sync":
            sd_root = str(payload.get("sd_root", "")).strip()
            dry_run = bool(payload.get("dry_run", True))
            script = str(payload.get("script", "")) or "Slide 1.\n---\nSlide 2."
            try:
                with tempfile.TemporaryDirectory() as td:
                    build_sd_pack(td, script_text=script)
                    res = sync_pack_to_sd(td, sd_root, dry_run=dry_run)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        self._send_json(404, {"error": "not_found"})

    def log_message(self, format: str, *args: object) -> None:
        return


def serve_studio(host: str = "127.0.0.1", port: int = 8765, *, open_browser: bool = False) -> None:
    srv = HTTPServer((host, port), StudioHandler)
    url = f"http://{host}:{port}"
    print(f"ZVE10-CreatorOS Visual Studio v3 running at {url} (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

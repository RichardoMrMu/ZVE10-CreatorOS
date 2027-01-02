"""Zero-dependency local Visual Studio v4 for ZVE10-CreatorOS v2.0.

Default view = Foolproof Easy Mode ("傻瓜一键模式") designed for zero-friction camera use:
  1. 3-Step One-Click Setup (Pick Goal -> Optional Script -> Auto-Detect SD Install or ZIP)
  2. Sony ZV-E10 Copy-Settings Cheat Card + Phone PNG Download
  3. Auto-Pilot Photo Doctor (0-100 plain-Chinese score + Top 3 visual film look cards + JPG/LUT export)
  4. Safe Read-Only Sony SD Media Organizer (DCIM + PRIVATE/M4ROOT/CLIP + M01.XML by date)
  + Fullscreen Teleprompter Rehearsal Modal

One-click top toggle switches into Pro Studio ("专业工坊") with all 6 power-user tabs intact.
"""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import tempfile
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .batch_cleaner import (
    empty_sd_trash,
    execute_batch_delete,
    list_sd_trash_batches,
    restore_sd_trash_batch,
    scan_batch_delete_candidates,
)
from .easy_assistant import (
    EASY_GOALS,
    build_sd_pack_zip_bytes,
    diagnose_and_recommend_photo,
    get_easy_goal,
    organize_sony_sd_media,
    render_camera_cheatcard_png,
    scan_sony_sd_media,
)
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
from .personal_suite import (
    EXIF_FRAME_STYLES,
    PERSONAL_BUTTON_PROFILES,
    audit_sd_card_health,
    audit_sony_clip_session,
    compile_timelapse_sequence,
    fuse_hdr_bracket,
    plan_timelapse_intervalometer,
    render_button_map_card_png,
    render_exif_gallery_frame,
    restore_sd_backup,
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
from .safe_roadmap import (
    DOUBLE_EXPOSURE_ASPECTS,
    DOUBLE_EXPOSURE_MODES,
    compose_double_exposure,
    cull_super_burst,
    get_local_lan_ip,
    list_mobile_album_items,
    render_burst_cull_sheet_png,
    render_dual_hud_preview_png,
    safe_resolve_album_file,
    stack_focus_bracket,
    stack_mfnr_denoise,
    verify_sd_backup_integrity,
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
    from PIL import Image, ImageEnhance, ImageFilter
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageEnhance = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]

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
    return Image.new("RGB", (640, 360), (96, 110, 128))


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
    if max_w > 0 and img.width > max_w:
        scale = max_w / img.width
        img = img.resize((max_w, max(120, int(round(img.height * scale)))))
    return img


def _png_b64(img: Any) -> str:
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _build_easy_status() -> dict[str, Any]:
    """Friendly plain-Chinese hardware status for Easy Mode (no raw JSON dumps)."""
    cards = detect_sony_sd_cards()
    usb = detect_connected_zve10()
    default_dest = str(Path.home() / "Desktop" / "ZVE10_素材整理")
    if cards:
        c0 = cards[0]
        free_txt = f" · 剩余 {c0.free_gb:.1f} GB" if c0.free_gb is not None else ""
        return {
            "level": "ready",
            "badge": f"已发现 SD 卡 ({c0.mount_path}{free_txt})",
            "headline": f"已自动找到索尼 SD 卡：{c0.mount_path}，直接点下方大按钮即可一键装机或导卡！",
            "sd_drive": c0.mount_path,
            "sd_cards": [c.to_dict() for c in cards],
            "usb_connected": bool(usb.detected_devices),
            "default_dest": default_dest,
        }
    if usb.detected_devices:
        dev = usb.detected_devices[0]
        return {
            "level": "usb_only",
            "badge": f"已连上 {dev.friendly_name}（未挂载 SD 盘符）",
            "headline": (
                "已识别到你的 Sony ZV-E10 相机！想直接一键写入 SD 卡，把 SD 卡插读卡器"
                "或在相机「菜单 → USB连接」切「大容量存储」；不想拔卡也可直接点「下载一键装机 ZIP」。"
            ),
            "sd_drive": "",
            "sd_cards": [],
            "usb_connected": True,
            "default_dest": default_dest,
        }
    return {
        "level": "offline",
        "badge": "离线就绪 · 没插卡也能直接用",
        "headline": "现在没插 SD 卡也没关系！选好场景点「下载一键装机 ZIP」或直接拖照片体检选色，插卡后点刷新即可自动识别。",
        "sd_drive": "",
        "sd_cards": [],
        "usb_connected": False,
        "default_dest": default_dest,
    }


def _resolve_mobile_album_root(custom_root: str | None = None) -> Path:
    """Resolve the read-only album root for /mobile (SD card -> Desktop backup -> samples)."""
    if custom_root:
        p = Path(custom_root).expanduser()
        if p.exists() and p.is_dir():
            return p.resolve()
    cards = detect_sony_sd_cards()
    if cards:
        p = Path(cards[0].mount_path)
        if p.exists() and p.is_dir():
            return p.resolve()
    desk = Path.home() / "Desktop" / "ZVE10_素材整理"
    if desk.exists() and desk.is_dir():
        return desk.resolve()
    return _samples_dir().resolve()


def _build_demo_burst_frames(sample_key: str, *, mode: str = "cull") -> list[Any]:
    """Generate deterministic multi-frame demo sequences when user tests without uploading."""
    base = _load_sample_image(sample_key)
    if base.width > 420:
        scale = 420 / base.width
        base = base.resize((420, max(120, int(round(base.height * scale)))))

    if mode == "mfnr":
        # 4 synthetic high-ISO noisy frames with zero-mean alternating grain
        raw = base.tobytes()
        out_frames: list[Any] = []
        for idx in range(4):
            buf = bytearray(len(raw))
            for i, val in enumerate(raw):
                # Deterministic pseudo-noise cancelling across frames 0..3
                delta = (((i * 37 + idx * 97) % 31) - 15) * (1 if (idx % 2 == 0) else -1)
                nv = val + delta
                buf[i] = 0 if nv < 0 else (255 if nv > 255 else nv)
            out_frames.append(Image.frombytes("RGB", base.size, bytes(buf)))
        return out_frames

    if mode == "focus":
        # Left-sharp vs right-sharp bracketed frames for verifiable fusion
        blurred = base.filter(ImageFilter.GaussianBlur(radius=3.5))
        w, h = base.size
        mid = w // 2
        f_left = blurred.copy()
        f_left.paste(base.crop((0, 0, mid, h)), (0, 0))
        f_right = blurred.copy()
        f_right.paste(base.crop((mid, 0, w, h)), (mid, 0))
        return [f_left, f_right]

    if mode == "hdr":
        # 3 bracketed exposures (-2EV / 0EV / +2EV) for Mertens exposure fusion
        dark = ImageEnhance.Brightness(base).enhance(0.45)
        bright = ImageEnhance.Brightness(base).enhance(1.65)
        return [dark, base, bright]

    if mode == "timelapse":
        # 8 synthetic interval frames with intentional exposure flicker spikes
        factors = [0.95, 1.28, 0.84, 1.00, 1.24, 0.86, 0.98, 1.02]
        return [ImageEnhance.Brightness(base).enhance(f) for f in factors]

    # Default mode == "cull": Frame #3 is sharp hero; others blurred/overexposed
    soft1 = base.filter(ImageFilter.GaussianBlur(radius=1.8))
    soft2 = base.filter(ImageFilter.GaussianBlur(radius=3.2))
    bright_soft = ImageEnhance.Brightness(soft1).enhance(1.55)
    return [soft1, soft2, base, bright_soft]


def build_mobile_companion_html(port: int) -> str:
    """Touch-first zero-install mobile web companion (/mobile) for iOS & Android."""
    lan_ip = get_local_lan_ip()
    goals_opts = "".join(
        f'<option value="{html.escape(g.goal_id)}">{html.escape(g.icon)} {html.escape(g.title_zh)}</option>'
        for g in EASY_GOALS
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>ZVE10 手机直连相册 · CreatorOS v3.0</title>
<style>
  :root {{ --bg:#080c14; --card:#111827; --border:#24314a; --accent:#ffaa00; --green:#4ade80; --text:#f8fafc; --muted:#94a3b8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif; padding-bottom:44px; }}
  .hdr {{ position:sticky; top:0; z-index:20; background:rgba(8,12,20,.95); backdrop-filter:blur(8px); border-bottom:1px solid var(--border); padding:14px 16px; }}
  .hdr h1 {{ margin:0; font-size:18px; display:flex; align-items:center; gap:8px; }}
  .pill {{ background:#0f291e; color:var(--green); border:1px solid #166534; font-size:11px; padding:3px 8px; border-radius:999px; font-weight:700; }}
  .wrap {{ padding:14px 16px; max-width:680px; margin:0 auto; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:14px; margin-bottom:14px; }}
  .btn {{ display:inline-flex; align-items:center; justify-content:center; gap:6px; background:var(--accent); color:#111; border:0; border-radius:10px; padding:10px 14px; font-weight:800; font-size:14px; cursor:pointer; text-decoration:none; }}
  .btn.sec {{ background:#1e293b; color:var(--text); border:1px solid var(--border); }}
  .btn.green {{ background:#22c55e; color:#052e16; }}
  .album-grid {{ display:grid; grid-template-columns:repeat(2,1fr); gap:10px; margin-top:10px; }}
  .item {{ background:#0b101b; border:1px solid var(--border); border-radius:12px; overflow:hidden; display:flex; flex-direction:column; }}
  .item img {{ width:100%; aspect-ratio:4/3; object-fit:cover; background:#05080f; }}
  .item-body {{ padding:8px 10px; display:flex; flex-direction:column; gap:6px; }}
  .muted {{ color:var(--muted); font-size:12.5px; line-height:1.45; }}
  select {{ width:100%; background:#0b101b; color:var(--text); border:1px solid var(--border); border-radius:10px; padding:10px; font-size:14px; }}
</style>
</head>
<body>
<div class="hdr">
  <h1>📱 ZVE10 手机直连伴侣 <span class="pill">零刷机 · 只读安全</span></h1>
  <div class="muted" style="margin-top:4px;">同 Wi-Fi 打开 <code>http://{html.escape(lan_ip)}:{port}/mobile</code> · 支持 ZV-E10 一代 / 二代</div>
</div>
<div class="wrap">
  <div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
      <strong>🖼️ 一键原图直存手机相册</strong>
      <div style="display:flex; gap:6px;">
        <button class="btn sec" style="padding:6px 10px; font-size:12px;" id="mobBatchToggleBtn" onclick="toggleMobBatchMode()">🗑️ 批量删废片</button>
        <button class="btn sec" style="padding:6px 10px; font-size:12px;" onclick="loadAlbum()">🔄 刷新相册</button>
      </div>
    </div>
    <div class="muted" id="albumRootTxt" style="margin-top:4px;">正在扫描只读相册目录...</div>
    <div id="mobBatchBar" style="display:none; margin-top:10px; padding:10px; border-radius:10px; background:#0b101b; border:1px solid #3b2a1a;">
      <div class="muted" style="margin-bottom:8px;">🛡️ 安全模式：点选下方废片将移入卡内 <code>.zve10_trash</code> 回收站（自动连带配对 RAW/M01.XML），随时可一键撤销恢复！</div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn sec" style="padding:6px 10px; font-size:12px;" onclick="mobSelectAll(true)">全选</button>
        <button class="btn sec" style="padding:6px 10px; font-size:12px;" onclick="mobSelectAll(false)">清空</button>
        <button class="btn" style="padding:6px 12px; font-size:12px;" onclick="mobMoveSelectedToTrash()">🛡️ 移入回收站 (<span id="mobSelCnt">0</span>)</button>
        <button class="btn green" style="padding:6px 10px; font-size:12px;" onclick="mobUndoTrash()">↩️ 撤销上次删除</button>
        <button class="btn sec" style="padding:6px 10px; font-size:12px; border-color:#7f1d1d; color:#fca5a5;" onclick="mobEmptyTrash()">🔥 清空回收站</button>
      </div>
      <div class="muted" id="mobBatchMsg" style="margin-top:6px;"></div>
    </div>
    <div class="album-grid" id="albumGrid"></div>
  </div>

  <div class="card">
    <strong>📋 出门随身抄作业卡（长按或点按钮直存相册）</strong>
    <div style="margin:10px 0;">
      <select id="mobGoal" onchange="refreshCard()">{goals_opts}</select>
    </div>
    <img id="mobCardImg" src="/api/easy/cheatcard.png?goal=talking_head" style="width:100%; border-radius:10px; border:1px solid var(--border);" alt="Cheat Card" />
    <div style="margin-top:10px; display:flex; gap:8px;">
      <button class="btn green" style="flex:1;" onclick="shareOrDownload('/api/easy/cheatcard.png?goal='+document.getElementById('mobGoal').value, 'ZVE10_抄作业卡.png')">📥 存到手机相册</button>
      <a class="btn sec" href="/">🖥️ 返回完整工作台</a>
    </div>
  </div>
</div>
<script>
function refreshCard() {{
  const g = document.getElementById('mobGoal').value;
  document.getElementById('mobCardImg').src = '/api/easy/cheatcard.png?goal=' + encodeURIComponent(g);
}}
async function shareOrDownload(url, filename) {{
  try {{
    const resp = await fetch(url);
    const blob = await resp.blob();
    const file = new File([blob], filename, {{ type: blob.type || 'application/octet-stream' }});
    if (navigator.canShare && navigator.canShare({{ files: [file] }})) {{
      await navigator.share({{ files: [file], title: filename }});
      return;
    }}
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
  }} catch (e) {{
    window.open(url, '_blank');
  }}
}}
let mobBatchMode = false;
let mobAlbumRoot = '';
let mobItems = [];
let mobSelected = new Set();

function toggleMobBatchMode() {{
  mobBatchMode = !mobBatchMode;
  document.getElementById('mobBatchBar').style.display = mobBatchMode ? 'block' : 'none';
  document.getElementById('mobBatchToggleBtn').textContent = mobBatchMode ? '✕ 退出批量清理' : '🗑️ 批量删废片';
  renderMobGrid();
}}
function mobToggleItem(rel) {{
  if (mobSelected.has(rel)) mobSelected.delete(rel);
  else mobSelected.add(rel);
  document.getElementById('mobSelCnt').textContent = String(mobSelected.size);
  renderMobGrid();
}}
function mobSelectAll(flag) {{
  mobSelected.clear();
  if (flag) mobItems.forEach(it => mobSelected.add(it.rel_path));
  document.getElementById('mobSelCnt').textContent = String(mobSelected.size);
  renderMobGrid();
}}
async function mobMoveSelectedToTrash() {{
  const msg = document.getElementById('mobBatchMsg');
  if (!mobSelected.size) {{ msg.textContent = '💡 请先点选要清理的照片或视频。'; return; }}
  const r = await fetch('/api/personal/batch-delete/execute', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{sd_root: mobAlbumRoot, rel_paths: Array.from(mobSelected), mode: 'trash', dry_run: false}})
  }});
  const d = await r.json();
  msg.textContent = d.ok ? ('✅ ' + d.summary_zh) : ('⚠️ ' + (d.error || '操作失败'));
  if (d.ok) {{ mobSelected.clear(); document.getElementById('mobSelCnt').textContent = '0'; await loadAlbum(); }}
}}
async function mobUndoTrash() {{
  const msg = document.getElementById('mobBatchMsg');
  const r = await fetch('/api/personal/batch-delete/restore', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{sd_root: mobAlbumRoot, batch_id: 'latest', dry_run: false}})
  }});
  const d = await r.json();
  msg.textContent = d.ok ? ('↩️ ' + d.summary_zh) : ('⚠️ ' + (d.error || '当前没有可撤销的回收站批次'));
  if (d.ok) await loadAlbum();
}}
async function mobEmptyTrash() {{
  if (!confirm('确认彻底清空卡内回收站以物理释放 SD 卡空间？（清空后不可撤销）')) return;
  const msg = document.getElementById('mobBatchMsg');
  const r = await fetch('/api/personal/batch-delete/empty-trash', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{sd_root: mobAlbumRoot, dry_run: false}})
  }});
  const d = await r.json();
  msg.textContent = d.ok ? ('🔥 ' + d.summary_zh) : ('⚠️ ' + (d.error || '清空失败'));
}}
function renderMobGrid() {{
  const grid = document.getElementById('albumGrid');
  if (!mobItems.length) {{
    grid.innerHTML = '<div class="muted" style="grid-column:1/-1; padding:12px 0;">暂未检测到照片/视频，插上 SD 卡或整理素材后点刷新即可。</div>';
    return;
  }}
  grid.innerHTML = mobItems.map(it => {{
    const fileUrl = '/api/mobile/file?path=' + encodeURIComponent(it.rel_path);
    const checked = mobSelected.has(it.rel_path);
    const mediaHtml = it.kind === 'photo' && ['.jpg','.jpeg','.png'].includes(it.ext)
      ? `<img src="${{fileUrl}}" loading="lazy" alt="${{it.name}}" />`
      : `<div style="aspect-ratio:4/3; display:flex; align-items:center; justify-content:center; font-size:28px; background:#0b1322;">${{it.kind==='video'?'🎬':'🎞️'}}</div>`;
    const actionBtn = mobBatchMode
      ? `<button class="btn ${{checked?'':'sec'}}" style="padding:7px 10px; font-size:12px;" onclick="mobToggleItem(${{JSON.stringify(it.rel_path).replace(/"/g,'&quot;')}})">${{checked?'✅ 已选待删':'⬜ 点选清理'}}</button>`
      : `<button class="btn" style="padding:7px 10px; font-size:12px;" onclick="shareOrDownload('${{fileUrl}}','${{it.name}}')">⬇ 存相册</button>`;
    return `<div class="item" style="${{checked?'border-color:#ffaa00;':''}}">
      ${{mediaHtml}}
      <div class="item-body">
        <div style="font-size:12.5px; font-weight:700; word-break:break-all;">${{it.name}}</div>
        <div class="muted">${{it.size_mb}} MB</div>
        ${{actionBtn}}
      </div>
    </div>`;
  }}).join('');
}}
async function loadAlbum() {{
  const r = await fetch('/api/mobile/album');
  const d = await r.json();
  mobAlbumRoot = d.album_root || '';
  mobItems = d.items || [];
  document.getElementById('albumRootTxt').textContent = `只读目录：${{d.album_root}}（共 ${{mobItems.length}} 项，默认绝不改动原卡）`;
  renderMobGrid();
}}
loadAlbum();
</script>
</body>
</html>
"""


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
    goals_json = json.dumps([g.to_dict() for g in EASY_GOALS], ensure_ascii=False)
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
<title>ZVE10-CreatorOS v4.0 终极全能傻瓜自用版 · All-in-One Studio</title>
<style>
  :root {{
    --bg:#090d14; --panel:#111827; --card:#0d1320; --border:#24314a;
    --accent:#ffaa00; --accent2:#38bdf8; --green:#4ade80; --red:#f87171;
    --text:#f8fafc; --muted:#94a3b8;
  }}
  * {{ box-sizing:border-box; }}
  body {{ background:var(--bg); color:var(--text); font-family:"Microsoft YaHei UI",ui-sans-serif,system-ui,sans-serif; margin:0; padding:0; }}
  .topbar {{
    position:sticky; top:0; z-index:40; background:rgba(9,13,20,.95); backdrop-filter:blur(10px);
    border-bottom:1px solid var(--border); padding:14px 24px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
  }}
  .brand {{ display:flex; align-items:center; gap:12px; }}
  .brand-pill {{ background:var(--accent); color:#111; font-weight:800; padding:5px 11px; border-radius:9px; font-size:12px; }}
  .brand h1 {{ margin:0; font-size:20px; letter-spacing:.2px; }}
  .mode-switch {{ display:flex; background:#0d1320; border:1px solid var(--border); border-radius:12px; padding:4px; gap:4px; }}
  .mode-btn {{
    background:transparent; color:var(--muted); border:0; border-radius:9px; padding:8px 16px; font-weight:800; font-size:13.5px; cursor:pointer;
  }}
  .mode-btn.active {{ background:var(--accent); color:#111; }}
  .wrap {{ max-width:1280px; margin:0 auto; padding:20px 24px 70px; }}
  .status-banner {{
    background:linear-gradient(135deg,#122033,#0e1726); border:1px solid #2a3d5f; border-radius:14px;
    padding:14px 18px; margin-bottom:20px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
  }}
  .status-dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:8px; background:var(--accent2); }}
  .status-dot.ready {{ background:var(--green); box-shadow:0 0 10px var(--green); }}
  .status-dot.usb_only {{ background:var(--accent); box-shadow:0 0 10px var(--accent); }}
  .easy-section {{ background:var(--panel); border:1px solid var(--border); border-radius:18px; padding:22px; margin-bottom:22px; }}
  .easy-title {{ display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; margin-bottom:14px; }}
  .easy-title h2 {{ margin:0; font-size:20px; display:flex; align-items:center; gap:10px; }}
  .step-num {{
    display:inline-flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:50%;
    background:var(--accent); color:#111; font-weight:900; font-size:15px;
  }}
  .goal-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:12px; }}
  .goal-card {{
    background:var(--card); border:2px solid var(--border); border-radius:14px; padding:15px; cursor:pointer; transition:.15s;
  }}
  .goal-card:hover {{ border-color:var(--accent2); transform:translateY(-2px); }}
  .goal-card.selected {{ border-color:var(--accent); background:#182236; box-shadow:0 0 0 1px rgba(255,170,0,.35); }}
  .goal-icon {{ font-size:28px; margin-bottom:6px; }}
  .goal-name {{ font-size:16px; font-weight:800; margin-bottom:5px; }}
  .goal-sub {{ font-size:12.5px; color:var(--muted); line-height:1.45; }}
  .big-btn {{
    background:linear-gradient(135deg,#ffb800,#ff8c00); color:#111; border:0; border-radius:12px;
    padding:14px 24px; font-size:16px; font-weight:900; cursor:pointer; box-shadow:0 6px 20px rgba(255,160,0,.25);
  }}
  .big-btn:hover {{ filter:brightness(1.06); }}
  .big-btn.blue {{ background:linear-gradient(135deg,#38bdf8,#0284c7); color:#fff; box-shadow:0 6px 18px rgba(56,189,248,.22); }}
  .big-btn.green {{ background:linear-gradient(135deg,#4ade80,#16a34a); color:#052e16; box-shadow:0 6px 18px rgba(74,222,128,.22); }}
  .cheat-grid {{ display:grid; grid-template-columns:1.1fr 1fr; gap:16px; }}
  @media (max-width:920px) {{ .cheat-grid, .two, .two-eq {{ grid-template-columns:1fr; }} }}
  .step-list {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:8px; }}
  .step-list li {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:10px 13px; font-size:14px; line-height:1.5; }}
  .pitfall-box {{ background:#22141a; border:1px solid #7f1d1d; border-radius:12px; padding:13px 15px; margin-top:12px; }}
  .pitfall-box li {{ color:#fecaca; font-size:13.5px; margin:6px 0; line-height:1.5; }}
  .doc-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-top:14px; }}
  @media (max-width:1040px) {{ .doc-grid {{ grid-template-columns:repeat(2,1fr); }} }}
  .doc-card {{ background:var(--card); border:1px solid var(--border); border-radius:13px; overflow:hidden; display:flex; flex-direction:column; }}
  .doc-card img {{ width:100%; aspect-ratio:16/10; object-fit:cover; display:block; background:#05080f; }}
  .doc-body {{ padding:11px 12px; display:flex; flex-direction:column; gap:6px; flex:1; }}
  .score-pill {{
    display:inline-flex; align-items:center; gap:8px; background:#0f291e; border:1px solid #22c55e;
    color:var(--green); border-radius:999px; padding:6px 14px; font-weight:900; font-size:16px;
  }}
  .score-pill.warn {{ background:#2b1f0f; border-color:var(--accent); color:var(--accent); }}
  .tip-pill {{ background:#0d1626; border-left:3px solid var(--accent2); border-radius:8px; padding:9px 12px; font-size:13.5px; line-height:1.5; margin-top:8px; }}
  .result-msg {{
    margin-top:12px; padding:12px 14px; border-radius:11px; background:#0d1828; border:1px solid #284066;
    font-size:13.5px; line-height:1.6; color:#d1fae5; display:none;
  }}
  .result-msg.show {{ display:block; }}
  /* Fullscreen Teleprompter Modal */
  .fs-modal {{
    position:fixed; inset:0; z-index:99; background:#04060a; display:none; flex-direction:column;
  }}
  .fs-modal.open {{ display:flex; }}
  .fs-bar {{
    padding:14px 24px; background:#0f172a; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;
  }}
  .fs-stage {{ flex:1; position:relative; overflow:hidden; display:flex; justify-content:center; padding:40px 8%; }}
  .fs-stage.mirrored {{ transform:scaleX(-1); }}
  .fs-eyeline {{ position:absolute; left:0; right:0; top:32%; height:3px; background:rgba(255,170,0,.45); pointer-events:none; }}
  .fs-text {{ max-width:900px; text-align:center; font-size:44px; font-weight:800; line-height:1.65; color:#fff; will-change:transform; }}

  /* Shared & Pro Mode styles */
  .hidden {{ display:none !important; }}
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
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:12px; margin-top:12px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:11px; padding:12px; transition:.15s; }}
  .look-card {{ cursor:pointer; }} .look-card:hover {{ border-color:var(--accent); transform:translateY(-1px); }}
  .scene-card {{ cursor:pointer; }} .scene-card:hover, .scene-card.selected {{ border-color:var(--accent); background:#172033; }}
  .row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }}
  .row-left {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; }}
  .tag {{ background:#1e293b; color:var(--accent); border:1px solid #334155; border-radius:999px; padding:3px 10px; font-size:11.5px; font-weight:700; }}
  .tag-ok {{ color:var(--green); border-color:#166534; }}
  .muted {{ color:var(--muted); font-size:13px; line-height:1.5; }}
  .meta {{ font-size:11.5px; color:var(--accent2); margin-top:6px; }}
  textarea, select, input[type=text], input[type=number] {{
    background:var(--card); color:var(--text); border:1px solid var(--border); border-radius:10px; padding:10px 12px; font-size:14px;
  }}
  textarea {{ width:100%; min-height:105px; font-family:inherit; }}
  button {{
    background:var(--accent); color:#111; border:0; border-radius:9px; padding:8px 14px; font-weight:700; font-size:13px; cursor:pointer;
  }}
  button.sec {{ background:#1e293b; color:var(--text); border:1px solid var(--border); }}
  button.sec:hover {{ border-color:var(--accent2); }}
  pre {{
    background:#070a10; border:1px solid var(--border); border-radius:10px; padding:12px; font-size:12px; color:#86efac;
    overflow:auto; max-height:240px; margin:10px 0 0;
  }}
  img.preview {{ width:100%; border-radius:10px; border:1px solid var(--border); background:#070a10; display:block; }}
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
    <span class="brand-pill">v4.1 稳定自用版</span>
    <div>
      <h1>索尼 ZV-E10 傻瓜创作助手 <span style="font-size:12px;color:var(--muted);font-weight:500;">(ZVE10-CreatorOS v4.1 · 零刷机 · 一代/二代全兼容)</span></h1>
      <div class="muted" id="subTitle">全部功能一站傻瓜集成 · 装卡/导卡/验真/体检/连拍/MFNR/景深/HDR/双曝/延时去闪烁/EXIF边框/按键映射/健康守护/手机直连</div>
    </div>
  </div>
  <div class="row-left">
    <div class="mode-switch">
      <button class="mode-btn active" id="btnModeEasy" onclick="switchMode('easy')">⚡ 傻瓜模式（推荐）</button>
      <button class="mode-btn" id="btnModePro" onclick="switchMode('pro')">🔧 专业工坊（6大工具）</button>
    </div>
    <button class="sec" onclick="refreshEasyStatus()">🔄 刷新 SD 卡</button>
  </div>
</div>

<!-- ====================================================================== -->
<!-- EASY MODE (DEFAULT FOOLPROOF LANDING SCREEN)                           -->
<!-- ====================================================================== -->
<div class="wrap" id="easyView">
  <div class="status-banner" id="easyBanner">
    <div>
      <div style="font-weight:800; font-size:15px;"><span class="status-dot" id="easyDot"></span><span id="easyBadge">正在自动检测 SD 卡与相机...</span></div>
      <div class="muted" id="easyHeadline" style="margin-top:4px;">全程只读检测相机、自动备份 SD 卡旧配置，绝不触碰你拍的照片与视频。</div>
    </div>
    <div class="row-left">
      <a href="/mobile" target="_blank"><button class="sec">📱 手机免装直连</button></a>
      <button class="sec" onclick="openFsPrompter()">📺 全屏大字提词排练</button>
      <button class="sec" onclick="downloadCheatCard()">📱 存手机抄作业卡</button>
    </div>
  </div>

  <!-- EASY CARD 1: 3-STEP 1-CLICK CAMERA PACK INSTALLER -->
  <div class="easy-section">
    <div class="easy-title">
      <h2><span class="step-num">1</span> 今天打算拍什么？点一下自动配齐全部方案</h2>
      <span class="tag tag-ok">全自动 · 不用懂任何专业参数</span>
    </div>
    <div class="goal-grid" id="easyGoalGrid"></div>

    <div style="margin-top:20px;">
      <div class="easy-title" style="margin-bottom:8px;">
        <h2><span class="step-num">2</span> 贴入你的口播词（可跳过，填了就自动上翻转屏 + 出剪映字幕）</h2>
        <div class="row-left">
          <span class="tag" id="easyDurTag">预计约 15 秒</span>
          <button class="sec" onclick="fillGoalScript()">✨ 填入本场景示例台词</button>
          <button class="sec" onclick="openFsPrompter()">📺 全屏排练一遍</button>
        </div>
      </div>
      <textarea id="easyScript" oninput="updateEasyDuration()" placeholder="直接粘贴口播稿，用 --- 分段；不拍口播可以直接跳过第 2 步！"></textarea>
    </div>

    <div style="margin-top:20px;">
      <div class="easy-title" style="margin-bottom:10px;">
        <h2><span class="step-num">3</span> 一键装进相机 SD 卡（或直接下载 ZIP 全家桶）</h2>
        <span class="muted">自动备份旧配置到 .zve10_creator_backup/ · 绝不删你任何照片视频</span>
      </div>
      <div class="row-left">
        <input type="text" id="easySdDrive" placeholder="自动识别 SD 卡盘符（如 G:\\）" style="width:240px;" />
        <button class="big-btn" onclick="easyQuickInstall()">🚀 一键装进 SD 卡</button>
        <button class="big-btn blue" onclick="easyDownloadZip()">📦 没插卡？下载完整装机 ZIP</button>
        <button class="sec" onclick="easyDownloadSrt()">⬇ 只要剪映字幕 (.srt)</button>
        <a href="/api/download/zplook"><button class="sec">⬇ 只要 20 款直出胶片 (.zplook)</button></a>
      </div>
      <div class="result-msg" id="easyInstallMsg"></div>
    </div>
  </div>

  <!-- EASY CARD 2: SONY ZV-E10 COPY-SETTINGS CHEAT SHEET -->
  <div class="easy-section">
    <div class="easy-title">
      <h2>📋 相机菜单怎么设？照着这份「抄作业卡」拧就行</h2>
      <button class="big-btn green" style="padding:10px 18px; font-size:14px;" onclick="downloadCheatCard()">📱 一键存成手机图片（出门随手看）</button>
    </div>
    <div id="easyCheatArea"></div>
  </div>

  <!-- EASY CARD 3: AUTO-PILOT PHOTO DOCTOR & TOP-3 VISUAL LOOK PICKER -->
  <div class="easy-section">
    <div class="easy-title">
      <h2>🩺 拍完废片体检 &amp; 自动挑出最搭的 3 款胶片色（所见即所得）</h2>
      <div class="row-left">
        <button class="sec" onclick="runPhotoDoctor('portrait')">☕ 试试口播样片</button>
        <button class="sec" onclick="runPhotoDoctor('street')">🌇 试试扫街样片</button>
        <label style="background:#1e293b; border:1px solid var(--accent2); color:var(--text); padding:7px 14px; border-radius:9px; cursor:pointer; font-size:13px; font-weight:700;">
          📷 上传我拍的照片体检
          <input type="file" id="easyPhotoIn" accept="image/*" style="display:none;" onchange="onEasyPhotoUpload()" />
        </label>
      </div>
    </div>
    <div id="easyDoctorSummary" class="row" style="margin-bottom:8px;"></div>
    <div id="easyDoctorTips"></div>
    <div class="doc-grid" id="easyDoctorGrid"></div>
  </div>

  <!-- EASY CARD 4: SAFE READ-ONLY SONY SD MEDIA ORGANIZER -->
  <div class="easy-section">
    <div class="easy-title">
      <h2>🗂️ 一键安全导卡整理（自动从 8 层深目录按日期归类 4K 视频 / JPG / RAW）</h2>
      <span class="tag tag-ok">严格只读复制 · 绝不删除 SD 卡原片 · 自动保留 M01.XML 陀螺仪数据</span>
    </div>
    <p class="muted" style="margin-top:0;">告别每次插卡去 <code>PRIVATE/M4ROOT/CLIP</code> 和 <code>DCIM</code> 翻半天！自动按拍摄日期整理为 <code>2026-12-27/视频_MP4</code>、<code>照片_JPG</code>、<code>照片_RAW</code>。</p>
    <div class="row-left">
      <input type="text" id="orgSdDrive" placeholder="SD 卡盘符（如 G:\\）" style="width:200px;" />
      <input type="text" id="orgDestDir" placeholder="整理复制到电脑哪个文件夹" style="flex:1; min-width:260px;" />
      <button class="sec" onclick="runMediaOrganize(true)">👀 1. 先扫描卡里有什么</button>
      <button class="big-btn green" style="padding:10px 18px; font-size:14px;" onclick="runMediaOrganize(false)">📥 2. 一键安全复制到电脑</button>
      <button class="sec" onclick="runBackupVerify()">🛡️ 3. 格式化前 SHA-256 验真</button>
    </div>
    <div class="result-msg" id="orgOutMsg"></div>
  </div>

  <!-- EASY CARD 4B: FOOLPROOF SAFE BATCH DELETE & SD RECYCLE BIN -->
  <div class="easy-section" style="border-color:#5b3a1e;">
    <div class="easy-title">
      <h2>🗑️ 一键傻瓜批量删废片 &amp; 卡内后悔药回收站（孤儿 RAW · &lt;3秒 NG 短片 · 糊片黑片 · 已备份旧片）</h2>
      <span class="tag tag-ok">默认进 .zve10_trash 回收站 · 一键撤销原位恢复 · 自动连带 RAW / M01.XML</span>
    </div>
    <p class="muted" style="margin-top:0;">专治索尼微单痛点：机内删了 JPG 却留一堆 25MB 孤儿 <code>.ARW</code>、误触录了 1–2 秒 NG 短片、忘摘镜头盖黑片/失焦糊片，或已备份验真过的旧素材——<strong>一键智能勾选 → 先移入卡内安全回收站（随时后悔恢复） → 确认无误再清空释放 4K 空间</strong>！</p>
    <div class="row-left" style="margin-bottom:10px;">
      <input type="text" id="bdSdDrive" placeholder="SD 卡盘符（如 G:\\，留空自动同步上方）" style="width:230px;" />
      <input type="text" id="bdBackupDir" placeholder="可选：电脑已备份目录（用于 SHA-256 验真勾选已备份旧片）" style="flex:1; min-width:250px;" />
      <label class="muted">NG短片&lt;<input type="number" id="bdMinClipSec" value="3.0" min="0.5" max="30" step="0.5" style="width:62px;" />秒</label>
      <label class="muted"><input type="checkbox" id="bdPairRaw" checked onchange="runBatchScan(curBdRules)" /> 连带配对 .ARW</label>
      <label class="muted"><input type="checkbox" id="bdPairXml" checked onchange="runBatchScan(curBdRules)" /> 连带 M01.XML/缩略图</label>
    </div>
    <div class="row-left" style="margin-bottom:10px;">
      <button class="sec" onclick="runBatchScan([])">🔍 扫描全卡自选</button>
      <button onclick="runBatchScan(['orphan_raw'])">🧩 一键勾孤儿 RAW</button>
      <button onclick="runBatchScan(['short_ng_clips'])">🎬 一键勾 &lt;3秒 NG 短片</button>
      <button onclick="runBatchScan(['bad_quality_photos'])">🌑 一键勾糊片/黑片/死白</button>
      <button class="sec" onclick="runBatchScan(['zero_or_corrupt'])">⚠️ 一键勾 0字节坏文件</button>
      <button class="sec" onclick="runBatchScan(['backed_up_verified'])">✅ 一键勾已备份验真旧片</button>
      <button onclick="runBatchScan(['orphan_raw','short_ng_clips','bad_quality_photos','zero_or_corrupt'])" style="background:#f59e0b; color:#111;">✨ 一键全勾 4 类常见废片</button>
    </div>
    <div id="bdToolbar" class="row" style="display:none; margin-bottom:8px; background:#0a101c; border:1px solid var(--border); border-radius:10px; padding:8px 12px;">
      <div class="row-left">
        <button class="sec" style="padding:5px 10px; font-size:12px;" onclick="toggleBatchSelect('all')">☑️ 全选当前筛选</button>
        <button class="sec" style="padding:5px 10px; font-size:12px;" onclick="toggleBatchSelect('invert')">🔁 反选</button>
        <button class="sec" style="padding:5px 10px; font-size:12px;" onclick="toggleBatchSelect('none')">⬜ 清空勾选</button>
        <select id="bdDateFilter" onchange="renderBatchList()" style="width:auto; padding:5px 8px; font-size:12px;">
          <option value="">📅 全部日期</option>
        </select>
        <select id="bdKindFilter" onchange="renderBatchList()" style="width:auto; padding:5px 8px; font-size:12px;">
          <option value="">🗂️ 全部类型</option>
          <option value="photo_jpg">📷 照片 JPG</option>
          <option value="photo_raw">🎞️ 照片 RAW (.ARW)</option>
          <option value="video">🎬 视频 MP4</option>
          <option value="sidecar">📄 孤儿旁挂 XML</option>
        </select>
      </div>
      <div id="bdSummaryBadge" style="font-size:13px; font-weight:800; color:var(--accent);">尚未勾选文件</div>
    </div>
    <div id="bdItemList" style="display:none; max-height:290px; overflow-y:auto; background:#080d17; border:1px solid var(--border); border-radius:10px; padding:8px; margin-bottom:10px;"></div>
    <div class="row" style="gap:8px; flex-wrap:wrap;">
      <div class="row-left">
        <button class="sec" onclick="runBatchExecute('trash', true)">👀 1. 预演清理清单（不改文件）</button>
        <button class="big-btn green" id="bdMoveTrashBtn" style="padding:10px 18px; font-size:14px;" onclick="runBatchExecute('trash', false)">🛡️ 2. 安全移入卡内回收站（可一键后悔恢复）</button>
        <button class="sec" id="bdPermDeleteBtn" style="border-color:#7f1d1d; color:#fca5a5;" onclick="runBatchExecute('permanent', false)">⚡ 直接永久删除</button>
      </div>
      <div class="row-left" id="bdTrashControlBar">
        <select id="bdTrashBatchSel" style="width:auto; min-width:170px; font-size:12.5px;">
          <option value="latest">最近一次回收站批次</option>
        </select>
        <button class="sec" id="bdUndoBtn" onclick="runBatchRestore()">↩️ 一键撤销恢复</button>
        <button class="sec" id="bdEmptyTrashBtn" style="border-color:#991b1b; color:#fecaca;" onclick="runEmptySdTrash()">🔥 清空回收站释放空间</button>
      </div>
    </div>
    <div class="result-msg" id="bdOutMsg"></div>
  </div>

  <!-- EASY CARD 5: SAFE ROADMAP WORKSHOP v3.0 (ZERO-BRICK · GEN 1 & ZV-E10 II) -->
  <div class="easy-section" style="border-color:#2a4563;">
    <div class="easy-title">
      <h2>🛡️ 安全增强路线工坊 v3.0（零刷机风险 · ZV-E10 一代 / 二代全通用）</h2>
      <span class="tag tag-ok">不写相机闪存 · 严格只读原片 · 零保修风险</span>
    </div>
    <div class="two-eq">
      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>⚡ 超级连拍智能挑片 · 多帧降噪 MFNR · 景深合成</strong>
          <span class="tag">3 合 1 多帧引擎</span>
        </div>
        <p class="muted" style="margin:0 0 10px;">直接选 2–8 张连拍图（或不上传直接用内置实景序列试跑），自动锁出最锐主图、夜景多帧降噪或前后全景深融合。</p>
        <div class="row-left" style="margin-bottom:10px;">
          <input type="file" id="burstFilesIn" accept="image/*" multiple style="max-width:210px;" />
          <button onclick="runRoadmapBurst('cull')">🏆 智能挑最锐主图</button>
          <button class="sec" onclick="runRoadmapBurst('mfnr')">🌙 多帧降噪 MFNR</button>
          <button class="sec" onclick="runRoadmapBurst('focus')">🔬 景深合成 Focus</button>
          <button class="sec" onclick="runRoadmapBurst('hdr')">🌅 包围曝光 HDR</button>
        </div>
        <div id="burstMetaMsg" class="muted" style="margin-bottom:8px;">点击任一按钮即可实时生成结果（不改任何原片）。</div>
        <div class="row-left" style="margin-bottom:8px;">
          <button class="sec" id="burstDownloadBtn" style="display:none;" onclick="downloadDataUrl('burstPreviewImg', curBurstFilename)">⬇ 一键保存成品图</button>
        </div>
        <img id="burstPreviewImg" class="preview" style="display:none;" alt="Safe Roadmap Multi-Frame Output" />
      </div>

      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>🎭 无损双重曝光（7 种混合模式 × 4 种画幅）</strong>
          <span class="tag">原片零改动</span>
        </div>
        <div class="row-left" style="margin-bottom:8px;">
          <select id="deMode">
            <option value="screen">滤色 Screen（人像+夜景经典）</option>
            <option value="lighten">变亮 Lighten</option>
            <option value="multiply">正片叠底 Multiply</option>
            <option value="overlay">叠加 Overlay</option>
            <option value="average">柔和平均 Average</option>
            <option value="add">相加 Add</option>
            <option value="soft_light">柔光 Soft Light</option>
          </select>
          <select id="deAspect">
            <option value="3:2">3:2 相机原画幅</option>
            <option value="16:9">16:9 电影宽屏</option>
            <option value="4:3">4:3 小红书横版</option>
            <option value="1:1">1:1 复古方画幅</option>
          </select>
          <label class="muted">混合度 <input type="range" id="deAlpha" min="0.2" max="0.9" step="0.05" value="0.55" style="width:90px;" /></label>
          <button onclick="runDoubleExposure()">✨ 立即合成</button>
        </div>
        <div class="row-left" style="margin-bottom:8px;">
          <label class="muted">底图A <input type="file" id="deFileA" accept="image/*" style="max-width:170px;" /></label>
          <label class="muted">叠图B <input type="file" id="deFileB" accept="image/*" style="max-width:170px;" /></label>
          <button class="sec" id="deDownloadBtn" style="display:none;" onclick="downloadDataUrl('dePreviewImg', 'ZVE10_double_exposure.png')">⬇ 保存双曝成品</button>
        </div>
        <img id="dePreviewImg" class="preview" style="display:none;" alt="Double Exposure Output" />
      </div>
    </div>

    <div class="two-eq" style="margin-top:14px;">
      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>📊 实时直方图 + 电子水平仪同屏 HUD 监看</strong>
          <div class="row-left">
            <button class="sec" onclick="runDualHudPreview()">生成同屏 HUD 预览</button>
            <button class="sec" id="dualHudDownloadBtn" style="display:none;" onclick="downloadDataUrl('dualHudImg', 'ZVE10_dual_hud.png')">⬇ 保存</button>
          </div>
        </div>
        <div id="dualHudMeta" class="muted" style="margin-bottom:8px;">打破机内 DISP 二选一限制，左下 32 柱亮度直方图 + 右下电子水平倾角同屏显示。</div>
        <img id="dualHudImg" class="preview" style="display:none;" alt="Dual HUD Preview" />
      </div>

      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>📱 手机免装 App 局域网直连相册 (/mobile)</strong>
          <a href="/mobile" target="_blank"><button>打开手机端页面</button></a>
        </div>
        <p class="muted" id="mobileLanInfo" style="margin:0 0 8px;">正在获取局域网地址...</p>
        <div class="tip-pill" style="margin-top:0;">
          🛡️ <strong>为什么选择零刷机安全架构？</strong> 全程不进入相机工程模式、不写入机身闪存，规避变砖与失去官方保修风险，同时兼容 <strong>Sony ZV-E10（一代）</strong>与 <strong>ZV-E10 II（二代）</strong>。
        </div>
      </div>
    </div>
  </div>

  <!-- EASY CARD 6: ALL-IN-ONE PERSONAL SUITE v4.0 (TIMELAPSE · EXIF FRAME · BUTTON MAP · GUARDIAN) -->
  <div class="easy-section" style="border-color:#1e4d3b;">
    <div class="easy-title">
      <h2>🧰 个人全能自用中心 v4.0（延时去闪烁 · EXIF 拍立得边框 · 按键/MR1-3 映射 · 4K 剪辑索引 · SD 健康守护）</h2>
      <span class="tag tag-ok">全量能力一站整合 · 稳定 · 安全 · 傻瓜自用</span>
    </div>

    <div class="two-eq">
      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>⏱️ 延时摄影间隔计算 &amp; 自动去闪烁合成</strong>
          <span class="tag">零依赖离线合成</span>
        </div>
        <div class="row-left" style="margin-bottom:8px;">
          <label class="muted">成片秒数 <input type="number" id="tlTargetSec" value="10" min="2" max="120" style="width:68px;" /></label>
          <label class="muted">帧率 <input type="number" id="tlFps" value="24" min="6" max="60" style="width:64px;" /></label>
          <label class="muted">拍摄分钟 <input type="number" id="tlShootMin" value="30" min="1" max="600" style="width:72px;" /></label>
          <button class="sec" onclick="runTimelapsePlan()">📐 算机身参数</button>
          <button onclick="runTimelapseDemo()">🎬 去闪烁合成试跑</button>
        </div>
        <div id="tlOutMsg" class="muted" style="margin-bottom:8px;">算好间隔秒数与张数直接填进 ZV-E10「间隔拍摄功能」；拍完选连拍序列即可自动去闪烁出动图。</div>
        <div class="row-left" style="margin-bottom:8px;">
          <button class="sec" id="tlDownloadBtn" style="display:none;" onclick="downloadDataUrl('tlPreviewImg', 'ZVE10_timelapse_deflicker.gif')">⬇ 保存去闪烁延时 GIF</button>
        </div>
        <img id="tlPreviewImg" class="preview" style="display:none;" alt="Deflickered Timelapse Output" />
      </div>

      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>🖼️ 一键 EXIF 电影 / 拍立得画廊边框直出</strong>
          <span class="tag">自动读索尼 EXIF</span>
        </div>
        <div class="row-left" style="margin-bottom:8px;">
          <select id="exifStyle">
            <option value="gallery_white">纯净画廊白边 (Gallery White)</option>
            <option value="cinema_dark">暗黑电影宽幅 (Cinema Dark)</option>
            <option value="polaroid_film">复古暖纸拍立得 (Polaroid Film)</option>
          </select>
          <input type="text" id="exifCaption" placeholder="可选标题（留空用机身型号）" style="flex:1; min-width:150px;" />
          <button onclick="runExifFrame()">✨ 一键加框</button>
        </div>
        <div id="exifOutMsg" class="muted" style="margin-bottom:8px;">自动读取机身、光圈、快门、ISO、焦段并无损生成分享成品图（使用上方已选样片或你上传的照片）。</div>
        <div class="row-left" style="margin-bottom:8px;">
          <button class="sec" id="exifDownloadBtn" style="display:none;" onclick="downloadDataUrl('exifPreviewImg', 'ZVE10_exif_frame.png')">⬇ 一键保存 EXIF 边框图</button>
        </div>
        <img id="exifPreviewImg" class="preview" style="display:none;" alt="EXIF Gallery Frame Output" />
      </div>
    </div>

    <div class="two-eq" style="margin-top:14px;">
      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>🎮 机身自定义键 &amp; MR1/2/3 傻瓜布局卡（设一次用一辈子）</strong>
          <select id="btnProfileSel" style="width:auto;">
            <option value="all_round_creator">全能自用（拍照+Vlog）</option>
            <option value="street_photo_fast">极速扫街盲操</option>
          </select>
          <button onclick="downloadButtonMapCard()">📱 存按键映射卡</button>
        </div>
        <div class="muted" style="margin-bottom:8px;">把 C1、垃圾桶键、Fn 6 格和 MR1/MR2/MR3 一次配好，以后出门完全不用再翻索尼多层菜单。</div>
        <div style="background:#0a101c; border:1px solid var(--border); border-radius:10px; padding:10px; font-size:13px; line-height:1.7;">
          <div class="row" style="margin-bottom:4px;">
            <strong>✅ 出门开拍前 60 秒防呆清单（自动记住勾选）：</strong>
            <button class="sec" style="padding:3px 9px; font-size:11px;" onclick="resetPreShootChecklist()">↺ 重置勾选</button>
          </div>
          <label><input type="checkbox" class="pf-chk" data-key="bat" onchange="savePreShootChecklist()" /> 电池满电 + 备电/充电宝</label> &nbsp;
          <label><input type="checkbox" class="pf-chk" data-key="sd" onchange="savePreShootChecklist()" /> SD 卡已插牢且空间够用</label> &nbsp;
          <label><input type="checkbox" class="pf-chk" data-key="shutter" onchange="savePreShootChecklist()" /> 180° 快门（30p→1/60s）</label><br/>
          <label><input type="checkbox" class="pf-chk" data-key="af" onchange="savePreShootChecklist()" /> 人眼自动对焦开启 + 防风毛衣扣稳</label> &nbsp;
          <label><input type="checkbox" class="pf-chk" data-key="zebra" onchange="savePreShootChecklist()" /> 斑马纹 95+ 开启防高光炸白</label>
        </div>
      </div>

      <div class="card">
        <div class="row" style="margin-bottom:8px;">
          <strong>🛡️ SD 卡健康守护 · 剩余 4K 时长 · 安全回滚 · 4K 剪辑索引</strong>
        </div>
        <div class="row-left" style="margin-bottom:8px;">
          <button onclick="runSdGuardian()">🩺 体检 SD 卡 &amp; 算剩余 4K 分钟</button>
          <button class="sec" onclick="runClipAudit()">🎬 扫描 4K 陀螺仪剪辑索引</button>
          <button class="sec" id="clipCsvDownloadBtn" style="display:none;" onclick="downloadClipAuditCsv()">⬇ 导出剪辑索引 CSV</button>
        </div>
        <div id="sdRollbackBar" class="row-left" style="display:none; margin-bottom:8px; background:#0a101c; border:1px solid var(--border); border-radius:10px; padding:8px;">
          <select id="sdBackupSel" style="flex:1; min-width:170px;"></select>
          <button class="sec" onclick="runSdRestore(true)">👀 预演回滚</button>
          <button onclick="runSdRestore(false)">♻️ 一键恢复旧配置</button>
        </div>
        <div id="guardianOutMsg" class="result-msg" style="margin-top:6px;"></div>
      </div>
    </div>
  </div>
</div>

<!-- FULLSCREEN TELEPROMPTER REHEARSAL MODAL -->
<div class="fs-modal" id="fsModal">
  <div class="fs-bar">
    <div class="row-left">
      <strong style="font-size:16px; color:var(--accent);">📺 全屏大字提词排练（按空格暂停/继续 · Esc 退出）</strong>
      <label class="muted">滚词速度 <input type="range" id="fsSpeed" min="0.5" max="4.0" step="0.2" value="1.5" /></label>
    </div>
    <div class="row-left">
      <button onclick="toggleFsPlay()" id="fsPlayBtn">▶ 开始滚词</button>
      <button class="sec" onclick="resetFsScroll()">↺ 回到开头</button>
      <button class="sec" onclick="document.getElementById('fsStage').classList.toggle('mirrored')">🪞 镜像翻转</button>
      <button class="sec" onclick="closeFsPrompter()">✕ 退出全屏</button>
    </div>
  </div>
  <div class="fs-stage" id="fsStage">
    <div class="fs-eyeline"></div>
    <div class="fs-text" id="fsText"></div>
  </div>
</div>

<!-- ====================================================================== -->
<!-- PRO STUDIO MODE (ALL 6 POWER-USER TABS FROM VISUAL STUDIO v3 INTACT)   -->
<!-- ====================================================================== -->
<div class="wrap hidden" id="proView">
  <div class="row" style="margin-bottom:14px;">
    <div class="muted">ZVE10-CreatorOS Visual Studio v3 · 专业 6 大工坊（全部底层参数、波形、二进制透视均已保留）</div>
    <div class="row-left">
      <a href="/api/download/zplook"><button>⬇ CREATOR_PRO_20.zplook</button></a>
      <a href="/api/download/safezones"><button class="sec">⬇ SAFEZONES.zppose</button></a>
      <button class="sec" onclick="toggleLang()" id="langBtn">EN / 中文</button>
    </div>
  </div>

  <div class="tabs">
    <button class="tab active" onclick="openTab('tab1', this)">🎬 1. 场景向导 &amp; 硬件自检</button>
    <button class="tab" onclick="openTab('tab2', this)">🎨 2. 20款调色 &amp; 自定义Look</button>
    <button class="tab" onclick="openTab('tab3', this)">📜 3. 提词器 + SRT + 排练</button>
    <button class="tab" onclick="openTab('tab4', this)">📐 4. 构图线稿 .zppose</button>
    <button class="tab" onclick="openTab('tab5', this)">🔬 5. 二进制透视 &amp; M01.XML</button>
    <button class="tab" onclick="openTab('tab6', this)">📖 6. ZV-E10 PP &amp; 180°快门</button>
  </div>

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
            <strong>🎙️ 浏览器实时提词排练</strong>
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
const GOALS = {goals_json};
const SCENES = {scenes_json};
let curGoalIdx = 0;
let curEasySample = 'portrait';
let curEasyPhotoB64 = null;
let curBurstFilename = 'ZVE10_burst_result.png';
let curClipAuditCsv = '';
let fsTimer = null;
let fsY = 180;

const LS_PREFIX = 'zve10_creator_v4_';
function lsGet(k, fallback = '') {{
  try {{ const v = localStorage.getItem(LS_PREFIX + k); return v !== null ? v : fallback; }}
  catch (e) {{ return fallback; }}
}}
function lsSet(k, v) {{
  try {{ localStorage.setItem(LS_PREFIX + k, String(v)); }} catch (e) {{}}
}}
function downloadDataUrl(imgId, filename) {{
  const el = document.getElementById(imgId);
  if (!el || !el.src) return;
  const a = document.createElement('a');
  a.href = el.src;
  a.download = filename;
  a.click();
}}
function savePreShootChecklist() {{
  const state = {{}};
  document.querySelectorAll('.pf-chk').forEach(cb => {{
    state[cb.dataset.key || cb.id] = cb.checked;
  }});
  lsSet('checklist', JSON.stringify(state));
}}
function loadPreShootChecklist() {{
  try {{
    const state = JSON.parse(lsGet('checklist', '{{}}'));
    document.querySelectorAll('.pf-chk').forEach(cb => {{
      const key = cb.dataset.key || cb.id;
      if (key in state) cb.checked = !!state[key];
    }});
  }} catch (e) {{}}
}}
function resetPreShootChecklist() {{
  document.querySelectorAll('.pf-chk').forEach(cb => {{ cb.checked = false; }});
  savePreShootChecklist();
}}

let curLang = 'zh';
let curSample = 'portrait';
let curPhotoB64 = null;
let curViewMode = 'graded';
let curCustomMode = false;
let curPoseSample = 'portrait';
let curPoseB64 = null;
let rehTimer = null;
let rehY = 120;

function switchMode(mode) {{
  const isEasy = mode !== 'pro';
  document.getElementById('easyView').classList.toggle('hidden', !isEasy);
  document.getElementById('proView').classList.toggle('hidden', isEasy);
  document.getElementById('btnModeEasy').classList.toggle('active', isEasy);
  document.getElementById('btnModePro').classList.toggle('active', !isEasy);
  if (!isEasy) {{
    checkUsb();
    renderLcd();
  }}
}}

/* =================== EASY MODE FUNCTIONS =================== */
function selectGoal(idx) {{
  curGoalIdx = idx;
  lsSet('goal_idx', idx);
  const g = GOALS[idx];
  document.getElementById('easyGoalGrid').innerHTML = GOALS.map((item, i) => `
    <div class="goal-card ${{i===idx?'selected':''}}" onclick="selectGoal(${{i}})">
      <div class="goal-icon">${{item.icon}}</div>
      <div class="goal-name">${{item.title_zh}}</div>
      <div class="goal-sub">${{item.subtitle_zh}}</div>
    </div>
  `).join('');
  if (!document.getElementById('easyScript').value.trim()) {{
    document.getElementById('easyScript').value = g.sample_script_zh;
    updateEasyDuration();
  }}
  renderEasyCheat(g);
}}

function fillGoalScript() {{
  document.getElementById('easyScript').value = GOALS[curGoalIdx].sample_script_zh;
  updateEasyDuration();
}}

function updateEasyDuration() {{
  const raw = document.getElementById('easyScript').value;
  lsSet('easy_script', raw);
  const txt = raw.trim();
  const units = txt.replace(/\\s+/g, '').length;
  const sec = Math.max(0, Math.round(units / 3.5));
  document.getElementById('easyDurTag').textContent = units ? `预计口播约 ${{sec}} 秒` : '已留空（跳过提词）';
}}

function renderEasyCheat(g) {{
  document.getElementById('easyCheatArea').innerHTML = `
    <div class="cheat-grid">
      <div>
        <div class="card" style="border-color:var(--accent); margin-bottom:12px;">
          <div style="font-size:15px; font-weight:800; color:var(--accent); margin-bottom:8px;">${{g.icon}} ${{g.title_zh}} · 核心三参数</div>
          <div style="font-size:14px; line-height:1.85;">
            <div>🎯 <strong>拨盘模式：</strong>${{g.dial_mode_zh}}</div>
            <div>🎬 <strong>画质规格：</strong><span style="color:var(--green);">${{g.video_format_zh}}</span></div>
            <div>⚙️ <strong>曝光参考：</strong><span style="color:var(--accent2);">${{g.shutter_aperture_iso_zh}}</span></div>
          </div>
        </div>
        <div class="pitfall-box">
          <div style="font-weight:800; color:#fca5a5; margin-bottom:4px;">⚠️ 新手防踩坑提醒</div>
          <ul style="margin:0; padding-left:18px;">
            ${{g.pitfalls_zh.map(p => `<li>${{p}}</li>`).join('')}}
          </ul>
        </div>
      </div>
      <div>
        <div style="font-weight:800; color:var(--accent2); margin-bottom:8px; font-size:15px;">📖 索尼 ZV-E10 中文菜单照抄步骤</div>
        <ul class="step-list">
          ${{g.menu_steps_zh.map(s => `<li>${{s}}</li>`).join('')}}
        </ul>
      </div>
    </div>
  `;
}}

async function refreshEasyStatus() {{
  const r = await fetch('/api/easy/status');
  const d = await r.json();
  const dot = document.getElementById('easyDot');
  dot.className = 'status-dot ' + (d.level || '');
  document.getElementById('easyBadge').textContent = d.badge;
  document.getElementById('easyHeadline').textContent = d.headline;
  if (d.sd_drive) {{
    document.getElementById('easySdDrive').value = d.sd_drive;
    document.getElementById('orgSdDrive').value = d.sd_drive;
    document.getElementById('sdDriveIn').value = d.sd_drive;
    const bdSd = document.getElementById('bdSdDrive');
    if (bdSd && !bdSd.value) bdSd.value = d.sd_drive;
  }}
  if (d.default_dest && !document.getElementById('orgDestDir').value) {{
    document.getElementById('orgDestDir').value = d.default_dest;
    const bdBk = document.getElementById('bdBackupDir');
    if (bdBk && !bdBk.value) bdBk.value = d.default_dest;
  }}
}}

async function easyQuickInstall() {{
  const sd_root = document.getElementById('easySdDrive').value.trim();
  const box = document.getElementById('easyInstallMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 还没检测到 SD 卡盘符哦！请先把 SD 卡插上读卡器后点右上角「刷新 SD 卡」，或者直接点旁边的 <strong>📦 下载完整装机 ZIP</strong>。';
    return;
  }}
  box.textContent = '⏳ 正在自动备份旧配置并安全写入 SD 卡（绝不触碰 DCIM / PRIVATE 原片）...';
  const r = await fetch('/api/easy/quick-install', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{
      sd_root,
      goal_id: GOALS[curGoalIdx].goal_id,
      script: document.getElementById('easyScript').value,
    }})
  }});
  const d = await r.json();
  if (d.ok) {{
    box.innerHTML = `✅ <strong>一键装机成功！</strong>已写入 <code>${{sd_root}}</code>（20款胶片配色 + 提词器 + 安全区 + 剪映字幕 + 手机抄作业卡），并通过全部 SHA-256 校验。<br/>旧配置已安全备份至：<code>${{d.backup_dir || '首次安装无需备份'}}</code>，你的照片/视频原片毫发无损！`;
  }} else {{
    box.innerHTML = `⚠️ 写入未完成：${{d.error || '请检查 SD 卡盘符是否正确且未开启写保护开关'}}`;
  }}
}}

async function easyDownloadZip() {{
  const g = GOALS[curGoalIdx];
  const r = await fetch('/api/easy/download-zip', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{goal_id: g.goal_id, script: document.getElementById('easyScript').value}})
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = `ZVE10_一键装机包_${{g.goal_id}}.zip`;
  a.click();
  const box = document.getElementById('easyInstallMsg');
  box.classList.add('show');
  box.innerHTML = '✅ <strong>完整装机 ZIP 已开始下载！</strong>解压后把里面的文件夹直接复制到 SD 卡根目录即可（包含 20 款胶片、提词器、安全区、剪映 .srt 字幕和手机抄作业卡）。';
}}

async function easyDownloadSrt() {{
  const text = document.getElementById('easyScript').value.trim() || GOALS[curGoalIdx].sample_script_zh;
  const r = await fetch('/api/download/prompter-srt', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{text, wpm: 210}})
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = '剪映字幕_ZVE10.srt';
  a.click();
}}

function downloadCheatCard() {{
  const g = GOALS[curGoalIdx];
  const a = document.createElement('a');
  a.href = `/api/easy/cheatcard.png?goal=${{encodeURIComponent(g.goal_id)}}`;
  a.download = `ZVE10_抄作业卡_${{g.goal_id}}.png`;
  a.click();
}}

async function runPhotoDoctor(sampleKey) {{
  if (sampleKey) {{ curEasySample = sampleKey; curEasyPhotoB64 = null; }}
  const r = await fetch('/api/easy/photo-doctor', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sample: curEasySample, image_b64: curEasyPhotoB64}})
  }});
  const d = await r.json();
  const warnCls = d.score < 80 ? 'warn' : '';
  document.getElementById('easyDoctorSummary').innerHTML = `
    <div class="row-left">
      <span class="score-pill ${{warnCls}}">曝光健康分：${{d.score}} / 100</span>
      <strong style="font-size:15px;">${{d.headline_zh}}</strong>
    </div>
  `;
  document.getElementById('easyDoctorTips').innerHTML = (d.tips_zh || []).map(t => `<div class="tip-pill">${{t}}</div>`).join('');
  let cardsHtml = `
    <div class="doc-card">
      <img src="data:image/jpeg;base64,${{d.original_jpg_b64}}" alt="Original" />
      <div class="doc-body">
        <strong>📷 你拍的原图</strong>
        <div class="muted">高光溢出 ${{d.metrics.clipped_highlight_pct}}% · 均值 ${{d.metrics.mean_ire}} IRE</div>
      </div>
    </div>
  `;
  for (const rec of (d.recommendations || [])) {{
    cardsHtml += `
      <div class="doc-card" style="border-color:#334155;">
        <img src="data:image/jpeg;base64,${{rec.preview_jpg_b64}}" alt="${{rec.name}}" />
        <div class="doc-body">
          <div class="row"><strong>✨ ${{rec.name}}</strong><span class="tag">${{rec.short_name}}</span></div>
          <div class="muted" style="flex:1;">${{rec.reason_zh}}</div>
          <div class="row-left" style="margin-top:6px;">
            <button style="padding:6px 10px; font-size:12px;" onclick="downloadGradedJpg('${{rec.look_id}}')">⬇ 存高清成品图</button>
            <button class="sec" style="padding:6px 10px; font-size:12px;" onclick="downloadSingleLook('${{rec.look_id}}','cube')">⬇ .cube</button>
          </div>
        </div>
      </div>
    `;
  }}
  document.getElementById('easyDoctorGrid').innerHTML = cardsHtml;
}}

async function onEasyPhotoUpload() {{
  const f = document.getElementById('easyPhotoIn').files[0];
  if (!f) return;
  curEasyPhotoB64 = arrayBufToB64(await f.arrayBuffer());
  runPhotoDoctor(null);
}}

async function downloadGradedJpg(lookId) {{
  const r = await fetch('/api/easy/export-graded-jpg', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sample: curEasySample, image_b64: curEasyPhotoB64, look_id: lookId}})
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = `ZVE10_直出成品_${{lookId}}.jpg`;
  a.click();
}}

async function downloadSingleLook(lookId, fmt) {{
  const r = await fetch('/api/easy/export-look', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{look_id: lookId, format: fmt}})
  }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
  a.download = `${{lookId}}.${{fmt}}`;
  a.click();
}}

async function runMediaOrganize(dryRun) {{
  const sd_root = document.getElementById('orgSdDrive').value.trim();
  const dest_root = document.getElementById('orgDestDir').value.trim();
  if (dest_root) lsSet('org_dest_dir', dest_root);
  const box = document.getElementById('orgOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先插好 SD 卡并点击右上角「刷新 SD 卡」（或直接输入 SD 卡盘符，如 <code>G:\\</code>）。';
    return;
  }}
  box.textContent = dryRun ? '⏳ 正在只读扫描 SD 卡 DCIM 与 PRIVATE/M4ROOT/CLIP...' : '⏳ 正在按日期安全复制素材到电脑（绝不删原卡）...';
  const r = await fetch('/api/easy/media-organize', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root, dest_root: dest_root || 'ZVE10_素材整理', dry_run: dryRun}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 扫描/整理失败：${{d.error || '请检查盘符路径'}}`;
    return;
  }}
  if (dryRun) {{
    box.innerHTML = `✅ <strong>扫描完成！</strong>在 <code>${{d.sd_root}}</code> 找到 <strong>${{d.total_files}}</strong> 个素材（🎬 视频 ${{d.videos}} 条 · 📷 JPG ${{d.photos_jpg}} 张 · 🎞️ RAW ${{d.photos_raw}} 张，共 <strong>${{d.total_mb}} MB</strong>）。<br/>将按拍摄日期安全复制到：<code>${{d.dest_root}}</code>（点击「2. 一键安全复制到电脑」开始）。`;
  }} else {{
    box.innerHTML = `🎉 <strong>导卡整理完成！</strong>新复制 <strong>${{d.copied_count}}</strong> 个文件，跳过已存在 <strong>${{d.skipped_existing_count}}</strong> 个文件，目标位置：<code>${{d.dest_root}}</code>。<br/>🛡️ ${{d.safety_note}}`;
  }}
}}

async function runBackupVerify() {{
  const sd_root = document.getElementById('orgSdDrive').value.trim();
  const dest_root = document.getElementById('orgDestDir').value.trim();
  const box = document.getElementById('orgOutMsg');
  box.classList.add('show');
  if (!sd_root || !dest_root) {{
    box.innerHTML = '💡 请先填写 SD 卡盘符与电脑备份文件夹，再执行格式化前 SHA-256 逐文件验真。';
    return;
  }}
  box.textContent = '⏳ 正在只读计算 SD 卡与电脑备份的 SHA-256 哈希值（绝不写入原卡）...';
  const r = await fetch('/api/roadmap/verify-backup', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root, dest_root}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 验真失败：${{d.error || '请检查路径'}}`;
    return;
  }}
  const icon = d.safe_to_format ? '✅' : '🛑';
  box.innerHTML = `${{icon}} <strong>${{d.verdict_zh}}</strong><br/>已校验通过：${{d.verified_ok}} / ${{d.total_sd_files}} · 缺失：${{(d.missing_files||[]).length}} · 不一致：${{(d.mismatched_files||[]).length}}`;
}}

let curBdItems = [];
let curBdSelected = new Set();
let curBdRules = [];

function _getBdSdRoot() {{
  return (
    document.getElementById('bdSdDrive').value.trim() ||
    document.getElementById('orgSdDrive').value.trim() ||
    document.getElementById('easySdDrive').value.trim()
  );
}}

function _getBdBackupDir() {{
  return (
    document.getElementById('bdBackupDir').value.trim() ||
    document.getElementById('orgDestDir').value.trim()
  );
}}

function _refreshBdTrashSelector(trash) {{
  const sel = document.getElementById('bdTrashBatchSel');
  if (!sel || !trash) return;
  const batches = trash.batches || [];
  if (!batches.length) {{
    sel.innerHTML = '<option value="latest">回收站当前为空 (0 MB)</option>';
    return;
  }}
  sel.innerHTML = batches.map(b =>
    `<option value="${{b.batch_id}}">批次 ${{b.batch_id}} (${{b.file_count}} 文件 · ${{b.total_mb}} MB)</option>`
  ).join('');
}}

async function runBatchScan(rules = []) {{
  curBdRules = rules || [];
  const sd_root = _getBdSdRoot();
  const box = document.getElementById('bdOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先插上 SD 卡或在输入框填写 SD 卡盘符（例如 <code>G:\\\\</code>）。';
    return;
  }}
  const backup_dir = curBdRules.includes('backed_up_verified') ? _getBdBackupDir() : '';
  if (curBdRules.includes('backed_up_verified') && !backup_dir) {{
    box.innerHTML = '💡 使用「一键勾已备份验真旧片」前，请先填写右侧「电脑已备份目录」路径，系统将逐个做 SHA-256 校验，未备份的文件绝不会勾选！';
    return;
  }}
  box.textContent = '⏳ 正在只读扫描 SD 卡素材、配对 RAW/M01.XML 并检测废片规则...';
  const r = await fetch('/api/personal/batch-delete/scan', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{
      sd_root,
      rules: curBdRules,
      min_clip_sec: parseFloat(document.getElementById('bdMinClipSec').value || '3.0'),
      backup_dir: backup_dir || null,
      include_paired_raw: document.getElementById('bdPairRaw').checked,
      include_video_sidecars: document.getElementById('bdPairXml').checked,
    }})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 扫描失败：${{d.error}}`;
    return;
  }}
  curBdItems = d.items || [];
  curBdSelected = new Set(curBdItems.filter(it => it.selected).map(it => it.rel_path));
  const dateSel = document.getElementById('bdDateFilter');
  const prevDate = dateSel.value;
  dateSel.innerHTML = '<option value="">📅 全部日期</option>' +
    (d.available_dates || []).map(dt => `<option value="${{dt}}">${{dt}}</option>`).join('');
  if ((d.available_dates || []).includes(prevDate)) dateSel.value = prevDate;
  document.getElementById('bdToolbar').style.display = 'flex';
  document.getElementById('bdItemList').style.display = 'block';
  _refreshBdTrashSelector(d.trash);
  renderBatchList();
  const rc = d.rule_counts || {{}};
  box.innerHTML = `🔍 <strong>只读扫描完成（共 ${{d.total_scanned_items}} 组素材）：</strong>孤儿RAW <strong>${{rc.orphan_raw||0}}</strong> · &lt;${{document.getElementById('bdMinClipSec').value}}s NG短片 <strong>${{rc.short_ng_clips||0}}</strong> · 糊片/黑片/死白 <strong>${{rc.bad_quality_photos||0}}</strong> · 0字节/残余 <strong>${{rc.zero_or_corrupt||0}}</strong>` +
    (d.trash && d.trash.batch_count ? ` · ♻️ 卡内回收站待清空：<strong>${{d.trash.total_files}} 个文件 (${{d.trash.total_mb}} MB)</strong>` : '');
}}

function _visibleBdItems() {{
  const df = document.getElementById('bdDateFilter').value;
  const kf = document.getElementById('bdKindFilter').value;
  return curBdItems.filter(it => (!df || it.date === df) && (!kf || it.kind === kf));
}}

function updateBatchSelectionBanner() {{
  const seen = new Set();
  let bytes = 0;
  let primary = 0;
  const byRel = new Map(curBdItems.map(it => [it.rel_path, it]));
  for (const rel of curBdSelected) {{
    const it = byRel.get(rel);
    if (!it) continue;
    primary += 1;
    if (!seen.has(it.rel_path)) {{
      seen.add(it.rel_path);
      bytes += it.size_bytes;
    }}
    for (const pr of (it.paired_rel_paths || [])) {{
      if (!seen.has(pr)) {{
        seen.add(pr);
        const pItem = byRel.get(pr);
        bytes += pItem ? pItem.size_bytes : 0;
      }}
    }}
    if ((it.paired_rel_paths || []).length && !byRel.has(it.paired_rel_paths[0])) {{
      bytes += it.paired_bytes || 0;
    }}
  }}
  const mb = (bytes / (1024 * 1024)).toFixed(2);
  const min4k = (bytes / ((100000000 / 8) * 60)).toFixed(2);
  document.getElementById('bdSummaryBadge').textContent = primary
    ? `已勾选 ${{primary}} 项 · 预计释放 ${{mb}} MB（+${{min4k}} 分钟 4K 100M）`
    : '当前未勾选任何文件';
}}

function onBdItemCheck(idx, checked) {{
  const it = curBdItems[idx];
  if (!it) return;
  if (checked) curBdSelected.add(it.rel_path);
  else curBdSelected.delete(it.rel_path);
  updateBatchSelectionBanner();
}}

function toggleBatchSelect(action) {{
  const vis = _visibleBdItems();
  if (action === 'all') vis.forEach(it => curBdSelected.add(it.rel_path));
  else if (action === 'none') vis.forEach(it => curBdSelected.delete(it.rel_path));
  else if (action === 'invert') {{
    vis.forEach(it => {{
      if (curBdSelected.has(it.rel_path)) curBdSelected.delete(it.rel_path);
      else curBdSelected.add(it.rel_path);
    }});
  }}
  renderBatchList();
}}

function renderBatchList() {{
  const box = document.getElementById('bdItemList');
  const sd_root = _getBdSdRoot();
  const vis = _visibleBdItems();
  updateBatchSelectionBanner();
  if (!vis.length) {{
    box.innerHTML = '<div class="muted" style="padding:10px;">当前筛选条件下暂无素材。</div>';
    return;
  }}
  box.innerHTML = vis.map(it => {{
    const idx = curBdItems.indexOf(it);
    const checked = curBdSelected.has(it.rel_path) ? 'checked' : '';
    const isWaste = (it.matched_rules || []).length > 0;
    const badgeColor = isWaste ? '#fbbf24' : '#94a3b8';
    const pairNote = (it.paired_rel_paths || []).length
      ? ` <span class="tag" style="font-size:11px;">+配对 ${{it.paired_rel_paths.map(p=>p.split('/').pop()).join(', ')}}</span>`
      : '';
    const durNote = it.duration_sec !== null && it.duration_sec !== undefined ? ` · ${{it.duration_sec}}s` : '';
    const thumbHtml = it.kind === 'photo_jpg' && sd_root
      ? `<img src="/api/mobile/file?root=${{encodeURIComponent(sd_root)}}&path=${{encodeURIComponent(it.rel_path)}}" style="width:46px;height:34px;object-fit:cover;border-radius:5px;border:1px solid var(--border);" loading="lazy" />`
      : `<div style="width:46px;height:34px;display:flex;align-items:center;justify-content:center;background:#111827;border-radius:5px;font-size:17px;">${{it.kind==='video'?'🎬':(it.kind==='photo_raw'?'🎞️':'📄')}}</div>`;
    return `<label style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:6px 8px;border-bottom:1px solid #162033;cursor:pointer;">
      <div style="display:flex;align-items:center;gap:10px;min-width:0;">
        <input type="checkbox" ${{checked}} onchange="onBdItemCheck(${{idx}}, this.checked)" />
        ${{thumbHtml}}
        <div style="min-width:0;">
          <div style="font-size:13px;font-weight:700;word-break:break-all;">${{it.name}}${{pairNote}}</div>
          <div class="muted" style="font-size:11.5px;">${{it.date || '未知日期'}} · ${{it.total_bundle_mb}} MB${{durNote}} · <span style="color:${{badgeColor}};">${{it.reason_zh}}</span></div>
        </div>
      </div>
      <code style="font-size:11px;color:#64748b;white-space:nowrap;">${{it.rel_path}}</code>
    </label>`;
  }}).join('');
}}

async function runBatchExecute(mode, dryRun) {{
  const sd_root = _getBdSdRoot();
  const box = document.getElementById('bdOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先填写或识别 SD 卡盘符。';
    return;
  }}
  if (!curBdItems.length) {{
    await runBatchScan(curBdRules);
  }}
  const selectedArr = Array.from(curBdSelected);
  if (!selectedArr.length) {{
    box.innerHTML = '💡 当前还没有勾选任何待清理文件（可点上方「一键勾孤儿 RAW / NG短片 / 糊片」或手动打勾）。';
    return;
  }}
  if (!dryRun && mode === 'permanent') {{
    if (!confirm(`确认直接永久删除这 ${{selectedArr.length}} 组已勾选素材（含配对文件）？\\n建议优先用左侧「安全移入卡内回收站」，支持随时后悔恢复！`)) return;
  }}
  const r = await fetch('/api/personal/batch-delete/execute', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{
      sd_root,
      rel_paths: selectedArr,
      include_paired_raw: document.getElementById('bdPairRaw').checked,
      include_video_sidecars: document.getElementById('bdPairXml').checked,
      mode,
      dry_run: dryRun,
    }})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 操作未完成：${{d.error}}`;
    return;
  }}
  _refreshBdTrashSelector(d.trash);
  const icon = dryRun ? '👀' : (mode === 'trash' ? '🛡️' : '⚡');
  if (!dryRun) {{
    await runBatchScan([]);
  }}
  box.innerHTML = `${{icon}} <strong>${{d.summary_zh}}</strong>`;
}}

async function runBatchRestore() {{
  const sd_root = _getBdSdRoot();
  const box = document.getElementById('bdOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先填写或识别 SD 卡盘符。';
    return;
  }}
  const batch_id = document.getElementById('bdTrashBatchSel').value || 'latest';
  const r = await fetch('/api/personal/batch-delete/restore', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{sd_root, batch_id, dry_run: false}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 恢复失败：${{d.error}}`;
    return;
  }}
  _refreshBdTrashSelector(d.trash);
  await runBatchScan([]);
  box.innerHTML = `↩️ <strong>${{d.summary_zh}}</strong>`;
}}

async function runEmptySdTrash() {{
  const sd_root = _getBdSdRoot();
  const box = document.getElementById('bdOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先填写或识别 SD 卡盘符。';
    return;
  }}
  if (!confirm('确认彻底清空 SD 卡回收站 (.zve10_trash) 中的全部废片并物理释放空间？（清空后不可撤销）')) return;
  const r = await fetch('/api/personal/batch-delete/empty-trash', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{sd_root, dry_run: false}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 清空回收站失败：${{d.error}}`;
    return;
  }}
  _refreshBdTrashSelector(d.trash);
  box.innerHTML = `🔥 <strong>${{d.summary_zh}}</strong>`;
}}

async function loadMobileInfo() {{
  try {{
    const r = await fetch('/api/mobile/info');
    const d = await r.json();
    const el = document.getElementById('mobileLanInfo');
    if (el) {{
      el.innerHTML = `手机连同一 Wi-Fi，浏览器直接访问：<code>${{d.mobile_url}}</code>（当前只读相册：<code>${{d.album_root}}</code>，点击即原图存相册）。`;
    }}
  }} catch (e) {{}}
}}

async function _readFilesAsB64(inputEl) {{
  const out = [];
  if (!inputEl || !inputEl.files) return out;
  for (const f of Array.from(inputEl.files).slice(0, 8)) {{
    out.push(arrayBufToB64(await f.arrayBuffer()));
  }}
  return out;
}}

async function runRoadmapBurst(op) {{
  const metaEl = document.getElementById('burstMetaMsg');
  const imgEl = document.getElementById('burstPreviewImg');
  const frames_b64 = await _readFilesAsB64(document.getElementById('burstFilesIn'));
  metaEl.textContent = '⏳ 正在本地纯只读计算多帧素材...';
  const epMap = {{cull:'/api/roadmap/burst-cull', mfnr:'/api/roadmap/mfnr', focus:'/api/roadmap/focus-stack', hdr:'/api/personal/hdr-merge'}};
  const r = await fetch(epMap[op] || '/api/roadmap/burst-cull', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sample: curEasySample, frames_b64}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    metaEl.textContent = '⚠️ 处理失败：' + (d.error || '请至少上传 2 张图片');
    return;
  }}
  if (op === 'cull') {{
    metaEl.innerHTML = `🏆 <strong>${{d.report.summary_zh}}</strong>`;
    imgEl.src = 'data:image/png;base64,' + d.sheet_png_b64;
    curBurstFilename = 'ZVE10_burst_cull_sheet.png';
  }} else if (op === 'mfnr') {{
    metaEl.innerHTML = `🌙 <strong>MFNR 多帧降噪完成！</strong>融合 ${{d.meta.frames_stacked}} 帧，高频噪点方差由 ${{d.meta.single_frame_noise_var}} 降至 ${{d.meta.stacked_noise_var}}（降噪 <strong>${{d.meta.noise_reduction_pct}}%</strong>）。`;
    imgEl.src = 'data:image/png;base64,' + d.result_png_b64;
    curBurstFilename = 'ZVE10_mfnr_denoise.png';
  }} else if (op === 'hdr') {{
    metaEl.innerHTML = `🌅 <strong>包围曝光 HDR 融合完成！</strong>融合 ${{d.meta.frames_fused}} 档曝光，高光溢出由 ${{d.meta.before_highlight_clip_pct}}% → ${{d.meta.after_highlight_clip_pct}}%，暗部死黑由 ${{d.meta.before_shadow_crush_pct}}% → ${{d.meta.after_shadow_crush_pct}}%。`;
    imgEl.src = 'data:image/png;base64,' + d.result_png_b64;
    curBurstFilename = 'ZVE10_hdr_fusion.png';
  }} else {{
    metaEl.innerHTML = `🔬 <strong>景深合成完成！</strong>融合 ${{d.meta.frames_fused}} 个焦点平面（各帧贡献占比：${{d.meta.frame_contributions_pct.join('% / ')}}%）。`;
    imgEl.src = 'data:image/png;base64,' + d.result_png_b64;
    curBurstFilename = 'ZVE10_focus_stack.png';
  }}
  imgEl.style.display = 'block';
  const dlBtn = document.getElementById('burstDownloadBtn');
  if (dlBtn) dlBtn.style.display = 'inline-block';
}}

async function runTimelapsePlan() {{
  const r = await fetch('/api/personal/timelapse-plan', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{
      target_video_sec: parseFloat(document.getElementById('tlTargetSec').value || '10'),
      fps: parseInt(document.getElementById('tlFps').value || '24', 10),
      shoot_duration_min: parseFloat(document.getElementById('tlShootMin').value || '30'),
    }})
  }});
  const d = await r.json();
  if (d.ok) {{
    document.getElementById('tlOutMsg').innerHTML =
      `📐 <strong>推荐间隔 ${{d.interval_seconds}} 秒 · 共拍 ${{d.total_shots}} 张 · 约占 ${{d.estimated_storage_gb}} GB</strong><br/>` +
      d.zve10_menu_steps_zh.join('<br/>');
  }}
}}

async function runTimelapseDemo() {{
  const msg = document.getElementById('tlOutMsg');
  const imgEl = document.getElementById('tlPreviewImg');
  const frames_b64 = await _readFilesAsB64(document.getElementById('burstFilesIn'));
  msg.textContent = '⏳ 正在执行滚动中值自动去闪烁并合成动图...';
  const r = await fetch('/api/personal/timelapse-compile', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sample: curEasySample, frames_b64, fps: 8, deflicker: true}})
  }});
  const d = await r.json();
  if (d.ok) {{
    msg.innerHTML = `🎬 <strong>延时去闪烁合成完成！</strong>共 ${{d.meta.frame_count}} 帧，亮度闪烁抖动由 ${{d.meta.flicker_before}} 降至 ${{d.meta.flicker_after}}（平顺提升 <strong>${{d.meta.flicker_reduction_pct}}%</strong>）。`;
    imgEl.src = 'data:image/gif;base64,' + d.gif_b64;
    imgEl.style.display = 'block';
    const dlBtn = document.getElementById('tlDownloadBtn');
    if (dlBtn) dlBtn.style.display = 'inline-block';
  }}
}}

async function runExifFrame() {{
  const r = await fetch('/api/personal/exif-frame', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{
      sample: curEasySample,
      image_b64: curEasyPhotoB64,
      style: document.getElementById('exifStyle').value,
      caption: document.getElementById('exifCaption').value,
    }})
  }});
  const d = await r.json();
  if (d.ok) {{
    document.getElementById('exifOutMsg').innerHTML = `🖼️ <strong>已生成 EXIF 边框成品图！</strong> 参数：<code>${{d.exif.model}} · ${{d.exif.shot_line}}</code>`;
    const imgEl = document.getElementById('exifPreviewImg');
    imgEl.src = 'data:image/png;base64,' + d.result_png_b64;
    imgEl.style.display = 'block';
    const dlBtn = document.getElementById('exifDownloadBtn');
    if (dlBtn) dlBtn.style.display = 'inline-block';
  }}
}}

function downloadButtonMapCard() {{
  const prof = document.getElementById('btnProfileSel').value;
  const a = document.createElement('a');
  a.href = `/api/personal/button-map.png?profile=${{encodeURIComponent(prof)}}`;
  a.download = `ZVE10_按键映射卡_${{prof}}.png`;
  a.click();
}}

async function runSdGuardian() {{
  const sd_root = document.getElementById('orgSdDrive').value.trim() || document.getElementById('easySdDrive').value.trim();
  const box = document.getElementById('guardianOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先插好 SD 卡并在上方识别盘符（或输入任意本地文件夹体验空间与备份体检）。';
    return;
  }}
  const r = await fetch('/api/personal/sd-health', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 体检失败：${{d.error}}`;
    return;
  }}
  const rem = d.remaining_minutes;
  const warnTxt = (d.warnings_zh || []).length ? '<br/>⚠️ ' + d.warnings_zh.join('<br/>⚠️ ') : '';
  const snaps = d.backup_snapshots || [];
  box.innerHTML = `🩺 <strong>${{d.verdict_zh}}</strong><br/>可用空间：${{d.free_gb}} GB / ${{d.total_gb}} GB · 预计可录：4K 100M 约 <strong>${{rem['4k_100mbps']}} 分钟</strong> / 1080p 约 <strong>${{rem['1080p_50mbps']}} 分钟</strong><br/>历史安全备份点：${{snaps.length}} 个 · 0字节坏文件：${{(d.zero_byte_files||[]).length}} 个${{warnTxt}}`;
  const rbBar = document.getElementById('sdRollbackBar');
  const sel = document.getElementById('sdBackupSel');
  if (rbBar && sel) {{
    if (snaps.length > 0) {{
      sel.innerHTML = snaps.map(s => `<option value="${{s.backup_name}}">${{s.backup_name}} (${{s.file_count}} 文件 · ${{s.size_kb}} KB)</option>`).join('');
      rbBar.style.display = 'flex';
    }} else {{
      rbBar.style.display = 'none';
    }}
  }}
}}

async function runSdRestore(dryRun) {{
  const sd_root = document.getElementById('orgSdDrive').value.trim() || document.getElementById('easySdDrive').value.trim();
  const sel = document.getElementById('sdBackupSel');
  const backup_name = sel ? sel.value : '';
  const box = document.getElementById('guardianOutMsg');
  box.classList.add('show');
  if (!sd_root || !backup_name) {{
    box.innerHTML = '💡 请先点击「体检 SD 卡」加载历史安全备份点。';
    return;
  }}
  const r = await fetch('/api/personal/sd-restore', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root, backup_name, dry_run: dryRun}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 回滚失败：${{d.error}}`;
    return;
  }}
  if (dryRun) {{
    box.innerHTML = `👀 <strong>回滚预演成功（未改动任何文件）：</strong>备份点 <code>${{d.backup_name}}</code> 将恢复 <strong>${{d.planned_count}}</strong> 个配置文件。<br/>🛡️ 严格隔离：DCIM / PRIVATE 照片视频原片零触碰。`;
  }} else {{
    box.innerHTML = `♻️ <strong>已安全回滚至 <code>${{d.backup_name}}</code>！</strong>共恢复 <strong>${{d.restored_count}}</strong> 个配置文件。<br/>🛡️ 严格隔离：DCIM / PRIVATE 照片视频原片毫发无损。`;
  }}
}}

async function runClipAudit() {{
  const sd_root = document.getElementById('orgSdDrive').value.trim() || document.getElementById('easySdDrive').value.trim();
  const box = document.getElementById('guardianOutMsg');
  box.classList.add('show');
  if (!sd_root) {{
    box.innerHTML = '💡 请先输入 SD 卡盘符或素材文件夹路径，即可扫描全部 4K MP4 与 M01.XML 陀螺仪防抖元数据。';
    return;
  }}
  const r = await fetch('/api/personal/clip-audit', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sd_root}})
  }});
  const d = await r.json();
  if (!d.ok) {{
    box.innerHTML = `⚠️ 扫描失败：${{d.error}}`;
    return;
  }}
  curClipAuditCsv = d.csv_index || '';
  const csvBtn = document.getElementById('clipCsvDownloadBtn');
  if (csvBtn) csvBtn.style.display = curClipAuditCsv ? 'inline-block' : 'none';
  box.innerHTML = `🎬 <strong>扫描完成！</strong>共找到 <strong>${{d.clip_count}}</strong> 条视频（总计 ${{d.total_mb}} MB），其中 <strong>${{d.gyro_xml_ready_count}}</strong> 条已匹配 <code>M01.XML</code> 陀螺仪/Gamma 旁挂元数据（严格只读，未改动任何原片）。`;
}}

function downloadClipAuditCsv() {{
  if (!curClipAuditCsv) return;
  const blob = new Blob(['\\uFEFF' + curClipAuditCsv], {{type: 'text/csv;charset=utf-8'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ZVE10_4K_clip_audit.csv';
  a.click();
}}

async function runDoubleExposure() {{
  const aArr = await _readFilesAsB64(document.getElementById('deFileA'));
  const bArr = await _readFilesAsB64(document.getElementById('deFileB'));
  const r = await fetch('/api/roadmap/double-exposure', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{
      image_a_b64: aArr[0] || null,
      image_b_b64: bArr[0] || null,
      blend_mode: document.getElementById('deMode').value,
      aspect: document.getElementById('deAspect').value,
      alpha: parseFloat(document.getElementById('deAlpha').value || '0.55'),
    }})
  }});
  const d = await r.json();
  if (d.ok && d.result_png_b64) {{
    const imgEl = document.getElementById('dePreviewImg');
    imgEl.src = 'data:image/png;base64,' + d.result_png_b64;
    imgEl.style.display = 'block';
    const dlBtn = document.getElementById('deDownloadBtn');
    if (dlBtn) dlBtn.style.display = 'inline-block';
  }}
}}

async function runDualHudPreview() {{
  const r = await fetch('/api/roadmap/dual-hud', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{sample: curEasySample, image_b64: curEasyPhotoB64}})
  }});
  const d = await r.json();
  if (d.ok) {{
    const h = d.hud;
    document.getElementById('dualHudMeta').innerHTML = `✅ 水平倾角 <strong>${{h.estimated_roll_deg}}°</strong>（${{h.is_level?'已水平':'略微倾斜'}}） · 平均亮度 ${{h.mean_luma}} · 高光溢出警报：${{h.highlight_clip?'⚠️ 是':'✅ 否'}}`;
    const imgEl = document.getElementById('dualHudImg');
    imgEl.src = 'data:image/png;base64,' + d.preview_png_b64;
    imgEl.style.display = 'block';
    const dlBtn = document.getElementById('dualHudDownloadBtn');
    if (dlBtn) dlBtn.style.display = 'inline-block';
  }}
}}

/* Fullscreen Teleprompter Modal */
function openFsPrompter() {{
  const txt = document.getElementById('easyScript').value.trim() || GOALS[curGoalIdx].sample_script_zh;
  const parts = txt.split(/\\n\\s*---\\s*\\n/).map(p => `<div style="margin-bottom:44px;">${{p.replace(/\\n/g,'<br/>')}}</div>`).join('');
  document.getElementById('fsText').innerHTML = parts;
  document.getElementById('fsModal').classList.add('open');
  resetFsScroll();
}}
function closeFsPrompter() {{
  if (fsTimer) {{ clearInterval(fsTimer); fsTimer = null; }}
  document.getElementById('fsModal').classList.remove('open');
}}
function resetFsScroll() {{
  if (fsTimer) {{ clearInterval(fsTimer); fsTimer = null; document.getElementById('fsPlayBtn').textContent = '▶ 开始滚词'; }}
  fsY = 160;
  document.getElementById('fsText').style.transform = `translateY(${{fsY}}px)`;
}}
function toggleFsPlay() {{
  const btn = document.getElementById('fsPlayBtn');
  if (fsTimer) {{ clearInterval(fsTimer); fsTimer = null; btn.textContent = '▶ 继续滚词'; return; }}
  btn.textContent = '⏸ 暂停滚词';
  fsTimer = setInterval(() => {{
    const spd = parseFloat(document.getElementById('fsSpeed').value || '1.5');
    fsY -= spd;
    document.getElementById('fsText').style.transform = `translateY(${{fsY}}px)`;
  }}, 33);
}}
window.addEventListener('keydown', (e) => {{
  const modal = document.getElementById('fsModal');
  if (!modal.classList.contains('open')) return;
  if (e.code === 'Space') {{ e.preventDefault(); toggleFsPlay(); }}
  if (e.code === 'Escape') closeFsPrompter();
}});

/* =================== PRO STUDIO FUNCTIONS =================== */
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
  curPhotoB64 = arrayBufToB64(await f.arrayBuffer());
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
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await r.blob());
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
  const savedScript = lsGet('easy_script', '');
  if (savedScript) {{
    document.getElementById('easyScript').value = savedScript;
    updateEasyDuration();
  }}
  const savedDest = lsGet('org_dest_dir', '');
  if (savedDest) document.getElementById('orgDestDir').value = savedDest;
  loadPreShootChecklist();
  const savedGoal = parseInt(lsGet('goal_idx', '0'), 10);
  selectGoal(Number.isFinite(savedGoal) && savedGoal >= 0 && savedGoal < GOALS.length ? savedGoal : 0);
  refreshEasyStatus();
  loadMobileInfo();
  runPhotoDoctor('portrait');
  renderScenes(0);
  setSplit(55);
  const qp = new URLSearchParams(window.location.search);
  const reqUi = qp.get('ui');
  const reqTab = qp.get('tab');
  const reqLook = qp.get('look');
  const reqMode = qp.get('mode');
  const reqSample = qp.get('sample');
  if (reqSample) runPhotoDoctor(reqSample);
  if (reqLook) document.getElementById('gradeLook').value = reqLook;
  if (reqMode) curViewMode = reqMode;
  if (reqUi === 'pro' || reqTab) {{
    switchMode('pro');
    if (reqTab && document.getElementById(reqTab)) {{
      const idx = parseInt(reqTab.replace('tab', ''), 10) - 1;
      const btns = document.querySelectorAll('.tab');
      openTab(reqTab, btns[idx] || btns[0]);
    }}
  }}
}});
</script>
</body>
</html>
"""


_MAX_JSON_BODY_BYTES = 64 * 1024 * 1024  # 64 MiB safety cap for multi-frame uploads


class _PayloadError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class CreatorStudioServer(ThreadingHTTPServer):
    """Multi-threaded local studio server so PC UI and /mobile never block each other."""

    daemon_threads = True
    allow_reuse_address = True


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
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise _PayloadError(400, f"invalid_content_length: {raw_len}") from exc
        if length < 0:
            raise _PayloadError(400, "invalid_content_length: negative")
        if length > _MAX_JSON_BODY_BYTES:
            raise _PayloadError(413, "payload_too_large")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise _PayloadError(400, f"invalid_json: {exc}") from exc
        if not isinstance(parsed, dict):
            raise _PayloadError(400, "invalid_json: expected JSON object")
        return parsed

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        if path == "/":
            self._send(200, build_studio_html().encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/mobile":
            port = int(self.server.server_address[1])
            self._send(
                200,
                build_mobile_companion_html(port).encode("utf-8"),
                "text/html; charset=utf-8",
            )
            return
        if path == "/api/mobile/info":
            port = int(self.server.server_address[1])
            lan_ip = get_local_lan_ip()
            custom_root = (qs.get("root") or [None])[0]
            album_root = _resolve_mobile_album_root(custom_root)
            self._send_json(
                200,
                {
                    "lan_ip": lan_ip,
                    "port": port,
                    "mobile_url": f"http://{lan_ip}:{port}/mobile",
                    "album_root": str(album_root),
                    "compatible_models": ["Sony ZV-E10", "Sony ZV-E10 II"],
                    "safety_note": "严格只读相册服务：绝不写入相机或修改 SD 卡原片。",
                },
            )
            return
        if path == "/api/mobile/album":
            custom_root = (qs.get("root") or [None])[0]
            album_root = _resolve_mobile_album_root(custom_root)
            self._send_json(
                200,
                {
                    "album_root": str(album_root),
                    "items": list_mobile_album_items(album_root),
                },
            )
            return
        if path == "/api/mobile/file":
            rel = (qs.get("path") or [""])[0]
            custom_root = (qs.get("root") or [None])[0]
            album_root = _resolve_mobile_album_root(custom_root)
            try:
                target = safe_resolve_album_file(album_root, rel)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
                return
            ctype, _ = mimetypes.guess_type(target.name)
            self._send(
                200,
                target.read_bytes(),
                ctype or "application/octet-stream",
                {"Content-Disposition": f'inline; filename="{target.name}"'},
            )
            return
        if path == "/api/easy/goals":
            self._send_json(200, [g.to_dict() for g in EASY_GOALS])
            return
        if path == "/api/easy/status":
            self._send_json(200, _build_easy_status())
            return
        if path == "/api/easy/cheatcard.png":
            goal_id = (qs.get("goal") or ["talking_head"])[0]
            png = render_camera_cheatcard_png(goal_id)
            self._send(
                200,
                png,
                "image/png",
                {"Content-Disposition": f'attachment; filename="ZVE10_cheatcard_{goal_id}.png"'},
            )
            return
        if path == "/api/personal/button-profiles":
            self._send_json(200, [p.to_dict() for p in PERSONAL_BUTTON_PROFILES])
            return
        if path == "/api/personal/button-map.png":
            prof_id = (qs.get("profile") or ["all_round_creator"])[0]
            png = render_button_map_card_png(prof_id)
            self._send(
                200,
                png,
                "image/png",
                {"Content-Disposition": f'attachment; filename="ZVE10_button_map_{prof_id}.png"'},
            )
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
        try:
            payload = self._read_json()
        except _PayloadError as exc:
            self._send_json(exc.status_code, {"ok": False, "error": exc.message})
            return

        # ---------------- EASY MODE ENDPOINTS ----------------
        if path == "/api/easy/photo-doctor":
            if Image is None:
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload, max_w=640)
            self._send_json(200, diagnose_and_recommend_photo(img))
            return

        if path == "/api/easy/export-graded-jpg":
            if Image is None:
                self._send_json(500, {"error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload, max_w=0)
            spec = _find_look(payload.get("look_id"))
            graded = apply_look_to_image(img, spec)
            buf = BytesIO()
            graded.save(buf, format="JPEG", quality=95)
            self._send(
                200,
                buf.getvalue(),
                "image/jpeg",
                {"Content-Disposition": f'attachment; filename="ZVE10_{spec.look_id}.jpg"'},
            )
            return

        if path == "/api/easy/export-look":
            spec = _find_look(payload.get("look_id"))
            fmt = str(payload.get("format", "cube"))
            if fmt == "zplook":
                raw = build_zplook_bundle([spec])
                self._send(
                    200,
                    raw,
                    "application/octet-stream",
                    {"Content-Disposition": f'attachment; filename="{spec.look_id}.zplook"'},
                )
            else:
                with tempfile.TemporaryDirectory() as td:
                    out_p = export_look_to_cube(spec, Path(td) / f"{spec.look_id}.cube", size=17)
                    self._send(
                        200,
                        out_p.read_bytes(),
                        "text/plain; charset=utf-8",
                        {"Content-Disposition": f'attachment; filename="{spec.look_id}.cube"'},
                    )
            return

        if path == "/api/easy/download-zip":
            goal_id = str(payload.get("goal_id", "talking_head"))
            script = str(payload.get("script", ""))
            zbytes = build_sd_pack_zip_bytes(goal_id=goal_id, script_text=script)
            self._send(
                200,
                zbytes,
                "application/zip",
                {"Content-Disposition": f'attachment; filename="ZVE10_pack_{goal_id}.zip"'},
            )
            return

        if path == "/api/easy/quick-install":
            sd_root = str(payload.get("sd_root", "")).strip()
            goal = get_easy_goal(str(payload.get("goal_id", "talking_head")))
            script = str(payload.get("script", "")).strip() or goal.sample_script_zh
            try:
                with tempfile.TemporaryDirectory() as td:
                    build_sd_pack(td, script_text=script)
                    res = sync_pack_to_sd(td, sd_root, dry_run=False)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/easy/media-scan":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                self._send_json(200, {"ok": True, **scan_sony_sd_media(sd_root)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/easy/media-organize":
            sd_root = str(payload.get("sd_root", "")).strip()
            dest_root = str(payload.get("dest_root", "")).strip() or str(
                Path.home() / "Desktop" / "ZVE10_素材整理"
            )
            dry_run = bool(payload.get("dry_run", True))
            try:
                res = organize_sony_sd_media(sd_root, dest_root, dry_run=dry_run)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        # ---------------- SAFE ROADMAP v3.0 ENDPOINTS ----------------
        if path == "/api/roadmap/burst-cull":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            raw_list = payload.get("frames_b64") or []
            if raw_list:
                frames = [
                    Image.open(BytesIO(base64.b64decode(item))).convert("RGB")
                    for item in raw_list[:8]
                ]
            else:
                frames = _build_demo_burst_frames(
                    str(payload.get("sample", "portrait")), mode="cull"
                )
            report = cull_super_burst(frames)
            sheet_png = render_burst_cull_sheet_png(frames, report)
            self._send_json(
                200,
                {
                    "ok": True,
                    "report": report.to_dict(),
                    "sheet_png_b64": base64.b64encode(sheet_png).decode("ascii"),
                },
            )
            return

        if path == "/api/roadmap/mfnr":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            raw_list = payload.get("frames_b64") or []
            try:
                if raw_list:
                    frames = [
                        Image.open(BytesIO(base64.b64decode(item))).convert("RGB")
                        for item in raw_list[:8]
                    ]
                else:
                    frames = _build_demo_burst_frames(
                        str(payload.get("sample", "portrait")), mode="mfnr"
                    )
                stacked, meta = stack_mfnr_denoise(frames)
                self._send_json(
                    200,
                    {"ok": True, "meta": meta, "result_png_b64": _png_b64(stacked)},
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/roadmap/focus-stack":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            raw_list = payload.get("frames_b64") or []
            try:
                if raw_list:
                    frames = [
                        Image.open(BytesIO(base64.b64decode(item))).convert("RGB")
                        for item in raw_list[:8]
                    ]
                else:
                    frames = _build_demo_burst_frames(
                        str(payload.get("sample", "portrait")), mode="focus"
                    )
                merged, meta = stack_focus_bracket(frames)
                self._send_json(
                    200,
                    {"ok": True, "meta": meta, "result_png_b64": _png_b64(merged)},
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/roadmap/double-exposure":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            try:
                img_a = (
                    Image.open(BytesIO(base64.b64decode(payload["image_a_b64"]))).convert("RGB")
                    if payload.get("image_a_b64")
                    else _load_sample_image("portrait")
                )
                img_b = (
                    Image.open(BytesIO(base64.b64decode(payload["image_b_b64"]))).convert("RGB")
                    if payload.get("image_b_b64")
                    else _load_sample_image("street")
                )
                blend_mode = str(payload.get("blend_mode", "screen"))
                aspect = str(payload.get("aspect", "3:2"))
                if blend_mode not in DOUBLE_EXPOSURE_MODES:
                    raise ValueError(f"Unsupported blend_mode: {blend_mode}")
                if aspect not in DOUBLE_EXPOSURE_ASPECTS:
                    raise ValueError(f"Unsupported aspect: {aspect}")
                out_img = compose_double_exposure(
                    img_a,
                    img_b,
                    blend_mode=blend_mode,
                    aspect=aspect,
                    alpha=float(payload.get("alpha", 0.55)),
                )
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "blend_mode": blend_mode,
                        "aspect": aspect,
                        "result_png_b64": _png_b64(out_img),
                    },
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/roadmap/dual-hud":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            img = _image_from_payload(payload, max_w=640)
            png_bytes, hud = render_dual_hud_preview_png(img)
            self._send_json(
                200,
                {
                    "ok": True,
                    "hud": hud.to_dict(),
                    "preview_png_b64": base64.b64encode(png_bytes).decode("ascii"),
                },
            )
            return

        if path == "/api/roadmap/verify-backup":
            sd_root = str(payload.get("sd_root", "")).strip()
            dest_root = str(payload.get("dest_root", "")).strip()
            try:
                rep = verify_sd_backup_integrity(sd_root, dest_root)
                self._send_json(200, {"ok": True, **rep.to_dict()})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        # ---------------- PERSONAL SUITE v4.0 ENDPOINTS ----------------
        if path == "/api/personal/hdr-merge":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            raw_list = payload.get("frames_b64") or []
            try:
                if raw_list:
                    frames = [
                        Image.open(BytesIO(base64.b64decode(item))).convert("RGB")
                        for item in raw_list[:5]
                    ]
                else:
                    frames = _build_demo_burst_frames(
                        str(payload.get("sample", "portrait")), mode="hdr"
                    )
                fused, meta = fuse_hdr_bracket(frames)
                self._send_json(200, {"ok": True, "meta": meta, "result_png_b64": _png_b64(fused)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/timelapse-plan":
            try:
                plan = plan_timelapse_intervalometer(
                    target_video_sec=float(payload.get("target_video_sec", 10.0)),
                    fps=int(payload.get("fps", 24)),
                    shoot_duration_min=float(payload.get("shoot_duration_min", 30.0)),
                )
                self._send_json(200, {"ok": True, **plan})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/timelapse-compile":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            raw_list = payload.get("frames_b64") or []
            try:
                if raw_list:
                    frames = [
                        Image.open(BytesIO(base64.b64decode(item))).convert("RGB")
                        for item in raw_list[:60]
                    ]
                else:
                    frames = _build_demo_burst_frames(
                        str(payload.get("sample", "street")), mode="timelapse"
                    )
                gif_bytes, meta = compile_timelapse_sequence(
                    frames,
                    fps=int(payload.get("fps", 8)),
                    deflicker=bool(payload.get("deflicker", True)),
                )
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "meta": meta,
                        "gif_b64": base64.b64encode(gif_bytes).decode("ascii"),
                    },
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/exif-frame":
            if Image is None:
                self._send_json(500, {"ok": False, "error": "pillow_not_installed"})
                return
            try:
                img = _image_from_payload(payload, max_w=1080)
                style = str(payload.get("style", "gallery_white"))
                if style not in EXIF_FRAME_STYLES:
                    raise ValueError(f"Unsupported style: {style}")
                framed, exif_info = render_exif_gallery_frame(
                    img, style=style, caption=str(payload.get("caption", ""))
                )
                self._send_json(
                    200,
                    {"ok": True, "exif": exif_info, "result_png_b64": _png_b64(framed)},
                )
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/sd-health":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                self._send_json(200, audit_sd_card_health(sd_root))
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/sd-restore":
            sd_root = str(payload.get("sd_root", "")).strip()
            backup_name = str(payload.get("backup_name", "")).strip()
            dry_run = bool(payload.get("dry_run", True))
            try:
                self._send_json(200, restore_sd_backup(sd_root, backup_name, dry_run=dry_run))
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/clip-audit":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                self._send_json(200, audit_sony_clip_session(sd_root))
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/batch-delete/scan":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                res_scan = scan_batch_delete_candidates(
                    sd_root,
                    rules=payload.get("rules") or None,
                    min_clip_sec=float(payload.get("min_clip_sec", 3.0)),
                    min_sharpness=float(payload.get("min_sharpness", 18.0)),
                    backup_dir=payload.get("backup_dir") or None,
                    dates=payload.get("dates") or None,
                    before_date=payload.get("before_date") or None,
                    kinds=payload.get("kinds") or None,
                    rel_paths=payload.get("rel_paths"),
                    include_paired_raw=bool(payload.get("include_paired_raw", True)),
                    include_video_sidecars=bool(payload.get("include_video_sidecars", True)),
                )
                self._send_json(200, res_scan)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/batch-delete/execute":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                res_exec = execute_batch_delete(
                    sd_root,
                    rel_paths=payload.get("rel_paths"),
                    rules=payload.get("rules") or None,
                    min_clip_sec=float(payload.get("min_clip_sec", 3.0)),
                    min_sharpness=float(payload.get("min_sharpness", 18.0)),
                    backup_dir=payload.get("backup_dir") or None,
                    dates=payload.get("dates") or None,
                    before_date=payload.get("before_date") or None,
                    kinds=payload.get("kinds") or None,
                    include_paired_raw=bool(payload.get("include_paired_raw", True)),
                    include_video_sidecars=bool(payload.get("include_video_sidecars", True)),
                    mode=str(payload.get("mode", "trash")),
                    dry_run=bool(payload.get("dry_run", True)),
                )
                self._send_json(200, res_exec)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/batch-delete/restore":
            sd_root = str(payload.get("sd_root", "")).strip()
            batch_id = str(payload.get("batch_id") or "latest").strip()
            try:
                res_rest = restore_sd_trash_batch(
                    sd_root,
                    batch_id=batch_id,
                    rel_paths=payload.get("rel_paths"),
                    dry_run=bool(payload.get("dry_run", False)),
                )
                self._send_json(200, res_rest)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/batch-delete/empty-trash":
            sd_root = str(payload.get("sd_root", "")).strip()
            raw_bid = payload.get("batch_id")
            batch_id = str(raw_bid).strip() if raw_bid else None
            try:
                res_emp = empty_sd_trash(
                    sd_root,
                    batch_id=batch_id,
                    dry_run=bool(payload.get("dry_run", False)),
                )
                self._send_json(200, res_emp)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/personal/batch-delete/trash":
            sd_root = str(payload.get("sd_root", "")).strip()
            try:
                self._send_json(200, {"ok": True, **list_sd_trash_batches(sd_root)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        # ---------------- PRO STUDIO ENDPOINTS ----------------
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


def probe_existing_studio(host: str, port: int, timeout: float = 0.6) -> bool:
    """Return True if a live ZVE10-CreatorOS server is already listening on host:port."""
    probe_host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
    url = f"http://{probe_host}:{port}/api/easy/status"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return isinstance(data, dict) and "level" in data and "badge" in data
    except Exception:
        return False


def create_studio_server(
    host: str = "127.0.0.1", port: int = 8765, *, max_port_attempts: int = 10
) -> tuple[CreatorStudioServer, int]:
    """Bind CreatorStudioServer on port, or auto-fallback across port+1..port+N if occupied."""
    if port == 0:
        srv = CreatorStudioServer((host, 0), StudioHandler)
        return srv, int(srv.server_address[1])
    last_exc: OSError | None = None
    for offset in range(max(1, max_port_attempts)):
        candidate = port + offset
        try:
            srv = CreatorStudioServer((host, candidate), StudioHandler)
            return srv, int(srv.server_address[1])
        except OSError as exc:
            last_exc = exc
    raise OSError(
        f"Unable to bind ZVE10-CreatorOS on {host}:{port}..{port + max(1, max_port_attempts) - 1}"
    ) from last_exc


def serve_studio(host: str = "127.0.0.1", port: int = 8765, *, open_browser: bool = False) -> None:
    if port > 0 and probe_existing_studio(host, port):
        url_host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
        url = f"http://{url_host}:{port}"
        print(f"ZVE10-CreatorOS 已在后台运行: {url}（直接复用现有实例，避免端口冲突）")
        if open_browser:
            webbrowser.open(url)
        return

    srv, actual_port = create_studio_server(host, port)
    url_host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
    url = f"http://{url_host}:{actual_port}"
    lan_url = f"http://{get_local_lan_ip()}:{actual_port}/mobile"
    if port > 0 and actual_port != port:
        print(f"提示: 端口 {port} 已被其他程序占用，已自动切换至空闲端口 {actual_port}。")
    print(f"ZVE10-CreatorOS v4.1 稳定自用版运行中: {url} (按 Ctrl+C 停止)")
    print(f"手机免装直连相册 (同 Wi-Fi 打开): {lan_url}")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

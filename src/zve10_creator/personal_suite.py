"""All-in-One Foolproof Personal Suite for ZVE10-CreatorOS v4.0.

Zero-brick, zero-reflash, warranty-safe personal utilities for Sony ZV-E10 & ZV-E10 II:
  1. Exposure-Bracketing HDR Fusion (Mertens well-exposedness fusion, halo-free)
  2. Timelapse Intervalometer Planner & Rolling-Median Deflicker Compiler (GIF/WebP)
  3. Non-Destructive EXIF Gallery / Cinema / Polaroid Frame Studio
  4. Foolproof Sony ZV-E10 Custom Button & MR1/MR2/MR3 Memory Recall Mapper
  5. Read-Only 4K M01.XML Clip Session Auditor & Editing Index CSV
  6. Personal Self-Use SD Health Guardian, 4K Remaining Minutes & 1-Click Safe Rollback
"""

from __future__ import annotations

import csv
import hashlib
import math
import shutil
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any

from .exposure_lab import analyze_exposure
from .post_studio import parse_sony_sidecar_xml
from .safe_roadmap import _open_rgb, _require_pillow

try:
    from PIL import ExifTags, Image, ImageDraw, ImageEnhance, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    ExifTags = None  # type: ignore[assignment]
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageEnhance = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]

EXIF_FRAME_STYLES: tuple[str, ...] = ("gallery_white", "cinema_dark", "polaroid_film")

# Precomputed Mertens well-exposedness lookup table for luma 0..255 (sigma = 0.22 around 0.5)
_MERTENS_LUT: tuple[float, ...] = tuple(
    max(1e-4, math.exp(-(((v / 255.0) - 0.5) ** 2) / (2.0 * 0.22 * 0.22))) for v in range(256)
)


# ---------------------------------------------------------------------------
# 1. Exposure-Bracketing HDR Fusion (-2EV / 0EV / +2EV)
# ---------------------------------------------------------------------------


def fuse_hdr_bracket(
    frames: Sequence[str | Path | Any],
    *,
    max_side: int = 960,
) -> tuple[Any, dict[str, Any]]:
    """Fuse 2..5 exposure-bracketed frames via Mertens well-exposedness weighting.

    Recovers blown sky highlights and lifted indoor shadows cleanly without HDR halos.
    Strictly non-destructive (reads inputs only).
    """
    _require_pillow()
    if len(frames) < 2:
        raise ValueError("HDR exposure fusion requires at least 2 bracketed frames.")

    loaded = [_open_rgb(f, max_side=max_side) for f in frames[:5]]
    base_size = loaded[0].size
    aligned = [im if im.size == base_size else im.resize(base_size) for im in loaded]

    # Reference middle frame for before/after clipping telemetry
    mid_frame = aligned[len(aligned) // 2]
    exp_before = analyze_exposure(mid_frame)

    raw_rgb = [im.tobytes() for im in aligned]
    raw_luma = [im.convert("L").tobytes() for im in aligned]
    n_pixels = base_size[0] * base_size[1]
    n_frames = len(aligned)
    lut = _MERTENS_LUT

    out = bytearray(n_pixels * 3)
    for p in range(n_pixels):
        off = p * 3
        w_sum = 0.0
        r_acc = 0.0
        g_acc = 0.0
        b_acc = 0.0
        for f_idx in range(n_frames):
            w = lut[raw_luma[f_idx][p]]
            w_sum += w
            src = raw_rgb[f_idx]
            r_acc += src[off] * w
            g_acc += src[off + 1] * w
            b_acc += src[off + 2] * w
        inv = 1.0 / w_sum
        rv = int(r_acc * inv + 0.5)
        gv = int(g_acc * inv + 0.5)
        bv = int(b_acc * inv + 0.5)
        out[off] = 255 if rv > 255 else (0 if rv < 0 else rv)
        out[off + 1] = 255 if gv > 255 else (0 if gv < 0 else gv)
        out[off + 2] = 255 if bv > 255 else (0 if bv < 0 else bv)

    fused = Image.frombytes("RGB", base_size, bytes(out))
    exp_after = analyze_exposure(fused)
    meta = {
        "frames_fused": n_frames,
        "width": base_size[0],
        "height": base_size[1],
        "before_highlight_clip_pct": exp_before.clipped_highlight_pct,
        "after_highlight_clip_pct": exp_after.clipped_highlight_pct,
        "before_shadow_crush_pct": exp_before.crushed_shadow_pct,
        "after_shadow_crush_pct": exp_after.crushed_shadow_pct,
        "after_mean_ire": exp_after.mean_ire,
        "readonly_safe": True,
    }
    return fused, meta


# ---------------------------------------------------------------------------
# 2. Timelapse Intervalometer Planner & Deflicker Compiler
# ---------------------------------------------------------------------------


def plan_timelapse_intervalometer(
    *,
    target_video_sec: float = 10.0,
    fps: int = 30,
    shoot_duration_min: float = 30.0,
    avg_jpg_mb: float = 6.5,
) -> dict[str, Any]:
    """Calculate exact Sony ZV-E10 intervalometer menu parameters and SD capacity needs."""
    if target_video_sec <= 0 or fps <= 0 or shoot_duration_min <= 0:
        raise ValueError("target_video_sec, fps, and shoot_duration_min must be positive.")

    total_shots = max(2, int(round(target_video_sec * fps)))
    shoot_sec = shoot_duration_min * 60.0
    interval_sec = max(1, int(round(shoot_sec / total_shots)))
    actual_shoot_min = round((interval_sec * total_shots) / 60.0, 1)
    est_storage_gb = round((total_shots * avg_jpg_mb) / 1024.0, 2)
    # Classic motion-blur drag shutter rule: half of interval (clamped safely for handheld/tripod)
    rec_shutter = min(max(0.1, interval_sec * 0.5), 4.0)

    return {
        "target_video_sec": target_video_sec,
        "fps": fps,
        "total_shots": total_shots,
        "interval_seconds": interval_sec,
        "actual_shoot_minutes": actual_shoot_min,
        "estimated_storage_gb": est_storage_gb,
        "recommended_max_shutter_sec": round(rec_shutter, 2),
        "zve10_menu_steps_zh": [
            "1. 拨盘切到「照片 M 档」，锁定手动对焦（MF）与固定白平衡（如日光 5500K）防色温跳变",
            "2. MENU → 拍摄1 → 间隔拍摄功能 → 开",
            f"3. 拍摄间隔设「{interval_sec} 秒」，拍摄次数设「{total_shots} 张」",
            "4. 间隔拍摄中的 AE 追踪灵敏度设「低」（配合本工具多帧去闪烁，日落过渡丝滑）",
            f"5. 预计占用 SD 卡约 {est_storage_gb} GB（建议插充电宝 USB-C 供电拍摄）",
        ],
    }


def _mean_luma(img: Any) -> float:
    hist = img.convert("L").histogram()
    total = sum(hist) or 1
    return float(sum(i * c for i, c in enumerate(hist)) / total)


def _std_dev(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    mu = sum(values) / len(values)
    return math.sqrt(sum((v - mu) ** 2 for v in values) / len(values))


def compile_timelapse_sequence(
    frames: Sequence[str | Path | Any],
    out_path: str | Path | None = None,
    *,
    fps: int = 12,
    deflicker: bool = True,
    max_w: int = 640,
) -> tuple[bytes, dict[str, Any]]:
    """Compile interval frames into a deflickered animated GIF/WebP (100% offline Pillow)."""
    _require_pillow()
    if len(frames) < 2:
        raise ValueError("Timelapse compilation requires at least 2 frames.")
    if fps <= 0:
        raise ValueError("fps must be positive.")

    loaded = [_open_rgb(f, max_side=max_w) for f in frames[:120]]
    base_size = loaded[0].size
    aligned = [im if im.size == base_size else im.resize(base_size) for im in loaded]

    lumas_before = [_mean_luma(im) for im in aligned]
    # Measure frame-to-frame luminance jump jitter (first-difference std dev)
    diffs_before = [abs(lumas_before[i] - lumas_before[i - 1]) for i in range(1, len(lumas_before))]
    flicker_before = (
        _std_dev(diffs_before)
        if len(diffs_before) >= 2
        else (diffs_before[0] if diffs_before else 0.0)
    )

    processed: list[Any] = []
    if deflicker:
        # Rolling 3-frame median target luma keeps gradual sunset ramps while crushing flicker spikes
        n = len(aligned)
        for idx, im in enumerate(aligned):
            lo = max(0, idx - 1)
            hi = min(n, idx + 2)
            window = sorted(lumas_before[lo:hi])
            target = window[len(window) // 2]
            cur = max(1.0, lumas_before[idx])
            gain = max(0.75, min(1.35, target / cur))
            processed.append(
                ImageEnhance.Brightness(im).enhance(gain) if abs(gain - 1.0) > 0.005 else im
            )
    else:
        processed = aligned

    lumas_after = [_mean_luma(im) for im in processed]
    diffs_after = [abs(lumas_after[i] - lumas_after[i - 1]) for i in range(1, len(lumas_after))]
    flicker_after = (
        _std_dev(diffs_after) if len(diffs_after) >= 2 else (diffs_after[0] if diffs_after else 0.0)
    )
    reduction_pct = (
        max(0.0, (1.0 - flicker_after / flicker_before) * 100.0) if flicker_before > 1e-4 else 0.0
    )

    fmt = "WEBP" if (out_path and str(out_path).lower().endswith(".webp")) else "GIF"
    duration_ms = max(20, int(round(1000.0 / fps)))
    buf = BytesIO()
    processed[0].save(
        buf,
        format=fmt,
        save_all=True,
        append_images=processed[1:],
        duration=duration_ms,
        loop=0,
    )
    raw_bytes = buf.getvalue()
    if out_path is not None:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw_bytes)

    meta = {
        "frame_count": len(processed),
        "fps": fps,
        "format": fmt.lower(),
        "width": base_size[0],
        "height": base_size[1],
        "deflicker_enabled": deflicker,
        "flicker_before": round(flicker_before, 2),
        "flicker_after": round(flicker_after, 2),
        "flicker_reduction_pct": round(reduction_pct, 1),
        "bytes": len(raw_bytes),
        "readonly_safe": True,
    }
    return raw_bytes, meta


# ---------------------------------------------------------------------------
# 3. Non-Destructive EXIF Gallery / Cinema / Polaroid Frame Studio
# ---------------------------------------------------------------------------


def _ratio_to_float(val: Any) -> float | None:
    try:
        return float(val)
    except Exception:
        if isinstance(val, tuple) and len(val) == 2 and val[1]:
            return float(val[0]) / float(val[1])
        return None


def read_exif_summary(img_or_path: str | Path | Any) -> dict[str, str]:
    """Extract clean camera EXIF fields (fallback gracefully to Sony ZV-E10 defaults)."""
    _require_pillow()
    im = Image.open(img_or_path) if isinstance(img_or_path, (str, Path)) else img_or_path
    tags: dict[str, Any] = {}
    try:
        exif = im.getexif()
        if exif and ExifTags is not None:
            for k, v in exif.items():
                tags[ExifTags.TAGS.get(k, str(k))] = v
            if hasattr(exif, "get_ifd"):
                sub = exif.get_ifd(0x8769)
                for k, v in sub.items():
                    tags[ExifTags.TAGS.get(k, str(k))] = v
    except Exception:
        tags = {}

    model = str(tags.get("Model") or "SONY ZV-E10").strip()
    lens = str(tags.get("LensModel") or "E 16-50mm / Prime Lens").strip()
    fnum = _ratio_to_float(tags.get("FNumber"))
    focal = _ratio_to_float(tags.get("FocalLength"))
    exp_t = _ratio_to_float(tags.get("ExposureTime"))
    iso = tags.get("ISOSpeedRatings") or tags.get("PhotographicSensitivity")
    if isinstance(iso, (list, tuple)) and iso:
        iso = iso[0]

    aperture_str = f"f/{fnum:.1f}" if fnum else "f/1.8"
    focal_str = f"{int(round(focal))}mm" if focal else "24mm"
    if exp_t and exp_t > 0:
        shutter_str = f"1/{int(round(1.0 / exp_t))}s" if exp_t < 0.5 else f"{exp_t:.1f}s"
    else:
        shutter_str = "1/125s"
    iso_str = f"ISO {int(iso)}" if iso else "ISO 200"

    return {
        "model": model,
        "lens": lens,
        "focal": focal_str,
        "aperture": aperture_str,
        "shutter": shutter_str,
        "iso": iso_str,
        "shot_line": f"{focal_str}  ·  {aperture_str}  ·  {shutter_str}  ·  {iso_str}",
    }


def _load_font(size: int) -> Any:
    for fp in (
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_exif_gallery_frame(
    img_or_path: str | Path | Any,
    *,
    style: str = "gallery_white",
    caption: str = "",
    max_w: int = 1280,
) -> tuple[Any, dict[str, str]]:
    """Render a non-destructive EXIF gallery/cinema/polaroid border around a photo."""
    _require_pillow()
    if style not in EXIF_FRAME_STYLES:
        raise ValueError(f"Unsupported style {style!r}; expected one of {EXIF_FRAME_STYLES}")

    exif_info = read_exif_summary(img_or_path)
    photo = _open_rgb(img_or_path, max_side=max_w)
    pw, ph = photo.size

    if style == "cinema_dark":
        bg = (14, 16, 22)
        fg_main = (248, 250, 252)
        fg_sub = (148, 163, 184)
        accent = (255, 170, 0)
        pad_x = max(24, pw // 28)
        pad_top = max(36, ph // 10)
        pad_bot = max(78, ph // 6)
    elif style == "polaroid_film":
        bg = (247, 244, 236)
        fg_main = (28, 30, 36)
        fg_sub = (100, 104, 114)
        accent = (217, 119, 6)
        pad_x = max(34, pw // 16)
        pad_top = pad_x
        pad_bot = max(116, ph // 4)
    else:  # gallery_white
        bg = (252, 252, 252)
        fg_main = (18, 22, 30)
        fg_sub = (100, 116, 139)
        accent = (234, 88, 12)
        pad_x = max(28, pw // 20)
        pad_top = pad_x
        pad_bot = max(92, ph // 6)

    canvas = Image.new("RGB", (pw + pad_x * 2, ph + pad_top + pad_bot), bg)
    canvas.paste(photo, (pad_x, pad_top))
    draw = ImageDraw.Draw(canvas)

    # Hairline inner frame
    draw.rectangle(
        [pad_x - 1, pad_top - 1, pad_x + pw, pad_top + ph],
        outline=(51, 65, 85) if style == "cinema_dark" else (226, 232, 240),
        width=1,
    )

    f_main = _load_font(max(16, min(28, pw // 34)))
    f_sub = _load_font(max(13, min(21, pw // 46)))
    bar_y = pad_top + ph + max(18, pad_bot // 4)

    # Left: Camera model + subtle amber dot
    draw.ellipse([pad_x, bar_y + 5, pad_x + 12, bar_y + 17], fill=accent)
    title_txt = caption.strip() or exif_info["model"]
    draw.text((pad_x + 20, bar_y), title_txt, fill=fg_main, font=f_main)
    draw.text((pad_x + 20, bar_y + max(24, pw // 30)), exif_info["lens"], fill=fg_sub, font=f_sub)

    # Right: Exposure recipe line
    shot_txt = exif_info["shot_line"]
    bbox = draw.textbbox((0, 0), shot_txt, font=f_sub)
    tw = bbox[2] - bbox[0]
    draw.text((pad_x + pw - tw, bar_y + 4), shot_txt, fill=fg_main, font=f_sub)

    return canvas, exif_info


# ---------------------------------------------------------------------------
# 4. Personal Custom Button & MR1 / MR2 / MR3 Mapper
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ButtonProfileSpec:
    profile_id: str
    title_zh: str
    subtitle_zh: str
    compatible_models: str
    buttons: tuple[tuple[str, str, str], ...]  # (button_name, assigned_fn, why_zh)
    mr_slots: tuple[tuple[str, str], ...]  # (MR slot, preset summary)
    fn_grid: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


PERSONAL_BUTTON_PROFILES: tuple[ButtonProfileSpec, ...] = (
    ButtonProfileSpec(
        profile_id="all_round_creator",
        title_zh="全能傻瓜自用按键布局（拍照 + Vlog 一机通吃）",
        subtitle_zh="只需照着设一次，以后出门切 MR1/2/3、按 C1/垃圾桶就能盲操，绝不再翻索尼菜单",
        compatible_models="Sony ZV-E10（一代）& ZV-E10 II（二代）通用",
        buttons=(
            ("C1 顶部按键", "产品展示设定 / 曝光锁定 AEL", "拍开箱一秒切近焦，扫街按住锁天空高光"),
            (
                "垃圾桶（删除键）",
                "斑马纹显示开关（Zebra 95+）",
                "随时一键查高光有没有过曝，绝不拍废片",
            ),
            ("方向键 下", "对焦区域切换（广域 ↔ 扩展点）", "人多或隔玻璃拍时一秒指哪打哪"),
            ("方向键 左", "拍摄模式（单拍 / 连拍 Hi / 间隔延时）", "一键切连拍或延时摄影"),
            ("方向键 右", "ISO 快捷调节（配合后拨轮）", "暗光/进室内顺手一拨不卡壳"),
            ("后拨轮中键", "人眼/动物眼部识别切换", "拍人拍宠物一键切不丢焦"),
        ),
        mr_slots=(
            (
                "MR1 · 室内口播",
                "4K 30p · 1/60s · 光圈全开 · ISO 自动上限 1600 · 人眼AF · 创意外观 ST",
            ),
            (
                "MR2 · 户外扫街",
                "A档 光圈优先 · 曝光补偿 -0.3 EV · 最低快门 1/250s · 连拍 Hi · 斑马纹 95+",
            ),
            (
                "MR3 · 夜景人像",
                "M档 1/60s · 光圈最大 · ISO 上限 3200 · 多帧降噪连拍 · 白平衡 4500K",
            ),
        ),
        fn_grid=(
            "1. 对焦模式 (AF-C)",
            "2. 对焦区域",
            "3. 曝光补偿",
            "4. 测光模式 (强光优先)",
            "5. 白平衡",
            "6. 创意外观 / PP",
        ),
    ),
    ButtonProfileSpec(
        profile_id="street_photo_fast",
        title_zh="极速扫街盲操布局（单手抓拍零延迟）",
        subtitle_zh="右手大拇指完成测光、白平衡偏移、高光保护与连拍切换，专注抓拍决定性瞬间",
        compatible_models="Sony ZV-E10（一代）& ZV-E10 II（二代）通用",
        buttons=(
            ("C1 顶部按键", "测光模式（强光优先 ↔ 多重测光）", "强光大逆光一秒保天空细节"),
            ("垃圾桶（删除键）", "AF/MF 一键切换（峰值对焦红）", "盲拍估焦或隔窗拍摄绝不拉风箱"),
            (
                "方向键 下",
                "曝光包围（±2EV 3 张 HDR 连拍）",
                "大光比建筑/日落一键拍 3 张回电脑无损融 HDR",
            ),
            ("方向键 左", "驱动模式（连拍 Hi+ 挑主图）", "配合本工具超级连拍挑片锁最锐瞬间"),
            ("方向键 右", "ISO 自动最小快门速度", "随时锁 1/500s 抓拍跑动或 1/60s 慢门"),
            ("后拨轮中键", "自定义白平衡偏移（琥珀/蓝绿）", "单手微调富士/理光感冷暖色调"),
        ),
        mr_slots=(
            ("MR1 · 晴天高光保护", "A档 f/2.8 · 强光测光 · -0.3 EV · 最低快门 1/500s · 连拍 Hi"),
            ("MR2 · 阴天胶片直出", "A档 f/2.0 · 阴影白平衡 +1 琥珀 · 创意外观 FL/VV"),
            ("MR3 · 蓝调夜景扫街", "M档 1/80s · f/1.8 · ISO 上限 6400 · 4张连拍做 MFNR 多帧降噪"),
        ),
        fn_grid=(
            "1. 驱动/包围",
            "2. 强光测光",
            "3. 斑马纹 95+",
            "4. 峰值对焦",
            "5. 白平衡微调",
            "6. 静音快门",
        ),
    ),
)


def get_button_profile(profile_id: str) -> ButtonProfileSpec:
    for p in PERSONAL_BUTTON_PROFILES:
        if p.profile_id == profile_id:
            return p
    return PERSONAL_BUTTON_PROFILES[0]


def render_button_map_card_png(profile_id: str = "all_round_creator") -> bytes:
    """Render a vertical mobile-ready Sony ZV-E10 button & MR1/2/3 setup card PNG."""
    _require_pillow()
    prof = get_button_profile(profile_id)
    w, h = 960, 1420
    img = Image.new("RGB", (w, h), (11, 15, 25))
    d = ImageDraw.Draw(img)
    f_title = _load_font(34)
    f_sec = _load_font(26)
    f_body = _load_font(22)
    f_sub = _load_font(19)

    d.rounded_rectangle(
        [32, 28, w - 32, 168], radius=18, fill=(22, 32, 52), outline=(255, 170, 0), width=2
    )
    d.text((58, 48), prof.title_zh, fill=(255, 196, 61), font=f_title)
    d.text(
        (58, 102),
        f"{prof.compatible_models}  ·  零刷机 · 照着设一次永久顺手",
        fill=(148, 163, 184),
        font=f_sub,
    )

    y = 196
    d.text(
        (44, y), "一、机身自定义按键映射（MENU → 设置 → 自定义键）", fill=(56, 189, 248), font=f_sec
    )
    y += 44
    for btn, fn, why in prof.buttons:
        d.rounded_rectangle(
            [36, y, w - 36, y + 92], radius=12, fill=(17, 24, 39), outline=(42, 56, 82), width=1
        )
        d.text((56, y + 12), f"【{btn}】 →  {fn}", fill=(248, 250, 252), font=f_body)
        d.text((56, y + 50), f"用处：{why}", fill=(148, 163, 184), font=f_sub)
        y += 104

    y += 14
    d.text(
        (44, y), "二、MR1 / MR2 / MR3 记忆召回档位（一秒切场景）", fill=(74, 222, 128), font=f_sec
    )
    y += 44
    for slot, desc in prof.mr_slots:
        d.rounded_rectangle(
            [36, y, w - 36, y + 84], radius=12, fill=(14, 30, 24), outline=(34, 197, 94), width=1
        )
        d.text((56, y + 10), slot, fill=(74, 222, 128), font=f_body)
        d.text((56, y + 44), desc, fill=(226, 232, 240), font=f_sub)
        y += 96

    y += 14
    d.text(
        (44, y),
        "三、Fn 快捷菜单推荐 6 格：" + "  |  ".join(prof.fn_grid[:3]),
        fill=(255, 196, 61),
        font=f_sub,
    )
    d.text((44, y + 32), "    " + "  |  ".join(prof.fn_grid[3:]), fill=(255, 196, 61), font=f_sub)

    d.text(
        (44, h - 46),
        "ZVE10-CreatorOS v4.0 终极傻瓜自用版 · 存进手机相册随时对照",
        fill=(100, 116, 139),
        font=f_sub,
    )
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 5. Read-Only 4K M01.XML Clip Session Auditor & Editing Index CSV
# ---------------------------------------------------------------------------


def audit_sony_clip_session(sd_root: str | Path) -> dict[str, Any]:
    """Read-only audit of Sony PRIVATE/M4ROOT/CLIP videos + paired M01.XML sidecars."""
    root = Path(sd_root)
    if not root.exists():
        raise FileNotFoundError(f"Path not found: {root}")

    clip_dir = root / "PRIVATE" / "M4ROOT" / "CLIP"
    search_root = clip_dir if clip_dir.exists() else root
    clips: list[dict[str, Any]] = []
    total_bytes = 0
    gyro_ready_count = 0

    for mp4 in sorted(search_root.rglob("*.MP4")) + sorted(search_root.rglob("*.mp4")):
        if not mp4.is_file():
            continue
        if any(part.startswith(".") for part in mp4.relative_to(root).parts):
            continue
        # Avoid duplicates on case-insensitive filesystems (Windows)
        resolved = str(mp4.resolve())
        if any(c["_resolved"] == resolved for c in clips):
            continue
        size = mp4.stat().st_size
        total_bytes += size
        xml_p = mp4.with_name(f"{mp4.stem}M01.XML")
        has_xml = xml_p.exists()
        parsed: dict[str, Any] = {}
        if has_xml:
            try:
                parsed = parse_sony_sidecar_xml(xml_p.read_text(encoding="utf-8", errors="ignore"))
                gyro_ready_count += 1
            except Exception:
                parsed = {}

        fps_str = str(parsed.get("fps") or "unknown")
        dur_frames = int(parsed.get("duration_frames") or 0)
        fps_num = (
            29.97
            if "29.97" in fps_str
            else (23.976 if "23.98" in fps_str else (59.94 if "59.94" in fps_str else 30.0))
        )
        dur_sec = round(dur_frames / fps_num, 1) if dur_frames > 0 else 0.0
        acq = parsed.get("acquisition") or {}
        vid = parsed.get("video") or {}
        clips.append(
            {
                "_resolved": resolved,
                "name": mp4.name,
                "size_mb": round(size / (1024 * 1024), 2),
                "creation_date": parsed.get("creation_date") or "",
                "codec": vid.get("videoCodec") or "",
                "fps": fps_str,
                "duration_sec": dur_sec,
                "gamma": acq.get("CaptureGammaEquation") or "rec709",
                "has_sidecar_xml": has_xml,
                "catalyst_gyro_ready": has_xml,
            }
        )

    csv_buf = StringIO()
    writer = csv.writer(csv_buf)
    writer.writerow(
        ["Clip", "Size_MB", "Date", "Codec", "FPS", "Duration_Sec", "Gamma", "XML_Gyro_Ready"]
    )
    clean_clips: list[dict[str, Any]] = []
    for c in clips:
        item = {k: v for k, v in c.items() if k != "_resolved"}
        clean_clips.append(item)
        writer.writerow(
            [
                item["name"],
                item["size_mb"],
                item["creation_date"],
                item["codec"],
                item["fps"],
                item["duration_sec"],
                item["gamma"],
                "YES" if item["catalyst_gyro_ready"] else "NO",
            ]
        )

    return {
        "ok": True,
        "root": str(root),
        "clip_count": len(clean_clips),
        "gyro_xml_ready_count": gyro_ready_count,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "clips": clean_clips,
        "csv_index": csv_buf.getvalue(),
        "readonly_safe": True,
    }


# ---------------------------------------------------------------------------
# 6. Personal Self-Use SD Health Guardian & 1-Click Safe Rollback
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def list_sd_backups(sd_root: str | Path) -> list[dict[str, Any]]:
    """List timestamped .zve10_creator_backup restore snapshots on an SD card."""
    root = Path(sd_root)
    bdir = root / ".zve10_creator_backup"
    if not bdir.exists() or not bdir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for child in sorted(bdir.iterdir(), reverse=True):
        if not child.is_dir():
            continue
        files = [p for p in child.rglob("*") if p.is_file()]
        out.append(
            {
                "backup_name": child.name,
                "file_count": len(files),
                "folders": sorted({p.relative_to(child).parts[0] for p in files}),
            }
        )
    return out


def audit_sd_card_health(sd_root: str | Path) -> dict[str, Any]:
    """Strictly read-only SD card pre-shoot health check & remaining 4K recording time."""
    root = Path(sd_root)
    if not root.exists():
        raise FileNotFoundError(f"SD path not found: {root}")

    usage = shutil.disk_usage(root)
    free_gb = round(usage.free / (1024**3), 2)
    total_gb = round(usage.total / (1024**3), 2)

    # 100 Mbps = 12.5 MB/s = 0.75 GB/min; 60 Mbps = 0.45 GB/min; 50 Mbps = 0.375 GB/min
    rem_4k_100m = int(usage.free / (100_000_000 / 8.0 * 60.0))
    rem_4k_60m = int(usage.free / (60_000_000 / 8.0 * 60.0))
    rem_1080_50m = int(usage.free / (50_000_000 / 8.0 * 60.0))

    zero_byte_files: list[str] = []
    for sub in ("DCIM", "PRIVATE"):
        p_sub = root / sub
        if p_sub.exists():
            for f in p_sub.rglob("*"):
                if f.is_file() and f.stat().st_size == 0:
                    zero_byte_files.append(f.relative_to(root).as_posix())

    has_sony_layout = (root / "DCIM").exists() or (root / "PRIVATE" / "M4ROOT").exists()
    backups = list_sd_backups(root)

    score = 100
    warnings_zh: list[str] = []
    if free_gb < 4.0:
        score -= 35
        warnings_zh.append(
            f"剩余空间偏紧（{free_gb} GB），拍 4K 100Mbps 仅剩约 {rem_4k_100m} 分钟，建议先备份清空。"
        )
    elif free_gb < 12.0:
        score -= 12
        warnings_zh.append(
            f"剩余空间 {free_gb} GB（4K 100Mbps 约 {rem_4k_100m} 分钟），长拍建议备第二张卡。"
        )
    if zero_byte_files:
        score -= 25
        warnings_zh.append(
            f"发现 {len(zero_byte_files)} 个 0 字节异常文件，可能为上次断电中断写入，建议备份后在相机内重新格式化。"
        )
    if not has_sony_layout:
        score -= 10
        warnings_zh.append("未发现标准索尼 DCIM / PRIVATE 目录，首次使用建议先在相机菜单内格式化。")

    score = max(0, min(100, score))
    verdict_zh = (
        f"状态极佳（{score}/100）：可放心出门拍摄（4K 100Mbps 剩余约 {rem_4k_100m} 分钟）。"
        if score >= 85
        else f"注意检查（{score}/100）：请先处理下方提示再开拍。"
    )
    return {
        "ok": True,
        "sd_root": str(root),
        "health_score": score,
        "verdict_zh": verdict_zh,
        "free_gb": free_gb,
        "total_gb": total_gb,
        "remaining_minutes": {
            "4k_100mbps": rem_4k_100m,
            "4k_60mbps": rem_4k_60m,
            "1080p_50mbps": rem_1080_50m,
        },
        "has_sony_layout": has_sony_layout,
        "zero_byte_files": zero_byte_files,
        "backup_snapshots": backups,
        "warnings_zh": warnings_zh,
        "readonly_on_sd": True,
    }


_RESTORABLE_TOP_DIRS = frozenset({"ZPLOOK", "ZPPOSE", "PROMPTER", "CINE_LUTS"})


def restore_sd_backup(
    sd_root: str | Path,
    backup_name: str,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Safely roll back an archived .zve10_creator_backup/<backup_name> snapshot.

    Strictly blocks path traversal and NEVER touches DCIM/ or PRIVATE/ media folders.
    """
    root = Path(sd_root).resolve()
    backup_base = (root / ".zve10_creator_backup").resolve()
    if "/" in backup_name or "\\" in backup_name or ".." in backup_name or not backup_name.strip():
        raise ValueError("Invalid backup snapshot name.")
    snap = (backup_base / backup_name).resolve()
    try:
        snap.relative_to(backup_base)
    except ValueError as exc:
        raise ValueError("Backup snapshot escapes backup directory.") from exc
    if not snap.exists() or not snap.is_dir():
        raise FileNotFoundError(f"Backup snapshot not found: {backup_name}")

    restored: list[str] = []
    skipped: list[str] = []
    for src in sorted(snap.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(snap)
        top = rel.parts[0] if rel.parts else ""
        if top not in _RESTORABLE_TOP_DIRS:
            skipped.append(rel.as_posix())
            continue
        dst = root / rel
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            if _sha256_file(src) != _sha256_file(dst):
                raise RuntimeError(f"SHA-256 mismatch while restoring {rel.as_posix()}")
        restored.append(rel.as_posix())

    return {
        "ok": True,
        "dry_run": dry_run,
        "backup_name": backup_name,
        "restored_files": restored,
        "skipped_protected_files": skipped,
        "dcim_private_untouched": True,
    }

"""Safe Roadmap Suite for ZVE10-CreatorOS v3.0.

100% non-destructive, zero-reflash, warranty-safe creator capabilities for both
Sony ZV-E10 (Gen 1) and ZV-E10 II:
  1. Super Burst Smart Culler (sharpness + exposure scoring & hero selection)
  2. Multi-Frame Noise Reduction (MFNR) & Focus Bracketing Fusion
  3. 7-Blend x 4-Aspect Non-Destructive Double Exposure Studio
  4. Simultaneous Dual HUD Analyzer (32-bin Luma Histogram + Electronic Level)
  5. Pre-Format SHA-256 SD Backup Integrity Verifier (strictly read-only on SD)
  6. Sandboxed Read-Only Mobile Companion Album Resolver (zero path traversal)
"""

from __future__ import annotations

import hashlib
import math
import socket
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from .easy_assistant import scan_sony_sd_media
from .exposure_lab import analyze_exposure

_MOBILE_PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".hif", ".heif", ".arw", ".dng"}
_MOBILE_VIDEO_EXTS = {".mp4", ".mov", ".mts"}

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageChops = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]

DOUBLE_EXPOSURE_MODES: tuple[str, ...] = (
    "screen",
    "lighten",
    "multiply",
    "overlay",
    "average",
    "add",
    "soft_light",
)

DOUBLE_EXPOSURE_ASPECTS: dict[str, tuple[int, int]] = {
    "3:2": (3, 2),
    "16:9": (16, 9),
    "4:3": (4, 3),
    "1:1": (1, 1),
}


def _require_pillow() -> None:
    if Image is None:
        raise RuntimeError("Pillow is required for ZVE10-CreatorOS v3.0 imaging features.")


def _open_rgb(item: str | Path | Any, *, max_side: int = 0) -> Any:
    _require_pillow()
    if isinstance(item, (str, Path)):
        img = Image.open(item).convert("RGB")
    else:
        img = item.convert("RGB")
    if max_side > 0 and max(img.width, img.height) > max_side:
        scale = max_side / max(img.width, img.height)
        img = img.resize(
            (max(32, int(round(img.width * scale))), max(32, int(round(img.height * scale))))
        )
    return img


@dataclass(frozen=True)
class BurstFrameScore:
    index: int
    label: str
    sharpness: float
    highlight_clip_pct: float
    shadow_clip_pct: float
    mean_luma: float
    quality_score: int
    is_hero: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "label": self.label,
            "sharpness": round(self.sharpness, 2),
            "highlight_clip_pct": round(self.highlight_clip_pct, 2),
            "shadow_clip_pct": round(self.shadow_clip_pct, 2),
            "mean_luma": round(self.mean_luma, 1),
            "quality_score": self.quality_score,
            "is_hero": self.is_hero,
        }


@dataclass(frozen=True)
class BurstCullReport:
    frame_count: int
    hero_index: int
    hero_label: str
    summary_zh: str
    frames: tuple[BurstFrameScore, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame_count": self.frame_count,
            "hero_index": self.hero_index,
            "hero_label": self.hero_label,
            "summary_zh": self.summary_zh,
            "frames": [f.to_dict() for f in self.frames],
        }


def score_frame_sharpness(img: Any) -> float:
    """Measure focus sharpness using 3x3 Laplacian edge energy on grayscale luminance."""
    _require_pillow()
    gray = _open_rgb(img, max_side=480).convert("L")
    edges = gray.filter(
        ImageFilter.Kernel(
            size=(3, 3),
            kernel=(0, -1, 0, -1, 4, -1, 0, -1, 0),
            scale=1,
            offset=128,
        )
    )
    hist = edges.histogram()
    total = sum(hist) or 1
    mean_sq = sum(((v - 128) ** 2) * c for v, c in enumerate(hist)) / total
    return float(mean_sq)


def cull_super_burst(
    frames: Sequence[str | Path | Any],
    labels: Sequence[str] | None = None,
) -> BurstCullReport:
    """Rank a super-burst photo sequence by focus sharpness and exposure health."""
    _require_pillow()
    if not frames:
        raise ValueError("At least one burst frame is required.")

    raw_metrics: list[tuple[int, str, float, float, float, float]] = []
    for idx, item in enumerate(frames):
        lbl = (
            labels[idx]
            if labels is not None and idx < len(labels)
            else (Path(item).name if isinstance(item, (str, Path)) else f"Frame {idx + 1}")
        )
        rgb = _open_rgb(item, max_side=640)
        sharp = score_frame_sharpness(rgb)
        exp = analyze_exposure(rgb)
        raw_metrics.append(
            (
                idx,
                lbl,
                sharp,
                exp.clipped_highlight_pct,
                exp.crushed_shadow_pct,
                exp.mean_ire * 2.55,
            )
        )

    max_sharp = max(m[2] for m in raw_metrics) or 1.0
    scored_temp: list[tuple[int, str, float, float, float, float, int]] = []
    for idx, lbl, sharp, hi_clip, lo_clip, luma in raw_metrics:
        sharp_norm = (sharp / max_sharp) * 70.0
        exp_health = max(0.0, 30.0 - hi_clip * 2.5 - lo_clip * 1.2)
        total_score = max(0, min(100, int(round(sharp_norm + exp_health))))
        scored_temp.append((idx, lbl, sharp, hi_clip, lo_clip, luma, total_score))

    hero_idx = max(scored_temp, key=lambda r: (r[6], r[2]))[0]
    hero_lbl = next(r[1] for r in scored_temp if r[0] == hero_idx)
    entries = tuple(
        BurstFrameScore(
            index=r[0],
            label=r[1],
            sharpness=r[2],
            highlight_clip_pct=r[3],
            shadow_clip_pct=r[4],
            mean_luma=r[5],
            quality_score=r[6],
            is_hero=(r[0] == hero_idx),
        )
        for r in scored_temp
    )
    summary_zh = (
        f"共扫描 {len(entries)} 张连拍素材，自动锁定最锐利且高光安全的主图："
        f"#{hero_idx + 1}（{hero_lbl}）。原始素材只读不改动。"
    )
    return BurstCullReport(
        frame_count=len(entries),
        hero_index=hero_idx,
        hero_label=hero_lbl,
        summary_zh=summary_zh,
        frames=entries,
    )


def render_burst_cull_sheet_png(
    frames: Sequence[str | Path | Any],
    report: BurstCullReport,
    *,
    thumb_w: int = 240,
    thumb_h: int = 160,
) -> bytes:
    """Render a side-by-side super-burst contact sheet highlighting the Hero frame."""
    _require_pillow()
    cols = min(4, max(1, len(frames)))
    rows = math.ceil(len(frames) / cols)
    pad = 14
    header_h = 46
    card_h = thumb_h + 38
    canvas = Image.new(
        "RGB",
        (pad + cols * (thumb_w + pad), header_h + pad + rows * (card_h + pad)),
        (16, 18, 24),
    )
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 14),
        f"SUPER BURST SMART CULLER  |  HERO: #{report.hero_index + 1} ({report.hero_label})",
        fill=(74, 222, 128),
    )
    for idx, item in enumerate(frames):
        sc = report.frames[idx]
        r_idx = idx // cols
        c_idx = idx % cols
        x0 = pad + c_idx * (thumb_w + pad)
        y0 = header_h + pad + r_idx * (card_h + pad)
        thumb = ImageOps.fit(_open_rgb(item, max_side=480), (thumb_w, thumb_h))
        canvas.paste(thumb, (x0, y0))
        border_col = (34, 197, 94) if sc.is_hero else (60, 68, 86)
        draw.rectangle([x0, y0, x0 + thumb_w - 1, y0 + thumb_h - 1], outline=border_col, width=3)
        tag = "HERO #1" if sc.is_hero else f"#{idx + 1}"
        draw.rectangle([x0, y0 + thumb_h, x0 + thumb_w - 1, y0 + card_h - 1], fill=(24, 28, 38))
        draw.text(
            (x0 + 6, y0 + thumb_h + 6),
            f"{tag}  Score {sc.quality_score}  Sharp {sc.sharpness:.0f}",
            fill=(74, 222, 128) if sc.is_hero else (226, 232, 240),
        )
        draw.text(
            (x0 + 6, y0 + thumb_h + 21),
            f"HiClip {sc.highlight_clip_pct:.1f}%  Luma {sc.mean_luma:.0f}",
            fill=(148, 163, 184),
        )
    buf = BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def stack_mfnr_denoise(
    frames: Sequence[str | Path | Any],
    *,
    max_side: int = 1280,
) -> tuple[Any, dict[str, Any]]:
    """Safe zero-brick Multi-Frame Noise Reduction (MFNR) across 2..8 burst frames.

    Averages aligned burst frames using trimmed/equal blending so random high-ISO
    sensor noise cancels while scene detail and highlight roll-off remain intact.
    """
    _require_pillow()
    if len(frames) < 2:
        raise ValueError("MFNR stacking requires at least 2 burst frames.")

    loaded = [_open_rgb(f, max_side=max_side) for f in frames[:8]]
    base_size = loaded[0].size
    aligned = [im if im.size == base_size else im.resize(base_size) for im in loaded]

    # Exact running average via Pillow Image.blend(acc, frame, 1 / (k + 1)) -> fast C path!
    acc = aligned[0].copy()
    for idx, frame in enumerate(aligned[1:], start=1):
        acc = Image.blend(acc, frame, 1.0 / (idx + 1))

    # Measure high-frequency noise reduction (variance of image - smoothed image)
    def _noise_metric(im: Any) -> float:
        gray = im.convert("L")
        smooth = gray.filter(ImageFilter.BoxBlur(1))
        diff = ImageChops.difference(gray, smooth)
        hist = diff.histogram()
        total = sum(hist) or 1
        return float(sum((v * v) * c for v, c in enumerate(hist)) / total)

    before_noise = _noise_metric(aligned[0])
    after_noise = _noise_metric(acc)
    reduction_pct = (
        max(0.0, (1.0 - after_noise / before_noise) * 100.0) if before_noise > 0 else 0.0
    )
    meta = {
        "frames_stacked": len(aligned),
        "width": base_size[0],
        "height": base_size[1],
        "single_frame_noise_var": round(before_noise, 2),
        "stacked_noise_var": round(after_noise, 2),
        "noise_reduction_pct": round(reduction_pct, 1),
        "readonly_safe": True,
    }
    return acc, meta


def stack_focus_bracket(
    frames: Sequence[str | Path | Any],
    *,
    patch_size: int = 7,
    max_side: int = 720,
) -> tuple[Any, dict[str, Any]]:
    """Safe Focus Bracketing Fusion selecting the sharpest focus plane per pixel."""
    _require_pillow()
    if len(frames) < 2:
        raise ValueError("Focus stacking requires at least 2 bracketed frames.")

    loaded = [_open_rgb(f, max_side=max_side) for f in frames[:8]]
    base_size = loaded[0].size
    aligned = [im if im.size == base_size else im.resize(base_size) for im in loaded]
    blur_radius = max(1, patch_size // 2)

    sharp_maps: list[bytes] = []
    rgb_bytes: list[bytes] = []
    for im in aligned:
        gray = im.convert("L")
        edges = gray.filter(
            ImageFilter.Kernel(
                size=(3, 3),
                kernel=(0, -1, 0, -1, 4, -1, 0, -1, 0),
                scale=1,
                offset=0,
            )
        )
        local_energy = edges.filter(ImageFilter.BoxBlur(blur_radius))
        sharp_maps.append(local_energy.tobytes())
        rgb_bytes.append(im.tobytes())

    n_pixels = base_size[0] * base_size[1]
    n_frames = len(aligned)
    out = bytearray(n_pixels * 3)
    win_counts = [0] * n_frames

    for p in range(n_pixels):
        best_f = 0
        best_e = sharp_maps[0][p]
        for f_idx in range(1, n_frames):
            e = sharp_maps[f_idx][p]
            if e > best_e:
                best_e = e
                best_f = f_idx
        win_counts[best_f] += 1
        off = p * 3
        src = rgb_bytes[best_f]
        out[off] = src[off]
        out[off + 1] = src[off + 1]
        out[off + 2] = src[off + 2]

    merged = Image.frombytes("RGB", base_size, bytes(out))
    meta = {
        "frames_fused": n_frames,
        "width": base_size[0],
        "height": base_size[1],
        "frame_contributions_pct": [round(c * 100.0 / max(1, n_pixels), 1) for c in win_counts],
        "readonly_safe": True,
    }
    return merged, meta


def _crop_to_aspect(img: Any, aspect: str) -> Any:
    if aspect not in DOUBLE_EXPOSURE_ASPECTS:
        raise ValueError(
            f"Unsupported aspect {aspect!r}; expected one of {tuple(DOUBLE_EXPOSURE_ASPECTS)}"
        )
    aw, ah = DOUBLE_EXPOSURE_ASPECTS[aspect]
    target_ratio = aw / ah
    w, h = img.size
    cur_ratio = w / max(1, h)
    if abs(cur_ratio - target_ratio) < 1e-3:
        return img
    if cur_ratio > target_ratio:
        new_w = max(1, int(round(h * target_ratio)))
        left = (w - new_w) // 2
        return img.crop((left, 0, left + new_w, h))
    new_h = max(1, int(round(w / target_ratio)))
    top = (h - new_h) // 2
    return img.crop((0, top, w, top + new_h))


def compose_double_exposure(
    img_a: str | Path | Any,
    img_b: str | Path | Any,
    *,
    blend_mode: str = "screen",
    aspect: str = "3:2",
    alpha: float = 0.55,
    max_side: int = 1200,
) -> Any:
    """Non-destructive Double Exposure with 7 blend modes and 4 aspect ratios."""
    _require_pillow()
    if blend_mode not in DOUBLE_EXPOSURE_MODES:
        raise ValueError(
            f"Unsupported blend_mode {blend_mode!r}; expected one of {DOUBLE_EXPOSURE_MODES}"
        )
    a = _crop_to_aspect(_open_rgb(img_a, max_side=max_side), aspect)
    b = ImageOps.fit(_open_rgb(img_b, max_side=max_side), a.size)
    mix = max(0.0, min(1.0, float(alpha)))

    if blend_mode == "screen":
        blended = ImageChops.screen(a, b)
    elif blend_mode == "lighten":
        blended = ImageChops.lighter(a, b)
    elif blend_mode == "multiply":
        blended = ImageChops.multiply(a, b)
    elif blend_mode == "overlay":
        blended = ImageChops.overlay(a, b)
    elif blend_mode == "average":
        blended = Image.blend(a, b, mix)
        return blended
    elif blend_mode == "add":
        blended = ImageChops.add(a, b, scale=1.35)
    else:  # soft_light
        blended = ImageChops.soft_light(a, b)

    return Image.blend(a, blended, mix)


@dataclass(frozen=True)
class DualHudAnalysis:
    bins_32: tuple[int, ...]
    highlight_clip: bool
    shadow_clip: bool
    estimated_roll_deg: float
    is_level: bool
    mean_luma: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "bins_32": list(self.bins_32),
            "highlight_clip": self.highlight_clip,
            "shadow_clip": self.shadow_clip,
            "estimated_roll_deg": round(self.estimated_roll_deg, 2),
            "is_level": self.is_level,
            "mean_luma": round(self.mean_luma, 1),
        }


def analyze_dual_hud(img: str | Path | Any) -> DualHudAnalysis:
    """Compute simultaneous 32-bin histogram and electronic horizon level telemetry."""
    _require_pillow()
    rgb = _open_rgb(img, max_side=480)
    gray = rgb.convert("L")
    raw_hist = gray.histogram()
    bins_raw = [sum(raw_hist[i * 8 : (i + 1) * 8]) for i in range(32)]
    peak = max(bins_raw) or 1
    bins_norm = tuple(min(100, int(round(v * 100 / peak))) for v in bins_raw)

    exp = analyze_exposure(rgb)
    # Estimate dominant horizon tilt via Sobel-like gradient structure tensor on a fast thumbnail
    small = gray.resize((96, 64))
    px = small.tobytes()
    sxx = 0.0
    syy = 0.0
    sxy = 0.0
    for y in range(1, 63):
        row_up = (y - 1) * 96
        row_mid = y * 96
        row_dn = (y + 1) * 96
        for x in range(1, 95):
            gx = float(px[row_mid + x + 1] - px[row_mid + x - 1])
            gy = float(px[row_dn + x] - px[row_up + x])
            # Focus on near-horizontal strong edges (|gy| > |gx|)
            if abs(gy) > 12.0 and abs(gy) > abs(gx) * 1.2:
                sxx += gx * gx
                syy += gy * gy
                sxy += gx * gy

    if syy + sxx > 1e-3:
        angle_rad = 0.5 * math.atan2(2.0 * sxy, syy - sxx)
        roll_deg = max(-15.0, min(15.0, math.degrees(angle_rad)))
    else:
        roll_deg = 0.0

    return DualHudAnalysis(
        bins_32=bins_norm,
        highlight_clip=exp.clipped_highlight_pct >= 2.0 or bins_norm[31] >= 85,
        shadow_clip=exp.crushed_shadow_pct >= 2.0 or bins_norm[0] >= 85,
        estimated_roll_deg=roll_deg,
        is_level=abs(roll_deg) <= 1.2,
        mean_luma=exp.mean_ire * 2.55,
    )


def render_dual_hud_preview_png(img: str | Path | Any) -> tuple[bytes, DualHudAnalysis]:
    """Render simultaneous bottom-left Histogram + bottom-right Electronic Level HUD preview."""
    _require_pillow()
    canvas = ImageOps.fit(_open_rgb(img, max_side=640), (640, 480)).convert("RGBA")
    hud = analyze_dual_hud(canvas)
    ov = Image.new("RGBA", (640, 480), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Bottom-left 32-bin Luma Histogram box (non-overlapping with center framing)
    hx0, hy0, hw, hh = 14, 376, 176, 90
    draw.rectangle(
        [hx0, hy0, hx0 + hw, hy0 + hh], fill=(10, 12, 18, 175), outline=(148, 163, 184, 210)
    )
    draw.text((hx0 + 8, hy0 + 5), "HISTOGRAM (LIVE)", fill=(226, 232, 240, 255))
    bar_w = (hw - 16) / 32.0
    for idx, val in enumerate(hud.bins_32):
        bh = int(round((val / 100.0) * (hh - 28)))
        bx0 = int(hx0 + 8 + idx * bar_w)
        bx1 = max(bx0 + 1, int(hx0 + 8 + (idx + 1) * bar_w) - 1)
        col = (248, 113, 113, 240) if idx >= 30 and hud.highlight_clip else (248, 250, 252, 225)
        draw.rectangle([bx0, hy0 + hh - 6 - bh, bx1, hy0 + hh - 6], fill=col)

    # Bottom-right Electronic Horizon Level box
    lx0, ly0, lw, lh = 450, 376, 176, 90
    lvl_col = (74, 222, 128, 255) if hud.is_level else (251, 191, 36, 255)
    draw.rectangle([lx0, ly0, lx0 + lw, ly0 + lh], fill=(10, 12, 18, 175), outline=lvl_col)
    draw.text(
        (lx0 + 8, ly0 + 5),
        f"LEVEL {hud.estimated_roll_deg:+.1f} deg",
        fill=lvl_col,
    )
    cx, cy = lx0 + lw // 2, ly0 + 52
    draw.line([lx0 + 18, cy, lx0 + lw - 18, cy], fill=(100, 116, 139, 180), width=1)
    rad = math.radians(hud.estimated_roll_deg)
    dx = int(round(56 * math.cos(rad)))
    dy = int(round(56 * math.sin(rad)))
    draw.line([cx - dx, cy - dy, cx + dx, cy + dy], fill=lvl_col, width=4)
    draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=lvl_col)

    out = Image.alpha_composite(canvas, ov).convert("RGB")
    buf = BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue(), hud


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


@dataclass(frozen=True)
class BackupVerifyReport:
    sd_root: str
    dest_root: str
    total_sd_files: int
    verified_ok: int
    missing_files: tuple[str, ...]
    mismatched_files: tuple[str, ...]
    safe_to_format: bool
    verdict_zh: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "sd_root": self.sd_root,
            "dest_root": self.dest_root,
            "total_sd_files": self.total_sd_files,
            "verified_ok": self.verified_ok,
            "missing_files": list(self.missing_files),
            "mismatched_files": list(self.mismatched_files),
            "safe_to_format": self.safe_to_format,
            "verdict_zh": self.verdict_zh,
            "readonly_on_sd": True,
        }


def verify_sd_backup_integrity(
    sd_root: str | Path,
    dest_root: str | Path,
) -> BackupVerifyReport:
    """Strictly read-only SHA-256 verification before formatting a Sony SD card."""
    sd = Path(sd_root)
    dst = Path(dest_root)
    scan = scan_sony_sd_media(sd)
    items = scan["items"]

    verified_ok = 0
    missing: list[str] = []
    mismatched: list[str] = []

    for it in items:
        src = Path(it["src"])
        subpath = str(it["target_subpath"])
        expected_dst = dst / subpath
        if not expected_dst.exists():
            missing.append(subpath)
        elif _sha256_file(src) != _sha256_file(expected_dst):
            mismatched.append(subpath)
        else:
            verified_ok += 1

        if it.get("sidecar_xml"):
            xml_src = Path(it["sidecar_xml"])
            xml_dst = expected_dst.with_name(xml_src.name)
            xml_rel = xml_dst.relative_to(dst).as_posix()
            if not xml_dst.exists():
                missing.append(xml_rel)
            elif _sha256_file(xml_src) != _sha256_file(xml_dst):
                mismatched.append(xml_rel)
            else:
                verified_ok += 1

    total = verified_ok + len(missing) + len(mismatched)
    safe = total > 0 and not missing and not mismatched
    if total == 0:
        verdict = "未在 SD 卡中检测到照片或视频素材，无需格式化。"
    elif safe:
        verdict = f"安全通过：全部 {verified_ok} 个文件（含 XML 伴随元数据）SHA-256 字节 100% 一致，可安心格式化 SD 卡。"
    else:
        verdict = f"请勿格式化！缺失 {len(missing)} 个、校验不一致 {len(mismatched)} 个文件，请先重新执行安全备份。"
    return BackupVerifyReport(
        sd_root=str(sd),
        dest_root=str(dst),
        total_sd_files=total,
        verified_ok=verified_ok,
        missing_files=tuple(missing),
        mismatched_files=tuple(mismatched),
        safe_to_format=safe,
        verdict_zh=verdict,
    )


def get_local_lan_ip() -> str:
    """Detect local LAN IPv4 address for mobile companion access (no external traffic)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        ip = str(sock.getsockname()[0])
        return ip if ip and not ip.startswith("127.") else "127.0.0.1"
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def list_mobile_album_items(
    media_root: str | Path,
    *,
    limit: int = 36,
) -> list[dict[str, Any]]:
    """Read-only directory scan of photos/videos for the zero-install mobile album."""
    root = Path(media_root).resolve()
    if not root.exists() or not root.is_dir():
        return []
    allowed = _MOBILE_PHOTO_EXTS | _MOBILE_VIDEO_EXTS
    files = [
        p
        for p in root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in allowed
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
    ]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[dict[str, Any]] = []
    for p in files[: max(1, limit)]:
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        out.append(
            {
                "rel_path": rel,
                "name": p.name,
                "kind": "video" if ext in _MOBILE_VIDEO_EXTS else "photo",
                "ext": ext,
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
            }
        )
    return out


def safe_resolve_album_file(media_root: str | Path, rel_path: str) -> Path:
    """Resolve a mobile album download path while strictly blocking path traversal."""
    root = Path(media_root).resolve()
    cleaned = rel_path.lstrip("/\\")
    candidate = (root / cleaned).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Path escapes read-only album root.") from exc
    if not candidate.is_file():
        raise FileNotFoundError(f"Album file not found: {rel_path}")
    return candidate

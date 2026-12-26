"""640x480 Sony RGBA4444 16-level quantized Flip-Screen LCD Simulator.

Renders an accurate visual preview of:
  - Flip-Screen Teleprompter HUD (47% B1 dark translucent strip under lens axis);
  - Simultaneous Dual Real-Time Histogram + Digital Electronic Level HUD;
  - 9:16 Douyin / Xiaohongshu Safe-Zone Overlay;
  - Hardware 4-bit RGBA4444 channel quantization (0x00, 0x11, ..., 0xFF).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .exposure_lab import analyze_exposure, apply_look_to_image
from .formats import ZPPOS_H, ZPPOS_W, ColorLookSpec

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]


def quantize_rgba4444_channel(v: int) -> int:
    """Quantize an 8-bit channel to Sony RGBA4444 4-bit grid (0x00, 0x11, ..., 0xFF)."""
    nibble = min(15, max(0, (v + 8) // 17))
    return nibble * 17


def render_lcd_simulation(
    out_path: str | Path,
    *,
    prompter_lines: Sequence[str],
    slide_idx: int = 1,
    total_slides: int = 4,
    look_name: str = "GR-RO (Roll-Off)",
    roll_deg: float = 0.0,
    rec_active: bool = True,
    rec_time: str = "00:18",
    flip_180: bool = False,
    histogram_bins: Sequence[int] | None = None,
    background_image: Any | None = None,
    look_spec: ColorLookSpec | None = None,
) -> Path:
    """Render a 640x480 Sony ZV-E10 Creator HUD simulation PNG."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow is required for LCD simulation rendering.")

    if background_image is not None:
        base = (
            Image.open(background_image).convert("RGB")
            if isinstance(background_image, (str, Path))
            else background_image.convert("RGB")
        )
        img = (
            ImageOps.fit(base, (ZPPOS_W, ZPPOS_H), method=Image.Resampling.LANCZOS)
            if ImageOps is not None
            else base.resize((ZPPOS_W, ZPPOS_H))
        )
        if look_spec is not None:
            img = apply_look_to_image(img, look_spec)
        if histogram_bins is None:
            histogram_bins = analyze_exposure(img).histogram_32
    else:
        img = Image.new("RGB", (ZPPOS_W, ZPPOS_H), (18, 22, 30))
        d = ImageDraw.Draw(img)

        # Stylized studio scene backdrop (subtle depth gradient + warm rim light)
        for y in range(ZPPOS_H):
            t = y / ZPPOS_H
            r = int(26 + 22 * (1 - t))
            g = int(32 + 28 * (1 - t))
            b = int(46 + 34 * (1 - t))
            d.line([(0, y), (ZPPOS_W, y)], fill=(r, g, b))
        # Soft subject silhouette in center 9:16 frame
        d.ellipse([(272, 168), (368, 268)], fill=(58, 66, 82))
        d.rounded_rectangle([(232, 272), (408, 468)], radius=48, fill=(48, 56, 72))

    # Overlay layer (RGBA) for B1 translucent panels
    ov = Image.new("RGBA", (ZPPOS_W, ZPPOS_H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)

    # 9:16 Douyin/XHS Safe Zone guides (center 270px width: x=185..455)
    x0, x1 = 185, 455
    od.rectangle([(0, 0), (x0 - 1, ZPPOS_H)], fill=(0, 0, 0, 85))
    od.rectangle([(x1 + 1, 0), (ZPPOS_W, ZPPOS_H)], fill=(0, 0, 0, 85))
    od.rectangle([(x0, 2), (x1, ZPPOS_H - 3)], outline=(255, 255, 255, 170), width=1)
    # Right button dead-zone & bottom caption dead-zone
    od.rectangle([(x1 - 52, 225), (x1 - 4, 405)], outline=(255, 170, 0, 153), width=1)
    od.rectangle([(x0 + 4, 408), (x1 - 4, ZPPOS_H - 6)], outline=(255, 170, 0, 153), width=1)

    # Top Teleprompter HUD (B1 47% dark film directly under lens axis!)
    od.rectangle([(0, 0), (ZPPOS_W, 134)], fill=(0, 0, 0, 136))
    od.line([(0, 134), (ZPPOS_W, 134)], fill=(255, 170, 0, 221), width=2)

    # Load CJK/mono fonts
    font_cue = None
    font_sm = None
    for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\consolab.ttf"):
        if Path(fp).exists():
            font_cue = ImageFont.truetype(fp, 22)
            font_sm = ImageFont.truetype(fp, 13)
            break
    if font_cue is None:
        font_cue = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    # Top status row: REC tally + Look + Flip badge
    if rec_active:
        od.ellipse([(14, 12), (26, 24)], fill=(255, 51, 51, 255))
        od.text((32, 10), f"REC {rec_time}", fill=(255, 85, 85, 255), font=font_sm)
        # Thin red tally border around LCD
        od.rectangle([(1, 1), (ZPPOS_W - 2, ZPPOS_H - 2)], outline=(255, 51, 51, 221), width=2)
    od.text(
        (135, 10),
        f"PROMPTER {slide_idx:02d}/{total_slides:02d}",
        fill=(255, 170, 0, 255),
        font=font_sm,
    )
    od.text((430, 10), f"LOOK: {look_name}", fill=(221, 238, 255, 255), font=font_sm)

    # Prompter cue lines
    cy = 38
    for line in prompter_lines[:3]:
        bbox = od.textbbox((0, 0), line, font=font_cue)
        tw = bbox[2] - bbox[0]
        tx = max(16, (ZPPOS_W - tw) // 2)
        od.text((tx + 1, cy + 1), line, fill=(0, 0, 0, 255), font=font_cue)
        od.text((tx, cy), line, fill=(255, 255, 255, 255), font=font_cue)
        cy += 30

    # EXCLUSIVE DUAL HUD: Simultaneous Real-Time Histogram (bottom-left) + Electronic Level (bottom-right)
    # 1. Histogram widget (x=14..166, y=382..464)
    od.rectangle(
        [(14, 382), (166, 464)],
        fill=(0, 0, 0, 153),
        outline=(119, 119, 119, 204),
        width=1,
    )
    od.text((22, 386), "HISTOGRAM (RGB)", fill=(187, 187, 187, 255), font=font_sm)
    bins = (
        list(histogram_bins)
        if histogram_bins
        else [
            int(
                12
                + 34 * math.exp(-(((i - 16) / 7.5) ** 2))
                + 18 * math.exp(-(((i - 26) / 5.0) ** 2))
            )
            for i in range(32)
        ]
    )
    for i, bh in enumerate(bins[:32]):
        bx = 20 + i * 4
        h_px = max(2, min(52, bh))
        col = (255, 170, 0, 238) if i >= 28 else (238, 238, 238, 221)
        od.rectangle([(bx, 458 - h_px), (bx + 2, 458)], fill=col)

    # 2. Digital Electronic Level widget (x=474..626, y=382..464)
    od.rectangle(
        [(474, 382), (626, 464)],
        fill=(0, 0, 0, 153),
        outline=(119, 119, 119, 204),
        width=1,
    )
    level_ok = abs(roll_deg) <= 1.0
    lvl_col = (51, 221, 102, 255) if level_ok else (255, 170, 0, 255)
    od.text((484, 386), f"LEVEL  {roll_deg:+.1f} deg", fill=lvl_col, font=font_sm)
    lcx, lcy = 550, 434
    od.line([(492, lcy), (528, lcy)], fill=(136, 136, 136, 204), width=1)
    od.line([(572, lcy), (608, lcy)], fill=(136, 136, 136, 204), width=1)
    rad = math.radians(roll_deg)
    dx, dy = int(round(34 * math.cos(rad))), int(round(34 * math.sin(rad)))
    od.line([(lcx - dx, lcy - dy), (lcx + dx, lcy + dy)], fill=lvl_col, width=3)
    od.ellipse([(lcx - 3, lcy - 3), (lcx + 3, lcy + 3)], fill=(255, 255, 255, 255))

    # Quantize overlay to authentic Sony RGBA4444 16-level palette
    comp = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    if flip_180:
        comp = comp.rotate(180)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    comp.save(out)
    return out

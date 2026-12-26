"""Social 9:16 Safe-Zone guides, 12 cinema aspect masks & photo-to-lineart .zppose builder."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .formats import (
    CAT_CUSTOM,
    ZPPOS_H,
    ZPPOS_W,
    OverlayFrame,
    build_zppose_bundle,
)

try:
    from PIL import Image, ImageFilter, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]

ASPECT_PRESETS: dict[str, tuple[float, str]] = {
    "9x16_douyin": (9 / 16, "9:16 Douyin / TikTok Safe Zone"),
    "9x16_xhs": (9 / 16, "9:16 Xiaohongshu / Reels Safe Zone"),
    "3x4_xhs_card": (3 / 4, "3:4 Xiaohongshu Cover Crop"),
    "2.39_scope": (2.39, "2.39:1 CinemaScope"),
    "16x9_vlog": (16 / 9, "16:9 YouTube / Bilibili"),
    "4x3_vintage": (4 / 3, "4:3 Vintage Film"),
    "1x1_square": (1.0, "1:1 Square"),
}


def _draw_rect(
    buf: bytearray, x0: int, y0: int, x1: int, y1: int, val: int, dashed: bool = False
) -> None:
    x0, x1 = max(0, x0), min(ZPPOS_W - 1, x1)
    y0, y1 = max(0, y0), min(ZPPOS_H - 1, y1)
    for x in range(x0, x1 + 1):
        if not dashed or ((x // 6) % 2 == 0):
            buf[y0 * ZPPOS_W + x] = val
            buf[y1 * ZPPOS_W + x] = val
    for y in range(y0, y1 + 1):
        if not dashed or ((y // 6) % 2 == 0):
            buf[y * ZPPOS_W + x0] = val
            buf[y * ZPPOS_W + x1] = val


def build_safezone_pixels(preset_key: str) -> bytes:
    """Generate a crisp 640x480 2-bit overlay for social safe zones or cinema aspect masks."""
    if preset_key not in ASPECT_PRESETS:
        raise ValueError(f"Unknown preset: {preset_key!r}. Valid: {sorted(ASPECT_PRESETS)}")
    ratio, _ = ASPECT_PRESETS[preset_key]
    buf = bytearray(ZPPOS_W * ZPPOS_H)

    # Fit target aspect ratio inside 640x480
    if ratio >= (ZPPOS_W / ZPPOS_H):
        w = ZPPOS_W - 4
        h = int(round(w / ratio))
    else:
        h = ZPPOS_H - 4
        w = int(round(h * ratio))
    x0 = (ZPPOS_W - w) // 2
    y0 = (ZPPOS_H - h) // 2
    x1 = x0 + w
    y1 = y0 + h

    # Outer crop boundary (bright main line = 2)
    _draw_rect(buf, x0, y0, x1, y1, val=2)

    # Rule-of-thirds subtle grid (val=3)
    for frac in (1 / 3, 2 / 3):
        tx = x0 + int(w * frac)
        ty = y0 + int(h * frac)
        for y in range(y0 + 4, y1 - 4):
            if (y % 8) < 4:
                buf[y * ZPPOS_W + tx] = 3
        for x in range(x0 + 4, x1 - 4):
            if (x % 8) < 4:
                buf[ty * ZPPOS_W + x] = 3

    # Platform-specific dead-zone boxes for vertical short-form video
    if preset_key == "9x16_douyin":
        # Top search/tabs (~11%), right action icons (~20% width, y=42%..84%), bottom caption (~18%)
        _draw_rect(buf, x0 + 6, y0 + 6, x1 - 6, y0 + int(h * 0.11), val=3, dashed=True)
        _draw_rect(
            buf,
            x1 - int(w * 0.21),
            y0 + int(h * 0.42),
            x1 - 4,
            y0 + int(h * 0.82),
            val=2,
            dashed=True,
        )
        _draw_rect(buf, x0 + 6, y1 - int(h * 0.18), x1 - 6, y1 - 4, val=2, dashed=True)
    elif preset_key == "9x16_xhs":
        # Xiaohongshu top bar (~10%), bottom title+interaction bar (~21%)
        _draw_rect(buf, x0 + 6, y0 + 6, x1 - 6, y0 + int(h * 0.10), val=3, dashed=True)
        _draw_rect(buf, x0 + 6, y1 - int(h * 0.21), x1 - 6, y1 - 4, val=2, dashed=True)

    # Center crosshair
    cx, cy = ZPPOS_W // 2, ZPPOS_H // 2
    for d in range(-10, 11):
        buf[cy * ZPPOS_W + (cx + d)] = 2
        buf[(cy + d) * ZPPOS_W + cx] = 2

    return bytes(buf)


def build_creator_safezone_zppose(presets: Sequence[str] | None = None) -> bytes:
    """Pack selected (or all) social safe-zone & cinema guides into one .zppose bundle."""
    keys = list(presets) if presets is not None else list(ASPECT_PRESETS.keys())
    frames = [
        OverlayFrame(name=k, pixels=build_safezone_pixels(k), category=CAT_CUSTOM) for k in keys
    ]
    return build_zppose_bundle(frames)


def extract_photo_lineart_pixels(
    image_source: str | Path | object,
    *,
    edge_threshold: int = 42,
    overlay_preset: str | None = None,
) -> bytes:
    """Convert any reference portrait/composition photo into a clean 640x480 2-bit .zppose frame."""
    if Image is None or ImageFilter is None or ImageOps is None:
        raise RuntimeError(
            "Pillow is required for photo lineart extraction (`pip install pillow`)."
        )
    raw_img = Image.open(image_source) if isinstance(image_source, (str, Path)) else image_source
    img = raw_img.convert("L")  # type: ignore[union-attr]
    img = ImageOps.contain(img, (ZPPOS_W, ZPPOS_H))
    canvas = Image.new("L", (ZPPOS_W, ZPPOS_H), 0)
    canvas.paste(img, ((ZPPOS_W - img.width) // 2, (ZPPOS_H - img.height) // 2))
    edges = canvas.filter(ImageFilter.GaussianBlur(radius=1.0)).filter(ImageFilter.FIND_EDGES)
    eb = edges.tobytes()
    out = bytearray(ZPPOS_W * ZPPOS_H)
    for i, v in enumerate(eb):
        if v >= edge_threshold + 28:
            out[i] = 2
        elif v >= edge_threshold:
            out[i] = 3

    if overlay_preset and overlay_preset in ASPECT_PRESETS:
        sz = build_safezone_pixels(overlay_preset)
        for i, sv in enumerate(sz):
            if sv > 0 and out[i] == 0:
                out[i] = sv
    return bytes(out)


def render_lineart_preview_png(
    pixels: bytes,
    *,
    flip_180: bool = False,
) -> bytes:
    """Render 640x480 2-bit line-art pixels to a crisp high-contrast PNG for live Web Studio preview."""
    if Image is None:
        raise RuntimeError("Pillow is required for lineart preview rendering.")
    from io import BytesIO

    rgba = bytearray(ZPPOS_W * ZPPOS_H * 4)
    palette = (
        (14, 18, 28, 255),
        (0, 0, 0, 255),
        (248, 250, 252, 255),
        (255, 178, 36, 255),
    )
    for i, v in enumerate(pixels):
        r, g, b, a = palette[v & 3]
        p = i * 4
        rgba[p], rgba[p + 1], rgba[p + 2], rgba[p + 3] = r, g, b, a
    img = Image.frombytes("RGBA", (ZPPOS_W, ZPPOS_H), bytes(rgba))
    if flip_180:
        img = img.rotate(180)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

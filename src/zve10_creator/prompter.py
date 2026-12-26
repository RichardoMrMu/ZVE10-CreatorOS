"""Flip-screen Teleprompter script slicer & zero-reflash .zppose binary compiler.

Turns any Douyin / Xiaohongshu / YouTube spoken script into:
  1. SD-card `PROMPTER/*.txt` cues for native C99 auto-scroll HUD (`overlay_prompter.c`);
  2. Ready-to-use binary `ZPPOS01` `.zppose` card deck so creators can flip script cards
     directly on a real ZV-E10 flip screen today using the W/T zoom rocker (0 reflashing!).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from .formats import (
    CAT_CUSTOM,
    ZPPOS_H,
    ZPPOS_W,
    OverlayFrame,
    build_zppose_bundle,
)

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]


@dataclass
class PrompterSlide:
    index: int
    lines: list[str]
    char_count: int
    est_seconds: float


@dataclass
class PrompterPlan:
    title: str
    slides: list[PrompterSlide]
    total_chars: int
    total_seconds: float
    wpm: int


def _weighted_char_len(text: str) -> float:
    return sum(1.0 if ord(ch) > 127 else 0.55 for ch in text)


def slice_script(
    script_text: str,
    *,
    title: str = "Creator Script",
    max_line_units: float = 16.0,
    max_lines_per_slide: int = 3,
    wpm: int = 210,
) -> PrompterPlan:
    """Split a Chinese/English spoken script into crisp 2-3 line camera-HUD cards."""
    raw_blocks = [
        b.strip() for b in re.split(r"\n\s*---+\s*\n|\n{2,}", script_text.strip()) if b.strip()
    ]
    slides: list[PrompterSlide] = []

    for block in raw_blocks:
        # Split sentences gently while keeping punctuation attached
        sentences = [s.strip() for s in re.split(r"(?<=[。！？!?\n])", block) if s.strip()]
        wrapped_lines: list[str] = []
        for sent in sentences:
            sent = re.sub(r"\s+", " ", sent).strip()
            cur = ""
            cur_u = 0.0
            for ch in sent:
                u = 1.0 if ord(ch) > 127 else 0.55
                if cur and cur_u + u > max_line_units:
                    wrapped_lines.append(cur.strip())
                    cur = ch
                    cur_u = u
                else:
                    cur += ch
                    cur_u += u
            if cur.strip():
                wrapped_lines.append(cur.strip())
            # Balance orphan trailing line (<= 2 units like a dangling char + punctuation)
            if len(wrapped_lines) >= 2 and _weighted_char_len(wrapped_lines[-1]) <= 2.2:
                prev = wrapped_lines[-2]
                tail = wrapped_lines[-1]
                if len(prev) > 4:
                    wrapped_lines[-2] = prev[:-2].rstrip()
                    wrapped_lines[-1] = prev[-2:] + tail

        for i in range(0, len(wrapped_lines), max_lines_per_slide):
            chunk = wrapped_lines[i : i + max_lines_per_slide]
            chars = sum(len(x.replace(" ", "")) for x in chunk)
            sec = max(1.5, round(chars / max(wpm / 60.0, 1.0), 1))
            slides.append(
                PrompterSlide(
                    index=len(slides) + 1,
                    lines=chunk,
                    char_count=chars,
                    est_seconds=sec,
                )
            )

    total_chars = sum(s.char_count for s in slides)
    total_sec = round(sum(s.est_seconds for s in slides), 1)
    return PrompterPlan(
        title=title,
        slides=slides,
        total_chars=total_chars,
        total_seconds=total_sec,
        wpm=wpm,
    )


def export_prompter_txt(plan: PrompterPlan) -> str:
    """Format script plan for SD-card `PROMPTER/*.txt` consumption by overlay_prompter.c."""
    out = [
        f"# TITLE: {plan.title}",
        f"# SLIDES: {len(plan.slides)} | EST_SECONDS: {plan.total_seconds} | WPM: {plan.wpm}",
        "",
    ]
    for s in plan.slides:
        out.append(f"[{s.index:02d}/{len(plan.slides):02d} ~{s.est_seconds:.0f}s]")
        out.extend(s.lines)
        out.append("---")
    return "\n".join(out).strip() + "\n"


def _load_cjk_font(size: int) -> object:
    if ImageFont is None:
        return None
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _render_slide_pixels_pure(slide: PrompterSlide, total: int, include_9x16: bool) -> bytes:
    """Fallback pure-Python 640x480 2-bit rasterizer when Pillow is not installed."""
    buf = bytearray(ZPPOS_W * ZPPOS_H)
    # Top HUD bar frame directly under lens axis (y=16..136, x=60..580)
    for x in range(60, 580):
        buf[16 * ZPPOS_W + x] = 2
        buf[136 * ZPPOS_W + x] = 2
    for y in range(16, 137):
        buf[y * ZPPOS_W + 60] = 2
        buf[y * ZPPOS_W + 579] = 2
    # Progress indicator ticks for slide index
    bar_w = int(500 * slide.index / max(total, 1))
    for y in range(22, 26):
        for x in range(70, 70 + bar_w):
            buf[y * ZPPOS_W + x] = 3
    if include_9x16:
        # 9:16 vertical crop guides inside 640x480 (width = 480 * 9/16 = 270 -> x=185..455)
        for y in range(ZPPOS_H):
            buf[y * ZPPOS_W + 185] = 3
            buf[y * ZPPOS_W + 455] = 3
    return bytes(buf)


def render_slide_to_2bit(
    slide: PrompterSlide,
    *,
    total_slides: int,
    include_9x16_safezone: bool = True,
    font_size: int = 24,
) -> bytes:
    """Rasterize one teleprompter slide (+ optional 9:16 safe-zone) into 640x480 2-bit pixels.

    Pixel values follow ZPPOS01 convention:
      0 = transparent
      1 = 1px dark contrast halo (readable on bright sky / studio key light)
      2 = crisp white primary text / border
      3 = subtle fine guide line (9:16 crop & Douyin/XHS button dead-zone)
    """
    if Image is None or ImageDraw is None:
        return _render_slide_pixels_pure(slide, total_slides, include_9x16_safezone)

    # Render stroke (1), primary text (2), and subtle guides (3) on an L-mode 640x480 mask
    text_mask = Image.new("L", (ZPPOS_W, ZPPOS_H), 0)
    guide_mask = Image.new("L", (ZPPOS_W, ZPPOS_H), 0)
    td = ImageDraw.Draw(text_mask)
    gd = ImageDraw.Draw(guide_mask)

    font = _load_cjk_font(font_size)
    small_font = _load_cjk_font(13)

    # Compact header pill at very top (lens axis eye-line!)
    header = (
        f"PROMPTER {slide.index:02d}/{total_slides:02d}  ~{slide.est_seconds:.0f}s  [W/T: NEXT]"
    )
    td.text((48, 12), header, fill=255, font=small_font)

    # Progress bar line
    gd.line([(48, 32), (592, 32)], fill=255, width=1)
    prog_x = 48 + int((592 - 48) * slide.index / max(total_slides, 1))
    td.rectangle([(48, 30), (prog_x, 34)], fill=255)

    # 2-3 large centered cue lines at top of screen (y=42..148) so eyes stay glued to lens!
    y = 44
    for line in slide.lines:
        bbox = td.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        x = max(24, (ZPPOS_W - tw) // 2)
        td.text((x, y), line, fill=255, font=font)
        y += font_size + 10

    if include_9x16_safezone:
        # 9:16 center crop inside 640x480: width=270px (x=185..455)
        x0, x1 = 185, 455
        gd.rectangle([(x0, 2), (x1, ZPPOS_H - 3)], outline=255, width=1)
        # Douyin / Xiaohongshu right-side like/comment column (~22% right width, bottom 55%)
        gd.rectangle([(x1 - 54, 210), (x1 - 4, 415)], outline=255, width=1)
        # Bottom caption / ticker dead-zone (bottom 18%)
        gd.line([(x0 + 4, 396), (x1 - 4, 396)], fill=255, width=1)
        # Eye-line rule-of-thirds horizontal mark
        gd.line([(x0 + 6, 160), (x0 + 36, 160)], fill=255, width=1)
        gd.line([(x1 - 36, 160), (x1 - 6, 160)], fill=255, width=1)

    t_bytes = text_mask.tobytes()
    g_bytes = guide_mask.tobytes()
    out = bytearray(ZPPOS_W * ZPPOS_H)

    # Pass 1: subtle guides = 3, crisp text = 2
    for idx in range(ZPPOS_W * ZPPOS_H):
        if t_bytes[idx] >= 120:
            out[idx] = 2
        elif g_bytes[idx] >= 120:
            out[idx] = 3

    # Pass 2: 1px dark outline (val=1) around val=2 text pixels for daylight legibility
    for row in range(1, ZPPOS_H - 1):
        r_off = row * ZPPOS_W
        for col in range(1, ZPPOS_W - 1):
            p = r_off + col
            if out[p] == 0 and (
                out[p - 1] == 2 or out[p + 1] == 2 or out[p - ZPPOS_W] == 2 or out[p + ZPPOS_W] == 2
            ):
                out[p] = 1

    return bytes(out)


def compile_prompter_zppose(
    plan: PrompterPlan,
    *,
    include_9x16_safezone: bool = True,
    font_size: int = 24,
) -> bytes:
    """Compile a PrompterPlan into a CRC32-verified ZPPOS01 .zppose bundle."""
    if not plan.slides:
        raise ValueError("Script produced zero prompter slides")
    frames: list[OverlayFrame] = []
    total = len(plan.slides)
    for slide in plan.slides:
        pix = render_slide_to_2bit(
            slide,
            total_slides=total,
            include_9x16_safezone=include_9x16_safezone,
            font_size=font_size,
        )
        preview = (slide.lines[0][:10] if slide.lines else "cue").replace(" ", "")
        frames.append(
            OverlayFrame(
                name=f"P{slide.index:02d}_{preview}",
                pixels=pix,
                category=CAT_CUSTOM,
                flags=0,
                angle=0,
            )
        )
    return build_zppose_bundle(frames)


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def export_prompter_srt(plan: PrompterPlan) -> str:
    """Export the exact teleprompter script plan as a timed .srt subtitle file for CapCut/DaVinci/PR."""
    blocks: list[str] = []
    cursor = 0.0
    for idx, slide in enumerate(plan.slides, 1):
        start_ts = _format_srt_timestamp(cursor)
        end_ts = _format_srt_timestamp(cursor + slide.est_seconds)
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n" + "\n".join(slide.lines))
        cursor += slide.est_seconds
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def estimate_scroll_speed_px_per_sec(wpm: int, font_size: int = 24) -> int:
    """Compute recommended vertical pixel/sec scroll rate for native overlay_prompter.c."""
    lines_per_min = max(wpm / 14.0, 4.0)
    return max(8, min(90, int(math.ceil((lines_per_min / 60.0) * (font_size + 10)))))

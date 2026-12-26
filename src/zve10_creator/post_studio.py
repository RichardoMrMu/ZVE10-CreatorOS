"""Post-Production Studio: Sony M01.XML sidecar parser, DaVinci/PR EDL & CSV marker export,
and Binary X-Ray Inspectors for .zplook and .zppose bundles.
"""

from __future__ import annotations

import base64
import csv
import json
import struct
import xml.etree.ElementTree as ET
import zlib
from io import BytesIO, StringIO
from typing import Any

from .formats import (
    ZPLOOK_ENTRY_SIZE,
    ZPLOOK_HEADER_SIZE,
    ZPLOOK_MAGIC,
    ZPLOOK_VERSION,
    ZPPOS_ENTRY_SIZE,
    ZPPOS_H,
    ZPPOS_HEADER_SIZE,
    ZPPOS_MAGIC,
    ZPPOS_VERSION,
    ZPPOS_W,
    rle_decode_2bit,
)
from .prompter import PrompterPlan

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]


def inspect_zplook_binary(raw: bytes) -> dict[str, Any]:
    """Deep Binary X-Ray inspector for any .zplook bundle (CRC32, matrix, skin-guard, curve)."""
    if len(raw) < ZPLOOK_HEADER_SIZE + 4 or raw[:8] != ZPLOOK_MAGIC:
        raise ValueError("Not a valid ZPLOOK01 binary file")
    ver, count, entry_sz, flags = struct.unpack_from("<IIII", raw, 8)
    if ver != ZPLOOK_VERSION or entry_sz != ZPLOOK_ENTRY_SIZE:
        raise ValueError(f"Unsupported ZPLOOK version/size: ver={ver}, entry_sz={entry_sz}")
    expected_len = ZPLOOK_HEADER_SIZE + count * entry_sz + 4
    if len(raw) != expected_len:
        raise ValueError(f"File length mismatch: {len(raw)} != {expected_len}")

    file_crc_stored = struct.unpack_from("<I", raw, len(raw) - 4)[0]
    file_crc_calc = zlib.crc32(raw[:-4]) & 0xFFFFFFFF
    file_crc_ok = file_crc_stored == file_crc_calc

    looks: list[dict[str, Any]] = []
    for i in range(count):
        off = ZPLOOK_HEADER_SIZE + i * entry_sz
        ent = raw[off : off + entry_sz]
        ecrc_stored = struct.unpack_from("<I", ent, entry_sz - 4)[0]
        ecrc_calc = zlib.crc32(ent[:-4]) & 0xFFFFFFFF
        mat = struct.unpack_from("<9h", ent, 120)
        coef8 = struct.unpack_from("<8h", ent, 156)
        gamma96 = struct.unpack_from("<96I", ent, 1812)
        red_sum = mat[0] + mat[1] + mat[2]
        monotonic = all(gamma96[j] <= gamma96[j + 1] for j in range(95))
        # Downsample 96 points to 24 compact points for quick SVG plotting
        curve_24 = [round(gamma96[int(round(k * 95 / 23))] / 4095.0, 4) for k in range(24)]
        looks.append(
            {
                "index": i,
                "look_id": ent[0:32].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "name": ent[32:96].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "short_name": ent[96:104].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "crc32_ok": ecrc_stored == ecrc_calc,
                "mat3x3": list(mat),
                "coef8": list(coef8),
                "red_row_sum": red_sum,
                "skin_safe_red": red_sum <= 1065,
                "curve_monotonic": monotonic,
                "highlight_ceiling": round(gamma96[-1] / 4095.0, 4),
                "shadow_floor": round(gamma96[0] / 4095.0, 4),
                "curve_24": curve_24,
            }
        )

    return {
        "format": "ZPLOOK01",
        "version": ver,
        "flags": flags,
        "bytes": len(raw),
        "file_crc32_hex": f"0x{file_crc_stored:08X}",
        "file_crc32_ok": file_crc_ok,
        "look_count": len(looks),
        "looks": looks,
    }


def _render_2bit_frame_png_b64(pixels: bytes) -> str | None:
    if Image is None:
        return None
    rgba = bytearray(ZPPOS_W * ZPPOS_H * 4)
    # 0=dark canvas, 1=halo black, 2=crisp white, 3=amber guide
    palette = (
        (16, 22, 34, 255),
        (5, 7, 10, 255),
        (245, 248, 255, 255),
        (255, 178, 36, 255),
    )
    for i, val in enumerate(pixels):
        r, g, b, a = palette[val & 3]
        p = i * 4
        rgba[p], rgba[p + 1], rgba[p + 2], rgba[p + 3] = r, g, b, a
    img = Image.frombytes("RGBA", (ZPPOS_W, ZPPOS_H), bytes(rgba))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def inspect_zppose_binary(raw: bytes, *, max_previews: int = 4) -> dict[str, Any]:
    """Deep Binary X-Ray inspector for any .zppose bundle (CRC32, RLE stats, PNG previews)."""
    if len(raw) < ZPPOS_HEADER_SIZE:
        raise ValueError("Bundle smaller than 32-byte ZPPOS01 header")
    magic, ver, count, w, h, _r0, _flg, _r1, hcrc = struct.unpack(
        "<8sIHHHHIII", raw[:ZPPOS_HEADER_SIZE]
    )
    if magic != ZPPOS_MAGIC or ver != ZPPOS_VERSION or (w, h) != (ZPPOS_W, ZPPOS_H):
        raise ValueError("Invalid ZPPOS01 header")
    header_crc_ok = (zlib.crc32(raw[:28]) & 0xFFFFFFFF) == hcrc

    frames: list[dict[str, Any]] = []
    for i in range(count):
        off = ZPPOS_HEADER_SIZE + i * ZPPOS_ENTRY_SIZE
        name_b, cat, flg, ang, _r, d_off, d_len, d_crc = struct.unpack(
            "<32sBBBBIII", raw[off : off + ZPPOS_ENTRY_SIZE]
        )
        blob = raw[d_off : d_off + d_len]
        crc_ok = len(blob) == d_len and ((zlib.crc32(blob) & 0xFFFFFFFF) == d_crc)
        pix = rle_decode_2bit(blob) if crc_ok else b""
        active_px = sum(1 for v in pix if v > 0) if pix else 0
        frames.append(
            {
                "index": i,
                "name": name_b.split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "category": cat,
                "flags": flg,
                "angle": ang,
                "compressed_bytes": d_len,
                "compression_ratio": round(76800 / max(1, d_len), 1),
                "crc32_ok": crc_ok,
                "active_pixel_pct": round(100.0 * active_px / (ZPPOS_W * ZPPOS_H), 2),
                "preview_png_b64": (
                    _render_2bit_frame_png_b64(pix) if (pix and i < max_previews) else None
                ),
            }
        )

    return {
        "format": "ZPPOS01",
        "version": ver,
        "resolution": f"{w}x{h}",
        "bytes": len(raw),
        "header_crc32_ok": header_crc_ok,
        "frame_count": len(frames),
        "frames": frames,
    }


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_sony_sidecar_xml(text: str) -> dict[str, Any]:
    """Parse Sony ZV-E10 non-realtime metadata XML (e.g. C0001M01.XML) or JSON sidecars."""
    stripped = text.strip()
    if stripped.startswith("{"):
        parsed = json.loads(stripped)
        return {"source_format": "json_sidecar", "metadata": parsed}

    root = ET.fromstring(stripped)
    info: dict[str, Any] = {
        "source_format": "sony_nrt_xml",
        "device": {},
        "video": {},
        "acquisition": {},
        "duration_frames": None,
        "fps": None,
        "creation_date": None,
        "timecode_start": None,
    }
    for elem in root.iter():
        tag = _strip_ns(elem.tag)
        if tag == "Duration" and "value" in elem.attrib:
            info["duration_frames"] = int(elem.attrib["value"])
        elif tag == "CreationDate" and "value" in elem.attrib:
            info["creation_date"] = elem.attrib["value"]
        elif tag == "Device":
            info["device"] = dict(elem.attrib)
        elif tag == "VideoFrame":
            info["video"].update(elem.attrib)
            if "captureFps" in elem.attrib:
                info["fps"] = elem.attrib["captureFps"]
        elif tag == "VideoLayout":
            info["video"].update(elem.attrib)
        elif tag == "LtcChangeTable":
            for child in elem:
                if (
                    _strip_ns(child.tag) == "LtcChange"
                    and child.attrib.get("status") == "increment"
                ):
                    info["timecode_start"] = child.attrib.get("value")
        elif tag == "Item" and "name" in elem.attrib and "value" in elem.attrib:
            info["acquisition"][elem.attrib["name"]] = elem.attrib["value"]
    return info


def _sec_to_smpte(seconds: float, fps: int = 30) -> str:
    total_frames = max(0, int(round(seconds * fps)))
    frames = total_frames % fps
    total_secs = total_frames // fps
    secs = total_secs % 60
    total_mins = total_secs // 60
    mins = total_mins % 60
    hrs = total_mins // 60
    return f"{hrs:02d}:{mins:02d}:{secs:02d}:{frames:02d}"


def export_edl_markers(plan: PrompterPlan, *, fps: int = 30) -> str:
    """Export CMX 3600 EDL timeline markers from a PrompterPlan for DaVinci Resolve / Premiere."""
    lines = [
        f"TITLE: {plan.title.upper()}",
        "FCM: NON-DROP FRAME",
        "",
    ]
    cursor = 0.0
    for idx, slide in enumerate(plan.slides, 1):
        tc_in = _sec_to_smpte(cursor, fps=fps)
        tc_out = _sec_to_smpte(cursor + slide.est_seconds, fps=fps)
        summary = " / ".join(slide.lines)[:60]
        lines.append(f"{idx:03d}  AX       V     C        {tc_in} {tc_out} {tc_in} {tc_out}")
        lines.append(f"* FROM CLIP NAME: SLIDE_{idx:02d}")
        lines.append(f"* COMMENT: {summary} |C:ResolveColorBlue |M:Slide {idx:02d} |D:1")
        lines.append("")
        cursor += slide.est_seconds
    return "\n".join(lines).rstrip() + "\n"


def export_davinci_csv_markers(plan: PrompterPlan, *, fps: int = 30) -> str:
    """Export DaVinci Resolve compatible CSV marker sheet from a PrompterPlan."""
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["#", "Timecode In", "Timecode Out", "Color", "Name", "Notes"])
    cursor = 0.0
    for idx, slide in enumerate(plan.slides, 1):
        tc_in = _sec_to_smpte(cursor, fps=fps)
        tc_out = _sec_to_smpte(cursor + slide.est_seconds, fps=fps)
        writer.writerow([idx, tc_in, tc_out, "Blue", f"Slide {idx:02d}", " / ".join(slide.lines)])
        cursor += slide.est_seconds
    return buf.getvalue()

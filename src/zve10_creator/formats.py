"""Clean-room binary encoders, decoders, and CRC32 verifiers for ZV-E10 open SD-card bundles.

Supports two open community binary formats used by ZV-E10 creator tools:
  1. ZPPOS01 (.zppose): 640x480 2-bit RLE transparent overlay bundles (poses, teleprompter cards,
     9:16 social safe-zone guides, aspect-ratio masks).
  2. ZPLOOK01 (.zplook): Hardware-parameter color look bundles (24B header + N * 2604B v1 entries
     with mat3x3, coef8, gamma96, 405-word 3D LUT payload, and per-entry + file CRC32).
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence
from dataclasses import dataclass

# --- ZPPOS01 (.zppose) constants ---
ZPPOS_MAGIC = b"ZPPOS01\x00"
ZPPOS_VERSION = 1
ZPPOS_W = 640
ZPPOS_H = 480
ZPPOS_PIXELS = ZPPOS_W * ZPPOS_H
ZPPOS_MASK_BYTES = ZPPOS_PIXELS // 4  # 76,800 bytes
ZPPOS_HEADER_SIZE = 32
ZPPOS_ENTRY_SIZE = 48
ZPPOS_MAX_ITEMS = 255

CAT_FULL = 0
CAT_HALF = 1
CAT_SIT = 2
CAT_CLOSEUP = 3
CAT_COUPLE = 4
CAT_CUSTOM = 5

# --- ZPLOOK01 (.zplook) constants ---
ZPLOOK_MAGIC = b"ZPLOOK01"
ZPLOOK_VERSION = 1
ZPLOOK_MAX_LOOKS = 72
ZPLOOK_HEADER_SIZE = 24
ZPLOOK_ENTRY_SIZE = 2604

CH_MATRIX = 1 << 0
CH_COEF8 = 1 << 1
CH_GAMMA96 = 1 << 2
CH_LUT3D = 1 << 3


def _fixed_utf8(text: str, size: int) -> bytes:
    """Truncate UTF-8 text cleanly on character boundaries and NUL-pad to fixed width."""
    raw = text.encode("utf-8")
    if len(raw) >= size:
        # Leave at least 1 NUL byte
        trimmed = text
        while len(trimmed.encode("utf-8")) >= size and trimmed:
            trimmed = trimmed[:-1]
        raw = trimmed.encode("utf-8")
    return raw + b"\x00" * (size - len(raw))


def pack_2bit_mask(pixels: bytes | bytearray) -> bytes:
    """Pack 307,200 2-bit pixel values (0..3) into 76,800 bytes (LSB-first per 4 pixels)."""
    if len(pixels) != ZPPOS_PIXELS:
        raise ValueError(f"Expected {ZPPOS_PIXELS} pixels, got {len(pixels)}")
    out = bytearray(ZPPOS_MASK_BYTES)
    mv = memoryview(pixels)
    for bi in range(ZPPOS_MASK_BYTES):
        base = bi * 4
        p0, p1, p2, p3 = mv[base], mv[base + 1], mv[base + 2], mv[base + 3]
        if (p0 | p1 | p2 | p3) > 3:
            raise ValueError("Pixel values must be in range 0..3")
        out[bi] = p0 | (p1 << 2) | (p2 << 4) | (p3 << 6)
    return bytes(out)


def unpack_2bit_mask(mask: bytes | bytearray) -> bytes:
    """Unpack 76,800 packed bytes back into 307,200 2-bit pixel values (0..3)."""
    if len(mask) != ZPPOS_MASK_BYTES:
        raise ValueError(f"Expected {ZPPOS_MASK_BYTES} mask bytes, got {len(mask)}")
    out = bytearray(ZPPOS_PIXELS)
    for bi, b in enumerate(mask):
        base = bi * 4
        out[base] = b & 0x03
        out[base + 1] = (b >> 2) & 0x03
        out[base + 2] = (b >> 4) & 0x03
        out[base + 3] = (b >> 6) & 0x03
    return bytes(out)


def rle_encode_2bit(pixels: bytes | bytearray) -> bytes:
    """Byte-level RLE compressor for 2-bit 640x480 masks (Cortex-A5 fast-decode compatible)."""
    raw = pack_2bit_mask(pixels)
    n = len(raw)
    out = bytearray()
    lit = bytearray()
    i = 0

    def flush_lit() -> None:
        if not lit:
            return
        pos = 0
        while pos < len(lit):
            chunk = lit[pos : pos + 64]
            out.append(0xC0 | (len(chunk) - 1))
            out.extend(chunk)
            pos += len(chunk)
        lit.clear()

    while i < n:
        b = raw[i]
        if b == 0:
            run = 1
            lim = min(n, i + 16384)
            while i + run < lim and raw[i + run] == 0:
                run += 1
            if run >= 2 or not lit:
                flush_lit()
                rm1 = run - 1
                if run <= 64:
                    out.append(rm1)
                else:
                    out.append(0x40 | (rm1 >> 8))
                    out.append(rm1 & 0xFF)
                i += run
                continue

        run = 1
        lim = min(n, i + 65)
        while i + run < lim and raw[i + run] == b:
            run += 1
        if run >= 3:
            flush_lit()
            out.append(0x80 | (run - 2))
            out.append(b)
            i += run
        else:
            lit.append(b)
            i += 1
            if len(lit) >= 64:
                flush_lit()

    flush_lit()
    return bytes(out)


def rle_decode_2bit(data: bytes | bytearray) -> bytes:
    """Decode RLE stream back to 307,200 2-bit pixel values (0..3)."""
    mask = bytearray()
    i = 0
    n = len(data)
    while i < n:
        tag = data[i]
        i += 1
        op = tag >> 6
        val = tag & 0x3F
        if op == 0:
            mask.extend(b"\x00" * (val + 1))
        elif op == 1:
            if i >= n:
                raise ValueError("Truncated long-zero RLE token")
            run = ((val << 8) | data[i]) + 1
            i += 1
            mask.extend(b"\x00" * run)
        elif op == 2:
            if i >= n:
                raise ValueError("Truncated repeat RLE token")
            mask.extend(bytes([data[i]]) * (val + 2))
            i += 1
        else:
            cnt = val + 1
            if i + cnt > n:
                raise ValueError("Truncated literal RLE chunk")
            mask.extend(data[i : i + cnt])
            i += cnt
    if len(mask) != ZPPOS_MASK_BYTES:
        raise ValueError(f"Decoded mask size mismatch: {len(mask)} != {ZPPOS_MASK_BYTES}")
    return unpack_2bit_mask(mask)


@dataclass
class OverlayFrame:
    name: str
    pixels: bytes
    category: int = CAT_CUSTOM
    flags: int = 0
    angle: int = 0


def build_zppose_bundle(frames: Sequence[OverlayFrame]) -> bytes:
    """Encode 1..255 640x480 2-bit overlays into a CRC32-verified ZPPOS01 .zppose bundle."""
    if not (1 <= len(frames) <= ZPPOS_MAX_ITEMS):
        raise ValueError(f"Frame count must be 1..{ZPPOS_MAX_ITEMS}, got {len(frames)}")

    count = len(frames)
    payload_start = ZPPOS_HEADER_SIZE + count * ZPPOS_ENTRY_SIZE
    index_buf = bytearray()
    payload_buf = bytearray()
    cur_off = payload_start

    for frame in frames:
        comp = rle_encode_2bit(frame.pixels)
        dcrc = zlib.crc32(comp) & 0xFFFFFFFF
        entry = struct.pack(
            "<32sBBBBIII",
            _fixed_utf8(frame.name, 32),
            frame.category & 0xFF,
            frame.flags & 0xFF,
            frame.angle & 0xFF,
            0,
            cur_off,
            len(comp),
            dcrc,
        )
        assert len(entry) == ZPPOS_ENTRY_SIZE
        index_buf.extend(entry)
        payload_buf.extend(comp)
        cur_off += len(comp)

    hdr_no_crc = struct.pack(
        "<8sIHHHHII",
        ZPPOS_MAGIC,
        ZPPOS_VERSION,
        count,
        ZPPOS_W,
        ZPPOS_H,
        0,
        0,
        0,
    )
    hcrc = zlib.crc32(hdr_no_crc) & 0xFFFFFFFF
    hdr = hdr_no_crc + struct.pack("<I", hcrc)
    assert len(hdr) == ZPPOS_HEADER_SIZE
    return hdr + bytes(index_buf) + bytes(payload_buf)


def verify_zppose_bundle(raw: bytes) -> list[dict[str, int | str]]:
    """Parse and verify header CRC32, entry bounds, entry CRC32, and RLE roundtrip."""
    if len(raw) < ZPPOS_HEADER_SIZE:
        raise ValueError("Bundle smaller than 32-byte ZPPOS01 header")
    magic, ver, count, w, h, _r0, _flg, _r1, hcrc = struct.unpack(
        "<8sIHHHHIII", raw[:ZPPOS_HEADER_SIZE]
    )
    if magic != ZPPOS_MAGIC or ver != ZPPOS_VERSION or (w, h) != (ZPPOS_W, ZPPOS_H):
        raise ValueError(f"Invalid ZPPOS01 header: magic={magic!r}, ver={ver}, size={w}x{h}")
    if (zlib.crc32(raw[:28]) & 0xFFFFFFFF) != hcrc:
        raise ValueError("ZPPOS01 header CRC32 mismatch")

    entries: list[dict[str, int | str]] = []
    for i in range(count):
        off = ZPPOS_HEADER_SIZE + i * ZPPOS_ENTRY_SIZE
        name_b, cat, flg, ang, _r, d_off, d_len, d_crc = struct.unpack(
            "<32sBBBBIII", raw[off : off + ZPPOS_ENTRY_SIZE]
        )
        blob = raw[d_off : d_off + d_len]
        if len(blob) != d_len:
            raise ValueError(f"Truncated payload for entry {i}")
        if (zlib.crc32(blob) & 0xFFFFFFFF) != d_crc:
            raise ValueError(f"Payload CRC32 mismatch for entry {i}")
        _ = rle_decode_2bit(blob)
        entries.append(
            {
                "name": name_b.split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "category": cat,
                "flags": flg,
                "angle": ang,
                "compressed_bytes": d_len,
            }
        )
    return entries


@dataclass
class ColorLookSpec:
    look_id: str
    name: str
    short_name: str
    mat3x3: tuple[int, ...]  # 9 ints, identity = (1024,0,0, 0,1024,0, 0,0,1024)
    coef8: tuple[int, ...]  # 8 ints: 4 signed [-255..255], 4 unsigned [0..255]
    gamma96: tuple[int, ...]  # 96 non-negative curve points [0..4095]
    default_adjust: tuple[int, int, int, int, int, int] = (0, 0, 0, 0, 0, 10)
    highlight_rolloff: float = 0.0
    skin_guard: bool = True
    description: str = ""


def _pack_zplook_entry_v1(spec: ColorLookSpec) -> bytes:
    if len(spec.mat3x3) != 9 or len(spec.coef8) != 8 or len(spec.gamma96) != 96:
        raise ValueError("Invalid hardware color table dimensions")
    contrast, sat, hi, sh, fade, str10 = spec.default_adjust
    buf = bytearray(ZPLOOK_ENTRY_SIZE)
    buf[0:32] = _fixed_utf8(spec.look_id, 32)
    buf[32:96] = _fixed_utf8(spec.name, 64)
    buf[96:104] = _fixed_utf8(spec.short_name, 8)
    struct.pack_into("<bbbbBB2B", buf, 104, contrast, sat, hi, sh, fade, str10, 0, 0)
    ch_mask = CH_MATRIX | CH_COEF8 | CH_GAMMA96
    struct.pack_into("<II", buf, 112, ch_mask, 0)
    struct.pack_into("<9h", buf, 120, *spec.mat3x3)
    struct.pack_into("<9h", buf, 138, *spec.mat3x3)
    struct.pack_into("<8h", buf, 156, *spec.coef8)
    struct.pack_into("<8h", buf, 172, *spec.coef8)
    struct.pack_into("<4B", buf, 188, 0, 0, 0, 0)
    # 405 zero LUT words reserved when CH_LUT3D is unset
    struct.pack_into("<96I", buf, 1812, *spec.gamma96)
    struct.pack_into("<96I", buf, 2196, *spec.gamma96)
    default_exps = (0, 0, 0, 0, 0, 0, 0, 0, 0)
    struct.pack_into("<9B9B2B", buf, 2580, *default_exps, *default_exps, 0, 0)
    entry_crc = zlib.crc32(buf[:2600]) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 2600, entry_crc)
    return bytes(buf)


def build_zplook_bundle(looks: Sequence[ColorLookSpec]) -> bytes:
    """Encode 1..72 film recipes into a CRC32-verified ZPLOOK01 v1 .zplook bundle."""
    if not (1 <= len(looks) <= ZPLOOK_MAX_LOOKS):
        raise ValueError(f"Look count must be 1..{ZPLOOK_MAX_LOOKS}, got {len(looks)}")
    body = bytearray()
    header = struct.pack(
        "<8sIIII",
        ZPLOOK_MAGIC,
        ZPLOOK_VERSION,
        len(looks),
        ZPLOOK_ENTRY_SIZE,
        0,
    )
    assert len(header) == ZPLOOK_HEADER_SIZE
    body.extend(header)
    seen: set[str] = set()
    for spec in looks:
        if spec.look_id in seen:
            raise ValueError(f"Duplicate look_id: {spec.look_id}")
        seen.add(spec.look_id)
        body.extend(_pack_zplook_entry_v1(spec))
    file_crc = zlib.crc32(body) & 0xFFFFFFFF
    body.extend(struct.pack("<I", file_crc))
    return bytes(body)


def verify_zplook_bundle(raw: bytes) -> list[dict[str, str | int]]:
    """Parse and verify file CRC32, header, and every entry CRC32 in a .zplook bundle."""
    if len(raw) < ZPLOOK_HEADER_SIZE + 4 or raw[:8] != ZPLOOK_MAGIC:
        raise ValueError("Invalid ZPLOOK01 file header")
    ver, count, entry_sz, _flags = struct.unpack_from("<IIII", raw, 8)
    if ver != ZPLOOK_VERSION or entry_sz != ZPLOOK_ENTRY_SIZE:
        raise ValueError(f"Unsupported ZPLOOK version/size: ver={ver}, entry_sz={entry_sz}")
    expected_len = ZPLOOK_HEADER_SIZE + count * entry_sz + 4
    if len(raw) != expected_len:
        raise ValueError(f"Length mismatch: {len(raw)} != {expected_len}")
    file_crc = struct.unpack_from("<I", raw, len(raw) - 4)[0]
    if (zlib.crc32(raw[:-4]) & 0xFFFFFFFF) != file_crc:
        raise ValueError("ZPLOOK01 file CRC32 mismatch")

    out: list[dict[str, str | int]] = []
    for i in range(count):
        off = ZPLOOK_HEADER_SIZE + i * entry_sz
        ent = raw[off : off + entry_sz]
        ecrc = struct.unpack_from("<I", ent, entry_sz - 4)[0]
        if (zlib.crc32(ent[:-4]) & 0xFFFFFFFF) != ecrc:
            raise ValueError(f"Entry {i} CRC32 mismatch")
        out.append(
            {
                "look_id": ent[0:32].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "name": ent[32:96].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "short_name": ent[96:104].split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
            }
        )
    return out

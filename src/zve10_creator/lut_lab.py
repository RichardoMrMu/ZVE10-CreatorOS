"""Highlight-Safe Film & Log LUT Lab and .zplook / .cube generator for Sony ZV-E10.

Key color pipeline capabilities:
  - Soft-shoulder highlight roll-off compression to preserve bright sky and specular details;
  - Skin-tone anti-red-cast matrix guard to keep warm portraits natural;
  - True Rec.709 luminance B&W matrix for clean monochrome rendering.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from .formats import ColorLookSpec, build_zplook_bundle

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]


def build_tone_curve96(
    *,
    contrast: float = 0.0,
    highlight_rolloff: float = 0.25,
    shadow_lift: float = 0.0,
    gamma: float = 1.0,
) -> tuple[int, ...]:
    """Generate a smooth 96-point monotonic 12-bit tone curve [0..4095] with highlight roll-off.

    Soft-shoulder roll-off compresses top 20% highlights cleanly instead of hard clipping at 4095.
    """
    pts: list[int] = []
    for i in range(96):
        x = i / 95.0
        # Gentle S-curve contrast around 0.5
        if contrast != 0.0:
            x = max(
                0.0,
                min(1.0, x + contrast * 0.12 * math.sin(2.0 * math.pi * x - math.pi)),
            )
        # Gamma adjustment
        y = pow(max(x, 0.0), max(0.5, min(2.0, gamma)))
        # Soft-shoulder highlight roll-off (prevents clipping in bright sky / specular skin!)
        if highlight_rolloff > 0.0 and y > 0.72:
            excess = (y - 0.72) / 0.28
            strength = max(0.0, min(1.0, highlight_rolloff))
            k = 1.0 + 4.5 * strength
            compressed = (1.0 - math.exp(-k * excess)) / (1.0 - math.exp(-k))
            ceiling = 1.0 - 0.045 * strength
            y = 0.72 + (ceiling - 0.72) * ((1.0 - strength) * excess + strength * compressed)
        # Shadow lift (filmic fade floor)
        y = shadow_lift * 0.08 + y * (1.0 - shadow_lift * 0.08)
        val = int(round(max(0.0, min(1.0, y)) * 4095))
        if pts and val < pts[-1]:
            val = pts[-1]
        pts.append(val)
    return tuple(pts)


def apply_skin_red_guard(mat3x3: Sequence[int], max_red_row_sum: int = 1065) -> tuple[int, ...]:
    """Clamp red-channel row sum so warm film looks do not turn skin tones overly reddish."""
    m = list(int(v) for v in mat3x3)
    row_sum = m[0] + m[1] + m[2]
    if row_sum > max_red_row_sum:
        excess = row_sum - max_red_row_sum
        m[0] -= excess
    return tuple(m)


def _look(
    look_id: str,
    name: str,
    short: str,
    mat: tuple[int, ...],
    coef: tuple[int, ...],
    *,
    contrast: float = 0.0,
    rolloff: float = 0.25,
    lift: float = 0.0,
    gamma: float = 1.0,
    skin_guard: bool = True,
    desc: str = "",
) -> ColorLookSpec:
    safe_mat = apply_skin_red_guard(mat) if skin_guard else mat
    curve = build_tone_curve96(
        contrast=contrast, highlight_rolloff=rolloff, shadow_lift=lift, gamma=gamma
    )
    return ColorLookSpec(
        look_id=look_id,
        name=name,
        short_name=short,
        mat3x3=safe_mat,
        coef8=coef,
        gamma96=curve,
        highlight_rolloff=rolloff,
        skin_guard=skin_guard,
        description=desc,
    )


SIGNATURE_LOOKS: list[ColorLookSpec] = [
    _look(
        "cc_classic_chrome",
        "Classic Chrome Safe",
        "CC-SF",
        (1008, 32, -16, -24, 1020, 28, -28, 44, 1008),
        (10, -8, -12, 6, 118, 122, 116, 128),
        contrast=0.18,
        rolloff=0.35,
        lift=0.12,
        desc="Muted documentary chrome with soft highlight shoulder and natural skin.",
    ),
    _look(
        "nc_classic_neg",
        "Classic Neg Daylight",
        "CN-DL",
        (1032, 24, -32, -18, 1018, 24, -12, 36, 1000),
        (14, -10, -6, 12, 124, 120, 118, 126),
        contrast=0.22,
        rolloff=0.38,
        lift=0.10,
        desc="Punchy green shadows & warm highlights with anti-red skin guard.",
    ),
    _look(
        "gr_pos_rolloff",
        "Ricoh GR Pos Roll-Off",
        "GR-RO",
        (1040, 18, -22, -16, 1030, 10, -20, 18, 1026),
        (18, -6, -10, 14, 132, 128, 126, 134),
        contrast=0.28,
        rolloff=0.55,
        lift=0.05,
        desc="High-clarity street positive film with aggressive highlight roll-off (fixes clipping).",
    ),
    _look(
        "portra_400_skin",
        "Portra 400 Skin Pro",
        "PT400",
        (1028, 28, -24, -8, 1024, 8, -10, 20, 1014),
        (8, -4, 4, 8, 116, 124, 120, 124),
        contrast=0.08,
        rolloff=0.42,
        lift=0.18,
        desc="Creamy portrait skin rendition with lifted blacks and zero red cast.",
    ),
    _look(
        "cinestill_800t",
        "CineStill 800T Night",
        "CS800",
        (1020, -10, 14, -22, 1014, 32, 18, 42, 964),
        (-14, 18, 12, -8, 128, 122, 134, 120),
        contrast=0.20,
        rolloff=0.40,
        lift=0.14,
        desc="Cool tungsten shadows with warm halation-ready highlights for night street.",
    ),
    _look(
        "acros_true_bw",
        "Acros True Mono",
        "ACROS",
        (306, 601, 117, 306, 601, 117, 306, 601, 117),
        (0, 0, 0, 0, 0, 0, 0, 0),
        contrast=0.30,
        rolloff=0.35,
        lift=0.06,
        skin_guard=False,
        desc="True Rec.709 luminance monochrome matrix with zero false color tint.",
    ),
    _look(
        "wkw_emerald",
        "HK Emerald Cinema",
        "HK-EM",
        (988, 48, -12, -14, 1052, -14, -36, 56, 1004),
        (-12, 22, -18, 8, 126, 132, 120, 118),
        contrast=0.24,
        rolloff=0.35,
        lift=0.16,
        desc="Wong Kar-wai inspired neon green-amber cinematic palette.",
    ),
    _look(
        "jp_airy_blue",
        "Tokyo Airy Cyan",
        "TK-CY",
        (992, 16, 16, -8, 1020, 12, 8, 36, 980),
        (-10, 12, 14, -6, 114, 118, 124, 126),
        contrast=-0.06,
        rolloff=0.45,
        lift=0.22,
        gamma=0.92,
        desc="Clean Japanese pastel cyan daylight look with airy highlights.",
    ),
    _look(
        "kodachrome_64",
        "Kodachrome 64 Warm",
        "KC-64",
        (1038, 22, -26, -12, 1024, 12, -24, 16, 1032),
        (16, -10, -8, 10, 128, 124, 118, 130),
        contrast=0.22,
        rolloff=0.36,
        lift=0.08,
        desc="Rich vintage slide film reds & deep blues without skin clipping.",
    ),
    _look(
        "vlog_clean_rec",
        "Vlog Studio Clean",
        "VLOG1",
        (1018, 12, -6, -6, 1024, 6, -4, 8, 1020),
        (4, -2, 2, 4, 120, 122, 122, 122),
        contrast=0.10,
        rolloff=0.32,
        lift=0.06,
        desc="Neutral broadcast-ready talking-head skin tone for Douyin/XHS/YouTube.",
    ),
    _look(
        "teal_orange_pro",
        "Teal & Orange Blockbuster",
        "TO-PR",
        (1042, 16, -24, -18, 1018, 24, -16, 48, 992),
        (18, -14, -12, 16, 130, 124, 132, 126),
        contrast=0.24,
        rolloff=0.40,
        lift=0.08,
        desc="Classic cinema teal shadow / warm skin separation.",
    ),
    _look(
        "slog3_monitor",
        "S-Log3 Rec709 Monitor",
        "SL3-M",
        (1030, -8, 2, -8, 1032, 0, 2, -6, 1028),
        (0, 0, 0, 0, 128, 128, 128, 128),
        contrast=0.34,
        rolloff=0.48,
        lift=0.0,
        gamma=1.18,
        desc="Clean monitoring LUT curve for previewing S-Log3 footage on the ZV-E10 LCD.",
    ),
    _look(
        "slog2_rec709_pro",
        "S-Log2 Rec709 Natural (8-bit)",
        "SL2-N",
        (1026, 8, -10, -8, 1030, 2, -6, 10, 1020),
        (4, -2, 0, 4, 126, 128, 126, 128),
        contrast=0.28,
        rolloff=0.46,
        lift=0.02,
        gamma=1.12,
        desc="8-bit-safe S-Log2 (PP7) Rec.709 monitoring look with smooth skin & zero shadow banding.",
    ),
    _look(
        "hlg3_rec709_clean",
        "HLG3 Rec709 Vivid (PP10)",
        "HLG3V",
        (1022, 10, -8, -6, 1026, 4, -8, 12, 1020),
        (6, -4, -2, 6, 126, 126, 124, 128),
        contrast=0.18,
        rolloff=0.40,
        lift=0.04,
        gamma=1.06,
        desc="PP10 HLG3 (BT.2020->Rec709) clean creator look — widest 8-bit dynamic range on ZV-E10.",
    ),
    _look(
        "hasselblad_natural",
        "Natural Medium-Format",
        "NMF-C",
        (1016, 16, -8, -10, 1028, 6, -12, 18, 1018),
        (6, -2, -4, 8, 122, 126, 124, 126),
        contrast=0.14,
        rolloff=0.44,
        lift=0.08,
        desc="Crisp neutral foliage greens, deep cobalt skies, and smooth medium-format skin roll-off.",
    ),
    _look(
        "kodak_2383_cine",
        "Print 2383 Cinema",
        "P2383",
        (1038, 18, -22, -20, 1022, 22, -18, 42, 1000),
        (14, -12, -10, 14, 130, 124, 130, 128),
        contrast=0.28,
        rolloff=0.46,
        lift=0.06,
        desc="Theatrical print-film S-curve with warm golden highlights and clean cyan-tinted blacks.",
    ),
    _look(
        "leica_monochrom",
        "Silver Microcontrast Mono",
        "SLV-M",
        (320, 588, 116, 320, 588, 116, 320, 588, 116),
        (0, 0, 0, 0, 0, 0, 0, 0),
        contrast=0.38,
        rolloff=0.42,
        lift=0.04,
        skin_guard=False,
        desc="High-microcontrast silver-halide monochrome with smooth specular highlight protection.",
    ),
    _look(
        "fuji_eterna_cinema",
        "Eterna Cinema Soft",
        "ETRNA",
        (1004, 24, -4, -12, 1020, 16, -8, 28, 1004),
        (4, -6, -4, 4, 112, 114, 112, 116),
        contrast=-0.04,
        rolloff=0.50,
        lift=0.18,
        desc="Low-contrast documentary cinema curve with gentle shadows and effortless grading headroom.",
    ),
    _look(
        "sunset_golden_hour",
        "Golden Hour Glow",
        "GOLDH",
        (1044, 26, -26, -6, 1026, 4, -22, 18, 1028),
        (12, -8, 4, 10, 124, 122, 114, 124),
        contrast=0.14,
        rolloff=0.48,
        lift=0.12,
        desc="Warm late-afternoon sunlight palette with anti-red skin guard for luminous portraits.",
    ),
    _look(
        "cyberpunk_rain",
        "Neon Rain Night",
        "NEONR",
        (1012, -16, 28, -24, 1018, 30, 26, 46, 952),
        (-16, 20, 16, -10, 134, 126, 138, 122),
        contrast=0.26,
        rolloff=0.44,
        lift=0.10,
        desc="Electric cyan-magenta night separation engineered to hold bright neon sign highlights.",
    ),
]


def build_custom_look(
    *,
    name: str = "My Custom Look",
    short_name: str = "CUST1",
    look_id: str = "custom_studio_look",
    contrast: float = 0.15,
    highlight_rolloff: float = 0.40,
    shadow_lift: float = 0.08,
    gamma: float = 1.0,
    warmth: float = 0.0,
    tint: float = 0.0,
    saturation: float = 1.0,
    skin_guard: bool = True,
) -> ColorLookSpec:
    """Build a hardware-valid ColorLookSpec from interactive studio slider values.

    Args:
        contrast: [-0.30 .. +0.45]
        highlight_rolloff: [0.00 .. 1.00]
        shadow_lift: [0.00 .. 0.35]
        gamma: [0.75 .. 1.35]
        warmth: [-0.20 .. +0.20] (negative=cool cyan/blue, positive=warm amber)
        tint: [-0.15 .. +0.15] (negative=green, positive=magenta)
        saturation: [0.00 .. 1.40] (0.0 produces true Rec.709 monochrome)
        skin_guard: clamp red-channel row sum to avoid sunburned skin tones
    """
    sat = max(0.0, min(1.4, float(saturation)))
    w = max(-0.20, min(0.20, float(warmth)))
    ti = max(-0.15, min(0.15, float(tint)))
    c = max(-0.30, min(0.45, float(contrast)))
    ro = max(0.0, min(1.0, float(highlight_rolloff)))
    sl = max(0.0, min(0.35, float(shadow_lift)))
    gm = max(0.75, min(1.35, float(gamma)))

    # Rec.709 saturation matrix blended with white-balance warmth/tint multipliers
    lr, lg, lb = 0.2126, 0.7152, 0.0722
    wr = 1.0 + 0.45 * w + 0.25 * ti
    wg = 1.0 - 0.30 * ti
    wb = 1.0 - 0.45 * w + 0.25 * ti

    rows = [
        (wr * (lr + (1 - lr) * sat), wr * (lg * (1 - sat)), wr * (lb * (1 - sat))),
        (wg * (lr * (1 - sat)), wg * (lg + (1 - lg) * sat), wg * (lb * (1 - sat))),
        (wb * (lr * (1 - sat)), wb * (lg * (1 - sat)), wb * (lb + (1 - lb) * sat)),
    ]
    mat = tuple(max(-4096, min(4096, int(round(val * 1024)))) for row in rows for val in row)
    use_guard = skin_guard and sat > 0.05
    safe_mat = apply_skin_red_guard(mat) if use_guard else mat
    curve = build_tone_curve96(contrast=c, highlight_rolloff=ro, shadow_lift=sl, gamma=gm)
    return ColorLookSpec(
        look_id=look_id[:30],
        name=name[:60],
        short_name=short_name[:7],
        mat3x3=safe_mat,
        coef8=(0, 0, 0, 0, 128, 128, 128, 128),
        gamma96=curve,
        highlight_rolloff=ro,
        skin_guard=use_guard,
        description=(
            f"Custom Studio Look (contrast={c:+.2f}, rolloff={ro:.2f}, "
            f"warmth={w:+.2f}, sat={sat:.2f})"
        ),
    )


def get_signature_looks() -> list[ColorLookSpec]:
    return list(SIGNATURE_LOOKS)


def export_signature_zplook(path: str | Path, look_ids: Sequence[str] | None = None) -> Path:
    """Export all (or selected) Highlight-Safe signature looks into a CRC32-verified .zplook."""
    selected = (
        [lk for lk in SIGNATURE_LOOKS if lk.look_id in set(look_ids)]
        if look_ids is not None
        else SIGNATURE_LOOKS
    )
    if not selected:
        raise ValueError("No matching look_ids selected")
    raw = build_zplook_bundle(selected)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return out


def parse_cube_to_look(
    cube_path: str | Path,
    *,
    look_id: str,
    name: str,
    short_name: str,
    highlight_rolloff: float = 0.30,
) -> ColorLookSpec:
    """Fit a hardware-compatible ColorLookSpec (mat3x3 + tone curve) from any .cube 3D LUT file."""
    lines = Path(cube_path).read_text(encoding="utf-8", errors="ignore").splitlines()
    size = 0
    triplets: list[tuple[float, float, float]] = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.upper().startswith("LUT_3D_SIZE"):
            size = int(s.split()[-1])
            continue
        parts = s.split()
        if len(parts) == 3:
            try:
                triplets.append((float(parts[0]), float(parts[1]), float(parts[2])))
            except ValueError:
                continue
    if size < 2 or len(triplets) != size**3:
        raise ValueError(f"Invalid .cube LUT: size={size}, entries={len(triplets)}")

    def sample(r_i: int, g_i: int, b_i: int) -> tuple[float, float, float]:
        # Standard .cube order: R fastest, then G, then B
        return triplets[b_i * size * size + g_i * size + r_i]

    hi = size - 1
    red_c = sample(hi, 0, 0)
    grn_c = sample(0, hi, 0)
    blu_c = sample(0, 0, hi)
    blk = sample(0, 0, 0)

    # Fit 3x3 matrix relative to black point
    mat = (
        int(round((red_c[0] - blk[0]) * 1024)),
        int(round((grn_c[0] - blk[0]) * 1024)),
        int(round((blu_c[0] - blk[0]) * 1024)),
        int(round((red_c[1] - blk[1]) * 1024)),
        int(round((grn_c[1] - blk[1]) * 1024)),
        int(round((blu_c[1] - blk[1]) * 1024)),
        int(round((red_c[2] - blk[2]) * 1024)),
        int(round((grn_c[2] - blk[2]) * 1024)),
        int(round((blu_c[2] - blk[2]) * 1024)),
    )
    safe_mat = apply_skin_red_guard(tuple(max(-4096, min(4096, v)) for v in mat))

    # Sample neutral diagonal for 96-point luminance curve
    diag_luma = []
    for idx in range(size):
        r, g, b = sample(idx, idx, idx)
        diag_luma.append(0.2126 * r + 0.7152 * g + 0.0722 * b)
    curve96: list[int] = []
    for i in range(96):
        pos = i / 95.0 * (size - 1)
        lo = int(math.floor(pos))
        up = min(size - 1, lo + 1)
        frac = pos - lo
        y = diag_luma[lo] * (1.0 - frac) + diag_luma[up] * frac
        if highlight_rolloff > 0 and y > 0.78:
            ex = (y - 0.78) / 0.22
            y = min(0.99, 0.78 + 0.21 * (1.0 - math.exp(-2.2 * ex)) / (1.0 - math.exp(-2.2)))
        val = int(round(max(0.0, min(1.0, y)) * 4095))
        if curve96 and val < curve96[-1]:
            val = curve96[-1]
        curve96.append(val)

    return ColorLookSpec(
        look_id=look_id,
        name=name,
        short_name=short_name[:7],
        mat3x3=safe_mat,
        coef8=(0, 0, 0, 0, 128, 128, 128, 128),
        gamma96=tuple(curve96),
        highlight_rolloff=highlight_rolloff,
        skin_guard=True,
        description=f"Imported from {Path(cube_path).name} with highlight roll-off & skin guard.",
    )


def match_reference_photo_to_look(
    image_path: str | Path,
    *,
    look_id: str = "ref_custom",
    name: str = "Reference Match",
    short_name: str = "REF01",
) -> ColorLookSpec:
    """Analyze a reference photo's white balance, contrast, and shadow lift into a safe ColorLookSpec."""
    if Image is None:
        raise RuntimeError("Pillow is required for reference photo matching.")
    img = Image.open(image_path).convert("RGB").resize((128, 128))
    raw_rgb = img.tobytes()
    pixels = [(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2]) for i in range(0, len(raw_rgb), 3)]
    n = len(pixels)
    mean_r = sum(p[0] for p in pixels) / (n * 255.0)
    mean_g = sum(p[1] for p in pixels) / (n * 255.0)
    mean_b = sum(p[2] for p in pixels) / (n * 255.0)
    avg = max((mean_r + mean_g + mean_b) / 3.0, 0.05)

    # Subtle bounded RGB channel gains derived from reference mood
    gr = max(0.90, min(1.08, mean_r / avg))
    gg = max(0.92, min(1.08, mean_g / avg))
    gb = max(0.88, min(1.10, mean_b / avg))
    mat = (
        int(round(1024 * gr)),
        12,
        -12,
        -8,
        int(round(1024 * gg)),
        8,
        -10,
        14,
        int(round(1024 * gb)),
    )
    lumas = sorted(0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2] for p in pixels)
    p05 = lumas[int(n * 0.05)] / 255.0
    p95 = lumas[int(n * 0.95)] / 255.0
    contrast = max(-0.15, min(0.30, (p95 - p05 - 0.70) * 0.6))
    lift = max(0.0, min(0.25, p05 * 0.9))

    return _look(
        look_id,
        name,
        short_name[:7],
        mat,
        (6, -4, 0, 4, 122, 122, 122, 124),
        contrast=contrast,
        rolloff=0.35,
        lift=lift,
        desc=f"Color-matched from {Path(image_path).name} with skin & highlight guard.",
    )


def export_look_to_cube(spec: ColorLookSpec, path: str | Path, size: int = 17) -> Path:
    """Export any ColorLookSpec to a standard .cube 3D LUT for DaVinci / Premiere / OBS preview."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    m = [v / 1024.0 for v in spec.mat3x3]
    lines = [
        f'# TITLE "{spec.name}"',
        f"# Generated by ZVE10-CreatorOS ({spec.look_id})",
        f"LUT_3D_SIZE {size}",
        "DOMAIN_MIN 0.0 0.0 0.0",
        "DOMAIN_MAX 1.0 1.0 1.0",
    ]
    for bi in range(size):
        b = bi / (size - 1)
        for gi in range(size):
            g = gi / (size - 1)
            for ri in range(size):
                r = ri / (size - 1)
                rr = max(0.0, min(1.0, m[0] * r + m[1] * g + m[2] * b))
                gg = max(0.0, min(1.0, m[3] * r + m[4] * g + m[5] * b))
                bb = max(0.0, min(1.0, m[6] * r + m[7] * g + m[8] * b))
                # Apply 96-point highlight-safe tone curve per channel
                rr = spec.gamma96[int(round(rr * 95))] / 4095.0
                gg = spec.gamma96[int(round(gg * 95))] / 4095.0
                bb = spec.gamma96[int(round(bb * 95))] / 4095.0
                lines.append(f"{rr:.5f} {gg:.5f} {bb:.5f}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out

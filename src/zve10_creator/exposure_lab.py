"""Real-Time Photo Grading, False-Color IRE Heatmap & Sony ZV-E10 Picture Profile Guide.

Provides instant offline exposure diagnostics and visual look preview directly on real ZV-E10
JPG/PNG frames — solving Sony 8-bit highlight clipping, S-Log2/HLG3 exposure confusion, and
skin-tone red/magenta cast before you ever step on set.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from .formats import ColorLookSpec

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]


@dataclass(frozen=True)
class PictureProfileRecipe:
    profile_id: str
    name: str
    gamma: str
    color_mode: str
    base_iso: int
    exposure_target: str
    zebra_ire: str
    detail: str
    recommended_look_id: str
    best_for: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SONY_ZVE10_PP_RECIPES: tuple[PictureProfileRecipe, ...] = (
    PictureProfileRecipe(
        profile_id="pp10_hlg3",
        name="PP10 · HLG3 (Recommended 8-bit Video)",
        gamma="HLG3",
        color_mode="BT.2020 (or 709 for fastest direct upload)",
        base_iso=125,
        exposure_target="+0.3 to +0.7 EV (protect sky highlights)",
        zebra_ire="95+ (Lower Limit 94+)",
        detail="-4 to -7 (removes digital oversharpening)",
        recommended_look_id="hlg3_rec709_clean",
        best_for="Best overall 8-bit dynamic range on ZV-E10 with minimal shadow noise.",
    ),
    PictureProfileRecipe(
        profile_id="pp7_slog2",
        name="PP7 · S-Log2 (Cinema Grading)",
        gamma="S-Log2",
        color_mode="S-Gamut3.Cine (set Saturation +8)",
        base_iso=500,
        exposure_target="+1.3 to +1.7 EV (ETTR without clipping >96 IRE)",
        zebra_ire="100+ (Custom1 Lower Limit 100+)",
        detail="-7",
        recommended_look_id="slog2_rec709_pro",
        best_for="Bright daylight outdoor filming when you want maximum highlight roll-off in 8-bit.",
    ),
    PictureProfileRecipe(
        profile_id="pp8_slog3",
        name="PP8 · S-Log3 (Controlled Studio Light)",
        gamma="S-Log3",
        color_mode="S-Gamut3.Cine",
        base_iso=500,
        exposure_target="+1.7 EV (avoid underexposing shadows on 8-bit!)",
        zebra_ire="94+ (clip ceiling on S-Log3)",
        detail="-7",
        recommended_look_id="slog3_monitor",
        best_for="Evenly lit studio / interview setups matching A7S3 / FX30 B-cam pipelines.",
    ),
    PictureProfileRecipe(
        profile_id="pp_off_vlog",
        name="PP Off · Direct Talking-Head Vlog",
        gamma="Standard / Creative Style Neutral (-1 Contrast, -1 Sharpness)",
        color_mode="Rec.709 (AWB Ambience Priority: White)",
        base_iso=100,
        exposure_target="0.0 to +0.3 EV (keep skin at 52–62 IRE pink zone)",
        zebra_ire="70 (skin highlight check) or 100+",
        detail="Sharpness -1",
        recommended_look_id="vlog_clean_rec",
        best_for="Zero-grading Douyin / Xiaohongshu / Bilibili talking-head with accurate skin tones.",
    ),
)


@dataclass(frozen=True)
class ExposureReport:
    width: int
    height: int
    mean_ire: float
    clipped_highlight_pct: float
    highlight_warning_pct: float
    skin_zone_pct: float
    mid_grey_pct: float
    crushed_shadow_pct: float
    histogram_32: list[int]
    recommended_ev_delta: float
    verdict: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _build_gamma_lut256(gamma96: tuple[int, ...]) -> list[int]:
    """Expand 96-point 12-bit hardware curve [0..4095] into an 8-bit [0..255] fast lookup table."""
    lut: list[int] = []
    for i in range(256):
        pos = (i / 255.0) * 95.0
        lo = int(pos)
        hi = min(95, lo + 1)
        frac = pos - lo
        v12 = gamma96[lo] * (1.0 - frac) + gamma96[hi] * frac
        lut.append(max(0, min(255, int(round((v12 / 4095.0) * 255.0)))))
    return lut


def apply_look_to_image(image: Any, spec: ColorLookSpec) -> Any:
    """Apply exact 3x3 fixed-point matrix (/1024) + 96-point highlight-safe curve to a PIL Image."""
    if Image is None:
        raise RuntimeError("Pillow is required for image grading.")
    rgb = image.convert("RGB")
    m = [v / 1024.0 for v in spec.mat3x3]
    # Pillow convert("RGB", matrix12) executes the 3x3 linear matrix in C speed!
    matrix12 = (
        m[0],
        m[1],
        m[2],
        0.0,
        m[3],
        m[4],
        m[5],
        0.0,
        m[6],
        m[7],
        m[8],
        0.0,
    )
    mixed = rgb.convert("RGB", matrix12)
    lut256 = _build_gamma_lut256(spec.gamma96)
    return mixed.point(lut256 * 3)


def _false_color_palette_rgb() -> tuple[bytes, bytes, bytes]:
    """256-entry RGB lookup tables mapping 8-bit luma (0..255 -> 0..100 IRE) to False Color."""
    r_lut = bytearray(256)
    g_lut = bytearray(256)
    b_lut = bytearray(256)
    for v in range(256):
        ire = (v / 255.0) * 100.0
        if ire < 5.0:
            col = (85, 0, 170)  # Clip_Black (#5500AA)
        elif ire < 18.0:
            col = (0, 68, 255)  # Deep_Shadow (#0044FF)
        elif 38.0 <= ire <= 48.0:
            col = (0, 170, 85)  # Mid_Grey_18pct (#00AA55)
        elif 52.0 <= ire <= 62.0:
            col = (255, 153, 204)  # Skin_Tone_Target (#FF99CC)
        elif 88.0 <= ire < 96.0:
            col = (255, 170, 0)  # Highlight_Warning (#FFAA00)
        elif ire >= 96.0:
            col = (255, 0, 0)  # Clip_White (#FF0000)
        else:
            # Neutral monochrome reference outside critical IRE bands
            col = (v, v, v)
        r_lut[v], g_lut[v], b_lut[v] = col
    return bytes(r_lut), bytes(g_lut), bytes(b_lut)


_FC_LUTS = _false_color_palette_rgb()


def render_false_color_ire(image: Any) -> Any:
    """Render a broadcast False-Color IRE exposure map matching FALSECOLOR.TXT thresholds."""
    if Image is None:
        raise RuntimeError("Pillow is required for False Color IRE rendering.")
    luma = image.convert("L")
    r_img = luma.point(_FC_LUTS[0])
    g_img = luma.point(_FC_LUTS[1])
    b_img = luma.point(_FC_LUTS[2])
    return Image.merge("RGB", (r_img, g_img, b_img))


def analyze_exposure(image: Any) -> ExposureReport:
    """Compute IRE histogram, highlight clipping %, skin-zone %, and EV correction advice."""
    if Image is None:
        raise RuntimeError("Pillow is required for exposure analysis.")
    luma = image.convert("L")
    w, h = luma.size
    hist256 = luma.histogram()
    total = max(1, sum(hist256))

    mean_luma = sum(i * c for i, c in enumerate(hist256)) / total
    mean_ire = round((mean_luma / 255.0) * 100.0, 2)

    crushed = sum(hist256[:13])  # < 5 IRE
    mid_grey = sum(hist256[97:123])  # 38..48 IRE
    skin_zone = sum(hist256[133:159])  # 52..62 IRE
    hi_warn = sum(hist256[224:245])  # 88..96 IRE
    clipped = sum(hist256[245:])  # >= 96 IRE

    clipped_pct = round(100.0 * clipped / total, 2)
    hi_warn_pct = round(100.0 * hi_warn / total, 2)
    skin_pct = round(100.0 * skin_zone / total, 2)
    mid_pct = round(100.0 * mid_grey / total, 2)
    crushed_pct = round(100.0 * crushed / total, 2)

    # Downsample 256 bins into 32 HUD bars normalized to 0..52 px height
    raw32 = [sum(hist256[i * 8 : (i + 1) * 8]) for i in range(32)]
    peak = max(1, max(raw32))
    hist32 = [int(round(52.0 * v / peak)) for v in raw32]

    if clipped_pct >= 3.0:
        ev = -1.0 if clipped_pct >= 10.0 else -0.7
        verdict = f"Highlight clipping ({clipped_pct:.1f}% >96 IRE) — dial {ev:+.1f} EV or enable Roll-Off look."
    elif crushed_pct >= 15.0 and mean_ire < 30.0:
        ev = 0.7 if mean_ire < 20.0 else 0.3
        verdict = f"Underexposed shadows ({crushed_pct:.1f}% <5 IRE) — lift exposure {ev:+.1f} EV."
    else:
        ev = 0.0
        verdict = f"Balanced exposure (mean {mean_ire:.1f} IRE, skin band {skin_pct:.1f}%, clip {clipped_pct:.1f}%)."

    return ExposureReport(
        width=w,
        height=h,
        mean_ire=mean_ire,
        clipped_highlight_pct=clipped_pct,
        highlight_warning_pct=hi_warn_pct,
        skin_zone_pct=skin_pct,
        mid_grey_pct=mid_pct,
        crushed_shadow_pct=crushed_pct,
        histogram_32=hist32,
        recommended_ev_delta=ev,
        verdict=verdict,
    )


def render_grade_comparison_png(
    image: Any,
    spec: ColorLookSpec,
    *,
    panel_width: int = 360,
) -> tuple[bytes, ExposureReport, ExposureReport]:
    """Render a 3-panel Original | Graded | False-Color IRE comparison PNG bytes."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow is required for comparison rendering.")
    src = image.convert("RGB")
    scale = panel_width / max(1, src.width)
    panel_h = max(120, int(round(src.height * scale)))
    thumb = src.resize((panel_width, panel_h))

    graded = apply_look_to_image(thumb, spec)
    fc = render_false_color_ire(graded)

    rep_orig = analyze_exposure(thumb)
    rep_graded = analyze_exposure(graded)

    header_h = 32
    footer_h = 34
    canvas = Image.new("RGB", (panel_width * 3 + 8, panel_h + header_h + footer_h), (14, 17, 23))
    canvas.paste(thumb, (0, header_h))
    canvas.paste(graded, (panel_width + 4, header_h))
    canvas.paste(fc, (panel_width * 2 + 8, header_h))

    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\consolab.ttf"):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 13)
            break

    draw.text(
        (8, 8),
        f"ORIGINAL (Clip {rep_orig.clipped_highlight_pct:.1f}%)",
        fill=(210, 220, 235),
        font=font,
    )
    draw.text(
        (panel_width + 12, 8),
        f"LOOK: {spec.name} (Clip {rep_graded.clipped_highlight_pct:.1f}%)",
        fill=(255, 190, 60),
        font=font,
    )
    draw.text(
        (panel_width * 2 + 16, 8),
        "FALSE COLOR IRE (Pink=Skin / Red=Clip)",
        fill=(120, 235, 170),
        font=font,
    )
    draw.text(
        (8, header_h + panel_h + 9),
        f"{rep_graded.verdict}  |  EV Advice: {rep_graded.recommended_ev_delta:+.1f} EV",
        fill=(230, 237, 243),
        font=font,
    )

    buf = BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue(), rep_orig, rep_graded

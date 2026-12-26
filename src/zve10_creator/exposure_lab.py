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


@dataclass(frozen=True)
class CreatorScenePreset:
    scene_id: str
    title_zh: str
    title_en: str
    mode: str
    shutter: str
    aperture: str
    iso: str
    picture_profile: str
    white_balance: str
    zebra: str
    focus_mode: str
    recommended_look_id: str
    safezone_preset: str
    pro_tip_zh: str
    pro_tip_en: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


CREATOR_SCENE_WIZARDS: tuple[CreatorScenePreset, ...] = (
    CreatorScenePreset(
        scene_id="indoor_talking_head",
        title_zh="室内口播 / 知识博主 (9:16)",
        title_en="Indoor Talking-Head Vlog (9:16)",
        mode="Movie (M) · 4K 30p 100M",
        shutter="1/60s (180° shutter)",
        aperture="f/1.8 – f/2.8",
        iso="ISO 100–400 (Fixed)",
        picture_profile="PP Off · Neutral (-1 Contrast, -1 Sharpness)",
        white_balance="Custom Kelvin (5200K–5600K) or AWB White Priority",
        zebra="70 (Skin) / 100+",
        focus_mode="AF-C · Face/Eye Priority ON · Wide/Zone",
        recommended_look_id="vlog_clean_rec",
        safezone_preset="9x16_douyin",
        pro_tip_zh="主光置于镜头斜上方 45°，用伪色模式把脸部高光区控制在粉色 52–62 IRE，打开翻转屏提词器眼睛紧贴镜头。",
        pro_tip_en="Place key light 45° above lens axis, keep face in 52–62 IRE pink band, and enable flip-screen teleprompter.",
    ),
    CreatorScenePreset(
        scene_id="street_backlit",
        title_zh="户外强光 / 黄金时刻扫街",
        title_en="Golden-Hour Backlit Street",
        mode="Aperture Priority (A) or Movie (M) + VND 2-5 Stop",
        shutter="1/50s (24p) or >=1/500s (Stills)",
        aperture="f/2.8 – f/5.6",
        iso="ISO 125 (PP10) / Auto 100–1600",
        picture_profile="PP10 · HLG3 (BT.2020 / 709) · Detail -5",
        white_balance="Daylight 5500K (keeps warm golden light intact)",
        zebra="95+ (Lower Limit 94+)",
        focus_mode="AF-C · Tracking Flexible Spot",
        recommended_look_id="gr_pos_rolloff",
        safezone_preset="3x4_xhs_card",
        pro_tip_zh="逆光天空极易过曝，建议压低 -0.3 至 -0.7 EV 配合 GR-RO / Classic Chrome 软肩高光曲线保住云层层次。",
        pro_tip_en="Protect bright backlit skies with -0.3 to -0.7 EV and GR-RO soft-shoulder highlight roll-off.",
    ),
    CreatorScenePreset(
        scene_id="night_neon",
        title_zh="夜景霓虹 / 暗光电影扫街",
        title_en="Night Neon Cinema Street",
        mode="Movie (M) · 4K 24p 100M",
        shutter="1/50s",
        aperture="f/1.4 – f/2.0",
        iso="ISO 800 – 3200 (Avoid PP8 S-Log3 in dark scenes)",
        picture_profile="PP10 HLG3 or PP Off (cleanest 8-bit shadow noise floor)",
        white_balance="3600K – 4200K (cool ambient + warm skin contrast)",
        zebra="95+ (watch neon sign highlights)",
        focus_mode="AF-C · Wide + Touch Tracking",
        recommended_look_id="cinestill_800t",
        safezone_preset="2.39_scope",
        pro_tip_zh="暗光下优先用 HLG3 或 PP Off 减少 8-bit 暗部噪点，搭配 CineStill 800T 或 Neon Rain 配方压住霓虹灯牌高光。",
        pro_tip_en="Use HLG3 or PP Off in low light for cleaner 8-bit shadows, paired with CineStill 800T or Neon Rain.",
    ),
    CreatorScenePreset(
        scene_id="portrait_bokeh",
        title_zh="自然光人像写真 / 咖啡厅探店",
        title_en="Natural-Light Cafe Portrait",
        mode="Aperture Priority (A) · RAW+JPG",
        shutter="Min SS 1/125s",
        aperture="f/1.4 – f/2.0",
        iso="ISO 100 – 800",
        picture_profile="PP Off · Portrait / Neutral",
        white_balance="AWB Ambience Priority (or 5400K + A1/G0)",
        zebra="70 (highlight cheek check)",
        focus_mode="AF-C · Eye AF Human ON",
        recommended_look_id="portra_400_skin",
        safezone_preset="3x4_xhs_card",
        pro_tip_zh="Portra 400 Skin Pro 开启了红通道肤色护盾（Skin Guard），窗边侧逆光下人像通透且不易泛红。",
        pro_tip_en="Portra 400 Skin Pro activates the red-channel Skin Guard for natural luminous skin under window backlight.",
    ),
    CreatorScenePreset(
        scene_id="slog2_cinema",
        title_zh="户外大光比 S-Log2 后期调色",
        title_en="Daylight S-Log2 Cinema Grading",
        mode="Movie (M) · 4K 24p 100M + VND Filter",
        shutter="1/50s",
        aperture="f/2.8 – f/4.0",
        iso="ISO 500 (Native Base ISO)",
        picture_profile="PP7 · S-Log2 · S-Gamut3.Cine · Saturation +8 · Detail -7",
        white_balance="Manual Kelvin (never AWB during Log clip)",
        zebra="100+ (ETTR +1.3 to +1.7 EV)",
        focus_mode="AF-C · Transition Speed 3 · Shift Sensitivity 2",
        recommended_look_id="slog2_rec709_pro",
        safezone_preset="2.39_scope",
        pro_tip_zh="ZV-E10 8-bit 拍 S-Log2 务必向右曝光 +1.3~+1.7 EV，并用 SL2-N 监看 LUT + 伪色检查阴影不要掉进紫色 <5 IRE。",
        pro_tip_en="ETTR +1.3 to +1.7 EV in 8-bit S-Log2 and monitor with SL2-N + False Color so shadows stay above 5 IRE.",
    ),
    CreatorScenePreset(
        scene_id="macro_product",
        title_zh="桌面产品开箱 / 数码评测",
        title_en="Desk Product Showcase & Review",
        mode="Movie (M) · Product Showcase Mode ON",
        shutter="1/60s (30p) or 1/120s (60p B-roll)",
        aperture="f/2.8 – f/4.0 (keep product sharp)",
        iso="ISO 100 – 250",
        picture_profile="PP Off · Neutral or PP10 HLG3",
        white_balance="Fixed to Key Light Kelvin (5600K)",
        zebra="95+ (protect metallic/glass reflections)",
        focus_mode="Product Showcase Set ON · Wide AF",
        recommended_look_id="hasselblad_natural",
        safezone_preset="16x9_vlog",
        pro_tip_zh="搭配 Natural Medium-Format 配方保持数码产品金属/绿色/蓝色还原准确，并用安全区避开 B站/小红书进度条。",
        pro_tip_en="Use Natural Medium-Format for accurate neutral product colors and enable Product Showcase AF.",
    ),
)


def render_zebra_overlay(
    image: Any,
    *,
    threshold_ire: float = 95.0,
    skin_band: bool = False,
) -> Any:
    """Render crisp broadcast diagonal zebra stripes over clipped highlights (or 52-62 IRE skin)."""
    if Image is None:
        raise RuntimeError("Pillow is required for Zebra overlay rendering.")
    rgb = image.convert("RGB")
    w, h = rgb.size
    luma = rgb.convert("L")
    l_bytes = luma.tobytes()
    out = bytearray(rgb.tobytes())
    thr_val = int(round((threshold_ire / 100.0) * 255.0))
    for y in range(h):
        row_off = y * w
        for x in range(w):
            v = l_bytes[row_off + x]
            hit_hi = v >= thr_val
            hit_skin = skin_band and (133 <= v <= 159)
            if (hit_hi or hit_skin) and ((x + y) % 8 < 4):
                p = (row_off + x) * 3
                if hit_hi:
                    out[p], out[p + 1], out[p + 2] = 255, 45, 45
                else:
                    out[p], out[p + 1], out[p + 2] = 255, 140, 210
    return Image.frombytes("RGB", (w, h), bytes(out))


def render_rgb_parade_png(image: Any, *, width: int = 540, height: int = 150) -> bytes:
    """Render a crisp 3-channel RGB histogram parade PNG for broadcast color balance inspection."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow is required for RGB parade rendering.")
    rgb = image.convert("RGB")
    hist = rgb.histogram()
    ch_data = [hist[0:256], hist[256:512], hist[512:768]]
    colors = [(248, 113, 113), (74, 222, 128), (96, 165, 250)]
    labels = ["RED", "GREEN", "BLUE"]

    canvas = Image.new("RGB", (width, height), (11, 15, 23))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\consolab.ttf"):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 12)
            break

    panel_w = (width - 24) // 3
    plot_top = 24
    plot_bot = height - 14
    plot_h = max(20, plot_bot - plot_top)

    for idx in range(3):
        x0 = 6 + idx * (panel_w + 6)
        x1 = x0 + panel_w
        draw.rounded_rectangle(
            [(x0, 4), (x1, height - 4)], radius=6, fill=(18, 24, 36), outline=(42, 54, 72)
        )
        draw.text((x0 + 8, 7), labels[idx], fill=colors[idx], font=font)
        # Downsample 256 bins into 32 bars
        raw32 = [sum(ch_data[idx][b * 8 : (b + 1) * 8]) for b in range(32)]
        peak = max(1, max(raw32))
        clip_pct = 100.0 * sum(ch_data[idx][245:]) / max(1, sum(ch_data[idx]))
        draw.text(
            (x1 - 58, 7),
            f"{clip_pct:.1f}%",
            fill=(255, 90, 90) if clip_pct >= 3.0 else (148, 163, 184),
            font=font,
        )
        bar_w = max(2, (panel_w - 16) // 32)
        for bi, val in enumerate(raw32):
            bh = max(1, int(round(plot_h * val / peak)))
            bx = x0 + 8 + bi * bar_w
            draw.rectangle([(bx, plot_bot - bh), (bx + bar_w - 1, plot_bot)], fill=colors[idx])

    buf = BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def build_batch_qc_report(
    image_paths: list[str | Path],
    spec: ColorLookSpec,
    *,
    thumb_width: int = 320,
) -> tuple[bytes, list[dict[str, Any]]]:
    """Batch-grade & audit multiple ZV-E10 frames into a single QC contact-sheet PNG + JSON rows."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow is required for batch QC reporting.")
    if not image_paths:
        raise ValueError("image_paths must not be empty")

    rows_meta: list[dict[str, Any]] = []
    strips: list[Any] = []
    for p in image_paths:
        path = Path(p)
        img = Image.open(path).convert("RGB")
        png_bytes, rep_orig, rep_graded = render_grade_comparison_png(
            img, spec, panel_width=thumb_width
        )
        strips.append(Image.open(BytesIO(png_bytes)).convert("RGB"))
        rows_meta.append(
            {
                "file": path.name,
                "original_clip_pct": rep_orig.clipped_highlight_pct,
                "graded_clip_pct": rep_graded.clipped_highlight_pct,
                "mean_ire": rep_graded.mean_ire,
                "skin_zone_pct": rep_graded.skin_zone_pct,
                "recommended_ev_delta": rep_graded.recommended_ev_delta,
                "verdict": rep_graded.verdict,
            }
        )

    total_w = max(s.width for s in strips)
    total_h = sum(s.height + 8 for s in strips) + 8
    sheet = Image.new("RGB", (total_w, total_h), (10, 14, 20))
    y = 4
    for s in strips:
        sheet.paste(s, (0, y))
        y += s.height + 8

    buf = BytesIO()
    sheet.save(buf, format="PNG")
    return buf.getvalue(), rows_meta

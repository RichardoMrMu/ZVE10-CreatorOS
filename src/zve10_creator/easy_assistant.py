"""Foolproof Creator Assistant ("傻瓜一键版") for Sony ZV-E10.

Solves everyday ZV-E10 creator pain points with zero jargon and 1-click actions:
  1. 5 One-Tap Shooting Goals with exact Sony ZV-E10 Chinese/English menu cheat sheets
  2. Auto-Pilot Photo Doctor (plain-language 0-100 score, EV advice, Top-3 auto look picker)
  3. Phone-ready Camera Setup Cheat Card PNG generator (save to phone album for on-set lookup)
  4. 1-Click Complete SD Pack ZIP builder (ready to unzip onto SD card root anytime)
  5. Safe Read-Only Sony SD Media Organizer (DCIM + PRIVATE/M4ROOT/CLIP + M01.XML by date)
"""

from __future__ import annotations

import base64
import hashlib
import shutil
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from .exposure_lab import analyze_exposure, apply_look_to_image
from .lut_lab import get_signature_looks
from .post_studio import parse_sony_sidecar_xml
from .sd_sync import build_sd_pack

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]


@dataclass(frozen=True)
class EasyGoalPreset:
    """One-tap foolproof shooting goal with Sony ZV-E10 menu copy-sheet."""

    goal_id: str
    icon: str
    title_zh: str
    title_en: str
    subtitle_zh: str
    subtitle_en: str
    top_look_ids: tuple[str, str, str]
    safezone_preset: str
    dial_mode_zh: str
    video_format_zh: str
    shutter_aperture_iso_zh: str
    menu_steps_zh: tuple[str, ...]
    pitfalls_zh: tuple[str, ...]
    sample_script_zh: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


EASY_GOALS: tuple[EasyGoalPreset, ...] = (
    EasyGoalPreset(
        goal_id="talking_head",
        icon="🎙️",
        title_zh="室内口播 / 知识博主",
        title_en="Indoor Talking Head & Vlog",
        subtitle_zh="肤色通透不发红 · 翻转屏提词不跑神 · 抖音/小红书防挡脸",
        subtitle_en="Clean skin tones, lens-axis teleprompter, 9:16 social safe zones",
        top_look_ids=("portra_400_skin", "vlog_clean_rec", "sunset_golden_hour"),
        safezone_preset="9x16_douyin",
        dial_mode_zh="顶部模式键切到【视频】→ Fn 选【手动曝光 M】",
        video_format_zh="4K 30p 100M（最清晰省空间）",
        shutter_aperture_iso_zh="快门 1/60 · 光圈 f/1.8~2.8 · ISO 固定 100~400",
        menu_steps_zh=(
            "1. MENU → 拍摄2 → 文件格式选 XAVC S 4K，记录设置选 30p 100M",
            "2. MENU → 拍摄1 → 图像配置文件「关」，创意风格「中性」对比度-1",
            "3. Fn → 白平衡选「色温 5200K~5600K」（固定色温不忽冷忽热）",
            "4. Fn → 对焦模式选「AF-C」，人脸/眼部优先选「开」",
            "5. 机身顶部「产品展示」键务必保持【关】（开了会不认人脸！）",
        ),
        pitfalls_zh=(
            "主灯放在镜头斜上方 45°，别正对鼻梁，脸部立体不油光",
            "拍口播架三脚架时请把「SteadyShot 防抖」设为关，画幅更广更清晰",
        ),
        sample_script_zh=(
            "大家好！今天分享 3 个超省心的索尼 ZV-E10 拍摄小技巧。\n---\n"
            "第一招：用 9:16 安全区框住画面，发布后右侧点赞按钮绝不挡脸。\n---\n"
            "第二招：固定白平衡 5400K 加上肤色直出配方，后期几乎不用调色！"
        ),
    ),
    EasyGoalPreset(
        goal_id="street_film",
        icon="🌇",
        title_zh="户外扫街 / 旅行胶片直出",
        title_en="Street & Travel Film Direct",
        subtitle_zh="大太阳天空不死白 · 拍完即发朋友圈/小红书 · 胶片质感拉满",
        subtitle_en="Highlight-safe skies, ready-to-post classic film colors",
        top_look_ids=("cc_classic_chrome", "gr_pos_rolloff", "nc_classic_neg"),
        safezone_preset="3x4_xhs",
        dial_mode_zh="拍照用【光圈优先 A 档】/ 拍视频用【视频 M 档】",
        video_format_zh="拍照选 RAW+JPEG / 视频选 4K 24p 或 30p",
        shutter_aperture_iso_zh="拍照快门 ≥1/500 · 视频 1/50~1/60 · 曝光补偿 -0.3~-0.7 EV",
        menu_steps_zh=(
            "1. MENU → 拍摄1 → 曝光补偿拨轮向左调 -0.3 或 -0.7 EV（保住天空云朵细节）",
            "2. MENU → 拍摄1 → 测光模式选「强光」（大逆光自动防过曝）",
            "3. Fn → 白平衡选「日光」或「自动白平衡-氛围优先」（保留暖金阳光）",
            "4. MENU → 拍摄2 → 斑马线选「开」，级别选「100+」（过曝处出条纹提醒）",
            "5. 拍视频时若白天想用大光圈虚化，镜头前拧一片 VND 2-5 档减光镜",
        ),
        pitfalls_zh=(
            "大晴天不要让 ISO 自动冲太高，视频拍不动大光圈就缩小到 f/5.6 或加 ND 镜",
            "开启「增强防抖」画面会裁切约 1.44 倍，自拍走路记得拿远半步",
        ),
        sample_script_zh=(
            "带着 ZV-E10 出门扫街，大太阳下最怕天空死白、人脸发黑。\n---\n"
            "曝光补偿降半档配上高光软肩胶片，直出就有电影质感！"
        ),
    ),
    EasyGoalPreset(
        goal_id="night_portrait",
        icon="🌃",
        title_zh="探店 / 咖啡馆 / 夜景人像",
        title_en="Cafe Portrait & Night Neon",
        subtitle_zh="暗光少噪点 · 暖光不偏黄发脏 · 霓虹高光不溢出",
        subtitle_en="Clean low-light portraits with smooth neon highlight roll-off",
        top_look_ids=("cinestill_800t", "portra_400_skin", "cyberpunk_rain"),
        safezone_preset="9x16_douyin",
        dial_mode_zh="【光圈优先 A 档】或【视频 M 档】大光圈全开",
        video_format_zh="4K 24p 100M（暗光进光量比 30p/60p 更大）",
        shutter_aperture_iso_zh="光圈开到最大 f/1.4~1.8 · 视频快门 1/50 · ISO 上限 3200",
        menu_steps_zh=(
            "1. Fn → 光圈直接开到镜头最大（如 f/1.4 或 f/1.8）保证进光量",
            "2. MENU → 拍摄1 → ISO AUTO 上限设为 3200（超过 6400 暗部噪点会明显增多）",
            "3. Fn → 白平衡选「自动白平衡-白色优先」（消除餐厅/咖啡馆灯光过黄）",
            "4. MENU → 拍摄1 → 柔肤效果选「低」（自然磨皮不假面）",
            "5. 夜晚拍霓虹灯牌选 CineStill 800T 或 Neon Rain 配方，色彩分离更干净",
        ),
        pitfalls_zh=(
            "室内灯光闪烁（画面出现横条纹）时，把快门从 1/60 改成 1/50 或 1/100 立刻消除！",
            "尽量让人脸面向窗户或店里主光源，别背靠强灯管",
        ),
        sample_script_zh=(
            "周末探店最考验暗光人像，光圈全开配白平衡白色优先。\n---\n"
            "把快门锁定 1/50 还能彻底避开室内灯管频闪！"
        ),
    ),
    EasyGoalPreset(
        goal_id="product_unbox",
        icon="📦",
        title_zh="桌面开箱 / 数码好物评测",
        title_en="Desktop Unboxing & Product Review",
        subtitle_zh="一键极速切换物距对焦 · 产品质感锐利准确 · 绝不偏色",
        subtitle_en="Fast product-showcase autofocus with accurate true-to-life color",
        top_look_ids=("hasselblad_natural", "vlog_clean_rec", "cc_classic_chrome"),
        safezone_preset="16x9_youtube",
        dial_mode_zh="【视频 M 档】+ 顶部一键开启【产品展示模式】",
        video_format_zh="讲解用 4K 30p / 特写慢动作 B-roll 用 1080p 60p 或 120p",
        shutter_aperture_iso_zh="30p 用 1/60 · 60p 用 1/120 · 光圈 f/2.8~4.0（产品前后都清晰）",
        menu_steps_zh=(
            "1. 按机身顶部「垃圾桶/产品展示」快捷键 → 开启【产品展示设定】",
            "2. 光圈收小到 f/2.8~4.0（防止镜头靠太近时产品前半清晰后半全糊）",
            "3. Fn → 白平衡手动固定 5500K，与桌面补光灯色温完全一致，保证商品无色差",
            "4. 拍 B-roll 慢动作时把帧率切 60p/120p，快门对应调到 1/120 或 1/250",
            "5. 色彩选用 Natural Medium-Format，金属/包装/数码产品质感最还原",
        ),
        pitfalls_zh=(
            "拍完产品展示切回日常口播时，记得关掉「产品展示模式」恢复人脸眼部追焦",
            "桌面反光严重时稍微侧转补光灯 30° 角度即可消除惨白反光",
        ),
        sample_script_zh=(
            "今天开箱这款数码好物，先看外观做工和三个最实用的升级点。\n---\n"
            "打开 ZV-E10 一键产品展示模式，凑近镜头秒对焦不拉风箱！"
        ),
    ),
    EasyGoalPreset(
        goal_id="cinema_log",
        icon="🎬",
        title_zh="电影感大片 / S-Log2 后期调色",
        title_en="Cinema Film & S-Log2 Grading",
        subtitle_zh="保留最大宽容度 · 剪映/达芬奇一键套 .cube LUT 出影院色",
        subtitle_en="Maximum 8-bit dynamic range with matched .cube LUT workflow",
        top_look_ids=("kodak_2383_cine", "slog2_rec709_pro", "fuji_eterna_cinema"),
        safezone_preset="239_cinema",
        dial_mode_zh="【视频 M 档】+ 图像配置文件 PP7 (S-Log2) 或 PP10 (HLG3)",
        video_format_zh="4K 24p 100M（经典电影帧率）",
        shutter_aperture_iso_zh="快门 1/50 · PP7 基准 ISO 500（曝光向右 +1.0~1.7 EV）",
        menu_steps_zh=(
            "1. MENU → 拍摄1 → 图像配置文件选「PP7」(S-Log2) 或「PP10」(HLG3 更稳妥)",
            "2. PP7 下 ISO 锁定 500 起步，画面要拍得比肉眼略亮（+1.0~+1.7 EV）防暗部噪点",
            "3. MENU → 拍摄2 → 伽马显示辅助选「开 → S-Log2」，屏幕预览不再灰蒙蒙",
            "4. 导片进剪映/达芬奇后，直接拖入资源包 CINE_LUTS 里的 .cube 还原电影色",
            "5. 2.39:1 宽银幕安全区提前帮你定好构图，后期加黑边不切头",
        ),
        pitfalls_zh=(
            "ZV-E10 是 8-bit 机身，光线复杂或不想花时间调色时优先用 PP10 (HLG3) 或关 PP 直出",
            "S-Log2 千万不要欠曝！宁可亮一档后期拉暗，也不要拍暗后期硬提亮（全是彩噪）",
        ),
        sample_script_zh=(
            "想用 ZV-E10 拍出电影感宽容度？记住 S-Log2 向右曝光的黄金法则。\n---\n"
            "前期留足暗部细节，后期套一键还原 LUT 就能轻松出大片！"
        ),
    ),
)


def get_easy_goals() -> list[dict[str, Any]]:
    return [g.to_dict() for g in EASY_GOALS]


def get_easy_goal(goal_id: str) -> EasyGoalPreset:
    for g in EASY_GOALS:
        if g.goal_id == goal_id:
            return g
    return EASY_GOALS[0]


def diagnose_and_recommend_photo(image: Any, *, max_w: int = 560) -> dict[str, Any]:
    """Auto-Pilot Photo Doctor: plain-Chinese score + advice + Top 3 auto-matched looks."""
    if Image is None:
        raise RuntimeError("Pillow is required for Photo Doctor.")
    img = image.convert("RGB")
    if img.width > max_w:
        scale = max_w / img.width
        img = img.resize((max_w, max(120, int(round(img.height * scale)))))

    rep = analyze_exposure(img)

    # Plain-Chinese friendly score (0-100) & human actionable tips
    score = 92
    tips_zh: list[str] = []
    tips_en: list[str] = []
    headline_zh = "✅ 曝光很健康，直接挑一款喜欢的胶片色就能发片！"
    headline_en = "Exposure looks well balanced — pick your favorite look below!"

    if rep.clipped_highlight_pct > 5.0:
        penalty = min(35, int(rep.clipped_highlight_pct * 2.2))
        score -= penalty
        ev_fix = -0.7 if rep.clipped_highlight_pct > 10 else -0.3
        headline_zh = (
            f"⚠️ 高光有点过曝（{rep.clipped_highlight_pct:.1f}% 死白），已自动匹配柔和救高光配方"
        )
        headline_en = f"Highlights clipped ({rep.clipped_highlight_pct:.1f}%) — highlight-safe looks recommended"
        tips_zh.append(
            f"☀️ 画面亮部（如天空/窗户）溢出 {rep.clipped_highlight_pct:.1f}%：下次拍摄把曝光补偿拨轮向左拧 {ev_fix:+.1f} EV，并打开机身斑马纹 100+。"
        )
        tips_en.append(
            f"Highlights clipped ({rep.clipped_highlight_pct:.1f}%): dial EV compensation {ev_fix:+.1f} next shoot."
        )
    elif rep.crushed_shadow_pct > 15.0 or rep.mean_ire < 30.0:
        score -= 20
        headline_zh = "🌙 画面偏暗，已自动推荐提亮暗部且少噪点的胶片风格"
        headline_en = "Scene is underexposed — shadow-lifting looks recommended"
        tips_zh.append(
            "🔦 暗部欠曝偏沉：下次把光圈开大到 f/1.8~2.8、ISO 提高 1 档，或在镜头斜上方加一盏小型补光灯。"
        )
        tips_en.append("Shadows are dark: open aperture wider or add +0.7 EV / key light.")
    else:
        tips_zh.append(
            f"✨ 整体明暗非常舒服（高光溢出仅 {rep.clipped_highlight_pct:.1f}%），几乎不用二次返工！"
        )
        tips_en.append(
            f"Clean exposure (highlight clipping only {rep.clipped_highlight_pct:.1f}%)."
        )

    if rep.skin_zone_pct >= 8.0:
        tips_zh.append(
            f"😊 肤色亮度命中黄金通透区（占比 {rep.skin_zone_pct:.1f}%），推荐开启「肤色护盾」防止人脸发红发黄。"
        )
        tips_en.append(f"Skin tones sit cleanly in the sweet spot ({rep.skin_zone_pct:.1f}%).")
    else:
        tips_zh.append("🏙️ 属于风景/街拍或大反差场景，优先选择高光软肩 Roll-Off 胶片保留层次。")
        tips_en.append(
            "Landscape/street contrast profile detected — soft highlight roll-off fits best."
        )

    score = max(45, min(99, score))

    # Smartly select Top 3 looks matching scene characteristics
    if rep.clipped_highlight_pct > 5.0:
        pick_ids = ("gr_pos_rolloff", "cc_classic_chrome", "fuji_eterna_cinema")
        reasons_zh = (
            "强力拉回过曝天空高光，反差利落有质感",
            "富士经典纪实胶片，高光柔和耐看",
            "柔和宽容度电影曲线，保留最多亮部细节",
        )
    elif rep.mean_ire < 33.0:
        pick_ids = ("cinestill_800t", "cyberpunk_rain", "kodak_2383_cine")
        reasons_zh = (
            "暗光/夜景专属暖青胶片，高光灯牌通透",
            "霓虹夜拍色彩分离干净，氛围感直接拉满",
            "影院级 S 曲线，暗部扎实不发灰",
        )
    elif rep.skin_zone_pct >= 9.0:
        pick_ids = ("portra_400_skin", "sunset_golden_hour", "kodak_2383_cine")
        reasons_zh = (
            "口播/人像王牌配方，内置防发红肤色护盾",
            "暖金通透光感，窗边/探店人像超显气色",
            "影院电影胶片感，质感高级不廉价",
        )
    else:
        pick_ids = ("cc_classic_chrome", "hasselblad_natural", "jp_airy_blue")
        reasons_zh = (
            "万能扫街纪实胶片，不挑场景直出高级",
            "自然还原中画幅色调，蓝天绿叶质感绝佳",
            "日系清透空气感，小清新日常 Vlog 首选",
        )

    looks_map = {lk.look_id: lk for lk in get_signature_looks()}

    def _to_b64(im: Any) -> str:
        buf = BytesIO()
        im.save(buf, format="JPEG", quality=88)
        return base64.b64encode(buf.getvalue()).decode("ascii")

    recommendations: list[dict[str, Any]] = []
    for lid, reason in zip(pick_ids, reasons_zh, strict=True):
        spec = looks_map[lid]
        graded = apply_look_to_image(img, spec)
        g_rep = analyze_exposure(graded)
        recommendations.append(
            {
                "look_id": spec.look_id,
                "name": spec.name,
                "short_name": spec.short_name,
                "reason_zh": reason,
                "clip_after_pct": g_rep.clipped_highlight_pct,
                "preview_jpg_b64": _to_b64(graded),
            }
        )

    return {
        "score": score,
        "headline_zh": headline_zh,
        "headline_en": headline_en,
        "tips_zh": tips_zh,
        "tips_en": tips_en,
        "original_jpg_b64": _to_b64(img),
        "recommendations": recommendations,
        "metrics": rep.to_dict(),
    }


def _load_font(size: int, bold: bool = False) -> Any:
    if ImageFont is None:
        return None
    candidates = (
        [
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: Any, text: str, fnt: Any, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in text:
        test = cur + ch
        bb = draw.textbbox((0, 0), test, font=fnt)
        if bb[2] - bb[0] > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines or [""]


def render_camera_cheatcard_png(goal_id: str) -> bytes:
    """Render a phone-sized vertical Sony ZV-E10 Chinese menu cheat card PNG."""
    if Image is None or ImageDraw is None:
        raise RuntimeError("Pillow is required to render cheat cards.")
    goal = get_easy_goal(goal_id)
    w, h = 900, 1460
    img = Image.new("RGB", (w, h), (10, 14, 22))
    d = ImageDraw.Draw(img)

    f_badge = _load_font(22, bold=True)
    f_title = _load_font(42, bold=True)
    f_sub = _load_font(22, bold=False)
    f_sec = _load_font(26, bold=True)
    f_body = _load_font(23, bold=False)
    f_bold = _load_font(24, bold=True)

    # Top accent bar
    d.rectangle([(0, 0), (w, 10)], fill=(255, 170, 0))
    d.rounded_rectangle([(44, 42), (370, 86)], radius=10, fill=(255, 170, 0))
    d.text((62, 50), "SONY ZV-E10 机身抄作业卡", fill=(14, 18, 26), font=f_badge)

    d.text((44, 108), goal.title_zh, fill=(244, 248, 255), font=f_title)
    d.text((44, 168), goal.subtitle_zh, fill=(148, 163, 184), font=f_sub)

    y = 222
    # Quick parameters box
    d.rounded_rectangle(
        [(44, y), (w - 44, y + 210)],
        radius=16,
        fill=(18, 26, 40),
        outline=(255, 170, 0),
        width=2,
    )
    d.text((68, y + 20), "核心三参数（直接照着拧）", fill=(255, 190, 60), font=f_sec)
    d.text((68, y + 66), f"• 拨盘模式：{goal.dial_mode_zh}", fill=(242, 246, 252), font=f_body)
    d.text((68, y + 110), f"• 画质规格：{goal.video_format_zh}", fill=(126, 231, 135), font=f_body)
    d.text(
        (68, y + 154),
        f"• 曝光参考：{goal.shutter_aperture_iso_zh}",
        fill=(147, 197, 253),
        font=f_body,
    )
    y += 238

    # Step-by-step Chinese menu box
    step_lines: list[str] = []
    for step in goal.menu_steps_zh:
        step_lines.extend(_wrap_text(d, step, f_body, w - 140))
    box_h = 74 + len(step_lines) * 38 + 20
    d.rounded_rectangle(
        [(44, y), (w - 44, y + box_h)],
        radius=16,
        fill=(16, 22, 34),
        outline=(46, 60, 84),
        width=2,
    )
    d.text((68, y + 20), "索尼 ZV-E10 菜单照抄步骤", fill=(56, 189, 248), font=f_sec)
    cy = y + 68
    for line in step_lines:
        d.text((68, cy), line, fill=(236, 242, 250), font=f_body)
        cy += 38
    y += box_h + 26

    # Pitfalls box
    pit_lines: list[str] = []
    for pit in goal.pitfalls_zh:
        pit_lines.extend(_wrap_text(d, f"• {pit}", f_body, w - 140))
    pit_h = 74 + len(pit_lines) * 38 + 20
    d.rounded_rectangle(
        [(44, y), (w - 44, y + pit_h)],
        radius=16,
        fill=(28, 20, 24),
        outline=(239, 68, 68),
        width=2,
    )
    d.text((68, y + 20), "新手防踩坑提醒", fill=(252, 165, 165), font=f_sec)
    cy = y + 68
    for line in pit_lines:
        d.text((68, cy), line, fill=(254, 226, 226), font=f_body)
        cy += 38
    y += pit_h + 26

    # Recommended looks footer
    looks_map = {lk.look_id: lk for lk in get_signature_looks()}
    names = "  ·  ".join(looks_map[lid].name for lid in goal.top_look_ids if lid in looks_map)
    d.rounded_rectangle(
        [(44, y), (w - 44, y + 112)],
        radius=16,
        fill=(16, 28, 24),
        outline=(34, 197, 94),
        width=2,
    )
    d.text(
        (68, y + 18), "本场景推荐直出配色（已内置 ZPLOOK & CUBE）", fill=(74, 222, 128), font=f_bold
    )
    for idx, line in enumerate(_wrap_text(d, names, f_body, w - 140)):
        d.text((68, y + 58 + idx * 32), line, fill=(240, 253, 244), font=f_body)

    d.text(
        (44, h - 54),
        "ZVE10-CreatorOS v2.0 傻瓜一键版 · 存手机相册，出门拍摄照着拧就行",
        fill=(100, 116, 139),
        font=f_sub,
    )

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_sd_pack_zip_bytes(goal_id: str = "talking_head", script_text: str | None = None) -> bytes:
    """Build a complete, SHA-256 verified SD-card starter pack as a 1-click ZIP archive."""
    goal = get_easy_goal(goal_id)
    script = (script_text or "").strip() or goal.sample_script_zh
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td) / "ZVE10_CreatorOS_SD"
        build_sd_pack(stage, script_text=script)
        # Add plain-Chinese copy-sheet text & phone card PNG right inside the ZIP!
        guide_lines = [
            f"=== Sony ZV-E10 傻瓜抄作业卡：{goal.title_zh} ===",
            f"拨盘模式：{goal.dial_mode_zh}",
            f"画质规格：{goal.video_format_zh}",
            f"曝光参考：{goal.shutter_aperture_iso_zh}",
            "",
            "--- 菜单照抄步骤 ---",
            *goal.menu_steps_zh,
            "",
            "--- 防踩坑提醒 ---",
            *(f"- {p}" for p in goal.pitfalls_zh),
            "",
            "--- 使用方法 ---",
            "把本压缩包解压后的 ZPLOOK / ZPPOSE / PROMPTER 文件夹复制到 SD 卡根目录即可（绝不覆盖 DCIM/PRIVATE）。",
            "PROMPTER/vlog_01.srt 可直接拖进剪映/PR 自动生成字幕；CINE_LUTS/*.cube 可直接拖进剪映/达芬奇调色。",
        ]
        (stage / "00_使用说明与机身抄作业卡.txt").write_text(
            "\n".join(guide_lines) + "\n", encoding="utf-8"
        )
        if Image is not None:
            (stage / f"00_手机抄作业卡_{goal.goal_id}.png").write_bytes(
                render_camera_cheatcard_png(goal.goal_id)
            )
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(stage.rglob("*")):
                if p.is_file():
                    zf.write(p, arcname=p.relative_to(stage).as_posix())
        return buf.getvalue()


# ---------------------------------------------------------------------------
# Safe Read-Only Sony SD Card Media Organizer (DCIM + PRIVATE/M4ROOT/CLIP)
# ---------------------------------------------------------------------------

_PHOTO_JPG_EXTS = {".jpg", ".jpeg", ".hif", ".heif"}
_PHOTO_RAW_EXTS = {".arw", ".dng"}
_VIDEO_EXTS = {".mp4", ".mov", ".mts"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_sony_sd_media(sd_root: str | Path) -> dict[str, Any]:
    """Read-only scan of a Sony ZV-E10 SD card (DCIM + PRIVATE/M4ROOT/CLIP + M01.XML)."""
    root = Path(sd_root)
    if not root.exists():
        raise FileNotFoundError(f"SD path not found: {root}")

    items: list[dict[str, Any]] = []
    scan_dirs = [root / "DCIM", root / "PRIVATE" / "M4ROOT" / "CLIP"]
    for base in scan_dirs:
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext in _VIDEO_EXTS:
                kind = "video"
                folder = "视频_MP4"
            elif ext in _PHOTO_JPG_EXTS:
                kind = "photo_jpg"
                folder = "照片_JPG"
            elif ext in _PHOTO_RAW_EXTS:
                kind = "photo_raw"
                folder = "照片_RAW"
            else:
                continue

            st = p.stat()
            day = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
            xml_meta: dict[str, Any] | None = None
            xml_path = p.with_name(f"{p.stem}M01.XML")
            if kind == "video" and xml_path.exists():
                try:
                    parsed = parse_sony_sidecar_xml(
                        xml_path.read_text(encoding="utf-8", errors="ignore")
                    )
                    cdate = parsed.get("creation_date")
                    if isinstance(cdate, str) and len(cdate) >= 10:
                        day = cdate[:10]
                    xml_meta = {
                        "fps": parsed.get("fps"),
                        "codec": parsed.get("video", {}).get("videoCodec"),
                        "gamma": parsed.get("acquisition", {}).get("CaptureGammaEquation"),
                        "duration_frames": parsed.get("duration_frames"),
                    }
                except Exception:
                    xml_meta = None

            items.append(
                {
                    "src": str(p),
                    "name": p.name,
                    "kind": kind,
                    "date": day,
                    "target_subpath": f"{day}/{folder}/{p.name}",
                    "size_bytes": st.st_size,
                    "sidecar_xml": str(xml_path) if xml_path.exists() else None,
                    "video_meta": xml_meta,
                }
            )

    total_bytes = sum(it["size_bytes"] for it in items)
    return {
        "sd_root": str(root),
        "total_files": len(items),
        "videos": sum(1 for it in items if it["kind"] == "video"),
        "photos_jpg": sum(1 for it in items if it["kind"] == "photo_jpg"),
        "photos_raw": sum(1 for it in items if it["kind"] == "photo_raw"),
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "dates": sorted({it["date"] for it in items}),
        "items": items,
        "safety_note": "严格只读复制：绝不删除或修改 SD 卡上的任何原始照片/视频。",
    }


def organize_sony_sd_media(
    sd_root: str | Path,
    dest_root: str | Path,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Safely copy Sony SD card media into YYYY-MM-DD/{视频_MP4,照片_JPG,照片_RAW}.

    Strictly read-only on the SD card (never deletes or modifies source files).
    Skips files that already exist at the destination with identical size and SHA-256.
    """
    scan = scan_sony_sd_media(sd_root)
    dest = Path(dest_root)
    copied: list[str] = []
    skipped: list[str] = []
    planned: list[str] = []

    for it in scan["items"]:
        src = Path(it["src"])
        target = dest / it["target_subpath"]
        if dry_run:
            planned.append(str(target))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.stat().st_size == src.stat().st_size:
            if _sha256_file(target) == _sha256_file(src):
                skipped.append(str(target))
                continue
        shutil.copy2(src, target)
        # Copy paired M01.XML alongside video so DaVinci/Catalyst Browse keeps gyro & gamma data
        if it["sidecar_xml"]:
            xml_src = Path(it["sidecar_xml"])
            xml_dst = target.with_name(xml_src.name)
            if not xml_dst.exists():
                shutil.copy2(xml_src, xml_dst)
        copied.append(str(target))

    return {
        "ok": True,
        "dry_run": dry_run,
        "sd_root": scan["sd_root"],
        "dest_root": str(dest),
        "total_files": scan["total_files"],
        "videos": scan["videos"],
        "photos_jpg": scan["photos_jpg"],
        "photos_raw": scan["photos_raw"],
        "total_mb": scan["total_mb"],
        "planned_count": len(planned),
        "copied_count": len(copied),
        "skipped_existing_count": len(skipped),
        "sample_targets": (planned or copied)[:12],
        "safety_note": "已严格只读复制，SD 卡原片毫发无损。",
    }

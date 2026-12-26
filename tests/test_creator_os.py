"""Comprehensive unit & binary-compatibility test suite for ZVE10-CreatorOS."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from zve10_creator import (
    ASPECT_PRESETS,
    SONY_ZVE10_PP_RECIPES,
    OverlayFrame,
    analyze_exposure,
    apply_look_to_image,
    build_creator_safezone_zppose,
    build_sd_pack,
    build_zplook_bundle,
    build_zppose_bundle,
    compile_prompter_zppose,
    detect_sony_sd_cards,
    export_look_to_cube,
    export_prompter_txt,
    get_signature_looks,
    match_reference_photo_to_look,
    parse_cube_to_look,
    render_false_color_ire,
    render_grade_comparison_png,
    rle_decode_2bit,
    rle_encode_2bit,
    slice_script,
    sync_pack_to_sd,
    verify_directory_manifest,
    verify_zplook_bundle,
    verify_zppose_bundle,
)
from zve10_creator.cli import main
from zve10_creator.formats import ZPPOS_H, ZPPOS_W
from zve10_creator.lut_lab import apply_skin_red_guard, build_tone_curve96
from zve10_creator.safezone import extract_photo_lineart_pixels
from zve10_creator.simulator import quantize_rgba4444_channel, render_lcd_simulation
from zve10_creator.web_studio import build_studio_html


def test_rle_2bit_exact_roundtrip_and_crc32() -> None:
    pix = bytearray(ZPPOS_W * ZPPOS_H)
    for i in range(0, 5000, 7):
        pix[i] = (i % 3) + 1
    for x in range(100, 500):
        pix[120 * ZPPOS_W + x] = 2
        pix[121 * ZPPOS_W + x] = 1
    raw_pix = bytes(pix)
    comp = rle_encode_2bit(raw_pix)
    assert len(comp) < 10_000  # High compression on sparse HUD overlays
    assert rle_decode_2bit(comp) == raw_pix

    bundle = build_zppose_bundle([OverlayFrame(name="test_hud", pixels=raw_pix)])
    meta = verify_zppose_bundle(bundle)
    assert len(meta) == 1
    assert meta[0]["name"] == "test_hud"

    # Corrupting 1 byte must trip CRC32 verification
    corrupted = bytearray(bundle)
    corrupted[-1] ^= 0xFF
    with pytest.raises(ValueError, match="CRC32"):
        verify_zppose_bundle(bytes(corrupted))


def test_teleprompter_slicer_and_zppose_compiler() -> None:
    script = (
        "第一段开场白，今天给大家看索尼 ZV-E10 翻转屏提词器！\n---\n"
        "第二段重点：9:16 抖音安全区直接叠在取景器上，绝不挡脸。"
    )
    plan = slice_script(script, title="DemoVlog")
    assert len(plan.slides) >= 2
    assert plan.total_seconds > 0
    txt = export_prompter_txt(plan)
    assert "# TITLE: DemoVlog" in txt
    assert "---" in txt

    raw = compile_prompter_zppose(plan, include_9x16_safezone=True)
    entries = verify_zppose_bundle(raw)
    assert len(entries) == len(plan.slides)


def test_safezone_bundle_and_photo_lineart(tmp_path: Path) -> None:
    raw = build_creator_safezone_zppose()
    entries = verify_zppose_bundle(raw)
    assert len(entries) == len(ASPECT_PRESETS)

    # Synthetic high-contrast test portrait image
    img = Image.new("RGB", (320, 480), (20, 20, 20))
    for y in range(100, 380):
        for x in range(100, 220):
            img.putpixel((x, y), (240, 230, 220))
    photo = tmp_path / "portrait.png"
    img.save(photo)
    lineart = extract_photo_lineart_pixels(photo)
    assert len(lineart) == ZPPOS_W * ZPPOS_H
    assert any(v == 2 for v in lineart)


def test_highlight_safe_film_looks_and_cube_roundtrip(tmp_path: Path) -> None:
    looks = get_signature_looks()
    assert len(looks) == 14
    look_ids = {lk.look_id for lk in looks}
    assert {"slog2_rec709_pro", "hlg3_rec709_clean", "slog3_monitor"} <= look_ids

    # Highlight roll-off must strictly respond to strength parameter (monotonic & non-clipping)
    curve_mild = build_tone_curve96(contrast=0.2, highlight_rolloff=0.15)
    curve_strong = build_tone_curve96(contrast=0.2, highlight_rolloff=0.60)
    assert len(curve_strong) == 96
    assert all(curve_strong[i] <= curve_strong[i + 1] for i in range(95))
    assert curve_strong[-1] < curve_mild[-1] <= 4095

    # Skin red guard clamps excessive R-row sum
    clamped = apply_skin_red_guard((1150, 40, -10, 0, 1024, 0, 0, 0, 1024))
    assert sum(clamped[:3]) <= 1065

    # Full 14-look .zplook CRC32 verification
    raw_zpl = build_zplook_bundle(looks)
    parsed = verify_zplook_bundle(raw_zpl)
    assert len(parsed) == 14
    assert parsed[0]["look_id"] == "cc_classic_chrome"

    # Export to .cube and re-import cleanly
    cube_path = export_look_to_cube(looks[2], tmp_path / "gr_pos.cube", size=9)
    reimported = parse_cube_to_look(
        cube_path, look_id="gr_imp", name="GR Imported", short_name="GRIMP"
    )
    assert len(reimported.gamma96) == 96
    assert len(verify_zplook_bundle(build_zplook_bundle([reimported]))) == 1

    # Reference photo color matching
    ref = tmp_path / "ref.png"
    Image.new("RGB", (64, 64), (180, 160, 130)).save(ref)
    matched = match_reference_photo_to_look(ref)
    assert matched.skin_guard is True


def test_sd_pack_sync_manifest_simulator_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack_dir = tmp_path / "sd_stage"
    res = build_sd_pack(pack_dir, script_text="第一段测试脚本。\n---\n第二段测试脚本。")
    assert res.look_count == 14
    assert res.prompter_slides == 2
    assert res.safezone_count == len(ASPECT_PRESETS)

    ok, errs = verify_directory_manifest(pack_dir)
    assert ok and not errs

    # Tampering with a file must be caught by SHA256 manifest
    (pack_dir / "FALSECOLOR.TXT").write_text("tampered", encoding="utf-8")
    ok2, errs2 = verify_directory_manifest(pack_dir)
    assert not ok2 and any("FALSECOLOR.TXT" in e for e in errs2)

    # LCD simulator + RGBA4444 quantization
    assert quantize_rgba4444_channel(255) == 255
    assert quantize_rgba4444_channel(136) == 136
    sim_png = render_lcd_simulation(
        tmp_path / "lcd.png",
        prompter_lines=["Line 1", "Line 2"],
        roll_deg=0.3,
    )
    assert sim_png.exists() and Image.open(sim_png).size == (640, 480)

    # LCD simulator with real photo backdrop + live look grading
    bg_img = Image.new("RGB", (320, 180), (160, 130, 110))
    looks_map = {lk.look_id: lk for lk in get_signature_looks()}
    sim_photo_png = render_lcd_simulation(
        tmp_path / "lcd_photo.png",
        prompter_lines=["Live backdrop slide"],
        roll_deg=0.0,
        background_image=bg_img,
        look_spec=looks_map["portra_400_skin"],
    )
    assert sim_photo_png.exists() and Image.open(sim_photo_png).size == (640, 480)

    # Web Studio v2 HTML sanity
    page = build_studio_html()
    assert "ZVE10-CreatorOS Visual Studio v2" in page
    assert "Ricoh GR Pos Roll-Off" in page
    assert "/api/grade-preview" in page

    # CLI demo end-to-end
    cli_out = tmp_path / "cli_demo"
    assert main(["demo", "-o", str(cli_out)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["looks"] == 14


def test_exposure_lab_grading_false_color_and_pp_guide(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert len(SONY_ZVE10_PP_RECIPES) == 4
    # Create synthetic test image with bright clipped sky + skin-tone band + dark shadows
    img = Image.new("RGB", (160, 120), (145, 145, 145))
    for y in range(30):
        for x in range(160):
            img.putpixel((x, y), (255, 255, 255))  # >96 IRE clipped
    for y in range(100, 120):
        for x in range(160):
            img.putpixel((x, y), (4, 4, 4))  # <5 IRE crushed

    looks = {lk.look_id: lk for lk in get_signature_looks()}
    graded = apply_look_to_image(img, looks["gr_pos_rolloff"])
    assert graded.size == img.size
    fc = render_false_color_ire(img)
    assert fc.getpixel((10, 5)) == (255, 0, 0)  # Clip_White red
    assert fc.getpixel((10, 110)) == (85, 0, 170)  # Clip_Black purple
    assert fc.getpixel((10, 60)) == (255, 153, 204)  # Skin_Tone_Target pink

    rep_orig = analyze_exposure(img)
    assert rep_orig.clipped_highlight_pct >= 20.0
    assert rep_orig.recommended_ev_delta < 0.0

    # Roll-off look must reduce clipped highlight pixels!
    png_bytes, _, rep_graded = render_grade_comparison_png(img, looks["gr_pos_rolloff"])
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    assert rep_graded.clipped_highlight_pct < rep_orig.clipped_highlight_pct

    # CLI grade & pp-guide commands
    src_img = tmp_path / "sample.png"
    img.save(src_img)
    out_cmp = tmp_path / "cmp.png"
    assert main(["grade", str(src_img), "--look", "slog2_rec709_pro", "-o", str(out_cmp)]) == 0
    g_out = json.loads(capsys.readouterr().out)
    assert g_out["ok"] is True and out_cmp.exists()
    assert main(["pp-guide"]) == 0
    pp_out = json.loads(capsys.readouterr().out)
    assert any(p["profile_id"] == "pp7_slog2" for p in pp_out)


def test_safe_sd_detect_and_backup_sync(tmp_path: Path) -> None:
    pack_dir = tmp_path / "pack"
    build_sd_pack(pack_dir, script_text="Test SD sync.\n---\nSlide 2.")

    fake_sd = tmp_path / "SONY_SD"
    (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
    media_file = fake_sd / "DCIM" / "100MSDCF" / "DSC00001.JPG"
    media_file.write_bytes(b"precious-user-photo")
    (fake_sd / "ZPLOOK").mkdir()
    (fake_sd / "ZPLOOK" / "OLD.zplook").write_bytes(b"old-look-data")

    cards = detect_sony_sd_cards([fake_sd])
    assert len(cards) == 1
    assert cards[0].is_sony_formatted is True
    assert "DCIM" in cards[0].markers_found
    assert cards[0].has_existing_zplook is True

    # Dry-run writes nothing
    dry = sync_pack_to_sd(pack_dir, fake_sd, dry_run=True)
    assert dry["dry_run"] is True
    assert not (fake_sd / "ZPPOSE").exists()

    # Apply backs up old ZPLOOK, copies & verifies SHA256, and NEVER touches DCIM
    applied = sync_pack_to_sd(pack_dir, fake_sd, dry_run=False)
    assert applied["ok"] is True
    assert applied["backup_dir"] is not None
    assert (Path(applied["backup_dir"]) / "ZPLOOK" / "OLD.zplook").read_bytes() == b"old-look-data"
    assert (fake_sd / "ZPPOSE" / "PROMPTER.zppose").exists()
    assert media_file.read_bytes() == b"precious-user-photo"

"""Comprehensive unit & binary-compatibility test suite for ZVE10-CreatorOS."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from zve10_creator import (
    ASPECT_PRESETS,
    OverlayFrame,
    build_creator_safezone_zppose,
    build_sd_pack,
    build_zplook_bundle,
    build_zppose_bundle,
    compile_prompter_zppose,
    export_look_to_cube,
    export_prompter_txt,
    get_signature_looks,
    match_reference_photo_to_look,
    parse_cube_to_look,
    rle_decode_2bit,
    rle_encode_2bit,
    slice_script,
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
    assert len(looks) == 12

    # Highlight roll-off keeps monotonic curve and prevents hard clip saturation
    curve = build_tone_curve96(contrast=0.3, highlight_rolloff=0.55)
    assert len(curve) == 96
    assert all(curve[i] <= curve[i + 1] for i in range(95))
    assert curve[-1] <= 4095

    # Skin red guard clamps excessive R-row sum
    clamped = apply_skin_red_guard((1150, 40, -10, 0, 1024, 0, 0, 0, 1024))
    assert sum(clamped[:3]) <= 1065

    # Full 12-look .zplook CRC32 verification
    raw_zpl = build_zplook_bundle(looks)
    parsed = verify_zplook_bundle(raw_zpl)
    assert len(parsed) == 12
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
    assert res.look_count == 12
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

    # Web Studio HTML sanity
    page = build_studio_html()
    assert "ZVE10-CreatorOS Studio" in page
    assert "Ricoh GR Pos Roll-Off" in page

    # CLI demo end-to-end
    cli_out = tmp_path / "cli_demo"
    assert main(["demo", "-o", str(cli_out)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["looks"] == 12

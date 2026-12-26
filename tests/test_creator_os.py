"""Comprehensive unit, binary-compatibility, post-studio & Visual Studio v3 API tests."""

from __future__ import annotations

import json
import threading
import urllib.request
import zipfile
from http.server import HTTPServer
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from zve10_creator import (
    ASPECT_PRESETS,
    CREATOR_SCENE_WIZARDS,
    EASY_GOALS,
    SONY_ZVE10_PP_RECIPES,
    OverlayFrame,
    analyze_exposure,
    apply_look_to_image,
    build_batch_qc_report,
    build_creator_safezone_zppose,
    build_custom_look,
    build_sd_pack,
    build_sd_pack_zip_bytes,
    build_zplook_bundle,
    build_zppose_bundle,
    compile_prompter_zppose,
    detect_sony_sd_cards,
    diagnose_and_recommend_photo,
    export_davinci_csv_markers,
    export_edl_markers,
    export_look_to_cube,
    export_prompter_srt,
    export_prompter_txt,
    get_signature_looks,
    inspect_zplook_binary,
    inspect_zppose_binary,
    match_reference_photo_to_look,
    organize_sony_sd_media,
    parse_cube_to_look,
    parse_sony_sidecar_xml,
    render_camera_cheatcard_png,
    render_false_color_ire,
    render_grade_comparison_png,
    render_lineart_preview_png,
    render_rgb_parade_png,
    render_zebra_overlay,
    rle_decode_2bit,
    rle_encode_2bit,
    scan_sony_sd_media,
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
from zve10_creator.web_studio import StudioHandler, build_studio_html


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


def test_teleprompter_slicer_srt_edl_csv_and_zppose() -> None:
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

    # SRT, CMX 3600 EDL, and DaVinci CSV markers
    srt = export_prompter_srt(plan)
    assert "00:00:00,000 -->" in srt
    assert "第二段重点" in srt

    edl = export_edl_markers(plan, fps=30)
    assert "TITLE: DEMOVLOG" in edl
    assert "SLIDE_01" in edl
    assert "ResolveColorBlue" in edl

    csv_text = export_davinci_csv_markers(plan, fps=30)
    assert "Timecode In,Timecode Out,Color,Name,Notes" in csv_text
    assert "Slide 01" in csv_text

    raw = compile_prompter_zppose(plan, include_9x16_safezone=True)
    entries = verify_zppose_bundle(raw)
    assert len(entries) == len(plan.slides)


def test_safezone_bundle_and_photo_lineart_with_overlay(tmp_path: Path) -> None:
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

    # Both Path and PIL Image inputs + safe-zone overlay compositing
    lineart = extract_photo_lineart_pixels(photo)
    assert len(lineart) == ZPPOS_W * ZPPOS_H
    assert any(v == 2 for v in lineart)

    lineart_with_sz = extract_photo_lineart_pixels(img, overlay_preset="9x16_douyin")
    assert any(v == 3 for v in lineart_with_sz)  # Amber safe-zone pixels present

    preview_png = render_lineart_preview_png(lineart_with_sz, flip_180=True)
    assert preview_png[:8] == b"\x89PNG\r\n\x1a\n"


def test_20_highlight_safe_looks_custom_builder_and_cube_roundtrip(tmp_path: Path) -> None:
    looks = get_signature_looks()
    assert len(looks) == 20
    look_ids = {lk.look_id for lk in looks}
    assert {
        "slog2_rec709_pro",
        "hlg3_rec709_clean",
        "slog3_monitor",
        "hasselblad_natural",
        "kodak_2383_cine",
        "leica_monochrom",
        "fuji_eterna_cinema",
        "sunset_golden_hour",
        "cyberpunk_rain",
    } <= look_ids

    # Highlight roll-off must strictly respond to strength parameter (monotonic & non-clipping)
    curve_mild = build_tone_curve96(contrast=0.2, highlight_rolloff=0.15)
    curve_strong = build_tone_curve96(contrast=0.2, highlight_rolloff=0.60)
    assert len(curve_strong) == 96
    assert all(curve_strong[i] <= curve_strong[i + 1] for i in range(95))
    assert curve_strong[-1] < curve_mild[-1] <= 4095

    # Skin red guard clamps excessive R-row sum
    clamped = apply_skin_red_guard((1150, 40, -10, 0, 1024, 0, 0, 0, 1024))
    assert sum(clamped[:3]) <= 1065

    # Custom parametric look builder (color + true monochrome)
    custom_color = build_custom_look(
        name="Warm Cinema",
        short_name="WMCIN",
        contrast=0.24,
        highlight_rolloff=0.55,
        shadow_lift=0.06,
        warmth=0.08,
        saturation=1.1,
        skin_guard=True,
    )
    assert sum(custom_color.mat3x3[:3]) <= 1065
    assert len(verify_zplook_bundle(build_zplook_bundle([custom_color]))) == 1

    custom_bw = build_custom_look(name="Mono Custom", short_name="MONO1", saturation=0.0)
    assert custom_bw.mat3x3[0:3] == custom_bw.mat3x3[3:6] == custom_bw.mat3x3[6:9]

    # Full 20-look .zplook CRC32 verification + Binary X-Ray inspector
    raw_zpl = build_zplook_bundle(looks)
    parsed = verify_zplook_bundle(raw_zpl)
    assert len(parsed) == 20
    assert parsed[0]["look_id"] == "cc_classic_chrome"

    xray = inspect_zplook_binary(raw_zpl)
    assert xray["file_crc32_ok"] is True
    assert xray["look_count"] == 20
    assert all(item["crc32_ok"] and item["curve_monotonic"] for item in xray["looks"])
    assert len(xray["looks"][0]["curve_24"]) == 24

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


def test_binary_xray_zppose_and_sony_sidecar_xml() -> None:
    sz_raw = build_creator_safezone_zppose()
    report = inspect_zppose_binary(sz_raw, max_previews=2)
    assert report["header_crc32_ok"] is True
    assert report["frame_count"] == len(ASPECT_PRESETS)
    assert report["frames"][0]["crc32_ok"] is True
    assert report["frames"][0]["preview_png_b64"] is not None

    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <NonRealTimeMeta xmlns="urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.00">
      <Duration value="900"/>
      <CreationDate value="2026-12-26T18:00:00+08:00"/>
      <Device manufacturer="Sony" modelName="ILCE-ZV-E10"/>
      <VideoFormat>
        <VideoFrame videoCodec="AVC_3840_2160_HP@L51" captureFps="29.97p"/>
        <VideoLayout pixel="3840" numOfVerticalLine="2160"/>
      </VideoFormat>
      <LtcChangeTable tcFps="30">
        <LtcChange frameCount="0" value="01000000" status="increment"/>
      </LtcChangeTable>
      <AcquisitionRecord>
        <Group name="CameraUnitMetadataSet">
          <Item name="CaptureGammaEquation" value="s-log2"/>
        </Group>
      </AcquisitionRecord>
    </NonRealTimeMeta>"""
    parsed = parse_sony_sidecar_xml(sample_xml)
    assert parsed["source_format"] == "sony_nrt_xml"
    assert parsed["device"]["modelName"] == "ILCE-ZV-E10"
    assert parsed["duration_frames"] == 900
    assert parsed["fps"] == "29.97p"
    assert parsed["acquisition"]["CaptureGammaEquation"] == "s-log2"

    parsed_json = parse_sony_sidecar_xml('{"camera": "ZV-E10", "fps": 30}')
    assert parsed_json["source_format"] == "json_sidecar"
    assert parsed_json["metadata"]["fps"] == 30


def test_sd_pack_sync_manifest_simulator_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack_dir = tmp_path / "sd_stage"
    res = build_sd_pack(pack_dir, script_text="第一段测试脚本。\n---\n第二段测试脚本。")
    assert res.look_count == 20
    assert res.prompter_slides == 2
    assert res.safezone_count == len(ASPECT_PRESETS)
    assert (pack_dir / "ZPLOOK" / "CREATOR_PRO_20.zplook").exists()
    assert (pack_dir / "PROMPTER" / "vlog_01.srt").exists()
    assert (pack_dir / "PROMPTER" / "vlog_01.edl").exists()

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

    # Web Studio v3 HTML sanity
    page = build_studio_html()
    assert "ZVE10-CreatorOS Visual Studio v3" in page
    assert "Natural Medium-Format" in page
    assert "Print 2383 Cinema" in page
    assert "/api/color-lab" in page
    assert "/api/inspect/builtin-zplook" in page

    # CLI demo + scenes + inspect end-to-end
    cli_out = tmp_path / "cli_demo"
    assert main(["demo", "-o", str(cli_out)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["looks"] == 20

    assert main(["scenes"]) == 0
    scenes_out = json.loads(capsys.readouterr().out)
    assert len(scenes_out) == len(CREATOR_SCENE_WIZARDS) == 6

    assert main(["inspect", str(cli_out / "ZPLOOK" / "CREATOR_PRO_20.zplook")]) == 0
    insp_out = json.loads(capsys.readouterr().out)
    assert insp_out["file_crc32_ok"] is True and insp_out["look_count"] == 20


def test_exposure_lab_zebra_parade_batch_qc_and_pp_guide(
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

    # Zebra overlays (95%+ highlights & 52-62 IRE skin band) + RGB Parade PNG
    z_hi = render_zebra_overlay(img, threshold_ire=95.0, skin_band=False)
    assert z_hi.size == img.size
    assert z_hi.getpixel((0, 0)) != (255, 255, 255)  # Diagonal highlight stripe applied
    z_skin = render_zebra_overlay(img, threshold_ire=95.0, skin_band=True)
    assert z_skin.size == img.size

    parade_png = render_rgb_parade_png(graded)
    assert parade_png[:8] == b"\x89PNG\r\n\x1a\n"

    rep_orig = analyze_exposure(img)
    assert rep_orig.clipped_highlight_pct >= 20.0
    assert rep_orig.recommended_ev_delta < 0.0

    # Roll-off look must reduce clipped highlight pixels!
    png_bytes, _, rep_graded = render_grade_comparison_png(img, looks["gr_pos_rolloff"])
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    assert rep_graded.clipped_highlight_pct < rep_orig.clipped_highlight_pct

    # Batch QC contact sheet + CLI grade / qc-batch / pp-guide commands
    src_img = tmp_path / "sample.png"
    src_img2 = tmp_path / "sample2.png"
    img.save(src_img)
    graded.save(src_img2)

    qc_sheet, qc_items = build_batch_qc_report([src_img, src_img2], looks["portra_400_skin"])
    assert qc_sheet[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(qc_items) == 2

    out_cmp = tmp_path / "cmp.png"
    assert main(["grade", str(src_img), "--look", "slog2_rec709_pro", "-o", str(out_cmp)]) == 0
    g_out = json.loads(capsys.readouterr().out)
    assert g_out["ok"] is True and out_cmp.exists()

    out_qc = tmp_path / "batch_qc.png"
    assert main(["qc-batch", str(src_img), str(src_img2), "-o", str(out_qc)]) == 0
    qc_out = json.loads(capsys.readouterr().out)
    assert qc_out["ok"] is True and qc_out["count"] == 2 and out_qc.exists()

    assert main(["pp-guide"]) == 0
    pp_out = json.loads(capsys.readouterr().out)
    assert any(p["profile_id"] == "pp7_slog2" for p in pp_out)


def test_visual_studio_v3_http_api_roundtrip() -> None:
    srv = HTTPServer(("127.0.0.1", 0), StudioHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # GET endpoints
        with urllib.request.urlopen(f"{base}/api/scenes") as r:
            assert len(json.loads(r.read())) == 6
        with urllib.request.urlopen(f"{base}/api/looks") as r:
            assert len(json.loads(r.read())) == 20
        with urllib.request.urlopen(f"{base}/api/inspect/builtin-zplook") as r:
            insp = json.loads(r.read())
            assert insp["file_crc32_ok"] is True and insp["look_count"] == 20
        with urllib.request.urlopen(f"{base}/api/sidecar/sample") as r:
            sc = json.loads(r.read())
            assert sc["device"]["modelName"] == "ILCE-ZV-E10"

        # POST /api/color-lab (custom sliders + zebra mode)
        req = urllib.request.Request(
            f"{base}/api/color-lab",
            data=json.dumps(
                {
                    "sample": "portrait",
                    "mode": "zebra_hi",
                    "custom": {"name": "Test Custom", "contrast": 0.2, "highlight_rolloff": 0.5},
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req) as r:
            cl = json.loads(r.read())
            assert cl["orig_png_b64"] and cl["view_png_b64"] and cl["parade_png_b64"]
            assert "Zebra" in cl["view_label"]

        # POST /api/pose-preview + /api/download/prompter-srt + /api/download/prompter-edl
        req_pose = urllib.request.Request(
            f"{base}/api/pose-preview",
            data=json.dumps({"sample": "portrait", "overlay_preset": "9x16_douyin"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_pose) as r:
            assert r.read()[:8] == b"\x89PNG\r\n\x1a\n"

        req_srt = urllib.request.Request(
            f"{base}/api/download/prompter-srt",
            data=json.dumps({"text": "第一句\n---\n第二句"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_srt) as r:
            assert "00:00:00,000 -->" in r.read().decode("utf-8")

        req_edl = urllib.request.Request(
            f"{base}/api/download/prompter-edl",
            data=json.dumps({"text": "第一句\n---\n第二句"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_edl) as r:
            assert "SLIDE_01" in r.read().decode("utf-8")
    finally:
        srv.shutdown()
        srv.server_close()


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


def test_easy_mode_assistant_doctor_cheatcard_zip_and_media_organizer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert len(EASY_GOALS) == 5

    # Photo Doctor: bright overexposed frame triggers highlight-safe top 3 looks
    bright = Image.new("RGB", (180, 120), (252, 252, 252))
    diag = diagnose_and_recommend_photo(bright)
    assert 45 <= diag["score"] <= 99
    assert len(diag["recommendations"]) == 3
    assert diag["recommendations"][0]["look_id"] == "gr_pos_rolloff"
    assert diag["original_jpg_b64"]

    # Phone cheat card PNG
    card_png = render_camera_cheatcard_png("talking_head")
    assert card_png[:8] == b"\x89PNG\r\n\x1a\n"

    # 1-click complete SD ZIP archive
    zbytes = build_sd_pack_zip_bytes(goal_id="street_film")
    with zipfile.ZipFile(BytesIO(zbytes)) as zf:
        names = set(zf.namelist())
        assert "ZPLOOK/CREATOR_PRO_20.zplook" in names
        assert "ZPPOSE/PROMPTER.zppose" in names
        assert "PROMPTER/vlog_01.srt" in names
        assert "00_使用说明与机身抄作业卡.txt" in names
        assert "00_手机抄作业卡_street_film.png" in names

    # Read-only Sony SD Media Organizer (DCIM + PRIVATE/M4ROOT/CLIP + paired M01.XML)
    fake_sd = tmp_path / "SONY_SD"
    (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
    (fake_sd / "PRIVATE" / "M4ROOT" / "CLIP").mkdir(parents=True)
    jpg_src = fake_sd / "DCIM" / "100MSDCF" / "DSC00001.JPG"
    arw_src = fake_sd / "DCIM" / "100MSDCF" / "DSC00001.ARW"
    mp4_src = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0001.MP4"
    xml_src = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0001M01.XML"
    jpg_src.write_bytes(b"fake-jpg-bytes")
    arw_src.write_bytes(b"fake-arw-bytes")
    mp4_src.write_bytes(b"fake-mp4-bytes")
    xml_src.write_text(
        '<?xml version="1.0"?><NonRealTimeMeta><CreationDate value="2026-12-26T15:00:00+08:00"/>'
        '<Duration value="600"/><VideoFormat><VideoFrame videoCodec="AVC_4K" captureFps="29.97p"/>'
        "</VideoFormat></NonRealTimeMeta>",
        encoding="utf-8",
    )

    scanned = scan_sony_sd_media(fake_sd)
    assert scanned["total_files"] == 3
    assert scanned["videos"] == 1 and scanned["photos_jpg"] == 1 and scanned["photos_raw"] == 1
    assert "2026-12-26" in scanned["dates"]

    dest_dir = tmp_path / "organized"
    dry = organize_sony_sd_media(fake_sd, dest_dir, dry_run=True)
    assert dry["dry_run"] is True and dry["planned_count"] == 3 and not dest_dir.exists()

    applied = organize_sony_sd_media(fake_sd, dest_dir, dry_run=False)
    assert applied["copied_count"] == 3 and applied["skipped_existing_count"] == 0
    assert (dest_dir / "2026-12-26" / "视频_MP4" / "C0001.MP4").read_bytes() == b"fake-mp4-bytes"
    assert (dest_dir / "2026-12-26" / "视频_MP4" / "C0001M01.XML").exists()
    # Originals on SD card MUST remain untouched!
    assert jpg_src.exists() and arw_src.exists() and mp4_src.exists() and xml_src.exists()

    # Re-running skips already-copied identical files cleanly
    rerun = organize_sony_sd_media(fake_sd, dest_dir, dry_run=False)
    assert rerun["copied_count"] == 0 and rerun["skipped_existing_count"] == 3

    # CLI cheatcard + zip-pack + organize
    cc_out = tmp_path / "cc.png"
    assert main(["cheatcard", "--goal", "night_portrait", "-o", str(cc_out)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True and cc_out.exists()

    zp_out = tmp_path / "pack.zip"
    assert main(["zip-pack", "--goal", "talking_head", "-o", str(zp_out)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True and zp_out.exists()

    assert main(["organize", str(fake_sd), str(tmp_path / "org2")]) == 0
    assert json.loads(capsys.readouterr().out)["dry_run"] is True


def test_easy_mode_http_api_endpoints() -> None:
    srv = HTTPServer(("127.0.0.1", 0), StudioHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/api/easy/goals") as r:
            assert len(json.loads(r.read())) == 5
        with urllib.request.urlopen(f"{base}/api/easy/status") as r:
            st = json.loads(r.read())
            assert st["level"] in {"ready", "usb_only", "offline"}
        with urllib.request.urlopen(f"{base}/api/easy/cheatcard.png?goal=talking_head") as r:
            assert r.read()[:8] == b"\x89PNG\r\n\x1a\n"

        req_doc = urllib.request.Request(
            f"{base}/api/easy/photo-doctor",
            data=json.dumps({"sample": "portrait"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_doc) as r:
            doc = json.loads(r.read())
            assert len(doc["recommendations"]) == 3 and doc["score"] >= 45

        req_jpg = urllib.request.Request(
            f"{base}/api/easy/export-graded-jpg",
            data=json.dumps({"sample": "portrait", "look_id": "portra_400_skin"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_jpg) as r:
            assert r.read()[:2] == b"\xff\xd8"  # Valid JPEG header

        req_zip = urllib.request.Request(
            f"{base}/api/easy/download-zip",
            data=json.dumps({"goal_id": "talking_head", "script": "Hello ZV-E10"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_zip) as r:
            assert r.read()[:2] == b"PK"  # Valid ZIP archive
    finally:
        srv.shutdown()
        srv.server_close()

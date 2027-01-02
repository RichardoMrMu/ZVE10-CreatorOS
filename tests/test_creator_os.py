"""Comprehensive unit, binary-compatibility, post-studio & Visual Studio v3 API tests."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import HTTPServer
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from zve10_creator import (
    ASPECT_PRESETS,
    BATCH_DELETE_RULES,
    CREATOR_SCENE_WIZARDS,
    DOUBLE_EXPOSURE_ASPECTS,
    DOUBLE_EXPOSURE_MODES,
    EASY_GOALS,
    EXIF_FRAME_STYLES,
    PERSONAL_BUTTON_PROFILES,
    SONY_ZVE10_PP_RECIPES,
    OverlayFrame,
    __version__,
    analyze_dual_hud,
    analyze_exposure,
    apply_look_to_image,
    audit_sd_card_health,
    audit_sony_clip_session,
    build_batch_qc_report,
    build_creator_safezone_zppose,
    build_custom_look,
    build_sd_pack,
    build_sd_pack_zip_bytes,
    build_zplook_bundle,
    build_zppose_bundle,
    compile_prompter_zppose,
    compile_timelapse_sequence,
    compose_double_exposure,
    cull_super_burst,
    detect_sony_sd_cards,
    diagnose_and_recommend_photo,
    empty_sd_trash,
    execute_batch_delete,
    export_davinci_csv_markers,
    export_edl_markers,
    export_look_to_cube,
    export_prompter_srt,
    export_prompter_txt,
    fuse_hdr_bracket,
    get_signature_looks,
    inspect_zplook_binary,
    inspect_zppose_binary,
    list_mobile_album_items,
    list_sd_backups,
    list_sd_trash_batches,
    match_reference_photo_to_look,
    organize_sony_sd_media,
    parse_cube_to_look,
    parse_sony_sidecar_xml,
    plan_timelapse_intervalometer,
    read_exif_summary,
    render_burst_cull_sheet_png,
    render_button_map_card_png,
    render_camera_cheatcard_png,
    render_dual_hud_preview_png,
    render_exif_gallery_frame,
    render_false_color_ire,
    render_grade_comparison_png,
    render_lineart_preview_png,
    render_rgb_parade_png,
    render_zebra_overlay,
    restore_sd_backup,
    restore_sd_trash_batch,
    rle_decode_2bit,
    rle_encode_2bit,
    safe_resolve_album_file,
    scan_batch_delete_candidates,
    scan_sony_sd_media,
    score_frame_sharpness,
    slice_script,
    stack_focus_bracket,
    stack_mfnr_denoise,
    sync_pack_to_sd,
    verify_directory_manifest,
    verify_sd_backup_integrity,
    verify_zplook_bundle,
    verify_zppose_bundle,
)
from zve10_creator.cli import main
from zve10_creator.formats import ZPPOS_H, ZPPOS_W
from zve10_creator.lut_lab import apply_skin_red_guard, build_tone_curve96
from zve10_creator.safezone import extract_photo_lineart_pixels
from zve10_creator.simulator import quantize_rgba4444_channel, render_lcd_simulation
from zve10_creator.web_studio import (
    CreatorStudioServer,
    StudioHandler,
    build_studio_html,
    create_studio_server,
    probe_existing_studio,
)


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


def _make_checker_image(w: int = 160, h: int = 120, cell: int = 8) -> Image.Image:
    im = Image.new("RGB", (w, h), (40, 44, 52))
    draw = ImageDraw.Draw(im)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                draw.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(215, 220, 230))
    return im


def test_safe_roadmap_v3_burst_mfnr_focus_double_exp_and_dual_hud() -> None:
    assert __version__ == "4.3.0"

    # 1. Super-Burst Smart Culler locks onto the sharp frame over blurred frames
    sharp = _make_checker_image()
    blur_soft = sharp.filter(ImageFilter.GaussianBlur(radius=2.5))
    blur_heavy = sharp.filter(ImageFilter.GaussianBlur(radius=5.0))
    assert score_frame_sharpness(sharp) > score_frame_sharpness(blur_soft)
    report = cull_super_burst([blur_soft, sharp, blur_heavy], labels=["blur1", "hero", "blur2"])
    assert report.hero_index == 1
    assert report.hero_label == "hero"
    assert report.frames[1].is_hero is True
    sheet = render_burst_cull_sheet_png([blur_soft, sharp, blur_heavy], report)
    assert sheet[:8] == b"\x89PNG\r\n\x1a\n"

    # 2. MFNR Multi-Frame Noise Reduction cancels zero-mean high-ISO grain
    clean = Image.new("RGB", (120, 90), (118, 122, 126))
    raw = clean.tobytes()
    noisy_frames: list[Image.Image] = []
    for idx in range(4):
        buf = bytearray(len(raw))
        sign = 1 if idx % 2 == 0 else -1
        for i, v in enumerate(raw):
            delta = (((i * 29 + idx * 53) % 41) - 20) * sign
            buf[i] = max(0, min(255, v + delta))
        noisy_frames.append(Image.frombytes("RGB", clean.size, bytes(buf)))
    stacked, mfnr_meta = stack_mfnr_denoise(noisy_frames)
    assert stacked.size == clean.size
    assert mfnr_meta["frames_stacked"] == 4
    assert mfnr_meta["stacked_noise_var"] < mfnr_meta["single_frame_noise_var"]
    assert mfnr_meta["noise_reduction_pct"] > 50.0

    # 3. Focus Bracketing Fusion combines left-sharp + right-sharp focal planes
    w, h = sharp.size
    mid = w // 2
    flat = Image.new("RGB", (w, h), (120, 120, 120))
    left_sharp = flat.copy()
    left_sharp.paste(sharp.crop((0, 0, mid, h)), (0, 0))
    right_sharp = flat.copy()
    right_sharp.paste(sharp.crop((mid, 0, w, h)), (mid, 0))
    fused, focus_meta = stack_focus_bracket([left_sharp, right_sharp])
    assert focus_meta["frames_fused"] == 2
    assert min(focus_meta["frame_contributions_pct"]) >= 30.0
    assert score_frame_sharpness(fused) > score_frame_sharpness(left_sharp)
    assert score_frame_sharpness(fused) > score_frame_sharpness(right_sharp)

    # 4. Non-Destructive Double Exposure: all 7 blend modes x 4 aspects
    img_a = Image.new("RGB", (300, 200), (80, 120, 180))
    img_b = Image.new("RGB", (300, 200), (200, 110, 70))
    for mode in DOUBLE_EXPOSURE_MODES:
        out_m = compose_double_exposure(img_a, img_b, blend_mode=mode, aspect="3:2", alpha=0.5)
        assert out_m.mode == "RGB"
    for aspect, (aw, ah) in DOUBLE_EXPOSURE_ASPECTS.items():
        out_a = compose_double_exposure(img_a, img_b, blend_mode="screen", aspect=aspect)
        assert abs((out_a.width / out_a.height) - (aw / ah)) < 0.05
    with pytest.raises(ValueError):
        compose_double_exposure(img_a, img_b, blend_mode="unsupported")
    with pytest.raises(ValueError):
        compose_double_exposure(img_a, img_b, aspect="99:1")

    # 5. Simultaneous Dual HUD (32-bin histogram + electronic horizon level)
    hud = analyze_dual_hud(sharp)
    assert len(hud.bins_32) == 32
    assert all(0 <= b <= 100 for b in hud.bins_32)
    hud_png, hud2 = render_dual_hud_preview_png(sharp)
    assert hud_png[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(hud2.bins_32) == 32


def test_safe_roadmap_v3_backup_verifier_and_mobile_sandbox(tmp_path: Path) -> None:
    fake_sd = tmp_path / "SONY_SD"
    (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
    (fake_sd / "PRIVATE" / "M4ROOT" / "CLIP").mkdir(parents=True)
    jpg = fake_sd / "DCIM" / "100MSDCF" / "DSC00101.JPG"
    mp4 = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0010.MP4"
    xml = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0010M01.XML"
    jpg.write_bytes(b"real-jpg-content-12345")
    mp4.write_bytes(b"real-mp4-content-67890")
    xml.write_text(
        '<?xml version="1.0"?><NonRealTimeMeta><CreationDate value="2026-12-27T10:00:00+08:00"/>'
        "</NonRealTimeMeta>",
        encoding="utf-8",
    )

    dest = tmp_path / "backup_dest"
    org = organize_sony_sd_media(fake_sd, dest, dry_run=False)
    assert org["copied_count"] == 2

    # Clean backup passes SHA-256 verification (JPG + MP4 + paired XML = 3 files)
    ok_rep = verify_sd_backup_integrity(fake_sd, dest)
    assert ok_rep.safe_to_format is True
    assert ok_rep.verified_ok == 3
    assert ok_rep.missing_files == ()
    assert ok_rep.mismatched_files == ()
    assert ok_rep.to_dict()["readonly_on_sd"] is True

    # Corrupted backup MUST block formatting
    copied_mp4 = dest / "2026-12-27" / "视频_MP4" / "C0010.MP4"
    copied_mp4.write_bytes(b"corrupted-bytes")
    bad_rep = verify_sd_backup_integrity(fake_sd, dest)
    assert bad_rep.safe_to_format is False
    assert len(bad_rep.mismatched_files) == 1

    # Missing backup file MUST block formatting
    copied_mp4.unlink()
    miss_rep = verify_sd_backup_integrity(fake_sd, dest)
    assert miss_rep.safe_to_format is False
    assert len(miss_rep.missing_files) == 1

    # SD card originals MUST remain untouched
    assert jpg.read_bytes() == b"real-jpg-content-12345"
    assert mp4.read_bytes() == b"real-mp4-content-67890"

    # Mobile album listing & strict path-traversal sandbox
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")
    items = list_mobile_album_items(fake_sd)
    assert len(items) == 2
    resolved = safe_resolve_album_file(fake_sd, items[0]["rel_path"])
    assert resolved.is_file()
    with pytest.raises(ValueError):
        safe_resolve_album_file(fake_sd, "../secret.txt")
    with pytest.raises(ValueError):
        safe_resolve_album_file(fake_sd, "DCIM/../../secret.txt")


def test_safe_roadmap_v3_cli_and_http_api(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Prepare small local test images for CLI commands
    sharp = _make_checker_image(120, 80)
    blur = sharp.filter(ImageFilter.GaussianBlur(radius=3.0))
    f1 = tmp_path / "f1.png"
    f2 = tmp_path / "f2.png"
    sharp.save(f1)
    blur.save(f2)

    sheet_p = tmp_path / "sheet.png"
    assert main(["burst-cull", str(f2), str(f1), "--sheet", str(sheet_p)]) == 0
    bc = json.loads(capsys.readouterr().out)
    assert bc["ok"] is True and bc["hero_index"] == 1 and sheet_p.exists()

    mfnr_p = tmp_path / "mfnr.png"
    assert main(["mfnr", str(f1), str(f2), "-o", str(mfnr_p)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True and mfnr_p.exists()

    focus_p = tmp_path / "focus.png"
    assert main(["focus-stack", str(f1), str(f2), "-o", str(focus_p)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True and focus_p.exists()

    de_p = tmp_path / "de.png"
    assert (
        main(
            [
                "double-exp",
                str(f1),
                str(f2),
                "--mode",
                "overlay",
                "--aspect",
                "1:1",
                "-o",
                str(de_p),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["ok"] is True and de_p.exists()

    hud_p = tmp_path / "hud.png"
    assert main(["dual-hud", str(f1), "-o", str(hud_p)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True and hud_p.exists()

    # Verify-backup CLI
    fake_sd = tmp_path / "sd"
    (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
    (fake_sd / "DCIM" / "100MSDCF" / "DSC0001.JPG").write_bytes(b"abc123")
    bk = tmp_path / "bk"
    organize_sony_sd_media(fake_sd, bk, dry_run=False)
    assert main(["verify-backup", str(fake_sd), str(bk)]) == 0
    assert json.loads(capsys.readouterr().out)["safe_to_format"] is True

    # HTTP v3.0 API + /mobile endpoints + traversal protection
    srv = HTTPServer(("127.0.0.1", 0), StudioHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/mobile") as r:
            mob_html = r.read().decode("utf-8")
            assert "ZVE10 手机直连" in mob_html
        with urllib.request.urlopen(f"{base}/api/mobile/info") as r:
            info = json.loads(r.read())
            assert "/mobile" in info["mobile_url"]
            assert "Sony ZV-E10 II" in info["compatible_models"]

        q_root = urllib.parse.quote(str(fake_sd))
        with urllib.request.urlopen(f"{base}/api/mobile/album?root={q_root}") as r:
            alb = json.loads(r.read())
            assert len(alb["items"]) == 1
            rel_path = alb["items"][0]["rel_path"]

        with urllib.request.urlopen(
            f"{base}/api/mobile/file?root={q_root}&path={urllib.parse.quote(rel_path)}"
        ) as r:
            assert r.read() == b"abc123"

        # Path traversal MUST be rejected with HTTP 400
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/api/mobile/file?root={q_root}&path=../secret.txt")
        assert exc_info.value.code == 400

        for ep, body, key in [
            ("/api/roadmap/burst-cull", {"sample": "portrait"}, "sheet_png_b64"),
            ("/api/roadmap/mfnr", {"sample": "portrait"}, "result_png_b64"),
            ("/api/roadmap/focus-stack", {"sample": "portrait"}, "result_png_b64"),
            (
                "/api/roadmap/double-exposure",
                {"blend_mode": "screen", "aspect": "16:9", "alpha": 0.6},
                "result_png_b64",
            ),
            ("/api/roadmap/dual-hud", {"sample": "portrait"}, "preview_png_b64"),
        ]:
            req = urllib.request.Request(
                f"{base}{ep}",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as r:
                res = json.loads(r.read())
                assert res["ok"] is True and res[key]

        req_vb = urllib.request.Request(
            f"{base}/api/roadmap/verify-backup",
            data=json.dumps({"sd_root": str(fake_sd), "dest_root": str(bk)}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_vb) as r:
            vb = json.loads(r.read())
            assert vb["ok"] is True and vb["safe_to_format"] is True
    finally:
        srv.shutdown()
        srv.server_close()


def test_personal_suite_v4_hdr_timelapse_exif_buttons_clips_and_guardian(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. Exposure-Bracketing HDR Fusion recovers both blown sky and dark shadow
    w, h = 120, 80
    under = Image.new("RGB", (w, h), (15, 15, 15))
    over = Image.new("RGB", (w, h), (252, 252, 252))
    # Top half bright (sky), bottom half dark (shadow)
    mid = Image.new("RGB", (w, h), (10, 10, 10))
    ImageDraw.Draw(mid).rectangle([0, 0, w - 1, h // 2], fill=(252, 252, 252))
    ImageDraw.Draw(under).rectangle([0, 0, w - 1, h // 2], fill=(135, 140, 150))
    ImageDraw.Draw(over).rectangle([0, h // 2, w - 1, h - 1], fill=(125, 130, 135))
    hdr_img, hdr_meta = fuse_hdr_bracket([under, mid, over])
    assert hdr_img.size == (w, h)
    assert hdr_meta["frames_fused"] == 3
    assert hdr_meta["after_highlight_clip_pct"] < hdr_meta["before_highlight_clip_pct"]
    assert hdr_meta["after_shadow_crush_pct"] < hdr_meta["before_shadow_crush_pct"]

    # 2. Timelapse Intervalometer Planner & Rolling-Median Deflicker Compiler
    plan = plan_timelapse_intervalometer(target_video_sec=10, fps=24, shoot_duration_min=20)
    assert plan["total_shots"] == 240 and plan["interval_seconds"] == 5
    assert len(plan["zve10_menu_steps_zh"]) >= 4

    base_lumas = [120, 185, 95, 122, 180, 98, 120, 124]
    flicker_frames = [Image.new("RGB", (80, 60), (v, v, v)) for v in base_lumas]
    gif_out = tmp_path / "tl.gif"
    gif_bytes, tl_meta = compile_timelapse_sequence(flicker_frames, gif_out, fps=10, deflicker=True)
    assert gif_bytes[:6] in (b"GIF87a", b"GIF89a") and gif_out.exists()
    assert tl_meta["flicker_after"] < tl_meta["flicker_before"]
    assert tl_meta["flicker_reduction_pct"] > 30.0

    # 3. EXIF Gallery / Cinema / Polaroid Frame Studio
    sample = _make_checker_image(140, 100)
    exif_info = read_exif_summary(sample)
    assert "SONY" in exif_info["model"]
    for st in EXIF_FRAME_STYLES:
        framed, info = render_exif_gallery_frame(sample, style=st, caption="My ZV-E10 Shot")
        assert framed.width > sample.width and framed.height > sample.height
        assert info["shot_line"]
    with pytest.raises(ValueError):
        render_exif_gallery_frame(sample, style="nonexistent")

    # 4. Personal Button & MR1/MR2/MR3 Profile Cards
    assert len(PERSONAL_BUTTON_PROFILES) == 2
    bcard = render_button_map_card_png("all_round_creator")
    assert bcard[:8] == b"\x89PNG\r\n\x1a\n"

    # 5. Read-Only 4K M01.XML Clip Session Auditor & SD Guardian + Safe Rollback
    fake_sd = tmp_path / "SONY_SD"
    (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
    (fake_sd / "PRIVATE" / "M4ROOT" / "CLIP").mkdir(parents=True)
    precious = fake_sd / "DCIM" / "100MSDCF" / "DSC00099.JPG"
    precious.write_bytes(b"precious-original-photo")
    (fake_sd / "DCIM" / "100MSDCF" / "BROKEN.JPG").write_bytes(b"")  # 0-byte warning trigger
    mp4 = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0020.MP4"
    xml = fake_sd / "PRIVATE" / "M4ROOT" / "CLIP" / "C0020M01.XML"
    mp4.write_bytes(b"mp4-payload-bytes")
    xml.write_text(
        '<?xml version="1.0"?><NonRealTimeMeta><CreationDate value="2026-12-27T12:00:00+08:00"/>'
        '<Duration value="900"/><VideoFormat><VideoFrame videoCodec="AVC_4K" captureFps="29.97p"/>'
        "</VideoFormat></NonRealTimeMeta>",
        encoding="utf-8",
    )

    clip_rep = audit_sony_clip_session(fake_sd)
    assert clip_rep["clip_count"] == 1 and clip_rep["gyro_xml_ready_count"] == 1
    assert "C0020.MP4" in clip_rep["csv_index"]

    # Create a real backup via sync_pack_to_sd then verify guardian + rollback
    (fake_sd / "ZPLOOK").mkdir()
    (fake_sd / "ZPLOOK" / "OLD.zplook").write_bytes(b"original-old-look")
    pack = tmp_path / "pack"
    build_sd_pack(pack, script_text="Test v4 guardian")
    sync_res = sync_pack_to_sd(pack, fake_sd, dry_run=False)
    assert sync_res["ok"] is True

    health = audit_sd_card_health(fake_sd)
    assert health["ok"] is True and health["readonly_on_sd"] is True
    assert len(health["zero_byte_files"]) == 1
    assert len(health["backup_snapshots"]) == 1
    snap_name = list_sd_backups(fake_sd)[0]["backup_name"]

    # Path traversal MUST be rejected on restore
    with pytest.raises(ValueError):
        restore_sd_backup(fake_sd, "../escape", dry_run=False)

    # Dry-run restores nothing; --apply restores OLD.zplook and NEVER touches DCIM
    (fake_sd / "ZPLOOK" / "OLD.zplook").write_bytes(b"overwritten")
    dry_r = restore_sd_backup(fake_sd, snap_name, dry_run=True)
    assert dry_r["dry_run"] is True
    assert (fake_sd / "ZPLOOK" / "OLD.zplook").read_bytes() == b"overwritten"
    app_r = restore_sd_backup(fake_sd, snap_name, dry_run=False)
    assert app_r["dcim_private_untouched"] is True
    assert (fake_sd / "ZPLOOK" / "OLD.zplook").read_bytes() == b"original-old-look"
    assert precious.read_bytes() == b"precious-original-photo"

    # 6. CLI subcommands: hdr-merge, timelapse, film-frame, button-map, clip-audit, guardian
    p1 = tmp_path / "u.png"
    p2 = tmp_path / "o.png"
    under.save(p1)
    over.save(p2)
    assert main(["hdr-merge", str(p1), str(p2), "-o", str(tmp_path / "h.png")]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert main(["timelapse", "--target-sec", "8", "--fps", "24", "--shoot-min", "16"]) == 0
    assert json.loads(capsys.readouterr().out)["total_shots"] == 192
    assert main(["timelapse", str(p1), str(p2), "-o", str(tmp_path / "cli_tl.gif")]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert (
        main(["film-frame", str(p1), "--style", "cinema_dark", "-o", str(tmp_path / "ff.png")]) == 0
    )
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert (
        main(["button-map", "--profile", "street_photo_fast", "-o", str(tmp_path / "bm.png")]) == 0
    )
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert main(["clip-audit", str(fake_sd), "--csv-out", str(tmp_path / "clips.csv")]) == 0
    assert json.loads(capsys.readouterr().out)["clip_count"] == 1
    assert main(["guardian", str(fake_sd)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    # 7. HTTP v4.0 endpoints roundtrip
    srv = HTTPServer(("127.0.0.1", 0), StudioHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/api/personal/button-profiles") as r:
            assert len(json.loads(r.read())) == 2
        with urllib.request.urlopen(
            f"{base}/api/personal/button-map.png?profile=all_round_creator"
        ) as r:
            assert r.read()[:8] == b"\x89PNG\r\n\x1a\n"

        for ep, body, key in [
            ("/api/personal/hdr-merge", {"sample": "portrait"}, "result_png_b64"),
            (
                "/api/personal/timelapse-plan",
                {"target_video_sec": 10, "fps": 24, "shoot_duration_min": 30},
                "total_shots",
            ),
            ("/api/personal/timelapse-compile", {"sample": "street", "fps": 8}, "gif_b64"),
            (
                "/api/personal/exif-frame",
                {"sample": "portrait", "style": "polaroid_film"},
                "result_png_b64",
            ),
            ("/api/personal/sd-health", {"sd_root": str(fake_sd)}, "health_score"),
            ("/api/personal/clip-audit", {"sd_root": str(fake_sd)}, "clip_count"),
        ]:
            req = urllib.request.Request(
                f"{base}{ep}",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as r:
                res = json.loads(r.read())
                assert res["ok"] is True and res[key] is not None
    finally:
        srv.shutdown()
        srv.server_close()


def test_v41_server_reliability_concurrency_bad_json_port_fallback_and_rollback(
    tmp_path: Path,
) -> None:
    import concurrent.futures
    import socket

    # 1. HTML includes v4.1 download buttons, in-UI rollback controls, and localStorage hooks
    html_doc = build_studio_html()
    for token in (
        "v4.1 稳定自用版",
        "burstDownloadBtn",
        "deDownloadBtn",
        "dualHudDownloadBtn",
        "tlDownloadBtn",
        "exifDownloadBtn",
        "clipCsvDownloadBtn",
        "sdRollbackBar",
        "runSdRestore",
        "savePreShootChecklist",
        "resetPreShootChecklist",
    ):
        assert token in html_doc

    # 2. Multi-threaded server handles concurrent requests + malformed JSON returns clean HTTP 400
    srv, port = create_studio_server("127.0.0.1", 0)
    assert isinstance(srv, CreatorStudioServer)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        assert probe_existing_studio("127.0.0.1", port) is True

        # Concurrent GET requests must all succeed cleanly
        def _fetch_status(_: int) -> int:
            with urllib.request.urlopen(f"{base}/api/easy/status") as resp:
                return resp.status

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            statuses = list(pool.map(_fetch_status, range(12)))
        assert statuses == [200] * 12

        # Malformed JSON & non-object JSON must return clean HTTP 400 JSON (never 500/crash)
        for bad_body in (b"{broken-json", b"[1, 2, 3]"):
            req = urllib.request.Request(
                f"{base}/api/easy/photo-doctor",
                data=bad_body,
                headers={"Content-Type": "application/json"},
            )
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(req)
            assert exc_info.value.code == 400
            err_payload = json.loads(exc_info.value.read().decode("utf-8"))
            assert err_payload["ok"] is False and "invalid_json" in err_payload["error"]

        # HTTP /api/personal/sd-restore roundtrip (dry-run + apply + traversal rejection)
        fake_sd = tmp_path / "SD_V41"
        (fake_sd / "DCIM" / "100MSDCF").mkdir(parents=True)
        (fake_sd / "DCIM" / "100MSDCF" / "DSC00001.JPG").write_bytes(b"keep-me")
        (fake_sd / "ZPLOOK").mkdir()
        (fake_sd / "ZPLOOK" / "OLD.zplook").write_bytes(b"v1-data")
        pack = tmp_path / "pack_v41"
        build_sd_pack(pack, script_text="v41 rollback test")
        sync_pack_to_sd(pack, fake_sd, dry_run=False)
        snap_name = list_sd_backups(fake_sd)[0]["backup_name"]
        (fake_sd / "ZPLOOK" / "OLD.zplook").write_bytes(b"mutated")

        req_dry = urllib.request.Request(
            f"{base}/api/personal/sd-restore",
            data=json.dumps(
                {"sd_root": str(fake_sd), "backup_name": snap_name, "dry_run": True}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_dry) as r:
            res_dry = json.loads(r.read())
            assert res_dry["ok"] is True and res_dry["dry_run"] is True
        assert (fake_sd / "ZPLOOK" / "OLD.zplook").read_bytes() == b"mutated"

        req_app = urllib.request.Request(
            f"{base}/api/personal/sd-restore",
            data=json.dumps(
                {"sd_root": str(fake_sd), "backup_name": snap_name, "dry_run": False}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_app) as r:
            res_app = json.loads(r.read())
            assert res_app["ok"] is True and res_app["dcim_private_untouched"] is True
        assert (fake_sd / "ZPLOOK" / "OLD.zplook").read_bytes() == b"v1-data"
        assert (fake_sd / "DCIM" / "100MSDCF" / "DSC00001.JPG").read_bytes() == b"keep-me"

        # Path traversal on sd-restore MUST return 400
        req_bad = urllib.request.Request(
            f"{base}/api/personal/sd-restore",
            data=json.dumps(
                {"sd_root": str(fake_sd), "backup_name": "../escape", "dry_run": False}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_bad:
            urllib.request.urlopen(req_bad)
        assert exc_bad.value.code == 400
    finally:
        srv.shutdown()
        srv.server_close()

    # 3. Auto port fallback when requested port is occupied by another socket
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    occupied_port = blocker.getsockname()[1]
    fallback_srv = None
    try:
        assert probe_existing_studio("127.0.0.1", occupied_port, timeout=0.2) is False
        fallback_srv, bound_port = create_studio_server(
            "127.0.0.1", occupied_port, max_port_attempts=5
        )
        assert bound_port != occupied_port
        assert occupied_port < bound_port < occupied_port + 5
    finally:
        if fallback_srv is not None:
            fallback_srv.server_close()
        blocker.close()


def test_v42_github_pages_zero_install_web_studio() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    web_html_path = repo_root / "docs" / "index.html"
    pages_wf_path = repo_root / ".github" / "workflows" / "pages.yml"
    assert web_html_path.is_file()
    assert pages_wf_path.is_file()

    html_text = web_html_path.read_text(encoding="utf-8")
    # Verify all 4 tabs, 4 Sony camera profiles, 20 film looks, .cube/.srt/.edl/.zip exporters
    for required in (
        "tab-doctor",
        "tab-cheatcard",
        "tab-prompter",
        "tab-sdpack",
        "Sony ZV-E10",
        "Sony ZV-E10 II",
        "Sony A6700",
        "Sony A7C II",
        "LUT_3D_SIZE",
        "ZPLOOK01",
        "ZPPOS01",
        "MANIFEST.sha256",
        "vlog_subtitles.srt",
        "vlog_markers.edl",
        "ZVE10_SD_Starter_Pack",
    ):
        assert required in html_text
    for lk in get_signature_looks():
        assert lk.look_id in html_text


def test_v43_foolproof_batch_delete_smart_rules_paired_sidecars_trash_undo_and_jail(
    tmp_path: Path,
) -> None:
    assert set(BATCH_DELETE_RULES) == {
        "orphan_raw",
        "zero_or_corrupt",
        "short_ng_clips",
        "bad_quality_photos",
        "backed_up_verified",
    }

    sd = tmp_path / "SONY_SD"
    dcim = sd / "DCIM" / "100MSDCF"
    clip_dir = sd / "PRIVATE" / "M4ROOT" / "CLIP"
    thumb_dir = sd / "PRIVATE" / "M4ROOT" / "THMBNL"
    zplook_dir = sd / "ZPLOOK"
    for d in (dcim, clip_dir, thumb_dir, zplook_dir):
        d.mkdir(parents=True)

    # Protected non-media config file
    keep_look = zplook_dir / "CREATOR_PRO_20.zplook"
    keep_look.write_bytes(b"protected-zplook-payload")

    # 1) Sharp keeper JPG + paired ARW (must NOT be flagged as waste)
    sharp_img = _make_checker_image(160, 120)
    keeper_jpg = dcim / "DSC0001.JPG"
    keeper_arw = dcim / "DSC0001.ARW"
    sharp_img.save(keeper_jpg, quality=95)
    keeper_arw.write_bytes(b"raw-keeper-bytes" * 200)

    # 2) Orphan RAW without sibling JPG -> orphan_raw
    orphan_arw = dcim / "DSC0002.ARW"
    orphan_arw.write_bytes(b"orphan-raw-payload" * 300)

    # 3) Lens-cap black JPG + paired ARW -> bad_quality_photos (and bundles paired ARW!)
    black_jpg = dcim / "DSC0003.JPG"
    black_arw = dcim / "DSC0003.ARW"
    Image.new("RGB", (120, 90), (2, 2, 2)).save(black_jpg, quality=90)
    black_arw.write_bytes(b"black-paired-raw" * 150)

    # 4) Blurry out-of-focus JPG -> bad_quality_photos
    blur_jpg = dcim / "DSC0004.JPG"
    Image.new("RGB", (120, 90), (110, 115, 120)).save(blur_jpg, quality=90)

    # 5) Severely blown white-out JPG -> bad_quality_photos
    blown_jpg = dcim / "DSC0005.JPG"
    Image.new("RGB", (120, 90), (254, 254, 254)).save(blown_jpg, quality=90)

    # 6) 0-byte broken JPG -> zero_or_corrupt
    zero_jpg = dcim / "DSC0006.JPG"
    zero_jpg.write_bytes(b"")

    # 7) 30-second good 4K clip + M01.XML + THMBNL (must NOT be flagged)
    good_mp4 = clip_dir / "C0001.MP4"
    good_xml = clip_dir / "C0001M01.XML"
    good_th = thumb_dir / "C0001T01.JPG"
    good_mp4.write_bytes(b"good-4k-video-payload" * 500)
    good_xml.write_text(
        '<?xml version="1.0"?><NonRealTimeMeta><CreationDate value="2027-01-02T10:00:00+08:00"/>'
        '<Duration value="900"/><VideoFormat><VideoFrame captureFps="29.97p"/></VideoFormat>'
        "</NonRealTimeMeta>",
        encoding="utf-8",
    )
    good_th.write_bytes(b"good-thumb")

    # 8) 1.5-second NG short clip + M01.XML + THMBNL -> short_ng_clips (bundles XML + THMBNL!)
    ng_mp4 = clip_dir / "C0002.MP4"
    ng_xml = clip_dir / "C0002M01.XML"
    ng_th = thumb_dir / "C0002T01.JPG"
    ng_mp4.write_bytes(b"ng-short-video-payload" * 200)
    ng_xml.write_text(
        '<?xml version="1.0"?><NonRealTimeMeta><CreationDate value="2027-01-02T10:05:00+08:00"/>'
        '<Duration value="45"/><VideoFormat><VideoFrame captureFps="29.97p"/></VideoFormat>'
        "</NonRealTimeMeta>",
        encoding="utf-8",
    )
    ng_th.write_bytes(b"ng-thumb")

    # 9) Orphan M01.XML without parent MP4 -> zero_or_corrupt
    orphan_xml = clip_dir / "C0099M01.XML"
    orphan_xml.write_text("<NonRealTimeMeta/>", encoding="utf-8")

    # Scan with all 4 intrinsic waste rules
    waste_rules = ["orphan_raw", "short_ng_clips", "bad_quality_photos", "zero_or_corrupt"]
    scan = scan_batch_delete_candidates(sd, rules=waste_rules, min_clip_sec=3.0)
    assert scan["ok"] is True
    assert scan["rule_counts"]["orphan_raw"] == 1
    assert scan["rule_counts"]["short_ng_clips"] == 1
    assert scan["rule_counts"]["bad_quality_photos"] == 3
    assert scan["rule_counts"]["zero_or_corrupt"] == 2
    # Keepers MUST NOT be selected
    assert "DCIM/100MSDCF/DSC0001.JPG" not in scan["planned_files"]
    assert "DCIM/100MSDCF/DSC0001.ARW" not in scan["planned_files"]
    assert "PRIVATE/M4ROOT/CLIP/C0001.MP4" not in scan["planned_files"]
    # Paired sidecars of waste shots MUST be automatically bundled!
    assert "DCIM/100MSDCF/DSC0003.ARW" in scan["planned_files"]
    assert "PRIVATE/M4ROOT/CLIP/C0002M01.XML" in scan["planned_files"]
    assert "PRIVATE/M4ROOT/THMBNL/C0002T01.JPG" in scan["planned_files"]

    # Dry-run MUST leave every file untouched
    dry = execute_batch_delete(sd, rules=waste_rules, mode="trash", dry_run=True)
    assert dry["dry_run"] is True and dry["affected_count"] == 10
    assert orphan_arw.exists() and ng_mp4.exists() and black_arw.exists()

    # Quarantine move to .zve10_trash/<batch_id>/
    quar = execute_batch_delete(sd, rules=waste_rules, mode="trash", dry_run=False)
    assert quar["ok"] is True and quar["dry_run"] is False and quar["batch_id"]
    assert not orphan_arw.exists()
    assert not black_jpg.exists() and not black_arw.exists()
    assert not ng_mp4.exists() and not ng_xml.exists() and not ng_th.exists()
    assert not zero_jpg.exists() and not orphan_xml.exists()
    # Keepers and ZPLOOK remain 100% intact
    assert keeper_jpg.exists() and keeper_arw.exists()
    assert good_mp4.exists() and good_xml.exists() and keep_look.exists()

    # Quarantined items inside .zve10_trash MUST NOT leak into mobile album or clip_audit
    mob_rels = {it["rel_path"] for it in list_mobile_album_items(sd)}
    assert "PRIVATE/M4ROOT/CLIP/C0002.MP4" not in mob_rels
    assert not any(r.startswith(".zve10_trash") for r in mob_rels)
    assert audit_sony_clip_session(sd)["clip_count"] == 1

    # 1-Click Undo restores every single file + paired sidecars back to exact original paths
    t_list = list_sd_trash_batches(sd)
    assert t_list["batch_count"] == 1 and t_list["total_files"] == 10
    rest = restore_sd_trash_batch(sd, "latest")
    assert rest["ok"] is True and rest["restored_count"] == 10
    assert orphan_arw.exists() and black_jpg.exists() and black_arw.exists()
    assert ng_mp4.exists() and ng_xml.exists() and ng_th.exists()
    assert not (sd / ".zve10_trash").exists()

    # Rule 5: backed_up_verified ONLY selects byte-identical SHA-256 verified files
    bk_dir = tmp_path / "PC_BACKUP"
    bk_dir.mkdir()
    (bk_dir / "DSC0001_copy.JPG").write_bytes(keeper_jpg.read_bytes())
    (bk_dir / "DSC0002_tampered.ARW").write_bytes(b"corrupted-not-matching")
    bk_scan = scan_batch_delete_candidates(
        sd,
        rules=["backed_up_verified"],
        backup_dir=bk_dir,
        include_paired_raw=False,
    )
    assert bk_scan["planned_files"] == ["DCIM/100MSDCF/DSC0001.JPG"]

    # Move orphan_raw to trash then test empty_sd_trash
    execute_batch_delete(sd, rules=["orphan_raw"], mode="trash", dry_run=False)
    assert not orphan_arw.exists()
    emp_dry = empty_sd_trash(sd, dry_run=True)
    assert emp_dry["purged_files"] == 1 and (sd / ".zve10_trash").exists()
    emp_apply = empty_sd_trash(sd, dry_run=False)
    assert emp_apply["purged_files"] == 1 and not (sd / ".zve10_trash").exists()

    # Permanent delete mode
    perm = execute_batch_delete(
        sd,
        rel_paths=["DCIM/100MSDCF/DSC0006.JPG"],
        mode="permanent",
        dry_run=False,
    )
    assert perm["affected_count"] == 1 and not zero_jpg.exists()

    # Security jail checks: path traversal, outside folders, home directory
    outside = tmp_path / "outside.txt"
    outside.write_text("do-not-touch", encoding="utf-8")
    for bad_rel in ("../outside.txt", "DCIM/../../outside.txt", "ZPLOOK/CREATOR_PRO_20.zplook"):
        with pytest.raises(ValueError):
            execute_batch_delete(sd, rel_paths=[bad_rel], dry_run=False)
    assert outside.exists() and keep_look.exists()

    with pytest.raises(ValueError):
        scan_batch_delete_candidates(Path.home())


def test_v43_batch_delete_cli_http_api_and_web_studio_tab5(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sd = tmp_path / "SD_CLI"
    dcim = sd / "DCIM" / "100MSDCF"
    dcim.mkdir(parents=True)
    orphan = dcim / "DSC0900.ARW"
    orphan.write_bytes(b"orphan-raw-cli" * 100)
    keeper = dcim / "DSC0901.JPG"
    _make_checker_image(120, 80).save(keeper, quality=92)

    # 1. CLI scan, dry-run, apply trash, list-trash, undo, permanent
    assert main(["batch-delete", str(sd), "--rule", "orphan_raw", "--scan-only"]) == 0
    s_out = json.loads(capsys.readouterr().out)
    assert s_out["selected_total_files"] == 1

    assert main(["batch-delete", str(sd), "--rule", "orphan_raw"]) == 0
    d_out = json.loads(capsys.readouterr().out)
    assert d_out["dry_run"] is True and orphan.exists()

    assert main(["batch-delete", str(sd), "--rule", "orphan_raw", "--apply"]) == 0
    a_out = json.loads(capsys.readouterr().out)
    assert a_out["dry_run"] is False and not orphan.exists()

    assert main(["batch-delete", str(sd), "--list-trash"]) == 0
    lt_out = json.loads(capsys.readouterr().out)
    assert lt_out["batch_count"] == 1

    assert main(["batch-delete", str(sd), "--undo"]) == 0
    u_out = json.loads(capsys.readouterr().out)
    assert u_out["restored_count"] == 1 and orphan.exists()

    assert main(["batch-delete", str(sd), "--rule", "orphan_raw", "--apply"]) == 0
    capsys.readouterr()
    assert main(["batch-delete", str(sd), "--empty-trash", "--apply"]) == 0
    et_out = json.loads(capsys.readouterr().out)
    assert et_out["purged_files"] == 1 and not orphan.exists()

    # 2. HTTP API roundtrip + Desktop Easy Mode & /mobile UI assertions
    orphan.write_bytes(b"orphan-http-test" * 80)
    html_doc = build_studio_html()
    for token in (
        "bdSdDrive",
        "runBatchScan",
        "runBatchExecute",
        "runBatchRestore",
        "runEmptySdTrash",
    ):
        assert token in html_doc

    srv, port = create_studio_server("127.0.0.1", 0)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/mobile") as r:
            mob_html = r.read().decode("utf-8")
            assert "mobBatchToggleBtn" in mob_html and "mobUndoTrash" in mob_html

        def _post(ep: str, body: dict) -> dict:
            req = urllib.request.Request(
                f"{base}{ep}",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read())

        sc_res = _post(
            "/api/personal/batch-delete/scan",
            {"sd_root": str(sd), "rules": ["orphan_raw"]},
        )
        assert sc_res["ok"] is True and sc_res["selected_total_files"] == 1

        ex_res = _post(
            "/api/personal/batch-delete/execute",
            {"sd_root": str(sd), "rules": ["orphan_raw"], "mode": "trash", "dry_run": False},
        )
        assert ex_res["ok"] is True and not orphan.exists()

        tr_res = _post("/api/personal/batch-delete/trash", {"sd_root": str(sd)})
        assert tr_res["ok"] is True and tr_res["batch_count"] == 1

        un_res = _post(
            "/api/personal/batch-delete/restore",
            {"sd_root": str(sd), "batch_id": "latest", "dry_run": False},
        )
        assert un_res["ok"] is True and orphan.exists()

        # Path traversal over HTTP MUST return 400
        bad_req = urllib.request.Request(
            f"{base}/api/personal/batch-delete/execute",
            data=json.dumps(
                {"sd_root": str(sd), "rel_paths": ["../escape.txt"], "dry_run": False}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_bad:
            urllib.request.urlopen(bad_req)
        assert exc_bad.value.code == 400
        assert keeper.exists()
    finally:
        srv.shutdown()
        srv.server_close()

    # 3. GitHub Pages Live Web Studio (docs/index.html) Tab 5 verification
    repo_root = Path(__file__).resolve().parents[1]
    web_html = (repo_root / "docs" / "index.html").read_text(encoding="utf-8")
    for req_tok in (
        "v4.3 Live Web",
        "tab-batchclean",
        ".zve10_trash",
        "showDirectoryPicker",
        "bcLoadSimulatedSdDemo",
        "bcUndoRestore",
        "ZVE10_Clean_Keepers.zip",
    ):
        assert req_tok in web_html

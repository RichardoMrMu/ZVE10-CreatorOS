"""Unified CLI for ZVE10-CreatorOS v4.0 (All-in-One Foolproof Personal Suite & Pro Studio)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .batch_cleaner import (
    BATCH_DELETE_RULES,
    empty_sd_trash,
    execute_batch_delete,
    list_sd_trash_batches,
    restore_sd_trash_batch,
    scan_batch_delete_candidates,
)
from .easy_assistant import (
    build_sd_pack_zip_bytes,
    organize_sony_sd_media,
    render_camera_cheatcard_png,
)
from .exposure_lab import (
    CREATOR_SCENE_WIZARDS,
    SONY_ZVE10_PP_RECIPES,
    build_batch_qc_report,
    render_grade_comparison_png,
)
from .formats import verify_zplook_bundle, verify_zppose_bundle
from .lut_lab import export_look_to_cube, export_signature_zplook, get_signature_looks
from .personal_suite import (
    EXIF_FRAME_STYLES,
    audit_sd_card_health,
    audit_sony_clip_session,
    compile_timelapse_sequence,
    fuse_hdr_bracket,
    plan_timelapse_intervalometer,
    render_button_map_card_png,
    render_exif_gallery_frame,
    restore_sd_backup,
)
from .post_studio import (
    export_davinci_csv_markers,
    export_edl_markers,
    inspect_zplook_binary,
    inspect_zppose_binary,
    parse_sony_sidecar_xml,
)
from .prompter import (
    compile_prompter_zppose,
    export_prompter_srt,
    export_prompter_txt,
    slice_script,
)
from .safe_roadmap import (
    DOUBLE_EXPOSURE_ASPECTS,
    DOUBLE_EXPOSURE_MODES,
    compose_double_exposure,
    cull_super_burst,
    render_burst_cull_sheet_png,
    render_dual_hud_preview_png,
    stack_focus_bracket,
    stack_mfnr_denoise,
    verify_sd_backup_integrity,
)
from .safezone import build_creator_safezone_zppose
from .sd_sync import build_sd_pack, detect_sony_sd_cards, sync_pack_to_sd
from .simulator import render_lcd_simulation
from .usb_guard import detect_connected_zve10, verify_directory_manifest
from .web_studio import serve_studio

DEMO_SCRIPT = """索尼 ZV-E10 翻转屏直接变身机内提词器，对着镜头读词眼睛不漂移。
---
9:16 抖音小红书安全区直接叠在屏幕上，右侧互动栏与底部字幕区一目了然。
---
左下实时直方图、右下电子水平仪同屏显示，20 款高光安全胶片与 Log 配方一键直出。
"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="zve10-creator",
        description=(
            "ZVE10-CreatorOS v1.0: Flip-Screen Teleprompter, 9:16 Safe Zones, "
            "20 Highlight-Safe Film/Log Looks, False-Color IRE & Visual Studio v3."
        ),
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    doc_p = sub.add_parser("doctor", help="Read-only USB check for connected Sony ZV-E10.")
    doc_p.add_argument("--json", action="store_true", dest="as_json")

    demo_p = sub.add_parser("demo", help="Stage a full Creator SD pack + LCD simulation preview.")
    demo_p.add_argument("-o", "--out", type=str, default="zve10_sd_pack")

    pr_p = sub.add_parser(
        "prompter",
        help="Compile a script file into PROMPTER.txt + .srt + .edl + .zppose deck.",
    )
    pr_p.add_argument("script_file", type=str)
    pr_p.add_argument("-o", "--out-dir", type=str, default="prompter_out")
    pr_p.add_argument("--wpm", type=int, default=210)
    pr_p.add_argument("--no-safezone", action="store_true")

    sz_p = sub.add_parser("safezone", help="Export 9:16 Douyin/XHS + cinema aspect .zppose bundle.")
    sz_p.add_argument("-o", "--out", type=str, default="SAFEZONES.zppose")

    lut_p = sub.add_parser(
        "lut", help="Export 20 Highlight-Safe film/Log looks to .zplook (+ optional .cube)."
    )
    lut_p.add_argument("-o", "--out", type=str, default="CREATOR_PRO_20.zplook")
    lut_p.add_argument("--cube-dir", type=str, default=None)

    sync_p = sub.add_parser(
        "sync", help="Build full verified SD-card folder tree with SHA256 manifest."
    )
    sync_p.add_argument("-o", "--out", type=str, required=True)
    sync_p.add_argument("--script", type=str, default=None)

    web_p = sub.add_parser("web", help="Launch local Foolproof Easy Mode & Visual Studio v4.")
    web_p.add_argument("--host", type=str, default="127.0.0.1")
    web_p.add_argument("--port", type=int, default=8765)
    web_p.add_argument("--open", action="store_true", help="Automatically open browser tab.")

    easy_p = sub.add_parser(
        "easy", help="One-command launch of Foolproof Easy Mode in your browser."
    )
    easy_p.add_argument("--host", type=str, default="127.0.0.1")
    easy_p.add_argument("--port", type=int, default=8765)

    cc_p = sub.add_parser(
        "cheatcard", help="Render a phone-sized Sony ZV-E10 Chinese menu cheat card PNG."
    )
    cc_p.add_argument(
        "--goal",
        type=str,
        default="talking_head",
        choices=["talking_head", "street_film", "night_portrait", "product_unbox", "cinema_log"],
    )
    cc_p.add_argument("-o", "--out", type=str, default="ZVE10_cheatcard.png")

    zp_p = sub.add_parser(
        "zip-pack", help="Export a 1-click ready-to-unzip SD starter pack ZIP archive."
    )
    zp_p.add_argument("--goal", type=str, default="talking_head")
    zp_p.add_argument("-o", "--out", type=str, default="ZVE10_CreatorOS_SD.zip")

    org_p = sub.add_parser(
        "organize",
        help="Read-only Sony SD card media organizer (DCIM + PRIVATE/M4ROOT/CLIP by date).",
    )
    org_p.add_argument("sd_root", type=str)
    org_p.add_argument("dest_root", type=str)
    org_p.add_argument(
        "--apply", action="store_true", help="Copy media to dest_root (never deletes SD originals)."
    )

    grade_p = sub.add_parser(
        "grade", help="Grade a real JPG/PNG frame with a film/Log look + False-Color IRE report."
    )
    grade_p.add_argument("image_path", type=str)
    grade_p.add_argument("--look", type=str, default="gr_pos_rolloff")
    grade_p.add_argument("-o", "--out", type=str, default="grade_comparison.png")

    qc_p = sub.add_parser(
        "qc-batch", help="Batch-grade & audit multiple frames into a QC contact sheet PNG."
    )
    qc_p.add_argument("images", nargs="+", help="Input JPG/PNG image paths.")
    qc_p.add_argument("--look", type=str, default="portra_400_skin")
    qc_p.add_argument("-o", "--out", type=str, default="qc_contact_sheet.png")

    insp_p = sub.add_parser(
        "inspect", help="Binary X-Ray inspector for .zplook, .zppose, or Sony M01.XML sidecars."
    )
    insp_p.add_argument("file_path", type=str)

    sub.add_parser("scenes", help="Print 6 ZV-E10 ready-to-shoot creator scene recipes.")
    sub.add_parser("pp-guide", help="Print Sony ZV-E10 PP7/PP8/PP10 exposure cheat sheets.")
    sub.add_parser("sd-detect", help="Read-only scan for mounted Sony SD cards.")

    sdi_p = sub.add_parser(
        "sd-install", help="Safely sync a verified pack to a mounted SD card (dry-run by default)."
    )
    sdi_p.add_argument("pack_dir", type=str)
    sdi_p.add_argument("sd_root", type=str)
    sdi_p.add_argument("--apply", action="store_true", help="Actually copy files with auto-backup.")

    bc_p = sub.add_parser(
        "burst-cull", help="Super-Burst smart sharpness/exposure culler & hero contact sheet."
    )
    bc_p.add_argument("images", nargs="+", help="Burst photo paths.")
    bc_p.add_argument(
        "-o", "--out", "--sheet", dest="out", type=str, default="burst_cull_sheet.png"
    )

    mfnr_p = sub.add_parser(
        "mfnr", help="Safe zero-brick Multi-Frame Noise Reduction (MFNR) burst stacker."
    )
    mfnr_p.add_argument("images", nargs="+", help="2-8 burst photo paths.")
    mfnr_p.add_argument("-o", "--out", type=str, default="mfnr_denoised.jpg")

    fs_p = sub.add_parser(
        "focus-stack", help="Safe non-destructive Focus Bracketing depth-fusion stacker."
    )
    fs_p.add_argument("images", nargs="+", help="2-8 focus-bracketed photo paths.")
    fs_p.add_argument("-o", "--out", type=str, default="focus_stacked.jpg")

    de_p = sub.add_parser(
        "double-exp", help="Non-destructive 7-blend x 4-aspect Double Exposure composer."
    )
    de_p.add_argument("image_a", type=str)
    de_p.add_argument("image_b", type=str)
    de_p.add_argument("--mode", type=str, default="screen", choices=list(DOUBLE_EXPOSURE_MODES))
    de_p.add_argument("--aspect", type=str, default="3:2", choices=list(DOUBLE_EXPOSURE_ASPECTS))
    de_p.add_argument("--alpha", type=float, default=0.55)
    de_p.add_argument("-o", "--out", type=str, default="double_exposure.jpg")

    dh_p = sub.add_parser(
        "dual-hud", help="Simultaneous Live Histogram + Electronic Horizon Level HUD analyzer."
    )
    dh_p.add_argument("image_path", type=str)
    dh_p.add_argument("-o", "--out", type=str, default="dual_hud_preview.png")

    vb_p = sub.add_parser(
        "verify-backup",
        help="Read-only SHA-256 backup verifier before formatting a Sony SD card.",
    )
    vb_p.add_argument("sd_root", type=str)
    vb_p.add_argument("dest_root", type=str)

    mob_p = sub.add_parser(
        "mobile",
        help="Launch LAN Mobile Touch Companion & Direct Album Saver (binds 0.0.0.0).",
    )
    mob_p.add_argument("--port", type=int, default=8765)

    hdr_p = sub.add_parser(
        "hdr-merge", help="Safe non-destructive Exposure-Bracketing HDR fusion (-2/0/+2 EV)."
    )
    hdr_p.add_argument("images", nargs="+", help="2-5 exposure-bracketed photo paths.")
    hdr_p.add_argument("-o", "--out", type=str, default="hdr_fused.jpg")

    tl_p = sub.add_parser(
        "timelapse", help="Intervalometer planner or deflickered animated GIF/WebP compiler."
    )
    tl_p.add_argument("images", nargs="*", help="Optional sequence photos to compile.")
    tl_p.add_argument("--fps", type=int, default=12)
    tl_p.add_argument("--target-sec", type=float, default=10.0)
    tl_p.add_argument("--shoot-min", type=float, default=30.0)
    tl_p.add_argument("--no-deflicker", action="store_true")
    tl_p.add_argument("-o", "--out", type=str, default="timelapse.gif")

    ff_p = sub.add_parser(
        "film-frame", help="Non-destructive EXIF gallery/cinema/polaroid photo border renderer."
    )
    ff_p.add_argument("image_path", type=str)
    ff_p.add_argument("--style", type=str, default="gallery_white", choices=list(EXIF_FRAME_STYLES))
    ff_p.add_argument("--caption", type=str, default="")
    ff_p.add_argument("-o", "--out", type=str, default="framed_photo.jpg")

    bm_p = sub.add_parser(
        "button-map", help="Export Sony ZV-E10 Custom Button & MR1/MR2/MR3 setup card PNG."
    )
    bm_p.add_argument("--profile", type=str, default="all_round_creator")
    bm_p.add_argument("-o", "--out", type=str, default="ZVE10_button_map.png")

    ca_p = sub.add_parser(
        "clip-audit", help="Read-only Sony 4K M01.XML clip session auditor & editing index CSV."
    )
    ca_p.add_argument("sd_root", type=str)
    ca_p.add_argument("--csv-out", type=str, default=None)

    gd_p = sub.add_parser(
        "guardian", help="Personal SD health check, remaining 4K minutes, or safe backup rollback."
    )
    gd_p.add_argument("sd_root", type=str)
    gd_p.add_argument("--restore", type=str, default=None, help="Backup snapshot name to restore.")
    gd_p.add_argument("--apply", action="store_true", help="Apply restore (dry-run by default).")

    bd_p = sub.add_parser(
        "batch-delete",
        help="Foolproof safe batch delete & SD recycle bin (.zve10_trash) with 1-click undo.",
    )
    bd_p.add_argument("sd_root", type=str, help="Sony SD card root path (e.g. G:\\).")
    bd_p.add_argument(
        "--rule",
        dest="rules",
        action="append",
        choices=list(BATCH_DELETE_RULES),
        default=None,
        help="Smart waste filter rule (can be repeated).",
    )
    bd_p.add_argument(
        "--min-clip-sec",
        type=float,
        default=3.0,
        help="Max duration (sec) for short_ng_clips rule (default: 3.0).",
    )
    bd_p.add_argument(
        "--min-sharpness",
        type=float,
        default=18.0,
        help="Minimum Laplacian sharpness threshold for bad_quality_photos (default: 18.0).",
    )
    bd_p.add_argument(
        "--backup-dir",
        type=str,
        default=None,
        help="Backup folder for SHA-256 verification under backed_up_verified rule.",
    )
    bd_p.add_argument(
        "--date", dest="dates", action="append", default=None, help="Filter YYYY-MM-DD."
    )
    bd_p.add_argument("--before-date", type=str, default=None, help="Filter on/before YYYY-MM-DD.")
    bd_p.add_argument(
        "--kind",
        dest="kinds",
        action="append",
        choices=["photo_jpg", "photo_raw", "video", "sidecar"],
        default=None,
    )
    bd_p.add_argument(
        "--files",
        nargs="*",
        default=None,
        help="Explicit relative media paths under DCIM/ or PRIVATE/M4ROOT/ to delete.",
    )
    bd_p.add_argument(
        "--no-pair-raw",
        action="store_true",
        help="Do not bundle paired .ARW/.DNG when deleting a .JPG photo.",
    )
    bd_p.add_argument(
        "--no-video-sidecars",
        action="store_true",
        help="Do not bundle paired M01.XML / THMBNL when deleting an .MP4 clip.",
    )
    bd_p.add_argument(
        "--permanent",
        action="store_true",
        help="Delete permanently instead of moving to reversible .zve10_trash recycle bin.",
    )
    bd_p.add_argument("--list-trash", action="store_true", help="List .zve10_trash batches on SD.")
    bd_p.add_argument(
        "--undo",
        nargs="?",
        const="latest",
        default=None,
        help="Undo/restore a .zve10_trash batch (default: latest).",
    )
    bd_p.add_argument(
        "--empty-trash",
        nargs="?",
        const="",
        default=None,
        help="Permanently purge .zve10_trash (all batches, or pass a specific batch_id).",
    )
    bd_p.add_argument(
        "--scan-only",
        action="store_true",
        help="Return full scanned candidate list & rule counts without modifying files.",
    )
    bd_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Force dry-run preview (default when --apply is omitted).",
    )
    bd_p.add_argument(
        "--apply",
        action="store_true",
        help="Execute batch delete or empty-trash (default is safe dry-run preview).",
    )

    args = parser.parse_args(argv)

    if args.cmd == "doctor":
        rep = detect_connected_zve10()
        if args.as_json:
            print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(f"OS: {rep.os_name} | Detected Sony USB devices: {len(rep.detected_devices)}")
            for dev in rep.detected_devices:
                print(
                    f"  - {dev.friendly_name} [{dev.device_class}] PID={dev.pid} "
                    f"status={dev.status} libusbk={dev.libusbk_ready} ({dev.mode_description})"
                )
            for note in rep.safety_notes:
                print(f"  * {note}")
        return 0

    if args.cmd == "prompter":
        text = Path(args.script_file).read_text(encoding="utf-8")
        plan = slice_script(text, title=Path(args.script_file).stem, wpm=args.wpm)
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "vlog_script.txt").write_text(export_prompter_txt(plan), encoding="utf-8")
        (out / "subtitles.srt").write_text(export_prompter_srt(plan), encoding="utf-8")
        (out / "markers.edl").write_text(export_edl_markers(plan), encoding="utf-8")
        (out / "markers.csv").write_text(export_davinci_csv_markers(plan), encoding="utf-8")
        raw = compile_prompter_zppose(plan, include_9x16_safezone=not args.no_safezone)
        entries = verify_zppose_bundle(raw)
        (out / "PROMPTER.zppose").write_bytes(raw)
        print(
            json.dumps(
                {
                    "ok": True,
                    "slides": len(entries),
                    "est_seconds": plan.total_seconds,
                    "zppose_bytes": len(raw),
                    "exports": [
                        "vlog_script.txt",
                        "subtitles.srt",
                        "markers.edl",
                        "markers.csv",
                        "PROMPTER.zppose",
                    ],
                    "out_dir": str(out.resolve()),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "safezone":
        raw = build_creator_safezone_zppose()
        entries = verify_zppose_bundle(raw)
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        print(
            f"Exported {len(entries)} safe-zone overlays to {p.resolve()} ({len(raw)} bytes, CRC32 OK)"
        )
        return 0

    if args.cmd == "lut":
        p = export_signature_zplook(args.out)
        looks = verify_zplook_bundle(p.read_bytes())
        if args.cube_dir:
            cdir = Path(args.cube_dir)
            for spec in get_signature_looks():
                export_look_to_cube(spec, cdir / f"{spec.look_id}.cube", size=9)
        print(
            f"Exported {len(looks)} Highlight-Safe looks to {p.resolve()} ({p.stat().st_size} bytes, CRC32 OK)"
        )
        return 0

    if args.cmd in ("demo", "sync"):
        script = (
            Path(args.script).read_text(encoding="utf-8")
            if getattr(args, "script", None)
            else DEMO_SCRIPT
        )
        res = build_sd_pack(args.out, script_text=script)
        ok, errs = verify_directory_manifest(res.output_dir)
        preview = None
        if args.cmd == "demo":
            plan = slice_script(script)
            try:
                preview = str(
                    render_lcd_simulation(
                        res.output_dir / "LCD_PREVIEW_640x480.png",
                        prompter_lines=plan.slides[0].lines,
                        slide_idx=1,
                        total_slides=len(plan.slides),
                        roll_deg=0.4,
                    )
                )
            except RuntimeError:
                preview = None
        print(
            json.dumps(
                {
                    "ok": ok,
                    "errors": errs,
                    "output_dir": str(res.output_dir.resolve()),
                    "looks": res.look_count,
                    "prompter_slides": res.prompter_slides,
                    "safezones": res.safezone_count,
                    "files": res.files_written,
                    "lcd_preview": preview,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if ok else 1

    if args.cmd == "web":
        serve_studio(host=args.host, port=args.port, open_browser=args.open)
        return 0

    if args.cmd == "easy":
        serve_studio(host=args.host, port=args.port, open_browser=True)
        return 0

    if args.cmd == "cheatcard":
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(render_camera_cheatcard_png(args.goal))
        print(json.dumps({"ok": True, "goal": args.goal, "out_png": str(p.resolve())}))
        return 0

    if args.cmd == "zip-pack":
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(build_sd_pack_zip_bytes(goal_id=args.goal))
        print(
            json.dumps(
                {
                    "ok": True,
                    "goal": args.goal,
                    "bytes": p.stat().st_size,
                    "out_zip": str(p.resolve()),
                }
            )
        )
        return 0

    if args.cmd == "organize":
        res_org = organize_sony_sd_media(args.sd_root, args.dest_root, dry_run=not args.apply)
        print(json.dumps(res_org, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "scenes":
        print(
            json.dumps([s.to_dict() for s in CREATOR_SCENE_WIZARDS], ensure_ascii=False, indent=2)
        )
        return 0

    if args.cmd == "pp-guide":
        print(
            json.dumps([p.to_dict() for p in SONY_ZVE10_PP_RECIPES], ensure_ascii=False, indent=2)
        )
        return 0

    if args.cmd == "sd-detect":
        cards = [c.to_dict() for c in detect_sony_sd_cards()]
        print(json.dumps({"sd_cards": cards}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "sd-install":
        res = sync_pack_to_sd(args.pack_dir, args.sd_root, dry_run=not args.apply)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "inspect":
        p = Path(args.file_path)
        raw = p.read_bytes()
        suf = p.suffix.lower()
        if suf == ".zplook" or raw[:8] == b"ZPLOOK01":
            rep_bin = inspect_zplook_binary(raw)
        elif suf == ".zppose" or raw[:8] == b"ZPPOS01\x00":
            rep_bin = inspect_zppose_binary(raw, max_previews=0)
        else:
            rep_bin = parse_sony_sidecar_xml(raw.decode("utf-8", errors="replace"))
        print(json.dumps(rep_bin, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "grade":
        from PIL import Image

        looks = {lk.look_id: lk for lk in get_signature_looks()}
        if args.look not in looks:
            raise SystemExit(f"Unknown look '{args.look}'. Available: {', '.join(looks)}")
        img = Image.open(args.image_path)
        png_bytes, rep_orig, rep_graded = render_grade_comparison_png(img, looks[args.look])
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png_bytes)
        print(
            json.dumps(
                {
                    "ok": True,
                    "out_png": str(out.resolve()),
                    "look": args.look,
                    "original_exposure": rep_orig.to_dict(),
                    "graded_exposure": rep_graded.to_dict(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "qc-batch":
        looks = {lk.look_id: lk for lk in get_signature_looks()}
        if args.look not in looks:
            raise SystemExit(f"Unknown look '{args.look}'. Available: {', '.join(looks)}")
        png_bytes, rows = build_batch_qc_report(args.images, looks[args.look])
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png_bytes)
        print(
            json.dumps(
                {"ok": True, "out_png": str(out.resolve()), "count": len(rows), "shots": rows},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "burst-cull":
        rep = cull_super_burst(args.images)
        sheet = render_burst_cull_sheet_png(args.images, rep)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(sheet)
        print(
            json.dumps(
                {"ok": True, "out_png": str(out.resolve()), **rep.to_dict()},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "mfnr":
        stacked, meta = stack_mfnr_denoise(args.images)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        stacked.save(out, quality=95)
        print(
            json.dumps(
                {"ok": True, "out_image": str(out.resolve()), **meta},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "focus-stack":
        fused, meta = stack_focus_bracket(args.images)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        fused.save(out, quality=95)
        print(
            json.dumps(
                {"ok": True, "out_image": str(out.resolve()), **meta},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "double-exp":
        comp = compose_double_exposure(
            args.image_a,
            args.image_b,
            blend_mode=args.mode,
            aspect=args.aspect,
            alpha=args.alpha,
        )
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        comp.save(out, quality=95)
        print(
            json.dumps(
                {
                    "ok": True,
                    "out_image": str(out.resolve()),
                    "blend_mode": args.mode,
                    "aspect": args.aspect,
                    "alpha": args.alpha,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "dual-hud":
        png_bytes, hud = render_dual_hud_preview_png(args.image_path)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png_bytes)
        print(
            json.dumps(
                {"ok": True, "out_png": str(out.resolve()), **hud.to_dict()},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "verify-backup":
        rep_v = verify_sd_backup_integrity(args.sd_root, args.dest_root)
        print(json.dumps(rep_v.to_dict(), ensure_ascii=False, indent=2))
        return 0 if rep_v.safe_to_format else 2

    if args.cmd == "mobile":
        serve_studio(host="0.0.0.0", port=args.port, open_browser=False)
        return 0

    if args.cmd == "hdr-merge":
        fused, meta = fuse_hdr_bracket(args.images)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        fused.save(out, quality=95)
        print(
            json.dumps(
                {"ok": True, "out_image": str(out.resolve()), **meta},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "timelapse":
        if args.images:
            _, meta = compile_timelapse_sequence(
                args.images,
                args.out,
                fps=args.fps,
                deflicker=not args.no_deflicker,
            )
            print(
                json.dumps(
                    {"ok": True, "out_file": str(Path(args.out).resolve()), **meta},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            plan = plan_timelapse_intervalometer(
                target_video_sec=args.target_sec,
                fps=args.fps,
                shoot_duration_min=args.shoot_min,
            )
            print(json.dumps({"ok": True, **plan}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "film-frame":
        framed, exif_info = render_exif_gallery_frame(
            args.image_path, style=args.style, caption=args.caption
        )
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        framed.save(out, quality=95)
        print(
            json.dumps(
                {
                    "ok": True,
                    "out_image": str(out.resolve()),
                    "style": args.style,
                    "exif": exif_info,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "button-map":
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(render_button_map_card_png(args.profile))
        print(
            json.dumps(
                {"ok": True, "profile": args.profile, "out_png": str(out.resolve())},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "clip-audit":
        rep_c = audit_sony_clip_session(args.sd_root)
        if args.csv_out:
            cp = Path(args.csv_out)
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(rep_c["csv_index"], encoding="utf-8")
            rep_c["csv_path"] = str(cp.resolve())
        print(json.dumps(rep_c, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "guardian":
        if args.restore:
            res_r = restore_sd_backup(args.sd_root, args.restore, dry_run=not args.apply)
            print(json.dumps(res_r, ensure_ascii=False, indent=2))
        else:
            rep_h = audit_sd_card_health(args.sd_root)
            print(json.dumps(rep_h, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "batch-delete":
        if args.list_trash:
            print(json.dumps(list_sd_trash_batches(args.sd_root), ensure_ascii=False, indent=2))
            return 0
        if args.undo is not None:
            res_u = restore_sd_trash_batch(
                args.sd_root,
                args.undo,
                rel_paths=args.files,
                dry_run=bool(args.dry_run and not args.apply),
            )
            print(json.dumps(res_u, ensure_ascii=False, indent=2))
            return 0
        if args.empty_trash is not None:
            bid = args.empty_trash.strip() or None
            res_e = empty_sd_trash(
                args.sd_root,
                batch_id=bid,
                dry_run=bool(args.dry_run or not args.apply),
            )
            print(json.dumps(res_e, ensure_ascii=False, indent=2))
            return 0
        if args.scan_only:
            res_s = scan_batch_delete_candidates(
                args.sd_root,
                rules=args.rules,
                min_clip_sec=args.min_clip_sec,
                min_sharpness=args.min_sharpness,
                backup_dir=args.backup_dir,
                dates=args.dates,
                before_date=args.before_date,
                kinds=args.kinds,
                rel_paths=args.files,
                include_paired_raw=not args.no_pair_raw,
                include_video_sidecars=not args.no_video_sidecars,
            )
            print(json.dumps(res_s, ensure_ascii=False, indent=2))
            return 0
        res_bd = execute_batch_delete(
            args.sd_root,
            rel_paths=args.files,
            rules=args.rules,
            min_clip_sec=args.min_clip_sec,
            min_sharpness=args.min_sharpness,
            backup_dir=args.backup_dir,
            dates=args.dates,
            before_date=args.before_date,
            kinds=args.kinds,
            include_paired_raw=not args.no_pair_raw,
            include_video_sidecars=not args.no_video_sidecars,
            mode="permanent" if args.permanent else "trash",
            dry_run=bool(args.dry_run or not args.apply),
        )
        print(json.dumps(res_bd, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())

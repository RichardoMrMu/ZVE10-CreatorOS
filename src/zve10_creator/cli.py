"""Unified CLI for ZVE10-CreatorOS v3.0 (Zero-Brick Safe Roadmap & Pro Studio)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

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

    return 0


if __name__ == "__main__":
    sys.exit(main())

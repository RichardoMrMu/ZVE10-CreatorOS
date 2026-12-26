"""Unified CLI for ZVE10-CreatorOS."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .formats import verify_zplook_bundle, verify_zppose_bundle
from .lut_lab import export_look_to_cube, export_signature_zplook, get_signature_looks
from .prompter import compile_prompter_zppose, export_prompter_txt, slice_script
from .safezone import build_creator_safezone_zppose
from .sd_sync import build_sd_pack
from .simulator import render_lcd_simulation
from .usb_guard import detect_connected_zve10, verify_directory_manifest
from .web_studio import serve_studio

DEMO_SCRIPT = """吃灰的一代索尼 ZV-E10 别卖！今天把翻转屏直接变成免费机内提词器。
---
9:16 抖音小红书安全区直接叠在屏幕上，再也不怕点赞栏和字幕挡脸！
---
左下实时直方图、右下电子水平仪同屏显示，12 款防过曝胶片色一键直出。
"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="zve10-creator",
        description="ZVE10-CreatorOS: Flip-Screen Teleprompter, 9:16 Safe Zones, Highlight-Safe Film Lab & USB Doctor.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    doc_p = sub.add_parser("doctor", help="Read-only USB check for connected Sony ZV-E10.")
    doc_p.add_argument("--json", action="store_true", dest="as_json")

    demo_p = sub.add_parser("demo", help="Stage a full Creator SD pack + LCD simulation preview.")
    demo_p.add_argument("-o", "--out", type=str, default="zve10_sd_pack")

    pr_p = sub.add_parser(
        "prompter", help="Compile a script file into PROMPTER.txt + .zppose deck."
    )
    pr_p.add_argument("script_file", type=str)
    pr_p.add_argument("-o", "--out-dir", type=str, default="prompter_out")
    pr_p.add_argument("--no-safezone", action="store_true")

    sz_p = sub.add_parser("safezone", help="Export 9:16 Douyin/XHS + cinema aspect .zppose bundle.")
    sz_p.add_argument("-o", "--out", type=str, default="SAFEZONES.zppose")

    lut_p = sub.add_parser(
        "lut", help="Export 12 Highlight-Safe film looks to .zplook (+ optional .cube)."
    )
    lut_p.add_argument("-o", "--out", type=str, default="CREATOR_PRO_12.zplook")
    lut_p.add_argument("--cube-dir", type=str, default=None)

    sync_p = sub.add_parser(
        "sync", help="Build full verified SD-card folder tree with SHA256 manifest."
    )
    sync_p.add_argument("-o", "--out", type=str, required=True)
    sync_p.add_argument("--script", type=str, default=None)

    web_p = sub.add_parser("web", help="Launch local zero-dependency interactive Web Studio.")
    web_p.add_argument("--host", type=str, default="127.0.0.1")
    web_p.add_argument("--port", type=int, default=8765)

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
        plan = slice_script(text, title=Path(args.script_file).stem)
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "vlog_script.txt").write_text(export_prompter_txt(plan), encoding="utf-8")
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
        serve_studio(host=args.host, port=args.port)
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())

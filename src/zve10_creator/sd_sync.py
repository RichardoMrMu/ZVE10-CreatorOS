"""One-click SD-card staging builder for ZV-E10 Creator packs with SHA256 manifest."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .formats import verify_zplook_bundle, verify_zppose_bundle
from .lut_lab import export_look_to_cube, export_signature_zplook, get_signature_looks
from .prompter import compile_prompter_zppose, export_prompter_txt, slice_script
from .safezone import build_creator_safezone_zppose
from .usb_guard import sha256_file

DEFAULT_FALSECOLOR_TXT = """# ZVE10-CreatorOS False Color IRE Thresholds (Monitoring Only)
# IRE_MIN IRE_MAX COLOR_HEX LABEL
0   5   #5500AA Clip_Black
5   18  #0044FF Deep_Shadow
38  48  #00AA55 Mid_Grey_18pct
52  62  #FF99CC Skin_Tone_Target
88  96  #FFAA00 Highlight_Warning
96  100 #FF0000 Clip_White
"""

DEFAULT_CREATOR_PRESETS: dict[str, Any] = {
    "schema": "zve10-creator-presets-v1",
    "presets": [
        {
            "id": "vlog_talking_head",
            "label": "Vlog / Talking Head",
            "look_id": "vlog_clean_rec",
            "overlay_bundle": "ZPPOSE/PROMPTER.zppose",
            "prompter_script": "PROMPTER/vlog_01.txt",
            "safezone": "9x16_douyin",
            "dual_level_hist": True,
            "rot180_flip": True,
        },
        {
            "id": "street_film",
            "label": "Street Film Roll-Off",
            "look_id": "gr_pos_rolloff",
            "overlay_bundle": "ZPPOSE/SAFEZONES.zppose",
            "safezone": "3x4_xhs_card",
            "dual_level_hist": True,
            "rot180_flip": False,
        },
        {
            "id": "portrait_skin",
            "label": "Portrait Soft Skin",
            "look_id": "portra_400_skin",
            "overlay_bundle": "ZPPOSE/SAFEZONES.zppose",
            "safezone": "3x4_xhs_card",
            "dual_level_hist": True,
            "rot180_flip": False,
        },
    ],
}


@dataclass
class SdSyncResult:
    output_dir: Path
    files_written: list[str]
    look_count: int
    prompter_slides: int
    safezone_count: int
    manifest_path: Path


def build_sd_pack(
    output_dir: str | Path,
    *,
    script_text: str,
    script_title: str = "Vlog Episode 01",
    include_cube_exports: bool = True,
) -> SdSyncResult:
    """Stage a complete, verified ZV-E10 Creator SD-card folder tree with SHA256 manifest."""
    root = Path(output_dir)
    zplook_dir = root / "ZPLOOK"
    zppose_dir = root / "ZPPOSE"
    prompter_dir = root / "PROMPTER"
    cube_dir = root / "CINE_LUTS"
    for d in (zplook_dir, zppose_dir, prompter_dir):
        d.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []

    # 1. Highlight-safe 12-look .zplook bundle + verification
    zplook_path = export_signature_zplook(zplook_dir / "CREATOR_PRO_12.zplook")
    looks_meta = verify_zplook_bundle(zplook_path.read_bytes())
    written.append(zplook_path)

    if include_cube_exports:
        cube_dir.mkdir(parents=True, exist_ok=True)
        for spec in get_signature_looks()[:3]:
            written.append(export_look_to_cube(spec, cube_dir / f"{spec.look_id}.cube", size=9))

    # 2. Teleprompter script (.txt + binary ZPPOS01 .zppose with 9:16 safe-zone!)
    plan = slice_script(script_text, title=script_title)
    txt_path = prompter_dir / "vlog_01.txt"
    txt_path.write_text(export_prompter_txt(plan), encoding="utf-8")
    written.append(txt_path)

    prompter_zpp = zppose_dir / "PROMPTER.zppose"
    prompter_raw = compile_prompter_zppose(plan, include_9x16_safezone=True)
    prompter_entries = verify_zppose_bundle(prompter_raw)
    prompter_zpp.write_bytes(prompter_raw)
    written.append(prompter_zpp)

    # 3. 9:16 Douyin/XHS + Cinema Aspect Safe-Zones .zppose
    sz_zpp = zppose_dir / "SAFEZONES.zppose"
    sz_raw = build_creator_safezone_zppose()
    sz_entries = verify_zppose_bundle(sz_raw)
    sz_zpp.write_bytes(sz_raw)
    written.append(sz_zpp)

    # 4. FALSECOLOR.TXT + CREATOR_PRESETS.json
    fc_path = root / "FALSECOLOR.TXT"
    fc_path.write_text(DEFAULT_FALSECOLOR_TXT, encoding="utf-8")
    written.append(fc_path)

    presets_path = root / "CREATOR_PRESETS.json"
    presets_path.write_text(
        json.dumps(DEFAULT_CREATOR_PRESETS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    written.append(presets_path)

    # 5. SHA256 integrity manifest
    rel_paths = sorted(p.relative_to(root).as_posix() for p in written)
    manifest_lines = [f"{sha256_file(root / rel)}  {rel}" for rel in rel_paths]
    mf_path = root / "MANIFEST.sha256"
    mf_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    return SdSyncResult(
        output_dir=root,
        files_written=rel_paths,
        look_count=len(looks_meta),
        prompter_slides=len(prompter_entries),
        safezone_count=len(sz_entries),
        manifest_path=mf_path,
    )

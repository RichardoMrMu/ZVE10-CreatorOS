"""One-click SD-card staging builder for ZV-E10 Creator packs with SHA256 manifest."""

from __future__ import annotations

import json
import os
import platform
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .formats import verify_zplook_bundle, verify_zppose_bundle
from .lut_lab import export_look_to_cube, export_signature_zplook, get_signature_looks
from .post_studio import export_edl_markers
from .prompter import (
    compile_prompter_zppose,
    export_prompter_srt,
    export_prompter_txt,
    slice_script,
)
from .safezone import build_creator_safezone_zppose
from .usb_guard import sha256_file, verify_directory_manifest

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

    # 1. Highlight-safe 20-look .zplook bundle + verification
    zplook_path = export_signature_zplook(zplook_dir / "CREATOR_PRO_20.zplook")
    looks_meta = verify_zplook_bundle(zplook_path.read_bytes())
    written.append(zplook_path)

    if include_cube_exports:
        cube_dir.mkdir(parents=True, exist_ok=True)
        for spec in get_signature_looks()[:5]:
            written.append(export_look_to_cube(spec, cube_dir / f"{spec.look_id}.cube", size=9))

    # 2. Teleprompter script (.txt + .srt + .edl + binary ZPPOS01 .zppose with 9:16 safe-zone!)
    plan = slice_script(script_text, title=script_title)
    txt_path = prompter_dir / "vlog_01.txt"
    txt_path.write_text(export_prompter_txt(plan), encoding="utf-8")
    written.append(txt_path)

    srt_path = prompter_dir / "vlog_01.srt"
    srt_path.write_text(export_prompter_srt(plan), encoding="utf-8")
    written.append(srt_path)

    edl_path = prompter_dir / "vlog_01.edl"
    edl_path.write_text(export_edl_markers(plan), encoding="utf-8")
    written.append(edl_path)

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


SONY_SD_MARKERS = ("DCIM", "PRIVATE", "AVF_INFO")
SAFE_SYNC_ITEMS = ("ZPLOOK", "ZPPOSE", "PROMPTER", "FALSECOLOR.TXT", "CREATOR_PRESETS.json")


@dataclass(frozen=True)
class DetectedSdCard:
    mount_path: str
    is_sony_formatted: bool
    markers_found: list[str]
    has_existing_zplook: bool
    has_existing_zppose: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_sony_sd_cards(candidate_roots: list[str | Path] | None = None) -> list[DetectedSdCard]:
    """Read-only scan for mounted removable SD cards (highlights Sony DCIM/PRIVATE cards)."""
    roots: list[Path] = []
    if candidate_roots is not None:
        roots = [Path(p) for p in candidate_roots]
    elif platform.system() == "Windows":
        import ctypes

        drive_mask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if drive_mask & (1 << idx):
                letter = chr(ord("A") + idx)
                root_str = f"{letter}:\\"
                # DRIVE_REMOVABLE = 2
                if ctypes.windll.kernel32.GetDriveTypeW(root_str) == 2:
                    roots.append(Path(root_str))
    else:
        for base in (Path("/Volumes"), Path("/media"), Path("/mnt")):
            if base.is_dir():
                for child in sorted(base.iterdir()):
                    if child.is_dir():
                        roots.append(child)

    found: list[DetectedSdCard] = []
    for root in roots:
        if not root.exists():
            continue
        markers = [m for m in SONY_SD_MARKERS if (root / m).exists()]
        found.append(
            DetectedSdCard(
                mount_path=str(root),
                is_sony_formatted=bool(markers),
                markers_found=markers,
                has_existing_zplook=(root / "ZPLOOK").exists(),
                has_existing_zppose=(root / "ZPPOSE").exists(),
            )
        )
    return found


def sync_pack_to_sd(
    pack_dir: str | Path,
    sd_root: str | Path,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Safely copy a SHA256-verified Creator pack onto a mounted SD card with automatic backup.

    Safety guarantees:
      - Verifies pack_dir/MANIFEST.sha256 before touching sd_root;
      - NEVER modifies or deletes DCIM/ or PRIVATE/ user media;
      - Backs up pre-existing ZPLOOK/ZPPOSE/PROMPTER to .zve10_creator_backup/<timestamp>/;
      - Re-verifies SHA256 of every copied file on the destination card.
    """
    src_root = Path(pack_dir).resolve()
    dst_root = Path(sd_root).resolve()
    ok, errs = verify_directory_manifest(src_root)
    if not ok:
        raise ValueError(f"Pack integrity verification failed: {errs}")
    if not dst_root.is_dir():
        raise FileNotFoundError(f"Destination SD root does not exist: {dst_root}")

    planned_files: list[str] = []
    for item in SAFE_SYNC_ITEMS:
        sp = src_root / item
        if sp.is_dir():
            for child in sorted(sp.rglob("*")):
                if child.is_file():
                    planned_files.append(child.relative_to(src_root).as_posix())
        elif sp.is_file():
            planned_files.append(item)

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "sd_root": str(dst_root),
            "planned_files": planned_files,
            "protected_untouched": ["DCIM", "PRIVATE", "AVF_INFO"],
        }

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = dst_root / ".zve10_creator_backup" / ts
    backed_up: list[str] = []
    for item in SAFE_SYNC_ITEMS:
        dp = dst_root / item
        if dp.exists():
            backup_dir.mkdir(parents=True, exist_ok=True)
            target_bk = backup_dir / item
            if dp.is_dir():
                shutil.copytree(dp, target_bk, dirs_exist_ok=True)
            else:
                shutil.copy2(dp, target_bk)
            backed_up.append(item)

    verified: list[str] = []
    for rel in planned_files:
        sp = src_root / rel
        dp = dst_root / rel
        dp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(sp, dp)
        if sha256_file(sp) != sha256_file(dp):
            raise RuntimeError(f"Post-copy SHA256 mismatch for {rel}")
        verified.append(rel)

    if hasattr(os, "sync"):
        os.sync()

    return {
        "ok": True,
        "dry_run": False,
        "sd_root": str(dst_root),
        "copied_and_verified": verified,
        "backup_dir": str(backup_dir) if backed_up else None,
        "backed_up_items": backed_up,
        "protected_untouched": ["DCIM", "PRIVATE", "AVF_INFO"],
    }

"""Foolproof, Safe-by-Default Smart Batch Delete & SD Recycle Bin for ZVE10-CreatorOS v4.3.

Designed for self-use reliability on Sony ZV-E10, ZV-E10 II, A6700 & A7C II SD cards:
  1. Five 1-Click Foolproof Smart Rules:
     - orphan_raw: Orphan .ARW/.DNG files whose sibling .JPG/.JPEG/.HIF was already deleted
     - zero_or_corrupt: 0-byte broken files, unreadable photos, & orphan M01.XML / THMBNL sidecars
     - short_ng_clips: False-trigger / NG video takes shorter than min_clip_sec (default 3.0s)
     - bad_quality_photos: Lens-cap black frames, severely blown white-outs, or blurry shots
     - backed_up_verified: Media already backed up & verified byte-identical by SHA-256
  2. Sony Paired-File Atomic Bundling:
     - Deleting DSC00123.JPG optionally bundles paired DSC00123.ARW
     - Deleting C0005.MP4 automatically bundles C0005M01.XML + PRIVATE/M4ROOT/THMBNL/C0005*.JPG
  3. Three-Layer Safety Architecture:
     - Strict OS-root & path-traversal jail (only DCIM/ and PRIVATE/M4ROOT/ inside SD root)
     - Dry-run preview first (exact count, MB/GB, and gained 4K 100Mbps recording minutes)
     - Reversible .zve10_trash/<batch_id>/ quarantine with 1-click Undo, plus explicit Empty Trash
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from .exposure_lab import analyze_exposure
from .post_studio import parse_sony_sidecar_xml
from .safe_roadmap import score_frame_sharpness

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]

BATCH_DELETE_RULES: tuple[str, ...] = (
    "orphan_raw",
    "zero_or_corrupt",
    "short_ng_clips",
    "bad_quality_photos",
    "backed_up_verified",
)

_JPG_LIKE_EXTS = frozenset({".jpg", ".jpeg", ".hif", ".heif", ".png"})
_DECODABLE_PHOTO_EXTS = frozenset({".jpg", ".jpeg", ".png"})
_RAW_EXTS = frozenset({".arw", ".dng"})
_VIDEO_EXTS = frozenset({".mp4", ".mov", ".mts"})
_XML_EXTS = frozenset({".xml"})
_ALLOWED_MEDIA_PREFIXES: tuple[tuple[str, ...], ...] = (
    ("DCIM",),
    ("PRIVATE", "M4ROOT"),
)
_BYTES_PER_4K_100M_MIN = (100_000_000.0 / 8.0) * 60.0  # 750 MB / min


def _gained_4k_minutes(num_bytes: int) -> float:
    if num_bytes <= 0:
        return 0.0
    return round(num_bytes / _BYTES_PER_4K_100M_MIN, 2)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _validate_sd_root_for_delete(sd_root: str | Path) -> Path:
    raw = str(sd_root or "").strip()
    if not raw:
        raise ValueError("SD card path is required.")
    root = Path(raw).resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"SD card path not found: {root}")

    # Block user home directory and OS system drive roots (e.g. C:\ or /)
    try:
        home_dir = Path.home().resolve()
        if root == home_dir:
            raise ValueError(f"Refusing batch delete on user home directory: {root}")
    except RuntimeError:
        pass

    sys_drive = os.environ.get("SystemDrive", "C:").rstrip("\\/").upper()
    drive_prefix = root.drive.rstrip("\\/").upper()
    is_fs_root = root.parent == root

    if is_fs_root:
        if not drive_prefix:
            # POSIX root "/"
            raise ValueError("Refusing batch delete on POSIX filesystem root '/'.")
        if drive_prefix == sys_drive:
            raise ValueError(f"Refusing batch delete on Windows system drive root: {root}")
        has_sony_markers = (
            (root / "DCIM").is_dir()
            or (root / "PRIVATE" / "M4ROOT").is_dir()
            or (root / ".zve10_trash").is_dir()
        )
        if not has_sony_markers:
            raise ValueError(
                f"Drive root {root} has no Sony DCIM / PRIVATE/M4ROOT directory; refusing operation."
            )

    # Extra guard against system trees on Windows/POSIX
    lower_parts = tuple(p.lower() for p in root.parts)
    for forbidden in ("windows", "program files", "program files (x86)", "system32"):
        if forbidden in lower_parts:
            raise ValueError(f"Refusing batch delete inside system directory: {root}")

    return root


def _is_allowed_media_rel(rel: Path) -> bool:
    parts_upper = tuple(p.upper() for p in rel.parts)
    for prefix in _ALLOWED_MEDIA_PREFIXES:
        if len(parts_upper) > len(prefix) and parts_upper[: len(prefix)] == prefix:
            return True
    return False


def _safe_resolve_media_rel(root: Path, rel_path: str) -> tuple[Path, str]:
    cleaned = (rel_path or "").strip().replace("\\", "/")
    if not cleaned or cleaned.startswith("/") or "\x00" in cleaned:
        raise ValueError(f"Invalid relative media path: {rel_path!r}")
    parts = [p for p in cleaned.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal blocked: {rel_path!r}")
    rel_obj = Path(*parts)
    if not _is_allowed_media_rel(rel_obj):
        raise ValueError(
            f"Batch delete only permits files inside DCIM/ or PRIVATE/M4ROOT/: {cleaned}"
        )
    candidate = root.joinpath(*parts)
    if candidate.is_symlink():
        raise ValueError(f"Refusing to operate on symlink: {cleaned}")
    resolved = candidate.resolve()
    try:
        norm_rel = resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Path escapes SD card root: {cleaned}") from exc
    if not _is_allowed_media_rel(norm_rel):
        raise ValueError(f"Resolved path escapes DCIM / PRIVATE/M4ROOT sandbox: {cleaned}")
    return resolved, norm_rel.as_posix()


def _parse_fps_float(fps_str: str) -> float:
    m = re.match(r"^\s*(\d+(?:\.\d+)?)", str(fps_str or ""))
    return float(m.group(1)) if m else 29.97


def _parse_clip_xml_meta(xml_path: Path) -> tuple[str, float | None]:
    """Return (YYYY-MM-DD, duration_seconds) from a Sony M01.XML sidecar."""
    try:
        text = xml_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return "", None
    date_str = ""
    dur_sec: float | None = None
    try:
        parsed = parse_sony_sidecar_xml(text)
        cdate = str(parsed.get("creation_date") or "")
        if len(cdate) >= 10:
            date_str = cdate[:10]
        dur_frames = parsed.get("duration_frames")
        vid = parsed.get("video") or {}
        fps_val = _parse_fps_float(str(vid.get("captureFps") or "29.97p"))
        if isinstance(dur_frames, int) and dur_frames > 0 and fps_val > 0:
            dur_sec = round(dur_frames / fps_val, 2)
    except Exception:
        pass
    if dur_sec is None:
        m_dur = re.search(r'<Duration\s+value="(\d+)"', text)
        if m_dur:
            m_fps = re.search(r'captureFps="(\d+(?:\.\d+)?)', text)
            fps_val = float(m_fps.group(1)) if m_fps else 29.97
            if fps_val > 0:
                dur_sec = round(int(m_dur.group(1)) / fps_val, 2)
    if not date_str:
        m_dt = re.search(r'CreationDate\s+value="(\d{4}-\d{2}-\d{2})', text)
        if m_dt:
            date_str = m_dt.group(1)
    return date_str, dur_sec


def _file_date_iso(path: Path) -> str:
    try:
        ts = path.stat().st_mtime
        return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    except OSError:
        return ""


def _build_backup_size_index(sd_root: Path, backup_dir: str | Path | None) -> dict[int, list[Path]]:
    if not backup_dir:
        return {}
    bk = Path(str(backup_dir).strip()).resolve()
    if not bk.exists() or not bk.is_dir():
        raise FileNotFoundError(f"Backup directory not found: {bk}")
    if bk == sd_root or sd_root in bk.parents or bk in sd_root.parents:
        raise ValueError("Backup directory must be separate from the SD card root.")
    by_size: dict[int, list[Path]] = {}
    for p in bk.rglob("*"):
        if p.is_file() and not p.is_symlink():
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            by_size.setdefault(sz, []).append(p)
    return by_size


def _is_verified_in_backup(
    file_path: Path,
    size_bytes: int,
    by_size: dict[int, list[Path]],
    digest_cache: dict[Path, str],
) -> bool:
    candidates = by_size.get(size_bytes)
    if not candidates:
        return False
    src_hash = _sha256_file(file_path)
    for cand in candidates:
        c_hash = digest_cache.get(cand)
        if c_hash is None:
            try:
                c_hash = _sha256_file(cand)
            except OSError:
                continue
            digest_cache[cand] = c_hash
        if c_hash == src_hash:
            return True
    return False


def scan_batch_delete_candidates(
    sd_root: str | Path,
    *,
    rules: Sequence[str] | None = None,
    min_clip_sec: float = 3.0,
    min_sharpness: float = 18.0,
    backup_dir: str | Path | None = None,
    dates: Sequence[str] | None = None,
    before_date: str | None = None,
    kinds: Sequence[str] | None = None,
    rel_paths: Sequence[str] | None = None,
    include_paired_raw: bool = True,
    include_video_sidecars: bool = True,
) -> dict[str, Any]:
    """Scan a Sony SD card for media items, auto-tagging smart waste rules & paired sidecars.

    Strictly read-only: never modifies any file on disk.
    """
    root = _validate_sd_root_for_delete(sd_root)
    active_rules = tuple(r for r in (rules or ()) if r)
    for r in active_rules:
        if r not in BATCH_DELETE_RULES:
            raise ValueError(f"Unsupported batch delete rule {r!r}; expected {BATCH_DELETE_RULES}")
    if "backed_up_verified" in active_rules and not backup_dir:
        raise ValueError("Rule 'backed_up_verified' requires backup_dir for SHA-256 verification.")

    backup_index = _build_backup_size_index(root, backup_dir) if backup_dir else {}
    backup_hash_cache: dict[Path, str] = {}

    # Collect all regular files under DCIM/ and PRIVATE/M4ROOT/
    all_files: dict[str, Path] = {}
    for top_parts in _ALLOWED_MEDIA_PREFIXES:
        top_dir = root.joinpath(*top_parts)
        if not top_dir.exists() or not top_dir.is_dir():
            continue
        for f in sorted(top_dir.rglob("*")):
            if f.is_file() and not f.is_symlink():
                rel_posix = f.relative_to(root).as_posix()
                all_files[rel_posix] = f

    # Build stem maps for pairing:
    # 1) Photos in each DCIM folder: stem_upper -> {jpg_rels, raw_rels}
    dcim_jpg_by_folder_stem: dict[tuple[str, str], list[str]] = {}
    dcim_raw_by_folder_stem: dict[tuple[str, str], list[str]] = {}
    # 2) Video clips in PRIVATE/M4ROOT/CLIP: clip_stem_upper -> mp4_rel
    clip_videos_by_stem: dict[str, str] = {}
    clip_xmls_by_rel: dict[str, str] = {}  # xml_rel -> parent_clip_stem_upper
    thmbnl_by_rel: dict[str, str] = {}  # thumb_rel -> parent_clip_stem_upper

    for rel_posix, fpath in all_files.items():
        ext = fpath.suffix.lower()
        parent_posix = fpath.parent.relative_to(root).as_posix()
        parent_upper = parent_posix.upper()
        stem_up = fpath.stem.upper()

        if parent_upper.startswith("DCIM"):
            if ext in _JPG_LIKE_EXTS:
                dcim_jpg_by_folder_stem.setdefault((parent_upper, stem_up), []).append(rel_posix)
            elif ext in _RAW_EXTS:
                dcim_raw_by_folder_stem.setdefault((parent_upper, stem_up), []).append(rel_posix)
        elif parent_upper.startswith("PRIVATE/M4ROOT/CLIP"):
            if ext in _VIDEO_EXTS:
                clip_videos_by_stem[stem_up] = rel_posix
            elif ext in _XML_EXTS:
                # Sony names sidecar C0001M01.XML for C0001.MP4
                base_stem = re.sub(r"M\d{2}$", "", stem_up)
                clip_xmls_by_rel[rel_posix] = base_stem
        elif parent_upper.startswith("PRIVATE/M4ROOT/THMBNL") and ext in _JPG_LIKE_EXTS:
            # Sony names clip thumbnail C0001T01.JPG for C0001.MP4
            base_stem = re.sub(r"T\d{2}$", "", stem_up)
            thmbnl_by_rel[rel_posix] = base_stem

    # Reverse map: clip_stem -> paired xmls & thumbnails
    paired_xml_for_clip: dict[str, list[str]] = {}
    for xml_rel, cstem in clip_xmls_by_rel.items():
        if cstem in clip_videos_by_stem:
            paired_xml_for_clip.setdefault(cstem, []).append(xml_rel)

    paired_thumb_for_clip: dict[str, list[str]] = {}
    for th_rel, cstem in thmbnl_by_rel.items():
        if cstem in clip_videos_by_stem:
            paired_thumb_for_clip.setdefault(cstem, []).append(th_rel)

    # Track sidecars that belong to a live parent clip so we don't list them twice as primary items
    attached_sidecars: set[str] = set()
    for xmls in paired_xml_for_clip.values():
        attached_sidecars.update(xmls)
    for thumbs in paired_thumb_for_clip.values():
        attached_sidecars.update(thumbs)

    explicit_set = (
        {_safe_resolve_media_rel(root, rp)[1] for rp in rel_paths if rp and rp.strip()}
        if rel_paths is not None
        else None
    )
    date_filter = {d.strip() for d in (dates or ()) if d and d.strip()}
    kind_filter = {k.strip() for k in (kinds or ()) if k and k.strip()}
    before_dt_str = (before_date or "").strip()

    rule_counts: dict[str, int] = {r: 0 for r in BATCH_DELETE_RULES}
    items: list[dict[str, Any]] = []
    available_dates: set[str] = set()

    for rel_posix, fpath in all_files.items():
        if rel_posix in attached_sidecars and (
            explicit_set is None or rel_posix not in explicit_set
        ):
            # Attached XML/THMBNL sidecars travel atomically with their parent video clip
            continue

        ext = fpath.suffix.lower()
        parent_upper = fpath.parent.relative_to(root).as_posix().upper()
        stem_up = fpath.stem.upper()
        size_bytes = fpath.stat().st_size

        if ext in _JPG_LIKE_EXTS and parent_upper.startswith("DCIM"):
            kind = "photo_jpg"
        elif ext in _RAW_EXTS:
            kind = "photo_raw"
        elif ext in _VIDEO_EXTS:
            kind = "video"
        elif ext in _XML_EXTS or parent_upper.startswith("PRIVATE/M4ROOT/THMBNL"):
            kind = "sidecar"
        else:
            # Unknown non-media helper file inside DCIM/PRIVATE: skip unless 0-byte or explicit
            if size_bytes > 0 and (explicit_set is None or rel_posix not in explicit_set):
                continue
            kind = "other"

        paired_rels: list[str] = []
        duration_sec: float | None = None
        date_str = _file_date_iso(fpath)
        quality_metrics: dict[str, float] = {}
        matched_rules: list[str] = []
        reasons_zh: list[str] = []

        # Pair resolution
        if kind == "photo_jpg" and include_paired_raw:
            for r_rel in dcim_raw_by_folder_stem.get((parent_upper, stem_up), ()):
                if r_rel != rel_posix:
                    paired_rels.append(r_rel)
        elif kind == "video":
            xml_list = paired_xml_for_clip.get(stem_up, [])
            if xml_list:
                xml_date, xml_dur = _parse_clip_xml_meta(all_files[xml_list[0]])
                if xml_date:
                    date_str = xml_date
                duration_sec = xml_dur
            if include_video_sidecars:
                paired_rels.extend(xml_list)
                paired_rels.extend(paired_thumb_for_clip.get(stem_up, []))

        if date_str:
            available_dates.add(date_str)

        # Evaluate 5 Smart Rules
        # Rule 1: zero_or_corrupt (0-byte file, orphan XML/THMBNL without parent MP4, or corrupt JPG)
        if size_bytes == 0:
            matched_rules.append("zero_or_corrupt")
            reasons_zh.append("0 字节损坏文件")
        elif kind == "sidecar":
            matched_rules.append("zero_or_corrupt")
            reasons_zh.append("孤儿视频元数据/缩略图（原 MP4 已删）")

        # Rule 2: orphan_raw (.ARW/.DNG without sibling .JPG/.JPEG/.HIF)
        if kind == "photo_raw":
            sibling_jpgs = dcim_jpg_by_folder_stem.get((parent_upper, stem_up), [])
            if not sibling_jpgs:
                matched_rules.append("orphan_raw")
                reasons_zh.append("孤儿 RAW（同目录无配对 JPG）")

        # Rule 3: short_ng_clips (video shorter than min_clip_sec)
        if kind == "video" and size_bytes > 0:
            if duration_sec is not None and duration_sec < min_clip_sec:
                matched_rules.append("short_ng_clips")
                reasons_zh.append(f"误触/NG 短视频 ({duration_sec:.1f}s < {min_clip_sec:.1f}s)")
            elif duration_sec is None and size_bytes < 380 * 1024:
                # Tiny <380KB MP4 without XML duration is an aborted/false-start recording
                matched_rules.append("short_ng_clips")
                reasons_zh.append("误触极短视频片段 (<0.4 MB)")

        # Rule 4: bad_quality_photos (lens-cap black, blown white-out, or out-of-focus blur)
        if (
            kind == "photo_jpg"
            and size_bytes > 0
            and ext in _DECODABLE_PHOTO_EXTS
            and Image is not None
        ):
            try:
                with Image.open(fpath) as raw_im:
                    rgb = raw_im.convert("RGB")
                exp = analyze_exposure(rgb)
                sharp = score_frame_sharpness(rgb)
                quality_metrics = {
                    "sharpness": round(sharp, 2),
                    "mean_ire": round(exp.mean_ire, 1),
                    "clipped_highlight_pct": round(exp.clipped_highlight_pct, 1),
                }
                if exp.mean_ire < 4.5:
                    matched_rules.append("bad_quality_photos")
                    reasons_zh.append(f"忘摘镜头盖/全黑废片 (亮度 {exp.mean_ire:.1f} IRE)")
                elif exp.clipped_highlight_pct > 62.0:
                    matched_rules.append("bad_quality_photos")
                    reasons_zh.append(
                        f"严重死白过曝废片 (高光溢出 {exp.clipped_highlight_pct:.0f}%)"
                    )
                elif sharp < min_sharpness:
                    matched_rules.append("bad_quality_photos")
                    reasons_zh.append(f"严重失焦糊片 (锐度 {sharp:.1f} < {min_sharpness:.0f})")
            except Exception:
                if "zero_or_corrupt" not in matched_rules:
                    matched_rules.append("zero_or_corrupt")
                    reasons_zh.append("图像解码损坏文件")

        # Rule 5: backed_up_verified (byte-for-byte SHA-256 verified in backup_dir)
        if backup_index and size_bytes > 0:
            if _is_verified_in_backup(fpath, size_bytes, backup_index, backup_hash_cache):
                matched_rules.append("backed_up_verified")
                reasons_zh.append("已备份且 SHA-256 100% 验真通过")

        for mr in matched_rules:
            rule_counts[mr] = rule_counts.get(mr, 0) + 1

        # Determine selection state
        if explicit_set is not None:
            selected = rel_posix in explicit_set
        else:
            has_filter = bool(active_rules or date_filter or before_dt_str or kind_filter)
            if not has_filter:
                selected = False
            else:
                ok_rule = (not active_rules) or any(r in matched_rules for r in active_rules)
                ok_date = (not date_filter) or (date_str in date_filter)
                ok_before = (not before_dt_str) or (bool(date_str) and date_str <= before_dt_str)
                ok_kind = (not kind_filter) or (kind in kind_filter)
                selected = ok_rule and ok_date and ok_before and ok_kind

        paired_bytes = sum(all_files[p].stat().st_size for p in paired_rels if p in all_files)
        items.append(
            {
                "rel_path": rel_posix,
                "name": fpath.name,
                "kind": kind,
                "ext": ext,
                "date": date_str,
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 3),
                "duration_sec": duration_sec,
                "paired_rel_paths": paired_rels,
                "paired_bytes": paired_bytes,
                "total_bundle_mb": round((size_bytes + paired_bytes) / (1024 * 1024), 3),
                "matched_rules": matched_rules,
                "reason_zh": "；".join(reasons_zh) if reasons_zh else "正常素材",
                "quality_metrics": quality_metrics,
                "selected": selected,
            }
        )

    # Compute deduplicated selected file plan (if both DSC001.JPG and DSC001.ARW are selected, count ARW once)
    selected_primary_rels: list[str] = []
    expanded_selected_rels: list[str] = []
    seen_expanded: set[str] = set()
    for it in items:
        if not it["selected"]:
            continue
        selected_primary_rels.append(it["rel_path"])
        for candidate_rel in (it["rel_path"], *it["paired_rel_paths"]):
            if candidate_rel in all_files and candidate_rel not in seen_expanded:
                seen_expanded.add(candidate_rel)
                expanded_selected_rels.append(candidate_rel)

    freed_bytes = sum(all_files[r].stat().st_size for r in expanded_selected_rels)
    paired_extra_count = max(0, len(expanded_selected_rels) - len(selected_primary_rels))
    trash_info = list_sd_trash_batches(root)

    return {
        "ok": True,
        "sd_root": str(root),
        "total_scanned_items": len(items),
        "selected_primary_count": len(selected_primary_rels),
        "paired_sidecar_count": paired_extra_count,
        "selected_total_files": len(expanded_selected_rels),
        "freed_bytes": freed_bytes,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
        "freed_gb": round(freed_bytes / (1024**3), 3),
        "gained_4k_100m_minutes": _gained_4k_minutes(freed_bytes),
        "rule_counts": rule_counts,
        "available_dates": sorted(available_dates, reverse=True),
        "items": items,
        "planned_files": expanded_selected_rels,
        "trash": trash_info,
        "readonly_scan": True,
    }


def list_sd_trash_batches(sd_root: str | Path) -> dict[str, Any]:
    """List reversible .zve10_trash/<batch_id> quarantine snapshots on the SD card."""
    root = _validate_sd_root_for_delete(sd_root)
    trash_root = root / ".zve10_trash"
    batches: list[dict[str, Any]] = []
    total_bytes = 0
    total_files = 0

    if trash_root.exists() and trash_root.is_dir():
        for bdir in sorted(trash_root.iterdir(), reverse=True):
            if not bdir.is_dir() or bdir.is_symlink():
                continue
            manifest_path = bdir / "MANIFEST.json"
            created_at = ""
            if manifest_path.is_file():
                try:
                    mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
                    created_at = str(mdata.get("created_at") or "")
                except Exception:
                    created_at = ""
            media_files = [
                p for p in sorted(bdir.rglob("*")) if p.is_file() and p.name != "MANIFEST.json"
            ]
            if not media_files:
                continue
            b_bytes = sum(p.stat().st_size for p in media_files)
            total_bytes += b_bytes
            total_files += len(media_files)
            batches.append(
                {
                    "batch_id": bdir.name,
                    "created_at": created_at or bdir.name,
                    "file_count": len(media_files),
                    "total_bytes": b_bytes,
                    "total_mb": round(b_bytes / (1024 * 1024), 2),
                    "sample_files": [p.relative_to(bdir).as_posix() for p in media_files[:5]],
                }
            )

    return {
        "batch_count": len(batches),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "total_gb": round(total_bytes / (1024**3), 3),
        "reclaimable_4k_100m_minutes": _gained_4k_minutes(total_bytes),
        "batches": batches,
    }


def _allocate_trash_batch_dir(trash_root: Path) -> tuple[str, Path]:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_id = stamp
    candidate = trash_root / batch_id
    idx = 2
    while candidate.exists():
        batch_id = f"{stamp}_{idx}"
        candidate = trash_root / batch_id
        idx += 1
    candidate.mkdir(parents=True, exist_ok=False)
    return batch_id, candidate


def execute_batch_delete(
    sd_root: str | Path,
    *,
    rel_paths: Sequence[str] | None = None,
    rules: Sequence[str] | None = None,
    min_clip_sec: float = 3.0,
    min_sharpness: float = 18.0,
    backup_dir: str | Path | None = None,
    dates: Sequence[str] | None = None,
    before_date: str | None = None,
    kinds: Sequence[str] | None = None,
    include_paired_raw: bool = True,
    include_video_sidecars: bool = True,
    mode: str = "trash",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Execute or dry-run batch deletion on a Sony SD card.

    Modes:
      - mode='trash' (default): moves files to <sd_root>/.zve10_trash/<batch_id>/ with 1-click Undo.
      - mode='permanent': permanently deletes the selected files to reclaim SD space immediately.
    """
    if mode not in ("trash", "permanent"):
        raise ValueError(f"Unsupported delete mode {mode!r}; expected 'trash' or 'permanent'.")
    root = _validate_sd_root_for_delete(sd_root)

    # Validate explicit rel_paths up front so traversal/invalid paths always raise ValueError
    normalized_explicit: list[str] | None = None
    if rel_paths is not None:
        normalized_explicit = []
        for rp in rel_paths:
            if not str(rp).strip():
                continue
            resolved_p, norm_rel = _safe_resolve_media_rel(root, rp)
            if not resolved_p.is_file():
                raise FileNotFoundError(f"Target media file not found on SD card: {norm_rel}")
            normalized_explicit.append(norm_rel)

    scan = scan_batch_delete_candidates(
        root,
        rules=rules,
        min_clip_sec=min_clip_sec,
        min_sharpness=min_sharpness,
        backup_dir=backup_dir,
        dates=dates,
        before_date=before_date,
        kinds=kinds,
        rel_paths=normalized_explicit,
        include_paired_raw=include_paired_raw,
        include_video_sidecars=include_video_sidecars,
    )

    planned_rels: list[str] = list(scan["planned_files"])
    # Also include any explicitly requested attached sidecars if passed directly
    if normalized_explicit:
        seen_p = set(planned_rels)
        for nr in normalized_explicit:
            if nr not in seen_p:
                planned_rels.append(nr)
                seen_p.add(nr)

    reason_map = {it["rel_path"]: it["reason_zh"] for it in scan["items"]}
    resolved_targets: list[tuple[Path, str, int]] = []
    for rel_p in planned_rels:
        abs_p, clean_rel = _safe_resolve_media_rel(root, rel_p)
        if abs_p.is_file():
            resolved_targets.append((abs_p, clean_rel, abs_p.stat().st_size))

    total_bytes = sum(t[2] for t in resolved_targets)
    freed_mb = round(total_bytes / (1024 * 1024), 2)
    freed_gb = round(total_bytes / (1024**3), 3)
    gained_4k = _gained_4k_minutes(total_bytes)

    if dry_run or not resolved_targets:
        action_lbl = "移入卡内安全回收站" if mode == "trash" else "永久删除释放空间"
        summary_zh = (
            f"预演完成（未改动任何文件）：共匹配 {len(resolved_targets)} 个文件（约 {freed_mb} MB，"
            f"相当约 +{gained_4k} 分钟 4K 100Mbps 录制空间），确认后将{action_lbl}。"
            if resolved_targets
            else "当前筛选条件下没有需要清理的废片文件。"
        )
        return {
            "ok": True,
            "dry_run": True,
            "mode": mode,
            "sd_root": str(root),
            "batch_id": None,
            "affected_count": len(resolved_targets),
            "primary_count": scan["selected_primary_count"],
            "paired_sidecar_count": scan["paired_sidecar_count"],
            "affected_files": [t[1] for t in resolved_targets],
            "freed_bytes": total_bytes,
            "freed_mb": freed_mb,
            "freed_gb": freed_gb,
            "gained_4k_100m_minutes": gained_4k,
            "can_undo": mode == "trash",
            "summary_zh": summary_zh,
            "trash": list_sd_trash_batches(root),
        }

    affected_rels: list[str] = []
    batch_id: str | None = None

    if mode == "trash":
        trash_root = root / ".zve10_trash"
        trash_root.mkdir(parents=True, exist_ok=True)
        batch_id, batch_dir = _allocate_trash_batch_dir(trash_root)
        manifest_entries: list[dict[str, Any]] = []
        for abs_p, clean_rel, sz in resolved_targets:
            dst = batch_dir.joinpath(*clean_rel.split("/"))
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(abs_p), str(dst))
            affected_rels.append(clean_rel)
            manifest_entries.append(
                {
                    "rel_path": clean_rel,
                    "size_bytes": sz,
                    "reason_zh": reason_map.get(clean_rel, "配对旁挂文件"),
                }
            )
        manifest = {
            "batch_id": batch_id,
            "created_at": dt.datetime.now().isoformat(timespec="seconds"),
            "file_count": len(manifest_entries),
            "total_bytes": total_bytes,
            "files": manifest_entries,
        }
        (batch_dir / "MANIFEST.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        summary_zh = (
            f"已安全移入卡内回收站 .zve10_trash/{batch_id}（共 {len(affected_rels)} 个文件，{freed_mb} MB）。"
            f"支持随时一键撤销恢复；清空回收站后可物理释放 +{gained_4k} 分钟 4K 空间。"
        )
    else:
        for abs_p, clean_rel, _ in resolved_targets:
            abs_p.unlink()
            affected_rels.append(clean_rel)
        summary_zh = (
            f"已永久清理 {len(affected_rels)} 个文件，立即释放 {freed_mb} MB"
            f"（新增约 +{gained_4k} 分钟 4K 100Mbps 录制空间）。"
        )

    return {
        "ok": True,
        "dry_run": False,
        "mode": mode,
        "sd_root": str(root),
        "batch_id": batch_id,
        "affected_count": len(affected_rels),
        "primary_count": scan["selected_primary_count"],
        "paired_sidecar_count": scan["paired_sidecar_count"],
        "affected_files": affected_rels,
        "freed_bytes": total_bytes,
        "freed_mb": freed_mb,
        "freed_gb": freed_gb,
        "gained_4k_100m_minutes": gained_4k,
        "can_undo": mode == "trash",
        "summary_zh": summary_zh,
        "trash": list_sd_trash_batches(root),
    }


def _resolve_trash_batch_dir(root: Path, batch_id: str) -> tuple[str, Path]:
    trash_root = (root / ".zve10_trash").resolve()
    if not trash_root.exists() or not trash_root.is_dir():
        raise FileNotFoundError("SD recycle bin (.zve10_trash) is currently empty.")
    bid = (batch_id or "latest").strip()
    if bid == "latest":
        batches = list_sd_trash_batches(root)["batches"]
        if not batches:
            raise FileNotFoundError("No restorable batches found in .zve10_trash.")
        bid = batches[0]["batch_id"]
    if "/" in bid or "\\" in bid or ".." in bid or not bid:
        raise ValueError(f"Invalid trash batch_id: {batch_id!r}")
    bdir = (trash_root / bid).resolve()
    try:
        bdir.relative_to(trash_root)
    except ValueError as exc:
        raise ValueError("Trash batch escapes .zve10_trash directory.") from exc
    if not bdir.exists() or not bdir.is_dir() or bdir.is_symlink():
        raise FileNotFoundError(f"Trash batch not found: {bid}")
    return bid, bdir


def _prune_empty_dirs(start_dir: Path, stop_at: Path) -> None:
    cur = start_dir
    while cur != stop_at and stop_at in cur.parents:
        try:
            next(cur.iterdir())
            break
        except StopIteration:
            cur.rmdir()
            cur = cur.parent
        except OSError:
            break


def restore_sd_trash_batch(
    sd_root: str | Path,
    batch_id: str = "latest",
    *,
    rel_paths: Iterable[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Undo a batch delete by restoring quarantined files back to their exact original paths."""
    root = _validate_sd_root_for_delete(sd_root)
    resolved_id, bdir = _resolve_trash_batch_dir(root, batch_id)
    filter_set = (
        {_safe_resolve_media_rel(root, rp)[1] for rp in rel_paths if rp and str(rp).strip()}
        if rel_paths is not None
        else None
    )

    restored: list[str] = []
    skipped_existing: list[str] = []
    restored_bytes = 0

    for src in sorted(bdir.rglob("*")):
        if not src.is_file() or src.name == "MANIFEST.json":
            continue
        rel_posix = src.relative_to(bdir).as_posix()
        dst_abs, clean_rel = _safe_resolve_media_rel(root, rel_posix)
        if filter_set is not None and clean_rel not in filter_set:
            continue
        if dst_abs.exists():
            skipped_existing.append(clean_rel)
            continue
        sz = src.stat().st_size
        if not dry_run:
            dst_abs.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst_abs))
            _prune_empty_dirs(src.parent, bdir)
        restored.append(clean_rel)
        restored_bytes += sz

    if not dry_run:
        remaining_media = [p for p in bdir.rglob("*") if p.is_file() and p.name != "MANIFEST.json"]
        if not remaining_media:
            shutil.rmtree(bdir, ignore_errors=True)
        trash_root = root / ".zve10_trash"
        if trash_root.exists() and not any(trash_root.iterdir()):
            trash_root.rmdir()

    return {
        "ok": True,
        "dry_run": dry_run,
        "sd_root": str(root),
        "batch_id": resolved_id,
        "restored_count": len(restored),
        "restored_files": restored,
        "restored_mb": round(restored_bytes / (1024 * 1024), 2),
        "skipped_existing": skipped_existing,
        "summary_zh": (
            f"已从回收站批次 {resolved_id} 原位恢复 {len(restored)} 个文件（{round(restored_bytes / (1024 * 1024), 2)} MB）！"
            if not dry_run
            else f"恢复预演：将从批次 {resolved_id} 原位恢复 {len(restored)} 个文件。"
        ),
        "trash": list_sd_trash_batches(root),
    }


def empty_sd_trash(
    sd_root: str | Path,
    batch_id: str | None = None,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Permanently purge .zve10_trash (all batches or a single batch) to reclaim physical SD space."""
    root = _validate_sd_root_for_delete(sd_root)
    trash_root = (root / ".zve10_trash").resolve()
    if not trash_root.exists() or not trash_root.is_dir():
        return {
            "ok": True,
            "dry_run": dry_run,
            "sd_root": str(root),
            "purged_batches": [],
            "purged_files": 0,
            "freed_bytes": 0,
            "freed_mb": 0.0,
            "freed_gb": 0.0,
            "gained_4k_100m_minutes": 0.0,
            "summary_zh": "卡内回收站当前已是空的，无需清理。",
            "trash": list_sd_trash_batches(root),
        }

    target_dirs: list[Path] = []
    if batch_id and batch_id.strip():
        _, single_dir = _resolve_trash_batch_dir(root, batch_id.strip())
        target_dirs.append(single_dir)
    else:
        for child in sorted(trash_root.iterdir()):
            if child.is_dir() and not child.is_symlink():
                target_dirs.append(child)

    purged_files = 0
    freed_bytes = 0
    purged_batch_ids: list[str] = []
    for td in target_dirs:
        purged_batch_ids.append(td.name)
        for f in td.rglob("*"):
            if f.is_file():
                if f.name != "MANIFEST.json":
                    purged_files += 1
                freed_bytes += f.stat().st_size
        if not dry_run:
            shutil.rmtree(td)

    if not dry_run and trash_root.exists() and not any(trash_root.iterdir()):
        trash_root.rmdir()

    freed_mb = round(freed_bytes / (1024 * 1024), 2)
    freed_gb = round(freed_bytes / (1024**3), 3)
    gained_4k = _gained_4k_minutes(freed_bytes)
    return {
        "ok": True,
        "dry_run": dry_run,
        "sd_root": str(root),
        "purged_batches": purged_batch_ids,
        "purged_files": purged_files,
        "freed_bytes": freed_bytes,
        "freed_mb": freed_mb,
        "freed_gb": freed_gb,
        "gained_4k_100m_minutes": gained_4k,
        "summary_zh": (
            f"已彻底清空回收站（共 {purged_files} 个废片文件），物理释放 {freed_mb} MB"
            f"（新增约 +{gained_4k} 分钟 4K 100Mbps 录制时长）！"
            if not dry_run
            else f"清空回收站预演：将释放 {purged_files} 个文件（约 {freed_mb} MB / +{gained_4k} 分钟 4K）。"
        ),
        "trash": list_sd_trash_batches(root),
    }

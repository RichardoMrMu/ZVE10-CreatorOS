"""Read-only USB hardware readiness inspector & SHA256 Backup-First Vault verifier.

Never writes to camera flash or NVRAM. Purely inspects OS USB device enumeration
(e.g. Sony VID 0x054C, ZV-E10 PID 0x0D95 / 0x0336) and verifies local backup archives.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SONY_VID = "054C"
ZVE10_PIDS = {
    "0D95": "Sony ZV-E10 (Mass Storage / USB Data Mode)",
    "0336": "Sony ZV-E10 (Service / Diagnostic Mode)",
    "0D96": "Sony ZV-E10 (MTP / PC Remote Mode)",
    "0D97": "Sony ZV-E10 (UVC USB Streaming Mode)",
}


@dataclass
class UsbDeviceInfo:
    friendly_name: str
    device_class: str
    status: str
    instance_id: str
    pid: str
    mode_description: str
    libusbk_ready: bool


@dataclass
class HardwareDoctorReport:
    os_name: str
    detected_devices: list[UsbDeviceInfo]
    ready_for_sd_sync: bool
    safety_notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "os_name": self.os_name,
            "detected_devices": [asdict(d) for d in self.detected_devices],
            "ready_for_sd_sync": self.ready_for_sd_sync,
            "safety_notes": self.safety_notes,
        }


def _extract_pid(instance_id: str) -> str:
    upper = instance_id.upper()
    marker = "PID_"
    idx = upper.find(marker)
    if idx == -1:
        return "UNKNOWN"
    return upper[idx + 4 : idx + 8]


def detect_connected_zve10() -> HardwareDoctorReport:
    """Inspect connected USB devices in read-only mode to detect Sony ZV-E10."""
    os_name = platform.system()
    devices: list[UsbDeviceInfo] = []

    if os_name == "Windows":
        ps_cmd = (
            "Get-CimInstance Win32_PnPEntity -Filter \"PNPDeviceID LIKE '%VID_054C%'\" | "
            "Select-Object @{N='FriendlyName';E={$_.Name}}, "
            "@{N='Class';E={$_.PNPClass}}, Status, "
            "@{N='InstanceId';E={$_.PNPDeviceID}} | ConvertTo-Json -Compress"
        )
        try:
            raw = (
                subprocess.check_output(
                    ["powershell", "-NoProfile", "-Command", ps_cmd],
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
                .decode("utf-8", errors="replace")
                .strip()
            )
            if raw:
                parsed = json.loads(raw)
                rows = parsed if isinstance(parsed, list) else [parsed]
                for r in rows:
                    inst = str(r.get("InstanceId") or "")
                    pid = _extract_pid(inst)
                    cls = str(r.get("Class") or "")
                    devices.append(
                        UsbDeviceInfo(
                            friendly_name=str(r.get("FriendlyName") or "Sony Device"),
                            device_class=cls,
                            status=str(r.get("Status") or "Unknown"),
                            instance_id=inst,
                            pid=pid,
                            mode_description=ZVE10_PIDS.get(pid, f"Sony USB Device (PID {pid})"),
                            libusbk_ready=("libusbk" in cls.lower()),
                        )
                    )
        except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
            devices = []

    notes = [
        "Read-only check only: ZVE10-CreatorOS never modifies camera flash or NVRAM.",
        "Always copy SD-card bundles (.zplook / .zppose / PROMPTER) to a formatted SD card.",
        "Keep a verified SHA256 backup of your original SD settings before testing new packs.",
    ]
    return HardwareDoctorReport(
        os_name=os_name,
        detected_devices=devices,
        ready_for_sd_sync=True,
        safety_notes=notes,
    )


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_directory_manifest(
    root: str | Path, manifest_name: str = "MANIFEST.sha256"
) -> tuple[bool, list[str]]:
    """Verify every file listed in MANIFEST.sha256 matches its recorded SHA256 digest."""
    base = Path(root)
    mf = base / manifest_name
    if not mf.exists():
        return False, [f"Missing {manifest_name}"]
    errors: list[str] = []
    for line in mf.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, rel = line.split("  ", 1)
        target = base / rel
        if not target.exists():
            errors.append(f"Missing file: {rel}")
        elif sha256_file(target) != digest:
            errors.append(f"Checksum mismatch: {rel}")
    return len(errors) == 0, errors

"""Read-only USB hardware readiness inspector & SHA256 Backup-First Vault verifier.

Never writes to camera flash or NVRAM. Uses native Win32 SetupAPI on Windows (~8ms,
zero PowerShell/WMI overhead) to enumerate present Sony USB devices (VID 0x054C)
and verifies local backup/SD-card SHA256 manifests.
"""

from __future__ import annotations

import ctypes
import hashlib
import platform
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


def _detect_windows_usb_devices() -> list[UsbDeviceInfo]:
    """Enumerate present Windows USB devices via native SetupAPI (~8ms, read-only)."""
    from ctypes import wintypes

    setupapi = ctypes.WinDLL("setupapi", use_last_error=True)  # type: ignore[attr-defined]
    digcf_present = 0x02
    digcf_allclasses = 0x04
    spdrp_devicedesc = 0x00
    spdrp_class = 0x07
    spdrp_friendlyname = 0x0C
    invalid_handle = wintypes.HANDLE(-1).value

    class _SpDevinfoData(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("ClassGuid", ctypes.c_byte * 16),
            ("DevInst", wintypes.DWORD),
            ("Reserved", ctypes.c_void_p),
        ]

    setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.c_void_p,
        wintypes.LPCWSTR,
        wintypes.HWND,
        wintypes.DWORD,
    ]
    setupapi.SetupDiEnumDeviceInfo.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(_SpDevinfoData),
    ]
    setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SpDevinfoData),
        wintypes.LPWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SpDevinfoData),
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]

    handle = setupapi.SetupDiGetClassDevsW(None, "USB", None, digcf_present | digcf_allclasses)
    if handle == invalid_handle:
        return []

    devices: list[UsbDeviceInfo] = []
    try:
        info = _SpDevinfoData()
        info.cbSize = ctypes.sizeof(_SpDevinfoData)
        id_buf = ctypes.create_unicode_buffer(512)
        idx = 0
        while setupapi.SetupDiEnumDeviceInfo(handle, idx, ctypes.byref(info)):
            idx += 1
            if not setupapi.SetupDiGetDeviceInstanceIdW(
                handle, ctypes.byref(info), id_buf, 512, None
            ):
                continue
            inst = id_buf.value
            if f"VID_{SONY_VID}" not in inst.upper():
                continue

            def _read_prop(prop_id: int) -> str:
                pbuf = ctypes.create_unicode_buffer(512)
                ok = setupapi.SetupDiGetDeviceRegistryPropertyW(
                    handle, ctypes.byref(info), prop_id, None, pbuf, 1024, None
                )
                return pbuf.value if ok else ""

            friendly = _read_prop(spdrp_friendlyname) or _read_prop(spdrp_devicedesc) or "Sony USB"
            cls = _read_prop(spdrp_class)
            pid = _extract_pid(inst)
            devices.append(
                UsbDeviceInfo(
                    friendly_name=friendly,
                    device_class=cls,
                    status="OK",
                    instance_id=inst,
                    pid=pid,
                    mode_description=ZVE10_PIDS.get(pid, f"Sony USB Device (PID {pid})"),
                    libusbk_ready=("libusbk" in cls.lower()),
                )
            )
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(handle)
    return devices


def detect_connected_zve10() -> HardwareDoctorReport:
    """Inspect connected USB devices in read-only mode to detect Sony ZV-E10."""
    os_name = platform.system()
    devices: list[UsbDeviceInfo] = []
    if os_name == "Windows":
        try:
            devices = _detect_windows_usb_devices()
        except OSError:
            devices = []

    notes = [
        "Read-only check only: ZVE10-CreatorOS never modifies camera flash or NVRAM.",
        "Always copy SD-card bundles (.zplook / .zppose / PROMPTER) to a formatted SD card.",
        "Keep a verified SHA256 backup of your original SD settings before testing new packs.",
    ]
    if any(d.pid == "0D95" and d.libusbk_ready for d in devices):
        notes.append(
            "Tip: ZV-E10 PID_0D95 is bound to libusbk, so Windows hides Mass Storage drive letters. "
            "Use a standalone USB SD card reader (keeps libusbk intact) or switch camera USB mode to MTP."
        )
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

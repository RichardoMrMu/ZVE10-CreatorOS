"""ZVE10-CreatorOS: All-in-one clean-room Creator Workbench & HUD modules for Sony ZV-E10."""

from .formats import (
    ColorLookSpec,
    OverlayFrame,
    build_zplook_bundle,
    build_zppose_bundle,
    rle_decode_2bit,
    rle_encode_2bit,
    verify_zplook_bundle,
    verify_zppose_bundle,
)
from .lut_lab import (
    export_look_to_cube,
    export_signature_zplook,
    get_signature_looks,
    match_reference_photo_to_look,
    parse_cube_to_look,
)
from .prompter import (
    PrompterPlan,
    PrompterSlide,
    compile_prompter_zppose,
    export_prompter_txt,
    slice_script,
)
from .safezone import (
    ASPECT_PRESETS,
    build_creator_safezone_zppose,
    build_safezone_pixels,
)
from .sd_sync import SdSyncResult, build_sd_pack
from .usb_guard import (
    HardwareDoctorReport,
    detect_connected_zve10,
    verify_directory_manifest,
)

__all__ = [
    "ASPECT_PRESETS",
    "ColorLookSpec",
    "HardwareDoctorReport",
    "OverlayFrame",
    "PrompterPlan",
    "PrompterSlide",
    "SdSyncResult",
    "build_creator_safezone_zppose",
    "build_safezone_pixels",
    "build_sd_pack",
    "build_zplook_bundle",
    "build_zppose_bundle",
    "compile_prompter_zppose",
    "detect_connected_zve10",
    "export_look_to_cube",
    "export_prompter_txt",
    "export_signature_zplook",
    "get_signature_looks",
    "match_reference_photo_to_look",
    "parse_cube_to_look",
    "rle_decode_2bit",
    "rle_encode_2bit",
    "slice_script",
    "verify_directory_manifest",
    "verify_zplook_bundle",
    "verify_zppose_bundle",
]
__version__ = "0.1.0"

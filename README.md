<div align="center">

# ZVE10-CreatorOS

**An Open Creator Workbench for Sony ZV-E10: Flip-Screen Teleprompter · Dual Histogram & Electronic Level HUD · 9:16 Social Safe Zones · 14 Highlight-Safe Film & Log Recipes · Broadcast False-Color IRE Analyzer · Local Visual Web Studio.**

Bit-exact `.zplook` & `.zppose` binary builders · Portable C99 `640×480` HUD modules · Read-only USB Doctor & SHA-256 Backup-First SD Sync.

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#portable-c99-hud-modules)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

English | [简体中文](README_CN.md)

<br />

![ZVE10-CreatorOS Real-Engine Showcase](assets/demo.gif)

**Full HD Videos (100% Real Engine Output):**
[16:9 Widescreen Showcase MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 Vertical Showcase MP4](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## Signature Capabilities

### 1. Flip-Screen Teleprompter + 9:16 Safe Zones + Dual HUD
- **Lens-Axis Teleprompter Compiler**: Paste Chinese or English talking-head scripts and compile them into both timed `PROMPTER/*.txt` cues and CRC32-verified binary `PROMPTER.zppose` slide decks (`ZPPOS01` 2-bit RLE) with 180° flip-screen mirroring support.
- **9:16 Social Safe-Zone Overlays**: Frame exact Douyin / Xiaohongshu / Reels right-hand action columns, bottom caption zones, and `3:4` / `2.39:1` / `16:9` / `4:3` / `1:1` aspect guides.
- **Simultaneous Histogram + Electronic Level HUD**: C99 `640×480` `RGBA4444` dual-HUD layout placing a real-time 32-bin RGB histogram and a digital roll indicator cleanly inside the side margins around a `9:16` frame.

<p align="center">
  <img src="assets/example_lcd_prompter_hud.png" alt="Live 640x480 Flip-Screen Teleprompter and Dual HUD Preview" width="680" />
</p>

---

### 2. Real-Time Photo Grading + Broadcast False-Color IRE Exposure Lab
- **14 Highlight-Safe Film & Log Looks**: Every recipe combines a `3×3` fixed-point color matrix, a monotonic 96-point soft-shoulder highlight roll-off curve, and an anti-red skin-tone guard (plus true Rec.709 luminance monochrome `Acros True Mono`).
- **8-bit Sony ZV-E10 Picture Profile Support**: Dedicated recipes and exposure cheat sheets for **PP7 S-Log2**, **PP8 S-Log3**, **PP10 HLG3**, and **Direct Talking-Head Vlog**.
- **Broadcast False-Color IRE Map & EV Advisor**: Instant offline exposure diagnostics highlighting `52–62 IRE` skin tones (pink), `38–48 IRE` 18% mid-grey (green), `88–96 IRE` highlight warning (amber), and `>96 IRE` clipping (red), plus automated EV correction advice.
- **`.cube` 3D LUT & Reference Photo Importer**: Import `.cube` LUTs (`parse_cube_to_look`), extract custom looks from reference photos (`match_reference_photo_to_look`), and export both `.zplook` and standard `.cube` files for DaVinci / Premiere / OBS.

<p align="center">
  <img src="assets/example_portrait_grading_ire.png" alt="Real Portrait Grading with Portra 400 Skin Pro and False-Color IRE" width="900" />
</p>

<p align="center">
  <img src="assets/example_street_rolloff_ire.png" alt="Golden-Hour Street Highlight Roll-Off and False-Color IRE" width="900" />
</p>

---

### 3. Zero-Dependency Local Visual Web Studio v2 & Safety-First SD Sync
- **Interactive Local Web Studio (`zve10-creator web`)**: Open `http://127.0.0.1:8765` to run read-only Sony USB hardware detection (`VID_054C` via native Win32 SetupAPI), preview `640×480` LCD teleprompter frames live, upload frames for instant grading + False-Color IRE inspection, and download `.zplook` / `.zppose` bundles in one click.
- **Safety-First Hardware & SD Architecture**: Strictly read-only on USB (never touches camera flash or NVRAM). `sd-install` defaults to dry-run, verifies `MANIFEST.sha256` before and after copying, backs up existing `ZPLOOK`/`ZPPOSE`/`PROMPTER` folders to `.zve10_creator_backup/<timestamp>/`, and never touches `DCIM/` or `PRIVATE/`.

<p align="center">
  <img src="assets/example_web_studio_live.png" alt="ZVE10-CreatorOS Visual Studio v2 Live Screenshot" width="900" />
</p>

---

## Quickstart & Reproducible Examples

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 1. Read-only hardware readiness check for connected Sony ZV-E10
zve10-creator doctor

# 2. Grade the bundled sample frames + render 3-panel False-Color IRE report
zve10-creator grade examples/samples/cafe_vlog_portrait.jpg --look portra_400_skin -o portrait_ire.png
zve10-creator grade examples/samples/tokyo_golden_street.jpg --look gr_pos_rolloff -o street_ire.png

# 3. Print Sony ZV-E10 PP7 / PP8 / PP10 exposure & zebra cheat sheets
zve10-creator pp-guide

# 4. Generate a complete SHA-256 verified SD-card creator pack
zve10-creator demo -o ./my_zve10_sd

# 5. Launch the local interactive Visual Web Studio v2
zve10-creator web

# 6. Safely preview (dry-run) or apply sync to a mounted Sony SD card
zve10-creator sd-install ./my_zve10_sd G:\
zve10-creator sd-install ./my_zve10_sd G:\ --apply
```

### Generated SD-Card Layout (`zve10-creator demo`)

```text
my_zve10_sd/
├── ZPLOOK/CREATOR_PRO_12.zplook    # 14 Highlight-Safe film & Log recipes (ZPLOOK01 + CRC32)
├── ZPPOSE/PROMPTER.zppose          # Flip-screen teleprompter deck (ZPPOS01 + 2-bit RLE + CRC32)
├── ZPPOSE/SAFEZONES.zppose         # Douyin 9:16, XHS 9:16, XHS 3:4, 2.39:1 Scope, 16:9, 4:3, 1:1
├── PROMPTER/vlog_01.txt            # Timed script cues for smooth auto-scroll C99 HUD
├── CINE_LUTS/*.cube                # Standard 3D .cube LUTs for DaVinci / Premiere / OBS preview
├── FALSECOLOR.TXT                  # Skin-tone & highlight-clipping false color IRE thresholds
├── CREATOR_PRESETS.json            # One-tap Vlog / Street Film / Portrait scene presets
└── MANIFEST.sha256                 # Full SHA-256 integrity manifest
```

---

## 14 Signature Highlight-Safe Film & Log Recipes

- **Film & Portrait**: `Classic Chrome Safe` (`CC-SF`) · `Classic Neg Daylight` (`CN-DL`) · `Ricoh GR Pos Roll-Off` (`GR-RO`) · `Portra 400 Skin Pro` (`PT400`) · `CineStill 800T Night` (`CS800`) · `Acros True Mono` (`ACROS`) · `HK Emerald Cinema` (`HK-EM`) · `Tokyo Airy Cyan` (`TK-CY`) · `Kodachrome 64 Warm` (`KC-64`) · `Vlog Studio Clean` (`VLOG1`) · `Teal & Orange Blockbuster` (`TO-PR`)
- **Sony ZV-E10 Log & HDR Monitoring**: `S-Log2 Rec709 Natural (8-bit)` (`SL2-N` · PP7) · `S-Log3 Rec709 Monitor` (`SL3-M` · PP8) · `HLG3 Rec709 Vivid` (`HLG3V` · PP10)

---

## Portable C99 HUD Modules (`hud_modules/`)

Clean-room C99 layout and state-machine modules built for `640×480` `RGBA4444` overlays with native `rot180` flip-screen coordinate mirroring:

- [`hud_modules/overlay_prompter.c`](hud_modules/overlay_prompter.c) — REC-linked auto-scrolling teleprompter with W/T zoom rocker speed/slide control.
- [`hud_modules/overlay_level_hist.c`](hud_modules/overlay_level_hist.c) — Simultaneous RGB histogram + digital electronic level positioned cleanly in the side margins.
- [`hud_modules/overlay_safezone.c`](hud_modules/overlay_safezone.c) — Douyin/XHS `9:16` safe-zone calculator + one-tap Creator Scene Presets.
- [`hud_modules/test_hud_host.c`](hud_modules/test_hud_host.c) — Compiled and tested on every push in CI with `gcc -std=c99 -Wall -Wextra -Werror`.

## License

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

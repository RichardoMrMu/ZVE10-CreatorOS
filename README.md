<div align="center">

# ZVE10-CreatorOS v1.0

**An All-in-One Open Creator Workbench for Sony ZV-E10: 6-Tab Visual Studio v3 · 20 Highlight-Safe Film & Log Recipes · Interactive Custom Look Designer · Flip-Screen Teleprompter + SRT/EDL · Broadcast False-Color IRE, Zebra & RGB Parade · Pose Line-Art `.zppose` · Binary X-Ray Inspector · Portable C99 HUD.**

Windows 1-click launcher (`Launch_ZVE10_CreatorOS.bat`) · Zero Node/npm dependencies · Read-only USB Doctor & SHA-256 Backup-First SD Sync.

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#portable-c99-hud-modules)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

English | [简体中文](README_CN.md)

<br />

![ZVE10-CreatorOS v1.0 Real-Engine Showcase](assets/demo.gif)

**Full HD Showcase Videos (100% Real Engine Output):**
[16:9 Widescreen Showcase MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 Vertical Showcase MP4](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## Signature Capabilities (v1.0)

### 1. Zero-Dependency 6-Tab Visual Studio v3 + Windows 1-Click Launcher
Double-click [`Launch_ZVE10_CreatorOS.bat`](Launch_ZVE10_CreatorOS.bat) (or run `zve10-creator web --open`) to open the dark pro-cinema local workbench (`http://127.0.0.1:8765`, bilingual ZH/EN):
- **Tab 1 — 6-Scene ZV-E10 Setup Wizard + USB/SD Doctor**: Instant ready-to-shoot camera recipes (`Indoor Talking Head`, `Golden-Hour Street`, `Night Neon`, `Natural Portrait`, `S-Log2 Cinema`, `Desktop Product`), native Win32 SetupAPI read-only `VID_054C` USB hardware check, and safe SD card sync with dry-run preview & automatic backup.
- **Tab 2 — Interactive 20-Look Color Lab + Custom Slider Designer**: Draggable Before/After split-screen curtain, live 4-mode toggle (`Graded` / `False-Color IRE` / `Zebra 95%+` / `Zebra Skin 52–62 IRE`), real-time 3-channel RGB Parade waveform, 6-parameter slider Look Designer (`.zplook` & `.cube` export), and Reference Photo Auto-Color Match.
- **Tab 3 — Flip-Screen Teleprompter + Live Rehearsal Player + SRT/EDL**: Live `640×480` LCD preview over real photo backdrop, browser scrolling rehearsal player (with mirror toggle), and one-click export to `PROMPTER.zppose`, CapCut/Premiere `.srt` subtitles, and DaVinci Resolve CMX 3600 `.edl` / `.csv` timeline markers.
- **Tab 4 — Pose & Composition Line-Art `.zppose` Studio**: Turn any reference portrait or product shot into a `640×480` 2-bit RLE camera viewfinder contour overlay with adjustable sensitivity, `9:16` / `3:4` / `2.39:1` safe-zone compositing, and 180° flip preview.
- **Tab 5 — Binary X-Ray Inspector & Sony `M01.XML` Sidecar Parser**: Inspect any `.zplook` or `.zppose` binary file with live CRC32 checks, 96-point SVG tone curve visualization, red-channel skin-guard verification, and Sony `C0001M01.XML` / JSON metadata parsing.
- **Tab 6 — Sony ZV-E10 PP7/PP8/PP10 Guide & 180° Shutter Calculator**: Instant 180° shutter rule calculation (`24p`/`25p`/`30p`/`60p`/`120p`) alongside ZV-E10 8-bit base ISO, target EV, and zebra reference cards.

<p align="center">
  <img src="assets/example_web_studio_live.png" alt="Visual Studio v3 Tab 1: 6-Scene Wizard, Read-Only USB Doctor, and Safe SD Sync" width="900" />
</p>

<p align="center">
  <img src="assets/example_color_lab_v3.png" alt="Visual Studio v3 Tab 2: Interactive Split-Screen Color Lab, RGB Parade, and Custom Slider Look Designer" width="900" />
</p>

---

### 2. 20 Highlight-Safe Film, Cinema & Log Recipes + Real-Time Exposure Lab
- **20 Engineered Looks**: Every recipe combines a `3×3` fixed-point color matrix, a monotonic 96-point soft-shoulder highlight roll-off curve, and an anti-red skin-tone guard (with true luminance matrices for monochrome profiles).
  - *Film & Cinema*: `Classic Chrome Safe` (`CC-SF`) · `Classic Neg Daylight` (`CN-DL`) · `Ricoh GR Pos Roll-Off` (`GR-RO`) · `Portra 400 Skin Pro` (`PT400`) · `CineStill 800T Night` (`CS800`) · `Acros True Mono` (`ACROS`) · `HK Emerald Cinema` (`HK-EM`) · `Tokyo Airy Cyan` (`TK-CY`) · `Kodachrome 64 Warm` (`KC-64`) · `Vlog Studio Clean` (`VLOG1`) · `Teal & Orange Blockbuster` (`TO-PR`) · `Natural Medium-Format` (`NMF-C`) · `Print 2383 Cinema` (`P2383`) · `Silver Microcontrast Mono` (`SLV-M`) · `Eterna Cinema Soft` (`ETRNA`) · `Golden Hour Glow` (`GOLDH`) · `Neon Rain Night` (`NEONR`)
  - *ZV-E10 8-bit Log & HDR*: `S-Log2 Rec709 Natural` (`SL2-N` · PP7) · `S-Log3 Rec709 Monitor` (`SL3-M` · PP8) · `HLG3 Rec709 Vivid` (`HLG3V` · PP10)
- **Broadcast False-Color IRE, Zebra Stripes, RGB Parade & Batch QC**: Quantify `52–62 IRE` skin exposure (pink), `>95 IRE` highlight clipping (red diagonal zebra / red IRE), inspect R/G/B channel histograms with clipping percentages, and generate multi-frame QC contact sheets via `zve10-creator qc-batch`.

<p align="center">
  <img src="assets/example_portrait_grading_ire.png" alt="Real Portrait Grading with Portra 400 Skin Pro and False-Color IRE" width="900" />
</p>

<p align="center">
  <img src="assets/example_zebra_parade.png" alt="Real Zebra 95%+ Highlight Stripes, 52-62 IRE Skin Band, and RGB Parade Waveforms" width="900" />
</p>

---

### 3. Flip-Screen Teleprompter + Pose Line-Art + Binary X-Ray
- **Single-Source Script Workflow**: Write your talking-head script once and generate `PROMPTER.zppose` (in-camera flip-screen slides), `vlog_01.txt` (timed C99 HUD cues), `vlog_01.srt` (CapCut / Jianying / Premiere subtitles), and `vlog_01.edl` (DaVinci Resolve timeline markers).
- **Pose Line-Art + Safe Zones**: Extract clean `640×480` contours from any reference frame overlaid with exact `9:16` Douyin / Xiaohongshu UI safe zones.
- **Hardware-Verified Binary Transparency**: Inspect every byte of `.zplook` and `.zppose` bundles (file & entry CRC32, curve monotonicity, highlight ceiling, RLE compression ratio) directly in Tab 5 or via `zve10-creator inspect`.

<p align="center">
  <img src="assets/example_lcd_prompter_hud.png" alt="Live 640x480 Flip-Screen Teleprompter and Dual HUD Preview" width="430" />
  &nbsp;
  <img src="assets/example_pose_lineart.png" alt="Real 640x480 Extracted Pose Line-Art with 9:16 Social Safe Zone" width="430" />
</p>

<p align="center">
  <img src="assets/example_binary_xray_v3.png" alt="Visual Studio v3 Tab 5: .zplook Binary X-Ray SVG Tone Curves and Sony M01.XML Sidecar Parser" width="900" />
</p>

---

## Quickstart & Reproducible Commands

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# Launch Visual Studio v3 & auto-open browser (or double-click Launch_ZVE10_CreatorOS.bat on Windows)
zve10-creator web --open

# Read-only USB hardware readiness check for connected Sony ZV-E10
zve10-creator doctor

# Print 6 ZV-E10 Scene Wizard camera setups & PP7/PP8/PP10 exposure guides
zve10-creator scenes
zve10-creator pp-guide

# Grade sample photos + render 3-panel False-Color IRE or multi-shot batch QC contact sheet
zve10-creator grade examples/samples/cafe_vlog_portrait.jpg --look portra_400_skin -o portrait_ire.png
zve10-creator qc-batch examples/samples/cafe_vlog_portrait.jpg examples/samples/tokyo_golden_street.jpg -o batch_qc.png

# Generate a full SHA-256 verified SD-card creator pack (20 looks + prompter + SRT/EDL + LUTs)
zve10-creator demo -o ./my_zve10_sd

# Binary X-Ray inspect any .zplook, .zppose, or Sony C0001M01.XML sidecar
zve10-creator inspect ./my_zve10_sd/ZPLOOK/CREATOR_PRO_20.zplook

# Safety-first SD card sync (dry-run by default; --apply auto-backs up old config & never touches DCIM/PRIVATE)
zve10-creator sd-install ./my_zve10_sd G:\
zve10-creator sd-install ./my_zve10_sd G:\ --apply
```

### Generated SD-Card Layout (`zve10-creator demo`)

```text
my_zve10_sd/
├── ZPLOOK/CREATOR_PRO_20.zplook    # 20 Highlight-Safe film, cinema & Log recipes (ZPLOOK01 + CRC32)
├── ZPPOSE/PROMPTER.zppose          # Flip-screen teleprompter deck (ZPPOS01 + 2-bit RLE + CRC32)
├── ZPPOSE/SAFEZONES.zppose         # Douyin 9:16, XHS 9:16, XHS 3:4, 2.39:1 Scope, 16:9, 4:3, 1:1
├── PROMPTER/vlog_01.txt            # Timed script cues for smooth auto-scroll C99 HUD
├── PROMPTER/vlog_01.srt            # Timed SRT subtitles for CapCut / Jianying / Premiere / DaVinci
├── PROMPTER/vlog_01.edl            # CMX 3600 EDL timeline markers for DaVinci Resolve / Premiere
├── CINE_LUTS/*.cube                # Standard 3D .cube LUTs for NLE & OBS preview
├── FALSECOLOR.TXT                  # Skin-tone & highlight-clipping false color IRE thresholds
├── CREATOR_PRESETS.json            # One-tap Vlog / Street Film / Portrait scene presets
└── MANIFEST.sha256                 # Full SHA-256 integrity manifest
```

---

## Portable C99 HUD Modules (`hud_modules/`)

Clean-room C99 layout and state-machine modules built for `640×480` `RGBA4444` overlays with native `rot180` flip-screen coordinate mirroring, compiled and verified on every commit with `gcc -std=c99 -Wall -Wextra -Werror`:

- [`hud_modules/overlay_prompter.c`](hud_modules/overlay_prompter.c) — REC-linked auto-scrolling teleprompter with W/T zoom rocker speed/slide control.
- [`hud_modules/overlay_level_hist.c`](hud_modules/overlay_level_hist.c) — Simultaneous 32-bin RGB histogram + digital electronic level in the side margins.
- [`hud_modules/overlay_safezone.c`](hud_modules/overlay_safezone.c) — Douyin/XHS `9:16` safe-zone calculator + one-tap Creator Scene Presets.
- [`hud_modules/test_hud_host.c`](hud_modules/test_hud_host.c) — Full host invariant test harness.

## Safety Architecture

- **Strictly Read-Only on Camera USB**: `doctor` queries Windows SetupAPI (`VID_054C`) in read-only mode and never writes camera flash or NVRAM.
- **Zero-Touch Media Protection**: `sd-install` defaults to `--dry-run`, verifies `MANIFEST.sha256` before and after transfer, archives any existing `ZPLOOK`/`ZPPOSE`/`PROMPTER` folders into `.zve10_creator_backup/<timestamp>/`, and never modifies `DCIM/` or `PRIVATE/`.

## License

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

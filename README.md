<div align="center">

# ZVE10-CreatorOS

**The All-in-One Open Creator Workbench, Flip-Screen Teleprompter, Dual Histogram+Level HUD, 9:16 Safe-Zone & Highlight-Safe Film Lab for Sony ZV-E10.**

Zero firmware reflashing required · Bit-exact `.zplook` & `.zppose` compatible · Portable C99 HUD modules + Local Web Studio.

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#portable-c99-hud-modules)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

English | [简体中文](README_CN.md)

<br />

![ZVE10-CreatorOS Demo](assets/demo.gif)

</div>

---

## Why `ZVE10-CreatorOS`?

Existing ZV-E10 community plugins unlocked incredible capabilities (film LUT drawers, pose overlays, OpenGate), yet **real creators still hit 5 huge daily walls**:

| Creator Pain Point | Existing CLI Tools | **ZVE10-CreatorOS** |
| :--- | :--- | :--- |
| **Talking-head teleprompter on 180° flip screen** | None — buy a \$50 external teleprompter rig | **Built-in!** Compiles Chinese/English scripts into `PROMPTER/*.txt` **AND** binary `.zppose` decks that flip via W/T zoom rocker today (0 reflashing!) |
| **9:16 Douyin / Xiaohongshu / Reels UI dead zones** | Generic 9:16 box only | **Exact platform dead-zone guides** (right like/comment column + bottom caption bar + rule-of-thirds eye-line) |
| **Simultaneous Histogram + Electronic Level** | Stock ZV-E10 forces choosing one or the other | **Dual HUD C99 module (`overlay_level_hist.c`)** placed in side margins with zero overlap on the 9:16 center frame |
| **Film looks clipping highlights or turning skin reddish** | Raw curves clip bright sky / warm skin | **12 Highlight-Safe Film Recipes** with soft-shoulder roll-off + anti-red skin matrix guard + `.cube` / reference-photo importer |
| **Beginner fear of CLI commands & corrupted SD files** | Manual scripts | **Local Interactive Web Studio**, read-only USB readiness doctor (`VID_054C`), & mandatory **`MANIFEST.sha256` + CRC32 verification** |

> **100% Clean-Room & Safety First**: Zero proprietary firmware blobs, zero NVRAM/flash writes. All PC tools are read-only on USB and stage CRC32 + SHA256 verified files cleanly for your SD card.

---

## Quickstart

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 1. Check connected Sony ZV-E10 USB readiness (read-only)
zve10-creator doctor

# 2. Generate a complete verified SD-card pack + 640x480 LCD preview PNG
zve10-creator demo -o ./my_zve10_sd

# 3. Compile your own Douyin / XHS / YouTube script into a flip-screen .zppose deck
zve10-creator prompter examples/vlog_script_cn.txt -o ./prompter_out

# 4. Launch the zero-dependency interactive Local Web Studio
zve10-creator web
```

### Generated SD-Card Layout (`zve10-creator demo`)

```text
my_zve10_sd/
├── ZPLOOK/CREATOR_PRO_12.zplook    # 12 Highlight-Safe film recipes (ZPLOOK01 + CRC32)
├── ZPPOSE/PROMPTER.zppose          # Zero-reflash flip-screen teleprompter deck (ZPPOS01 + RLE + CRC32)
├── ZPPOSE/SAFEZONES.zppose         # Douyin 9:16, XHS 9:16, XHS 3:4, 2.39:1 Scope, 16:9, 4:3, 1:1
├── PROMPTER/vlog_01.txt            # Timed script cues for smooth auto-scroll C99 HUD
├── CINE_LUTS/*.cube                # Standard 3D .cube LUTs for DaVinci / Premiere / OBS preview
├── FALSECOLOR.TXT                  # Skin-tone & highlight-clipping false color IRE table
├── CREATOR_PRESETS.json            # One-tap Vlog / Street Film / Portrait scene presets
└── MANIFEST.sha256                 # Full SHA256 integrity manifest
```

---

## 12 Signature Highlight-Safe Film Recipes

Every built-in recipe applies a **monotonic 96-point soft-shoulder highlight roll-off curve** and an **anti-red skin-tone matrix guard** (except true Rec.709 luminance monochrome `Acros True Mono`):

- `Classic Chrome Safe` (`CC-SF`) · `Classic Neg Daylight` (`CN-DL`) · `Ricoh GR Pos Roll-Off` (`GR-RO`)
- `Portra 400 Skin Pro` (`PT400`) · `CineStill 800T Night` (`CS800`) · `Acros True Mono` (`ACROS`)
- `HK Emerald Cinema` (`HK-EM`) · `Tokyo Airy Cyan` (`TK-CY`) · `Kodachrome 64 Warm` (`KC-64`)
- `Vlog Studio Clean` (`VLOG1`) · `Teal & Orange Blockbuster` (`TO-PR`) · `S-Log3 Rec709 Monitor` (`SL3-M`)

You can also import **any `.cube` 3D LUT** (`parse_cube_to_look`) or **extract a custom film look from any reference photo** (`match_reference_photo_to_look`) and export directly to `.zplook` + `.cube`.

---

## Portable C99 HUD Modules (`hud_modules/`)

Clean-room C99 layout and state-machine modules built for `640×480` `RGBA4444` camera overlays with native `rot180` flip-screen coordinate mirroring:

- [`hud_modules/overlay_prompter.c`](hud_modules/overlay_prompter.c) — REC-linked auto-scrolling teleprompter with W/T zoom rocker speed/slide control.
- [`hud_modules/overlay_level_hist.c`](hud_modules/overlay_level_hist.c) — Simultaneous RGB histogram + digital electronic level positioned outside the center 9:16 frame.
- [`hud_modules/overlay_safezone.c`](hud_modules/overlay_safezone.c) — Douyin/XHS 9:16 dead-zone calculator + one-tap Creator Scene Presets (`Vlog`, `Street Film`, `Portrait`).
- [`hud_modules/test_hud_host.c`](hud_modules/test_hud_host.c) — Verified on every push in GitHub Actions with `gcc -std=c99 -Wall -Wextra -Werror`.

## License

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

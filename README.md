<div align="center">

# ZVE10-CreatorOS v2.0

**The Foolproof 1-Click Creator Assistant & Pro Studio for Sony ZV-E10.**

Double-click [`点我启动_ZVE10傻瓜助手.bat`](点我启动_ZVE10傻瓜助手.bat) / [`Launch_ZVE10_CreatorOS.bat`](Launch_ZVE10_CreatorOS.bat) → **3-Step 1-Click SD Install or ZIP** · **Auto-Pilot Photo Doctor (0–100 Score + Top-3 Visual Looks + Save HD JPG)** · **Phone-Ready Copy-Settings Cheat Cards** · **Safe Read-Only SD Media Organizer** · **1-Click Pro Studio Toggle (6 Power Tabs)**.

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#portable-c99-hud-modules)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

English | [简体中文](README_CN.md)

<br />

![ZVE10-CreatorOS v2.0 Foolproof Easy Mode Showcase](assets/demo.gif)

**Full HD Showcase Videos (100% Real Engine Output):**
[16:9 Widescreen Showcase MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 Vertical Showcase MP4](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## Foolproof Easy Mode (Default Landing Screen — Zero Jargon!)

Open the app with a double-click (or `zve10-creator easy`) and solve the 4 biggest daily Sony ZV-E10 headaches immediately:

### 1. Three-Step 1-Click Setup (Auto-Detect SD Card or 1-Click ZIP)
1. **Tap what you are shooting today**: Indoor Talking Head · Street Film · Cafe/Night Portrait · Desktop Unboxing · Cinema S-Log2.
2. **Paste your script (optional)**: Automatically compiles in-camera flip-screen `PROMPTER.zppose`, CapCut/Premiere `.srt` subtitles, DaVinci `.edl` markers, plus a **Fullscreen Large-Text Teleprompter Rehearsal Modal** (Spacebar pause, speed slider, mirror flip).
3. **Click one big button**: Auto-detects mounted Sony SD cards and installs with automatic backup & SHA-256 verification (never touches `DCIM/` or `PRIVATE/`) — or click **Download Complete ZIP** when your SD card isn't plugged in.

<p align="center">
  <img src="assets/example_easy_mode_top.png" alt="ZVE10-CreatorOS v2.0 Foolproof Easy Mode — 3-Step 1-Click Installer" width="900" />
</p>

---

### 2. Auto-Pilot Photo Doctor + Top-3 Visual Look Picker & Safe SD Media Organizer
- **Drop any photo for instant plain-language feedback**: Get a `0–100` exposure health score, actionable EV tips, and **3 automatically matched film looks** rendered side-by-side — click any look you like to **save the full-res graded JPG** directly or export `.cube`/`.zplook`.
- **1-Click Safe Sony SD Media Organizer**: Automatically pulls 4K videos out of buried `PRIVATE/M4ROOT/CLIP/` folders (preserving paired `M01.XML` gyro/gamma sidecars!) and `DCIM/` JPG/RAW files into clean `YYYY-MM-DD/{视频_MP4,照片_JPG,照片_RAW}` folders — **strictly read-only copy, never deletes SD card originals**.

<p align="center">
  <img src="assets/example_easy_mode_doctor.png" alt="Auto-Pilot Photo Doctor Top-3 Looks and Safe Sony SD Media Organizer" width="900" />
</p>

---

### 3. Phone-Ready Sony ZV-E10 Copy-Settings Cheat Card
Pick your shooting goal and download a crisp vertical phone PNG card with exact Sony ZV-E10 menu steps and beginner pitfall reminders — save it to your phone album and dial settings in seconds on location.

<p align="center">
  <img src="assets/example_phone_cheatcard.png" alt="Phone-Ready Sony ZV-E10 Menu Copy-Settings Cheat Card" width="380" />
</p>

---

## 1-Click Pro Studio Toggle (All 6 Power-User Tools Included)

Click **Pro Studio (`🔧 专业工坊`)** in the top bar anytime to unlock the full 6-tab pro workbench:
- **20 Highlight-Safe Film, Cinema & Log Recipes** + draggable Before/After split-screen curtain + 6-parameter custom slider Look Designer + Reference Photo Auto-Color Match
- **Broadcast Exposure Scopes**: False-Color IRE, Zebra 95%+ Highlights, Zebra 52–62 IRE Skin Band, 3-channel RGB Parade waveform, and `qc-batch` contact sheets
- **640×480 Flip-Screen LCD Simulator & Pose Line-Art `.zppose` Studio** (with `9:16` Douyin/XHS safe zones)
- **Binary X-Ray Inspector** (`.zplook` 96-pt SVG tone curves & CRC32, `.zppose` previews) + **Sony `M01.XML` Sidecar Parser** + **180° Shutter Rule Calculator**

<p align="center">
  <img src="assets/example_color_lab_v3.png" alt="Pro Studio: Interactive Split-Screen Color Lab, RGB Parade, and 6-Slider Designer" width="440" />
  &nbsp;
  <img src="assets/example_zebra_parade.png" alt="Zebra 95%+ Highlights, 52-62 IRE Skin Band, and RGB Parade" width="440" />
</p>

---

## Quickstart

**Option A — Zero-Install Prebuilt Pack (Fastest)**:
Download `ZVE10_CreatorOS_v2_SD.zip` and `ZVE10_cheatcard_talking_head.png` directly from [GitHub Releases](https://github.com/RichardoMrMu/ZVE10-CreatorOS/releases/latest) and copy the extracted folders onto your SD card root.

**Option B — Local Foolproof App (1-Click Windows Launcher or CLI)**:
```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# Launch Foolproof Easy Mode directly in your browser (or double-click Launch_ZVE10_CreatorOS.bat)
zve10-creator easy

# Export phone cheat card PNG or 1-click ready-to-unzip SD starter ZIP
zve10-creator cheatcard --goal talking_head -o ZVE10_cheatcard.png
zve10-creator zip-pack --goal talking_head -o ZVE10_SD_Pack.zip

# Safe read-only Sony SD card media organizer (dry-run by default; --apply copies without deleting originals)
zve10-creator organize G:\ D:\Videos\ZVE10_Organized
zve10-creator organize G:\ D:\Videos\ZVE10_Organized --apply
```

## Portable C99 HUD Modules (`hud_modules/`)

Clean-room C99 layout modules for `640×480` `RGBA4444` overlays with native `rot180` flip-screen mirroring (`gcc -std=c99 -Wall -Wextra -Werror` verified on every commit): `overlay_prompter.c`, `overlay_level_hist.c`, `overlay_safezone.c`, `test_hud_host.c`.

## Safety Architecture

- **Read-Only on Camera USB & SD Media**: Never writes camera flash/NVRAM; `organize` only copies media and never deletes SD card files.
- **Backup-First SD Sync**: Automatically archives existing `ZPLOOK`/`ZPPOSE`/`PROMPTER` into `.zve10_creator_backup/<timestamp>/`, verifies `MANIFEST.sha256`, and never modifies `DCIM/` or `PRIVATE/`.

## License

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

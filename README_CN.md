<div align="center">

# ZVE10-CreatorOS v1.0

**专为 Sony ZV-E10 打造的开源全链路创作者工作台：6 大标签 Visual Studio v3 · 20 套高光安全胶片与 Log 配方 · 6 维自定义滑块设计器 · 翻转屏提词器 + SRT/EDL 字幕标记 · 广播级伪色 IRE / 斑马纹 / RGB 波形 · 构图线稿 `.zppose` · 二进制透视仪 · 便携 C99 HUD。**

Windows 双击启动（`Launch_ZVE10_CreatorOS.bat`）· 零 Node/npm 依赖 · USB 只读自检与 SHA-256 自动备份安全同步。

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#c99-机内-hud-模块)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) | 简体中文

<br />

![ZVE10-CreatorOS v1.0 真实引擎演示](assets/demo.gif)

**高清实录演示视频（100% 真实引擎渲染输出）：**
[16:9 横屏完整演示 MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 竖屏演示 MP4（适配抖音/小红书）](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## v1.0 六大核心能力与真实样例

### 1. 零依赖 Visual Studio v3 工作台 + Windows 双击启动
双击 [`Launch_ZVE10_CreatorOS.bat`](Launch_ZVE10_CreatorOS.bat)（或执行 `zve10-creator web --open`）即刻在浏览器打开暗黑专业影院风本地工作台（`http://127.0.0.1:8765`，支持中英双语切换）：
- **Tab 1 · 6 大场景机身向导 & USB/SD 硬件自检**：点击场景（室内口播 / 黄金时刻扫街 / 夜景霓虹 / 自然人像 / S-Log2 大光比 / 桌面数码开箱）直接给出完整快门、光圈、ISO、图像配置文件、斑马纹与安全区配置；原生 Win32 SetupAPI 只读检测 `VID_054C` 相机并支持安全 SD 卡一键预演与写入。
- **Tab 2 · 20 款实时调色工坊 & 6 维滑块设计器**：可拖动原图/调色分屏幕布，一键切换 **调色直出 / 广播伪色 IRE / 95%+ 高光斑马纹 / 52–62 IRE 肤色斑马纹**，下方实时渲染三通道 **RGB Parade 波形图**；支持 6 维参数滑块零代码定制配方与 **参考图以图仿色**，一键导出 `.zplook` 和 `.cube`。
- **Tab 3 · 翻转屏提词器 + 浏览器滚词排练 + SRT/EDL 导出**：粘贴口播稿一份多用，实时生成带真实照片底图的 `640×480` 模拟屏与浏览器镜像排练器，并同源导出机内 `PROMPTER.zppose`、剪映/PR `.srt` 字幕和达芬奇 CMX 3600 `.edl` / `.csv` 时间线标记。
- **Tab 4 · 构图线稿 `.zppose` 实时工坊**：上传任意人像姿势或产品构图参考图，滑动阈值实时提取 `640×480` 2-bit RLE 透明线稿并叠加 `9:16` 抖音/小红书安全区与 180° 翻转预览。
- **Tab 5 · 二进制透视仪 & 索尼 `M01.XML` 元数据解析**：拖拽任意 `.zplook` 或 `.zppose` 即时校验文件/条目 CRC32、绘制 96 点高光软肩 SVG 曲线、核验红通道肤色护盾；支持解析索尼机身旁挂 `C0001M01.XML` 与 JSON 元数据。
- **Tab 6 · ZV-E10 PP7/PP8/PP10 指南 & 180° 快门速算器**：内置 24p/25p/30p/60p/120p 180° 快门法则计算器与索尼 8-bit 常用图像配置文件基准 ISO/曝光速查卡。

<p align="center">
  <img src="assets/example_web_studio_live.png" alt="Visual Studio v3 Tab 1：6大场景向导、只读 USB 自检与安全 SD 同步" width="900" />
</p>

<p align="center">
  <img src="assets/example_color_lab_v3.png" alt="Visual Studio v3 Tab 2：交互分屏调色工坊、RGB Parade 波形与 6 维自定义滑块设计器" width="900" />
</p>

---

### 2. 20 套高光安全胶片 & Log 色彩引擎 + 专业曝光实验室
- **20 款内置配方**：每套配方均结合 `3×3` 定点色彩矩阵、96 点单调软肩高光 Roll-Off 曲线与 Anti-Red 肤色护盾（黑白配方采用纯亮度矩阵）：
  - *胶片与电影感（17 套）*：`Classic Chrome Safe` · `Classic Neg Daylight` · `Ricoh GR Pos Roll-Off` · `Portra 400 Skin Pro` · `CineStill 800T Night` · `Acros True Mono` · `HK Emerald Cinema` · `Tokyo Airy Cyan` · `Kodachrome 64 Warm` · `Vlog Studio Clean` · `Teal & Orange Blockbuster` · `Natural Medium-Format` · `Print 2383 Cinema` · `Silver Microcontrast Mono` · `Eterna Cinema Soft` · `Golden Hour Glow` · `Neon Rain Night`
  - *ZV-E10 8-bit Log/HDR 监看（3 套）*：`S-Log2 Rec709 Natural (PP7)` · `S-Log3 Rec709 Monitor (PP8)` · `HLG3 Rec709 Vivid (PP10)`
- **伪色 IRE + 斑马纹 + RGB 波形 + 批量质检**：精准定位 **粉色 52–62 IRE 肤色健康区**、**红色 >95/96 IRE 过曝高光**、实时 R/G/B 通道溢出百分比，并可通过 `zve10-creator qc-batch` 一键输出多图曝光质检联系表。

<p align="center">
  <img src="assets/example_portrait_grading_ire.png" alt="窗边口播人像 Portra 400 Skin Pro 实时调色与伪色 IRE 分析" width="900" />
</p>

<p align="center">
  <img src="assets/example_zebra_parade.png" alt="街景 95%+ 过曝斑马纹、人像 52-62 IRE 肤色斑马纹与三通道 RGB Parade 波形" width="900" />
</p>

---

### 3. 翻转屏提词器 + 构图线稿 + 二进制透视仪

<p align="center">
  <img src="assets/example_lcd_prompter_hud.png" alt="640x480 翻转屏提词器与双联 HUD 真实样例" width="430" />
  &nbsp;
  <img src="assets/example_pose_lineart.png" alt="640x480 真实人像提取构图线稿叠加 9:16 抖音安全区" width="430" />
</p>

<p align="center">
  <img src="assets/example_binary_xray_v3.png" alt="Visual Studio v3 Tab 5：.zplook 二进制透视 96 点 SVG 曲线与索尼 M01.XML 解析" width="900" />
</p>

---

## 30 秒上手与可复现命令

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 启动本地 Visual Studio v3 并自动打开浏览器（Windows 也可直接双击 Launch_ZVE10_CreatorOS.bat）
zve10-creator web --open

# 只读检测已连接的 Sony ZV-E10 USB 状态（绝不碰闪存）
zve10-creator doctor

# 查看 6 大场景一键机身配置与 PP7/PP8/PP10 曝光速查表
zve10-creator scenes
zve10-creator pp-guide

# 体验真实样片调色 + 伪色 IRE 三联图，或批量生成多图曝光质检联系表
zve10-creator grade examples/samples/cafe_vlog_portrait.jpg --look portra_400_skin -o portrait_ire.png
zve10-creator qc-batch examples/samples/cafe_vlog_portrait.jpg examples/samples/tokyo_golden_street.jpg -o batch_qc.png

# 一键生成带 SHA-256 校验的完整 SD 卡创作者资源包（20款Look + 提词器 + SRT/EDL + LUT）
zve10-creator demo -o ./my_zve10_sd

# 二进制透视校验任意 .zplook / .zppose 或解析索尼 M01.XML
zve10-creator inspect ./my_zve10_sd/ZPLOOK/CREATOR_PRO_20.zplook

# 安全预演 / 自动备份写入已挂载 SD 卡（绝不修改 DCIM/PRIVATE）
zve10-creator sd-install ./my_zve10_sd G:\
zve10-creator sd-install ./my_zve10_sd G:\ --apply
```

## C99 机内 HUD 模块（`hud_modules/`）

净室 C99 便携实现（对齐 `640×480`、`RGBA4444` 16 阶色板与 `rot180` 翻转屏坐标），每次提交均在 GitHub Actions 用 `gcc -std=c99 -Wall -Wextra -Werror` 编译并执行全部不变量单测：
- `overlay_prompter.c`：REC 联动自动滚词 + W/T 变焦拨杆调速/切卡
- `overlay_level_hist.c`：双联 32 阶实时直方图（含高光/暗部溢出告警）+ 电子水平仪
- `overlay_safezone.c`：抖音/小红书 9:16 安全区计算 + 博主一键场景预设

## 安全原则

- **USB 全程只读**：`doctor` 仅通过 Win32 SetupAPI 读取设备状态，绝不触碰相机闪存或 NVRAM。
- **零触碰媒体原片**：`sd-install` 默认 dry-run 预演，写入前先验 `MANIFEST.sha256` 并把旧配置备份至 `.zve10_creator_backup/<时间戳>/`，绝不触碰 `DCIM/` 与 `PRIVATE/`。

## 开源协议

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

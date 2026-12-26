<div align="center">

# ZVE10-CreatorOS

**专为 Sony ZV-E10 打造的开源创作者工作台：翻转屏提词器 · 双联直方图与电子水平仪 HUD · 9:16 社交安全区 · 14 套高光安全胶片与 Log 色彩引擎 · 广播级伪色 IRE 曝光分析 · 本地可视化 Web Studio。**

原生 `.zplook` / `.zppose` 二进制打包与 CRC32 校验 · 便携 C99 `640×480` HUD 模块 · 只读 USB 硬件自检与 SHA-256 自动备份同步。

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#c99-机内-hud-模块)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) | 简体中文

<br />

![ZVE10-CreatorOS 真实引擎演示](assets/demo.gif)

**高清实录演示视频（100% 真实引擎渲染输出）：**
[16:9 横屏完整演示 MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 竖屏演示 MP4（适配抖音/小红书）](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## 核心特色能力与真实样例

### 1. 180° 翻转屏提词器 + 9:16 社交安全区 + 双联 HUD
- **贴近镜头轴线的提词卡编译**：粘贴任意中英文口播稿，自动切分节奏并同时输出 `PROMPTER/*.txt` 定时字幕与带 CRC32 校验的二进制 `PROMPTER.zppose`（`ZPPOS01` 2-bit RLE 压缩），支持 180° 自拍翻转镜像。
- **9:16 抖音 / 小红书防遮挡安全区**：精准标出右侧点赞评论栏、底部文案区以及 `3:4` / `2.39:1` / `16:9` / `4:3` / `1:1` 常用画幅框。
- **双联实时直方图 + 电子水平仪 HUD**：C99 `640×480` `RGBA4444` 模块将 32 阶实时直方图与电子水平仪分别布置在 9:16 画面左右留白区，同屏清晰呈现曝光与水平倾角。

<p align="center">
  <img src="assets/example_lcd_prompter_hud.png" alt="640x480 翻转屏提词器与双联 HUD 真实样例" width="680" />
</p>

---

### 2. 14 套高光安全胶片 & Log 色彩引擎 + 广播级伪色 IRE 曝光分析
- **高光软肩 Roll-Off + 肤色护盾**：每套配方均结合 `3×3` 定点色彩矩阵、96 点单调软肩高光 Roll-Off 曲线与红通道肤色防过饱和保护（黑白配方 `Acros True Mono` 采用纯 Rec.709 亮度矩阵）。
- **ZV-E10 8-bit 专属 Log/HDR 监看**：内置 **PP7 S-Log2**、**PP8 S-Log3**、**PP10 HLG3** 与 **口播直出** 四套拍摄参数速查表（基准 ISO、目标 EV 与斑马纹阈值）及对应监看配方。
- **广播级伪色 IRE 热力图 + EV 建议**：离线对真实 JPG/PNG 画面秒级输出曝光诊断——**粉色 52–62 IRE 肤色健康区**、**绿色 38–48 IRE 18% 灰**、**橙色 88–96 IRE 高光预警**、**红色 >96 IRE 过曝**，并自动给出 EV 调整建议。
- **`.cube` 3D LUT 与参考图吸色**：支持将任意 `.cube` LUT 转为机内 `.zplook`，也支持从参考图自动提取色彩配方并同步导出 `.cube` 供达芬奇 / PR / OBS 使用。

<p align="center">
  <img src="assets/example_portrait_grading_ire.png" alt="窗边口播人像 Portra 400 Skin Pro 实时调色与伪色 IRE 分析" width="900" />
</p>

<p align="center">
  <img src="assets/example_street_rolloff_ire.png" alt="黄金时刻高反差街景高光 Roll-Off 与伪色 IRE 分析" width="900" />
</p>

---

### 3. 零依赖本地可视化 Web Studio v2 与安全备份同步
- **浏览器打开即用（`zve10-creator web`）**：在 `http://127.0.0.1:8765` 一站式完成实机 USB 只读检测（原生 Win32 SetupAPI 识别 `VID_054C`）、实时 640×480 翻转屏提词预览、实拍样片上传调色与伪色 IRE 分析，以及一键下载 `.zplook` / `.zppose`。
- **硬件与存储安全设计**：PC 端对相机 USB 全程只读，绝不触碰相机闪存或 NVRAM；`sd-install` 默认 dry-run 预演，写入前先验 `MANIFEST.sha256` 并自动将旧配置备份至 `.zve10_creator_backup/<时间戳>/`，绝不修改 `DCIM/` 与 `PRIVATE/` 下的任何照片视频，拷贝完成后逐文件复验 SHA-256。

<p align="center">
  <img src="assets/example_web_studio_live.png" alt="ZVE10-CreatorOS Visual Studio v2 实机运行截图" width="900" />
</p>

---

## 30 秒上手与可复现样例命令

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 1. 只读检测已连接的 Sony ZV-E10 USB 状态
zve10-creator doctor

# 2. 直接用内置真实样片体验实时调色 + 广播级伪色 IRE 三联分析图
zve10-creator grade examples/samples/cafe_vlog_portrait.jpg --look portra_400_skin -o portrait_ire.png
zve10-creator grade examples/samples/tokyo_golden_street.jpg --look gr_pos_rolloff -o street_ire.png

# 3. 查看索尼 ZV-E10 PP7 / PP8 / PP10 曝光与斑马纹速查表
zve10-creator pp-guide

# 4. 一键生成带 SHA-256 完整性校验的 SD 卡创作者资源包
zve10-creator demo -o ./my_zve10_sd

# 5. 启动零依赖本地可视化 Web 工作台
zve10-creator web

# 6. 安全预演 / 备份写入已挂载的 SD 卡
zve10-creator sd-install ./my_zve10_sd G:\
zve10-creator sd-install ./my_zve10_sd G:\ --apply
```

## C99 机内 HUD 模块（`hud_modules/`）

净室 C99 便携实现（对齐 `640×480`、`RGBA4444` 16 阶色板与 `rot180` 翻转屏坐标），每次提交均在 GitHub Actions 用 `gcc -std=c99 -Wall -Wextra -Werror` 编译并执行全部不变量单测：
- `overlay_prompter.c`：REC 联动自动滚词 + W/T 变焦拨杆调速/切卡
- `overlay_level_hist.c`：双联实时直方图（含高光/暗部溢出告警）+ 电子水平仪
- `overlay_safezone.c`：抖音/小红书 9:16 安全区计算 + 博主一键场景预设

## 开源协议

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

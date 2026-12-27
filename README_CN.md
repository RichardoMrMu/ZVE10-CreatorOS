<div align="center">

# ZVE10-CreatorOS v3.0（安全增强路线版）

**专为 Sony ZV-E10 一代 / 二代打造的零刷机安全创作助手 + 计算摄影工坊 + 专业工作台：绝不刷固件、零变砖与保修风险、傻瓜 3 秒上手。**

Windows 双击 [`点我启动_ZVE10傻瓜助手.bat`](点我启动_ZVE10傻瓜助手.bat) 即开 → **超级连拍智能挑片 / 多帧降噪 MFNR / 景深合成** · **7 模式 × 4 画幅无损双重曝光** · **直方图 + 电子水平仪同屏 HUD** · **格式化前 SHA-256 逐文件验真** · **手机免装 App 局域网直存相册 (`/mobile`)** · **3 步一键装 SD 卡 & 6 大专业工坊**。

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#c99-机内-hud-模块)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) | 简体中文

<br />

![ZVE10-CreatorOS v2.0 傻瓜一键版实录演示](assets/demo.gif)

**高清实录演示视频（100% 真实引擎与界面实录）：**
[16:9 横屏演示 MP4](assets/zve10_showcase_landscape_16x9.mp4) · [9:16 竖屏演示 MP4（适配抖音/小红书）](assets/zve10_showcase_vertical_9x16.mp4)

</div>

---

## 打开即用「⚡ 傻瓜一键模式」（零术语 · 解决 4 大核心痛点）

### 1. 三步一键装机（自动认 SD 卡，没插卡也能直接下 ZIP）
1. **点选今天拍什么**：室内口播 / 户外扫街 / 探店夜景 / 桌面开箱 / 电影感 S-Log2，一键配好所有配色、安全区和相机参数。
2. **贴入你的口播词（可跳过）**：自动估算口播时长，一键弹出**全屏大字提词排练器**（空格暂停、可调速、一键镜像），并同步编译机内翻转屏提词卡、剪映/PR `.srt` 字幕与达芬奇 `.edl` 标记。
3. **点大按钮一键装进 SD 卡**：自动发现已插好的索尼 SD 卡，写入前自动备份旧配置到 `.zve10_creator_backup/` 并做 SHA-256 校验，**绝不触碰你拍的任何照片视频**；没插卡直接点蓝色按钮下载完整装机 ZIP 包！

<p align="center">
  <img src="assets/example_easy_mode_top.png" alt="ZVE10-CreatorOS v2.0 傻瓜一键模式首屏：3步一键装机" width="900" />
</p>

---

### 2. 拍完废片大白话体检 + 自动挑 3 款最佳胶片色 & 一键安全导卡整理
- **拖一张照片进来，秒出答案**：不再给冷冰冰的术语，直接给出 **0–100 曝光健康分** 和大白话下次调参建议（例如“天空高光略过曝，把曝光补偿拨轮向左拧 -0.7 EV”），同时自动挑出最搭这张照片的 **3 款胶片风格** 4 列并排展示——**哪张好看直接点「存高清成品图」发小红书/朋友圈**，或顺手导出 `.cube` / `.zplook`！
- **告别 `PRIVATE/M4ROOT/CLIP` 八层目录找素材**：插卡点两下，严格只读把卡里的 4K 视频（自动保留同名的 `M01.XML` 陀螺仪/Gamma 旁挂文件！）、JPG 和 RAW 按拍摄日期自动整理复制到电脑 `YYYY-MM-DD/{视频_MP4,照片_JPG,照片_RAW}`，**绝不删 SD 卡原片**。

<p align="center">
  <img src="assets/example_easy_mode_doctor.png" alt="自动废片体检打分、TOP 3 胶片选片墙与一键安全导卡整理" width="900" />
</p>

---

### 3. 索尼 ZV-E10 中文菜单「抄作业卡」（一键存手机相册）
选好拍摄场景自动生成高清竖版手机图，按索尼 ZV-E10 真实中文菜单一步步写好拨盘、画质、快门/光圈/ISO 和防踩坑提醒，出门拍摄掏出手机照着拧就行。

<p align="center">
  <img src="assets/example_phone_cheatcard.png" alt="索尼 ZV-E10 室内口播中文菜单手机抄作业卡" width="380" />
</p>

---

### 4. 安全增强路线工坊 v3.0（绝不刷机 · ZV-E10 一代 / 二代全通用）
全程不进相机工程模式、不写入机身闪存、对 SD 卡原片严格只读，零变砖与官方保修风险：
- **超级连拍智能挑片**：按拉普拉斯锐度与高光安全综合打分，自动锁定连拍序列中最清晰的主图并生成对比总览表。
- **夜景多帧降噪 (MFNR) & 微距景深合成 (Focus Stack)**：本地融合 2–8 张连拍显著降低高感噪点，或将近/远焦点合成为全景深清晰成片。
- **无损双重曝光工坊**：支持 7 种经典混合模式（`screen` / `lighten` / `multiply` / `overlay` / `average` / `add` / `soft_light`）× 4 种画幅（`3:2` / `16:9` / `4:3` / `1:1`），原片零改动。
- **直方图 + 电子水平仪同屏 HUD**：左下 32 柱亮度直方图与右下电子水平仪同屏显示，并配套纯 C99 连拍/温控/只读安全锁模块（`overlay_burst_safety.c`）。
- **格式化前 SHA-256 逐文件验真**：格式化 SD 卡前对 `DCIM/`、`PRIVATE/M4ROOT/CLIP/` 及同名 `M01.XML` 旁挂元数据逐字节比对哈希，100% 一致才放行。
- **手机免装 App 直连伴侣 (`/mobile`)**：手机连同一 Wi-Fi 浏览器即开，支持 Web Share / 一键原图直存手机相册与随身抄作业卡，下载接口内置防路径穿越沙箱保护。

---

## 右上角一键切换「🔧 专业工坊」（6 大进阶工具全部保留）
新手日常用「傻瓜模式」3 秒搞定；想深度调色或研究底层，随时点右上角切进 6 大专业工坊：
- **20 套高光安全胶片 & Log 配方** + 可拖动原图/调色分屏幕布 + 6 维自定义滑块 + 电影截图以图仿色
- **广播级曝光监看**：伪色 IRE、95%+ 高光斑马纹、52–62 IRE 肤色斑马纹、三通道 RGB Parade 波形与 `qc-batch` 批量质检
- **640×480 翻转屏模拟器 + 构图线稿 `.zppose` 工坊**（任意参考人像提取透明线稿叠 9:16 安全区）
- **二进制透视仪**（`.zplook` 96 点 SVG 曲线与 CRC32 校验）+ **索尼 `M01.XML` 解析** + **180° 快门计算器**

<p align="center">
  <img src="assets/example_color_lab_v3.png" alt="专业工坊：分屏调色、RGB 波形与 6 维滑块设计器" width="440" />
  &nbsp;
  <img src="assets/example_zebra_parade.png" alt="95%+ 高光斑马纹、52-62 IRE 肤色斑马纹与 RGB Parade" width="440" />
</p>

---

## 最快上手方式

- **方式一（不装任何软件，最快）**：直接到 [GitHub Releases](https://github.com/RichardoMrMu/ZVE10-CreatorOS/releases/latest) 下载开箱即用的 `ZVE10_CreatorOS_v2_SD.zip`（解压拷到 SD 卡根目录）和手机抄作业卡图片！
- **方式二（Windows 双击打开傻瓜助手）**：克隆仓库安装后，双击 [`点我启动_ZVE10傻瓜助手.bat`](点我启动_ZVE10傻瓜助手.bat) 即可自动打开浏览器进入傻瓜模式：

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 一键启动傻瓜模式并自动打开浏览器（Windows 可直接双击 点我启动_ZVE10傻瓜助手.bat）
zve10-creator easy

# 直接生成手机抄作业卡 PNG 或完整装机 ZIP
zve10-creator cheatcard --goal talking_head -o ZVE10_抄作业卡.png
zve10-creator zip-pack --goal talking_head -o ZVE10_一键装机包.zip

# 只读安全整理索尼 SD 卡素材 + 格式化前 SHA-256 逐文件验真
zve10-creator organize G:\ D:\Videos\ZVE10_素材整理 --apply
zve10-creator verify-backup G:\ D:\Videos\ZVE10_素材整理

# 安全增强路线 v3.0 命令行工具（全只读、绝不改原片）
zve10-creator burst-cull burst_01.jpg burst_02.jpg burst_03.jpg --sheet burst_sheet.png
zve10-creator mfnr night_01.jpg night_02.jpg night_03.jpg night_04.jpg -o night_clean.png
zve10-creator focus-stack near.jpg far.jpg -o macro_fused.png
zve10-creator double-exp portrait.jpg street.jpg --mode screen --aspect 3:2 -o double_exp.png
zve10-creator dual-hud photo.jpg -o dual_hud.png
zve10-creator mobile --port 8765
```

## C99 机内 HUD 与安全保护模块（`hud_modules/`）
净室 C99 实现（`640×480`、`RGBA4444`、`rot180` 翻转屏镜像、连拍缓冲与机身温控/只读安全锁 `overlay_burst_safety.c`），每次提交由 CI 用 `gcc -std=c99 -Wall -Wextra -Werror` 严格编译并运行单测。

## 开源协议
[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

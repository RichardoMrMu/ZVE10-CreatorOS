<div align="center">

# ZVE10-CreatorOS v4.3（免安装在线网页工作台 + 全能傻瓜自用版）

**专为 Sony ZV-E10 / ZV-E10 II / A6700 / A7C II 打造的「免安装纯网页工作台 + 一站式零刷机全能套件」：点开网页即用，100% 本地浏览器运算（照片绝不上传服务器）。**

### 🌐 [点此直接打开免安装在线网页版 / Launch Live Web Studio (Zero Install)](https://richardomrmu.github.io/ZVE10-CreatorOS/)
**无需安装 Python、手机电脑点开即用**：拖照片秒出 0–100 曝光体检 & 20 款防过曝胶片色直出高清大图 · 一键导出剪映/达芬奇/机身 `.cube` 3D LUT · 一键保存四大索尼机身「手机参数抄作业卡」竖图 · 翻转屏镜像全屏提词器直出 `.srt` 字幕 · 网页一键打包 `ZVE10_SD_Starter_Pack.zip` · **傻瓜安全批量删废片 & 卡内 `.zve10_trash` 后悔药回收站**！

Windows 桌面完整版双击 [`点我启动_ZVE10傻瓜助手.bat`](点我启动_ZVE10傻瓜助手.bat) 即开 → **装卡/导卡/SHA-256 验真** · **废片体检 + 20 款胶片** · **超级连拍挑片 / MFNR 降噪 / 景深合成 / 包围曝光 HDR / 双重曝光** · **延时去闪烁 & 间隔计算** · **EXIF 拍立得边框** · **自定义键 & MR1-3 映射卡** · **4K M01.XML 剪辑索引** · **SD 卡健康守护 & 一键安全回滚** · **手机免装直连 (`/mobile`)**。

[![Live Web Studio](https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E7%BD%91%E9%A1%B5%E7%89%88-%E5%85%8D%E5%AE%89%E8%A3%85%E7%9B%B4%E5%BC%80-ff6b2b?logo=githubpages&logoColor=white)](https://richardomrmu.github.io/ZVE10-CreatorOS/)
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

### 5. 个人全能自用中心 v4.0（面向长期自用：稳定 · 安全 · 傻瓜全集成）
- **包围曝光 HDR 融合（`hdr-merge`）**：针对 ZV-E10 8-bit 逆光/大光比痛点，2–5 档曝光（`-2/0/+2 EV`）自动融合高光天空与暗部细节，无白边光晕。
- **延时摄影间隔计算 & 自动去闪烁合成（`timelapse`）**：一键算好机身「间隔拍摄功能」的间隔秒数、张数与占用空间，并用滚动中值亮度平滑自动消除日落/云层曝光闪烁，离线直出动图。
- **EXIF 画廊 / 暗黑电影 / 复古拍立得边框（`film-frame`）**：自动读取索尼照片 EXIF（机身/焦段/光圈/快门/ISO）无损生成分享成片。
- **自定义按键 & MR1/2/3 傻瓜映射卡（`button-map`）**：C1、垃圾桶键、Fn 6 格与 MR1–MR3 档位一次配好，出门不再翻菜单，附出门前 60 秒防呆清单。
- **4K `M01.XML` 剪辑总览索引（`clip-audit`）**：只读汇总整卡视频编码、帧率、Gamma、时长、Catalyst Browse 陀螺仪就绪状态并导出 CSV。
- **SD 卡健康守护 & 一键安全回滚（`guardian`）**：实时体检剩余空间、预估 4K 100Mbps/1080p 剩余可录分钟、排查 0 字节异常坏文件，并支持把 `.zve10_creator_backup/` 历史配置带 SHA-256 校验一键回滚（绝不触碰 `DCIM/` / `PRIVATE/`）。
- **傻瓜安全批量删废片 & 卡内后悔药回收站（`batch-delete` + 在线工坊 Tab 5 + 本地傻瓜模式 + `/mobile` 手机直连）**：
  - **5 类常见废片一键智能勾选**：机内删了 JPG 残留的 25MB **孤儿 `.ARW` RAW**（`orphan_raw`）、自动解析 `M01.XML` 揪出的 **`<3秒` 误触 NG 短视频**（`short_ng_clips`）、**忘摘镜头盖全黑片 / 严重失焦糊片 / 死白过曝废片**（`bad_quality_photos`）、**0 字节坏文件 & 孤儿 XML**（`zero_or_corrupt`），以及**已备份到电脑且 SHA-256 100% 验真通过的旧片**（`backed_up_verified`，未备份文件自动锁定保护）。
  - **索尼配对文件连带清理**：删 JPG 自动连带同名 `.ARW`，删 MP4 自动连带 `CxxxxM01.XML` 陀螺仪旁挂与 `THMBNL` 缩略图，告别垃圾残余。
  - **三层防误删后悔药架构**：默认先 Dry-Run 预演 → 确认后先移入卡内 `.zve10_trash/<批次>/` 安全回收站（随时**一键原位恢复**！） → 确认无误再一键清空回收站物理释放空间与 `+4K` 录制分钟。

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

- **方式零（🌐 免安装在线网页版，手机/电脑点开即用，最推荐！）**：直接点击打开 **[ZVE10-CreatorOS 在线工作台 (`richardomrmu.github.io/ZVE10-CreatorOS`)](https://richardomrmu.github.io/ZVE10-CreatorOS/)** —— 无需装 Python，100% 本地浏览器离线级运算（照片绝不离开你的设备），原生适配 **ZV-E10 / ZV-E10 II / A6700 / A7C II**，支持照片体检 + 20 款防过曝胶片直出大图、导出 `.cube` 3D LUT、生成手机参数抄作业卡 PNG、全屏镜像提词导出剪映 `.srt` 字幕，以及一键打包 `ZVE10_SD_Starter_Pack.zip`！
- **方式一（直接下载预编译装机包）**：直接到 [GitHub Releases](https://github.com/RichardoMrMu/ZVE10-CreatorOS/releases/latest) 下载开箱即用的 `ZVE10_CreatorOS_v4.3_SD.zip`（解压拷到 SD 卡根目录）和高清手机抄作业卡图片！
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
# 个人全能自用 v4.0 命令行工具（全只读、零刷机）
zve10-creator hdr-merge dark.jpg mid.jpg bright.jpg -o hdr_fused.jpg
zve10-creator timelapse --target-sec 10 --fps 24 --shoot-min 30
zve10-creator timelapse frame_01.jpg frame_02.jpg frame_03.jpg -o sunset_deflickered.gif
zve10-creator film-frame photo.jpg --style polaroid_film -o photo_framed.jpg
zve10-creator button-map --profile all_round_creator -o ZVE10_按键映射卡.png
zve10-creator clip-audit G:\ --csv-out clips_index.csv
zve10-creator guardian G:\

# 傻瓜安全批量删废片 & 卡内后悔药回收站（默认只读预演；--apply 移入 .zve10_trash，支持 --undo 一键撤销）
zve10-creator batch-delete G:\ --rule orphan_raw --rule short_ng_clips --rule bad_quality_photos
zve10-creator batch-delete G:\ --rule orphan_raw --rule short_ng_clips --apply
zve10-creator batch-delete G:\ --undo
zve10-creator batch-delete G:\ --empty-trash --apply
```

## C99 机内 HUD 与安全保护模块（`hud_modules/`）
净室 C99 实现（`640×480`、`RGBA4444`、`rot180` 翻转屏镜像、连拍温控安全锁 `overlay_burst_safety.c` 与延时/HDR 低电温控守卫 `overlay_timelapse_hdr.c`），每次提交由 CI 用 `gcc -std=c99 -Wall -Wextra -Werror` 严格编译并运行单测。

## 开源协议
[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

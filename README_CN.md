<div align="center">

# ZVE10-CreatorOS

**专为 Sony ZV-E10 打造的一站式开源创作者工作台：翻转屏提词器 · 同屏直方图与水平仪 · 9:16 抖音/小红书安全区 · 防过曝胶片 LUT 工坊。**

免重刷固件即刻可用 · 原生兼容 `.zplook` 与 `.zppose` 二进制格式 · 附带 C99 机内 HUD 模块与零依赖本地 Web 工作台。

[![CI](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml/badge.svg)](https://github.com/RichardoMrMu/ZVE10-CreatorOS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![C99 HUD](https://img.shields.io/badge/C99%20HUD-640x480%20RGBA4444-ffaa00)](#c99-机内-hud-模块)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) | 简体中文

<br />

![ZVE10-CreatorOS 演示](assets/demo.gif)

</div>

---

## 为什么做 `ZVE10-CreatorOS`？

现有 ZV-E10 社区插件很强，但普通摄影和口播博主依然卡在 5 个痛点上：

1. **全网 0 竞品：180° 翻转屏机内提词器**：粘贴任意抖音/小红书/B站口播稿，自动切分成贴近镜头轴线的 2-3 行大字提示卡，既导出 `PROMPTER/*.txt`，又直接编译为原生 `ZPPOS01` 二进制 `.zppose`——**不用重刷固件，拷进 SD 卡就能用变焦拨杆切台词**，省掉几百块外挂提词器！
2. **9:16 抖音 / 小红书防遮挡安全区**：精准标出右侧点赞评论栏、底部文案区与顶部搜索栏，拍竖屏口播绝不挡脸。
3. **直方图 + 电子水平仪同屏 HUD**：原厂只能二选一，`hud_modules/overlay_level_hist.c` 把两者放进 9:16 画面左右安全留白区，零遮挡同时查看曝光与水平。
4. **12 款防过曝防偏红胶片配方**：内置软肩高光 Roll-off 曲线 + 肤色红通道防过饱和保护（直击社区理光正片高光过曝、滤镜偏红、假黑白三大槽点），同时支持 `.cube` 导入与参考图一键吸色。
5. **零变砖安全底线**：PC 端只做只读 USB 硬件检测（`VID_054C`）与 SD 卡打包，绝不写相机闪存/NVRAM，所有产物带完整 CRC32 与 `MANIFEST.sha256` 校验。

---

## 30 秒上手

```bash
git clone https://github.com/RichardoMrMu/ZVE10-CreatorOS.git
cd ZVE10-CreatorOS
pip install -e ".[imaging]"

# 1. 只读检测已连接的 Sony ZV-E10 USB 状态
zve10-creator doctor

# 2. 一键生成完整 SD 卡创作者资源包 + 640x480 翻转屏模拟图
zve10-creator demo -o ./my_zve10_sd

# 3. 把你自己的口播稿编译为机内 .zppose 提词包
zve10-creator prompter examples/vlog_script_cn.txt -o ./prompter_out

# 4. 启动零依赖本地可视化 Web 工作台
zve10-creator web
```

## C99 机内 HUD 模块（`hud_modules/`）

100% 净室 C99 便携实现（对齐 `640×480`、`RGBA4444` 16 阶色板与 `rot180` 翻转屏坐标），每次提交均在 GitHub Actions 用 `gcc -std=c99 -Wall -Wextra -Werror` 编译并执行全部不变量单测：
- `overlay_prompter.c`：REC 联动自动滚词 + W/T 变焦拨杆调速/切卡
- `overlay_level_hist.c`：双联实时直方图（含高光/暗部溢出告警）+ 电子水平仪
- `overlay_safezone.c`：抖音/小红书 9:16 死区计算 + 博主一键场景预设

## 开源协议

[Apache-2.0](LICENSE) © 2026 [RichardoMrMu](https://github.com/RichardoMrMu)

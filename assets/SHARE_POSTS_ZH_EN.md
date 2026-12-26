# ZVE10-CreatorOS 三端发布文案包（零竞品对比 · 纯展示自身特色能力）

## 1. 抖音（直接上传 `assets/zve10_showcase_vertical_9x16.mp4`）
- **标题（18 字，≤20 字硬限）**：`给索尼ZV-E10写了套开源创作工作台`
- **正文**：
  给手里的索尼 ZV-E10 开源了一套创作者工作台 `ZVE10-CreatorOS`，视频里全都是本地真实引擎跑出来的效果：

  1. 翻转屏机内提词器 + 9:16 抖音/小红书安全区：粘贴口播稿一键编译 `.zppose` 提词卡，右侧互动栏与底部字幕区直接标在屏幕上，支持 180° 自拍镜像；
  2. 左下 32 阶实时直方图 + 右下电子水平仪双联 HUD（C99 便携模块）；
  3. 14 套高光安全胶片 & Log 配方：3×3 色彩矩阵 + 96 点软肩 Roll-Off + 肤色保护，实测 1080p 单帧调色 18ms，同步导出 `.zplook` 和 `.cube`；
  4. 广播级伪色 IRE 曝光分析仪：粉色直接标出 52–62 IRE 肤色区，红色标出 >96 IRE 过曝区，并自动算好 EV 建议与 PP7/PP8/PP10 参数速查；
  5. 零依赖本地 Web Studio：浏览器打开就能只读检测 ZV-E10 USB 状态、传图实时预览调色和 IRE，一键打包带 SHA-256 校验的 SD 卡资源包（自动备份、绝不碰 DCIM 原片）。

  完整源码和示例样片全开源（Apache-2.0），想要地址或具体配置直接在评论区扣「ZVE10」。
  #索尼ZVE10 #摄影装备 #开源项目 #Vlog拍摄 #自媒体提效

---

## 2. 小红书（可发视频 `assets/zve10_showcase_vertical_9x16.mp4` 或 4 张实拍样例图）
- **标题（19 字，≤20 字硬限）**：`给索尼ZVE10开源了翻转屏提词+伪色工坊`
- **配图/视频**：
  - 视频版：直接上传 `assets/zve10_showcase_vertical_9x16.mp4`
  - 图文版：`assets/example_lcd_prompter_hud.png`、`assets/example_portrait_grading_ire.png`、`assets/example_street_rolloff_ire.png`、`assets/example_web_studio_live.png`
- **正文**：
  最近把给自己索尼 ZV-E10 写的开源创作者工作台 `ZVE10-CreatorOS` 整理发布了，核心围绕日常口播和扫街的 5 个顺手能力：

  - **翻转屏提词 + 9:16 安全区**：粘贴中文/英文口播稿自动按语速切片，编译出 `PROMPTER.zppose` 与定时文本，镜头正下方读词不漂移，右侧点赞栏和底部字幕安全框一目了然。
  - **直方图 + 电子水平仪双联 HUD**：把 32 阶实时直方图与电子水平仪放进 9:16 两侧留白区，同屏随时看曝光和水平。
  - **14 套高光安全胶片 & Log 色彩引擎**：含 `Portra 400 Skin Pro`、`Classic Chrome Safe`、`Ricoh GR Pos Roll-Off`、`Tokyo Airy Cyan`、`Acros True Mono` 以及针对 ZV-E10 8-bit 优化的 `PP7 S-Log2` / `PP8 S-Log3` / `PP10 HLG3` 监看配方，支持 `.cube` 互转和参考图吸色。
  - **广播级伪色 IRE 曝光诊断**：上传实拍样片毫秒级出三联对比图（原图 / 调色 / 伪色 IRE），粉色 52–62 IRE 肤色带、红色 >96 IRE 过曝区和 EV 调整建议直接量化。
  - **本地可视化 Web Studio + 安全同步**：`zve10-creator web` 浏览器即开即用，USB 全程只读自检，同步 SD 卡前自动备份旧配置并逐文件做 SHA-256 校验，绝不触碰 `DCIM/PRIVATE`。

  全部代码、C99 HUD 模块和可复现样片都在 GitHub 开源了，评论区留「工作台」我把上手命令发你。
  #索尼ZVE10 #摄影干货 #Vlog神器 #开源工具 #调色思路

---

## 3. X（`@Richardomuhuai`，上传 `assets/zve10_showcase_landscape_16x9.mp4`）
- **主帖（实测 237/280 加权字符，主帖不放链接）**：
  Open-sourced ZVE10-CreatorOS v0.2 for Sony ZV-E10:

  - Flip-screen teleprompter (.zppose) + 9:16 social safe zones
  - Dual live histogram & level C99 HUD
  - 14 highlight-safe film & Log recipes + 18ms 1080p grading
  - Broadcast False-Color IRE map + local Web Studio

  Repo in reply.
- **首评 `first_reply`**：
  Apache-2.0 source, C99 HUD modules, bundled sample frames, and reproducible CLI commands: https://github.com/RichardoMrMu/ZVE10-CreatorOS

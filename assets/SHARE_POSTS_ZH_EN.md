# ZVE10-CreatorOS v1.0 三端发布文案包（核心特色与实机样例展示）

## 1. 抖音（直接上传 `assets/zve10_showcase_vertical_9x16.mp4`）
- **标题（19 字，≤20 字硬限）**：`给索尼ZVE10写了套开源工作台v1.0`
- **正文**：
  给手里的索尼 ZV-E10 开源了一套全链路创作工作台 `ZVE10-CreatorOS v1.0`，视频里所有画面都是本地真实引擎跑出来的效果：

  1. 双击 `.bat` 直接打开 6 大标签浏览器工作台（零 Node 依赖），内含 6 套常见拍摄场景机身参数向导 + 只读 USB 秒检；
  2. 20 款高光安全胶片 & Log 配方（新增 Print 2383 / Eterna / 日落暖金 / 中画幅自然色等）+ 6 维滑块零代码自定义 Look + 电影截图以图仿色，一键导出 `.zplook` 和 `.cube`；
  3. 翻转屏机内提词器一份口播稿多用：同时编译机内 `PROMPTER.zppose`、剪映/PR `.srt` 字幕、达芬奇 `.edl` 标记，还能直接在浏览器镜像滚词排练；
  4. 广播级伪色 IRE + 95% 过曝斑马纹 + 52–62 IRE 肤色斑马纹 + 实时 RGB Parade 波形图 + 多图批量质检；
  5. 构图线稿工坊：上传任意参考人像或探店图，一键提取 640×480 透明线稿叠加抖音 9:16 安全区；外加 `.zplook` 96 点曲线二进制透视与索尼 `M01.XML` 元数据解析。

  全程 USB 只读、SD 卡自动备份 + SHA-256 校验，绝不碰 `DCIM` 原片。完整源码 Apache-2.0 开源，想要地址直接在评论区扣「ZVE10」。
  #索尼ZVE10 #摄影装备 #开源项目 #Vlog拍摄 #自媒体提效

---

## 2. 小红书（可发视频 `assets/zve10_showcase_vertical_9x16.mp4` 或 6 张实拍样例图）
- **标题（19 字，≤20 字硬限）**：`索尼ZVE10开源工坊：提词+调色+线稿`
- **配图/视频**：
  - 视频版：直接上传 `assets/zve10_showcase_vertical_9x16.mp4`
  - 图文版：`assets/example_color_lab_v3.png`、`assets/example_lcd_prompter_hud.png`、`assets/example_zebra_parade.png`、`assets/example_pose_lineart.png`、`assets/example_binary_xray_v3.png`、`assets/example_web_studio_live.png`
- **正文**：
  把给索尼 ZV-E10 打造的开源全链路创作者工作台升级到了 `ZVE10-CreatorOS v1.0`，从开机配参数、现场提词构图到后期字幕全打通，Windows 双击即开：

  - **6 大场景机身向导**：口播 / 黄金时刻扫街 / 夜景霓虹 / 人像 / S-Log2 / 数码开箱，一键给出快门、光圈、PP、斑马纹和 180° 快门速算。
  - **20 款高光安全胶片 & 滑块工坊**：拖动分屏幕布实时看原图对比，内置 6 维参数滑块和「以图仿色」，零代码导出机内 `.zplook` 与达芬奇 `.cube`。
  - **专业曝光监看**：实时切换广播级伪色 IRE、95%+ 高光斑马纹、52–62 IRE 肤色斑马纹和三通道 RGB Parade 波形图，还支持多图批量 QC 质检联系表。
  - **提词器一份四用**：贴入中英文口播稿，自动切分生成机内 `PROMPTER.zppose`、剪映/PR `.srt` 字幕、达芬奇 `.edl` 标记，自带浏览器镜像滚词排练。
  - **构图线稿 + 二进制透视**：任意参考图一键提取 `640×480` 线稿叠 9:16 安全区；内置 `.zplook`/`.zppose` 96 点 SVG 曲线透视和索尼 `M01.XML` 解析。
  - **安全底线**：USB 全程只读自检，SD 卡同步前自动备份旧配置并逐文件做 SHA-256 校验，绝不碰 `DCIM/PRIVATE`。

  全部代码、C99 HUD 模块和可复现样片都在 GitHub 开源了，评论区留「工作台」我把一键启动方法发你。
  #索尼ZVE10 #摄影干货 #Vlog神器 #开源工具 #调色思路

---

## 3. X（`@Richardomuhuai`，上传 `assets/zve10_showcase_landscape_16x9.mp4`）
- **主帖（259/280 加权字符，主帖不放链接）**：
  Open-sourced ZVE10-CreatorOS v1.0 for Sony ZV-E10:

  - 6-tab Visual Studio v3 (1-click .bat)
  - 20 film/Log looks + custom sliders & .zplook/.cube
  - Teleprompter + SRT/DaVinci EDL + pose line-art
  - False-Color IRE, Zebra 95%+, RGB Parade & X-Ray

  Repo in reply.
- **首评 `first_reply`**：
  Apache-2.0 source, 6-tab zero-dep Visual Studio v3, C99 HUD modules, bundled sample frames, and CLI tools: https://github.com/RichardoMrMu/ZVE10-CreatorOS

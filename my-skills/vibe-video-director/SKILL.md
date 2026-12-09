---
name: vibe-video-director
description: 个人定制的视频制作总控工作流（外挂解耦层）：先在 vibe-motion 原生体系（路线A）、motion-showreel 独立引擎（路线B）与混合模式（路线C）之间引导用户拍定路线，再联动 gemini-tts 与 Sound-Skills（procedural-audio / sfx-sources / audio-mixing）完成全流程出片与验收。
---

# Vibe Video Director（个人定制总控层）

这是一个独立于上游 `vibe-motion`、`auto-motion`、`sound-skills` 与全局 `motion-showreel` 的个人编排 Skill。所有跨引擎选型规范、口播前置流程和质量门禁都沉淀在这里，避免与任何上游仓库产生合并冲突。

---

## 0. 强制前置步骤：先选路线，再动手（Phase 0）

每次接到新视频制作需求时，**严禁直接写代码或默认混用引擎**。必须先根据用户需求分析并清晰列出以下三条路线的优缺点与适用场景，给出推荐建议，**等用户明确拍定路线后再进入分镜与开发**：

### 路线 A · `vibe-motion` 原生 Remotion / 专项模板体系
- **来源**：`upstream/vibe-motion-skills/` + `create-vibe-motion` + `upstream/auto-motion/`
- **适用技能**：`brand-launch-video-star`、`fisheye-motion`、`perspective-illusion`、`pixel2motion`、`threejs-earth-render`、`3d-chladni-render`、`claude-typer`、`wechat-2d-render`、`ruler-progress-render`、`remotion-3d-ticker`、`remotion-candlestick`、`remotion-vinyl-player`、`light-spotlight-render`、`printed-curtain-render`、`procedural-fish-render`、`colorize`、`disney-animation-rule-skill` 等，以及基于 `.srt` 自动出片的 `auto-motion`。
- **优点**：React / Remotion 组件生态成熟、专项 3D/物理/视觉特效模板质感极强、适合快节奏品牌宣传与短平快特效片。
- **局限**：长口播句段精细对齐与跨镜时间轴编排较重，各专项模板风格相对固定，无统一单文件 `editor.mjs` 预览与 `inspect.mjs` 质检闭环。
- **最适合**：品牌发布片、Logo 动效演绎、现成 3D/物理/金融图表特效、已有 `.srt` 字幕自动成片。

### 路线 B · `motion-showreel` 独立引擎
- **来源**：`ConardLi/garden-skills`，全局安装在 `~/.agents/skills/motion-showreel`（与本仓 `upstream/` 独立）。
- **核心机制**：单 HTML `render(t)` 确定性逐帧渲染 + 43 套预设美术风格 + 最长 20 分钟长口播时间轴锁定 + `editor.mjs` 浏览器工作区预览/打点 + `inspect.mjs` 技术与可读性验收。
- **优点**：长口播音画严丝合缝、单 `timeline.js` 全局同步、适合品牌 IP / 实景复原 / 门店培训类多幕叙事，且自带黑帧/闪帧/响度/手机端尺幅质检。
- **局限**：重度 Three.js 物理粒子或现成专项 Remotion 组件不如路线 A 丰富。
- **最适合**：培训讲解片、功能演示、口播驱动型 MG 动画、多页图文结构化故事线。

### 路线 C · 混合搭配模式
- **组合方式**：用路线 A（Remotion / `pixel2motion` / `threejs-earth-render` 等）生成高质感视觉片段或片头，再用路线 B（`motion-showreel`）或 `gemini-tts` + `Sound-Skills` 完成长口播时间戳对齐、背景乐/音效合成与 FFmpeg 最终组装。
- **优点**：兼顾特效张力与长口播控制力，可复用各自最强环节。
- **局限**：需多工程衔接与统一分辨率/帧率/色彩空间规范，制作周期略长。
- **最适合**：既需要惊艳片头/3D 转场，又需要复杂叙事口播的商业演示或作品集核心样片。

> **交互动作**：每次开片第一轮回复先做「需求拆解 + 路线 A / B / C 对比与推荐」，请用户拍定后再执行后续阶段。

---

## 1. 全流程协同规范（选定路线后执行）

1. **阶段 1 · 视觉与结构锁定**
   - 明确画幅（`16:9` / `9:16`）、目标时长、品牌色板与核心文案。
   - 若涉及实拍截图复原或角色定妆，先输出静态视觉验收板确认后再做动态（如多角色规范、服装细节）。
2. **阶段 2 · 口播定稿与 `gemini-tts` 分段合成**
   - 有 AI 配音需求时，优先调用 **`gemini-tts` Skill**（`my-skills/gemini-tts/`）：
     - 先跑 `batch_tts.py --dry-run` 检查**多音字与数字量词读音**（如界面显示 `2件`，TTS 专用文本须改为 `两件`；区分「画面文字」与「口播稿」）。
     - 批量生成分段 WAV 与真实时间戳 JSON（`narration.json`），再锁定画面时间轴（`timeline.js` 或 Remotion `<Sequence>` 帧号），严禁反过来强行裁剪口播。
3. **阶段 3 · 画面生成与 `Sound-Skills` 配乐音效**
   - **画面制作**：严格按已拍定的路线（A / B / C）调用对应底层 Skill；动画质感可叠加参考 `disney-animation-rule-skill`。
   - **开源音效（`sfx-sources`）**：检索 Freesound / Pixabay / Mixkit / Kenney 真实质感音效。
   - **离线音乐与合成（`procedural-audio`）**：用 Python + `pedalboard` 合成情绪匹配的 BGM/SFX 分轨，先做 `probe` 与 `check` 核验频谱和逐拍响度。
4. **阶段 4 · 母带混音与质量验收**
   - **多轨混音（`audio-mixing`）**：使用 FFmpeg 做 EQ 去浑浊、口播侧链避让与两遍 `loudnorm`。
   - **硬性验收底线**：
     - 成片响度 **`-16` 至 `-14 LUFS`**，AAC 导出后真峰值 **`≤ -1 dBTP`**（注意 MP4 AAC 编码可能带来约 1 dB 过冲，需实测 `out/*.mp4` 而非只测 WAV）。
     - 首尾无黑帧、无闪帧、文字在手机缩放下清晰可读、多角色/道具锚点无穿帮。
     - 若对外公网展示，保留本地无水印原片，另行导出带防盗暗纹与避让角标的水印版本。

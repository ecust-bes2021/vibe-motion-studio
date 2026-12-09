---
name: vibe-video-director
description: 个人定制的视频制作总控工作流（外挂解耦层）：把 vibe-motion 的视觉特效技能与 Sound-Skills（procedural-audio / sfx-sources / audio-mixing）串联成完整出片流水线，用于个人持续优化而不与上游仓库产生合并冲突。
---

# Vibe Video Director（个人定制总控层）

这是一个独立于上游 `vibe-motion` 和 `sound-skills` 仓库的个人编排 Skill。所有跨仓库工作流偏好、提示词模板和质量规范都写在这里；上游仓库只保留纯净源码或极少量的 `custom` 分支补丁。

## 1. 协作分工（按任务自动调用对应底层 Skill）

- **画面与视觉模块**：
  - 需整体单 HTML 导演级制片、43 套美术风格、实时工作区预览 → 调用 `motion-showreel`
  - 需 Remotion 专项特效、3D 场景、Logo 矢量化或特定动画规律 → 调用 `upstream/vibe-motion-skills/` 下对应技能（如 `pixel2motion`、`perspective-illusion`、`claude-typer`、`disney-animation-rule-skill`、`brand-launch-video-star` 等）
  - 已有 `.srt` 字幕需自动出片 → 参考 `upstream/auto-motion/PROMPT.md`
- **声音与混音管线（优先使用满血 Sound-Skills）**：
  1. **真实录音/开源音效**：优先按 `sfx-sources` 检索 Freesound / Pixabay / Mixkit / Kenney
  2. **离线音乐与高质感合成**：按 `procedural-audio` 使用 Python + `pedalboard`（可接入 Surge XT / sfizz / VSCO 2 CE / VCSL）生成分轨 WAV，并务必先跑 `probe` 与 `check` 核验频谱和逐拍响度
  3. **多轨混音与母带交付**：按 `audio-mixing` 使用 FFmpeg 做 EQ 去浑浊、侧链避让与两遍 `loudnorm` 统一响度（成片 `-16` 至 `-14 LUFS`，真峰值 `≤ -1 dBTP`）

## 2. 个人定制规范（在这里持续沉淀你的优化）

- **开片前先对齐**：明确主题、时长、画幅（16:9 / 9:16）、声音方案（`procedural-audio` / `sfx-sources` / 外部音频 / 口播）。
- **音画同步锚点**：先锁定统一节拍网格或口播时间戳，再分轨制作画面与声音。
- **验收底线**：导出后必须检查音画对齐、文字可读性、响度/真峰值指标以及首尾无黑帧/无戛然而止。

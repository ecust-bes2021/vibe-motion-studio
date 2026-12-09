# Vibe Motion Studio

个人视频制作多引擎工作区：将 **`vibe-motion` 原生体系**、**`motion-showreel` 独立引擎**、**`Sound-Skills` 音频管线** 与 **个人外挂增强层（`my-skills`）** 清晰解耦管理。

---

## 三大制作路线定位（清晰拆分，不再混淆）

| 路线 | 引擎与目录来源 | 核心能力与技术栈 | 最适用场景 |
| :--- | :--- | :--- | :--- |
| **路线 A：`vibe-motion` 原生体系** | `upstream/vibe-motion-skills/`、`upstream/auto-motion/` + `create-vibe-motion` | React / Remotion 工程、高质感专项 3D/物理模板（`fisheye-motion`、`perspective-illusion`、`pixel2motion`、`threejs-earth-render`、`brand-launch-video-star` 等）、SRT 自动出片 | 快节奏品牌宣传片、现成专项特效、Remotion 组件化工程、已有 `.srt` 快速成片 |
| **路线 B：`motion-showreel` 独立引擎** | 全局 Skill `~/.agents/skills/motion-showreel`（`ConardLi/garden-skills`，非本仓 `upstream/`） | 单 HTML `render(t)` 逐帧确定性渲染、43 套美术风格、长口播对齐（最长 20 分钟）、`editor.mjs` 浏览器工作区、`inspect.mjs` 技术与美学质检 | 门店培训/课程讲解、长口播驱动 MG 动画、品牌 IP 剧情演绎、严谨音画同步与高可读性交付 |
| **路线 C：混合搭配模式** | 路线 A（视觉片段/片头）+ 路线 B（长口播/主干编排）+ `my-skills/gemini-tts` + `Sound-Skills` | 用 `vibe-motion` 产出高质感片头/Logo/3D 片段，再用 `motion-showreel` 或 `gemini-tts` + `Sound-Skills` 做时间轴对齐、配乐与母带混音 | 既要专项高燃视觉冲击、又要稳定中文口播叙事与统一响度验收的复合项目 |

---

## 目录结构

```text
vibe-motion-studio/
├── upstream/
│   ├── vibe-motion-skills/    # 上游 github.com/vibe-motion/skills（专项特效 / Remotion 模板）
│   ├── auto-motion/           # 上游 github.com/vibe-motion/auto-motion（SRT 自动出片）
│   └── sound-skills/          # Sound-Skills 完整版（procedural-audio / audio-mixing / sfx-sources）
├── my-skills/
│   ├── vibe-video-director/   # 个人定制总控工作流（含路线选择前置网关 + 全流程验收）
│   └── gemini-tts/            # 可复用 Gemini TTS 批量分段合成 Skill（含 .env.example 与时间轴脚本）
├── sync-upstream.sh           # 一键同步上游更新到 main 并安全合并到 custom 分支
├── .gitignore                 # 已忽略 .env / .venv/ / tts_outputs/（仅保留 .env.example）
├── LICENSE
└── README.md
```

> 外部关联引擎：`motion-showreel` 全局安装在 `~/.agents/skills/motion-showreel`（并软链至 `~/.gemini/config/skills/motion-showreel`），与本仓库 `upstream/` 保持独立。

---

## Gemini TTS 集成与安全规范

`my-skills/gemini-tts/` 已挂载为独立 Skill，提供单句测试（`scripts/tts_demo.py`）与批量分段合成（`scripts/batch_tts.py`），一次输出分段 WAV、合并轨道 `narration.wav` 与同时兼容 Remotion `<Audio>` 和 `motion-showreel` `narration.mjs` 的时间轴 JSON。

1. **配置环境变量（切勿提交真实密钥）**：
   ```sh
   cp my-skills/gemini-tts/.env.example my-skills/gemini-tts/.env
   # 在 .env 中填入 GEMINI_API_KEY
   ```
2. **安装依赖（独立虚拟环境 `.venv`，已被 `.gitignore` 忽略）**：
   ```sh
   python3 -m venv my-skills/gemini-tts/.venv
   my-skills/gemini-tts/.venv/bin/pip install google-genai python-dotenv
   ```
3. **运行批量预检（推荐先跑 `--dry-run` 核对数字/量词多音字）**：
   ```sh
   my-skills/gemini-tts/.venv/bin/python my-skills/gemini-tts/scripts/batch_tts.py --script narration.txt --dry-run
   ```

---

## 分支与日常开发规范

本仓库绑定至 `git@github.com:ecust-bes2021/vibe-motion-studio.git`（双分支隔离）：

- **`main` 分支**：仅用于 `sync-upstream.sh` 同步纯净上游，**不要直接在 `main` 上魔改**。
- **`custom` 分支**（默认工作分支）：所有个人 `my-skills/` 扩展、工作流规范、文档整理全部提交在 `custom` 分支。

### 常用命令

```sh
# 1. 拉取上游最新更新到 main 并安全合并到 custom 分支
sh sync-upstream.sh

# 2. 日常在 custom 分支提交并备份到 GitHub
git add -A && git commit -m "feat: 你的优化说明"
git push origin custom
```

> 所有 `my-skills/*` 与 `upstream/*` 技能均通过软链接（`ln -s`）挂载到 `~/.agents/skills/` 与 `~/.gemini/config/skills/`，在 `custom` 分支更新后会即时对 Agent 生效。

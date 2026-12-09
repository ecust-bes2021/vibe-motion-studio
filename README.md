# Vibe Motion Studio

将 **`vibe-motion`**、**`Sound-Skills`（`procedural-audio` / `sfx-sources` / `audio-mixing`）** 与 **个人外挂增强层（`my-skills`）** 整合管理的一体化工作区。

## 目录结构

```text
vibe-motion-studio/
├── upstream/
│   ├── vibe-motion-skills/    # 上游 github.com/vibe-motion/skills（17 个视觉/动效 Skill）
│   ├── auto-motion/           # 上游 github.com/vibe-motion/auto-motion（SRT 自动出片）
│   └── sound-skills/          # Sound-Skills-20261115 完整版（含 procedural-audio / audio-mixing / sfx-sources）
├── my-skills/
│   └── vibe-video-director/   # 个人定制总控工作流（外挂解耦层，零冲突）
├── sync-upstream.sh           # 一键同步上游更新到 main 并合并到 custom 分支
├── LICENSE
└── README.md
```

## 分支与日常开发规范

本仓库绑定至 `git@github.com:ecust-bes2021/vibe-motion-studio.git`（采用双分支隔离）：

- **`main` 分支**：保持纯净上游代码与同步脚本，**不要直接在 `main` 上魔改**。
- **`custom` 分支**（默认开发分支）：你所有的个人优化、`my-skills/` 扩展和工作流沉淀全部提交在 `custom` 分支。

### 常用命令

```sh
# 1. 拉取原博主最新更新并安全合并到你的 custom 分支
sh sync-upstream.sh

# 2. 日常提交并备份到你自己的 GitHub
git add -A && git commit -m "feat: 你的优化说明"
git push origin main custom
```

> 注：所有 Skill 目录均已通过软链接（`ln -s`）挂载到 `~/.agents/skills/` 与 `~/.gemini/config/skills/`，你在 `custom` 分支的改动会即时对 Agent 生效。

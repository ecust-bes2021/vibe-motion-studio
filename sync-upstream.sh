#!/bin/sh
# 安全同步所有上游仓库最新更新到 main 分支，再合并进你的 custom 分支
# 说明：本仓库采用 SHA-256 对象格式（与 GitHub 仓库一致），而上游仓库为 SHA-1，
#       因此通过 .upstream-cache/（已 gitignore）维护 SHA-1 浅克隆镜像再同步进 main。
set -e

BASE=$(cd "$(dirname "$0")" && pwd)
cd "$BASE"

if [ -n "$(git status --porcelain)" ]; then
  echo "✗ 当前工作区有未提交修改，请先 commit 或 stash 后再同步！"
  exit 1
fi

sync_from_upstream() {
  NAME=$1
  URL=$2
  CACHE="$BASE/.upstream-cache/$NAME"
  TARGET="$BASE/upstream/$NAME"

  echo "==> 检查并同步 $NAME ($URL)..."
  if [ ! -d "$CACHE/.git" ]; then
    mkdir -p "$(dirname "$CACHE")"
    git clone --depth 1 "$URL" "$CACHE"
  else
    git -C "$CACHE" fetch --depth 1 upstream
    BRANCH=$(git -C "$CACHE" symbolic-ref --short refs/remotes/upstream/HEAD 2>/dev/null | sed 's@^upstream/@@' || echo "main")
    git -C "$CACHE" checkout -B "$BRANCH" "upstream/$BRANCH"
  fi

  mkdir -p "$TARGET"
  rsync -a --delete --exclude='.git' "$CACHE/" "$TARGET/"
}

git checkout main
sync_from_upstream "vibe-motion-skills" "https://github.com/vibe-motion/skills.git"
sync_from_upstream "auto-motion" "https://github.com/vibe-motion/auto-motion.git"

# sound-skills 为完整的 Sound-Skills-20261115 快照（含 procedural-audio / audio-mixing），
# 仅 fetch 远端供手动 diff 参考，不自动覆盖本地。
if [ -d "$BASE/.upstream-cache/sound-skills/.git" ]; then
  echo "==> 检查 sound-skills 远端更新（仅 fetch，不自动覆盖）..."
  git -C "$BASE/.upstream-cache/sound-skills" fetch --depth 1 upstream
fi

if [ -n "$(git status --porcelain)" ]; then
  git add -A upstream/
  git commit -m "chore(upstream): sync vibe-motion skills & auto-motion"
  echo "✓ 已将上游最新代码提交到 main 分支"
else
  echo "✓ 上游仓库无新增改动"
fi

git checkout custom
git merge main --no-edit
echo "✓ 已将 main 合并入 custom 分支。现在可运行: git push origin main custom"

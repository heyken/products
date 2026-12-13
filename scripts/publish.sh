#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 scripts/build.py

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Git repository not initialized yet."
  exit 1
fi

git add -A
if git diff --cached --quiet; then
  echo "No changes to publish."
  exit 0
fi

MSG="${1:-Publish blog update $(date '+%Y-%m-%d %H:%M')}"
git commit -m "$MSG"
git push
echo "Published to GitHub Pages!"

#!/bin/sh
cat >/dev/null
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

if [ -n "$(git -C "$REPO_ROOT" status --porcelain)" ]; then
  git -C "$REPO_ROOT" add -A >/dev/null 2>&1
  git -C "$REPO_ROOT" commit -m "Auto-sync wiki $(date '+%Y-%m-%d %H:%M')" >/dev/null 2>&1
  git -C "$REPO_ROOT" push >/dev/null 2>&1
fi

echo '{}'

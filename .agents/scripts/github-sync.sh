#!/bin/sh
cat >/dev/null
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

if [ -n "$(git -C "$REPO_ROOT" status --porcelain)" ]; then
  PROSSIMI_CHANGED=0
  if [ -n "$(git -C "$REPO_ROOT" status --porcelain -- wiki/eventi/prossimi.md)" ]; then
    PROSSIMI_CHANGED=1
  fi

  git -C "$REPO_ROOT" add -A >/dev/null 2>&1
  git -C "$REPO_ROOT" commit -m "Auto-sync wiki $(date '+%Y-%m-%d %H:%M')" >/dev/null 2>&1
  git -C "$REPO_ROOT" push >/dev/null 2>&1

  if [ "$PROSSIMI_CHANGED" -eq 1 ] && [ -x /usr/bin/python3 ]; then
    /usr/bin/python3 "$REPO_ROOT/.agents/scripts/telegram-notify.py" >/dev/null 2>&1
  fi
fi

echo '{}'

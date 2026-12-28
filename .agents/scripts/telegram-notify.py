#!/usr/bin/env python3
"""Send the current Roma events bulletin (wiki/eventi/prossimi.md) to Telegram."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from telegram_common import REPO_ROOT, load_env, markdown_to_telegram_html, send_text


def main() -> int:
    try:
        env = load_env()
    except FileNotFoundError:
        return 0

    token = env.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = env.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        return 0

    bulletin_path = REPO_ROOT / "wiki" / "eventi" / "prossimi.md"
    if not bulletin_path.exists():
        return 0

    body = markdown_to_telegram_html(bulletin_path.read_text(encoding="utf-8"))
    send_text(token, chat_id, body, parse_mode="HTML")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

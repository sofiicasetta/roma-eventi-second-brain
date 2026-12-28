"""Shared helpers for Roma Second Brain Telegram integration."""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

ENV_PATH = Path.home() / ".gemini" / "config" / "roma-telegram.env"
REPO_ROOT = Path(__file__).resolve().parents[2]
MAX_MSG_LEN = 3800


def load_env(path: Path = ENV_PATH) -> Dict[str, str]:
    """Read KEY=VALUE pairs from the local env file outside the git repo."""
    if not path.exists():
        raise FileNotFoundError(f"Missing config file: {path}")
    values: Dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def clean_markdown(text: str) -> str:
    """Convert Obsidian wikilinks and markdown clutter to clean plain text."""
    text = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = text.replace("**", "")
    return text.strip()


def split_chunks(text: str, limit: int = MAX_MSG_LEN) -> List[str]:
    """Split long text on line boundaries under Telegram's 4096-char cap."""
    if len(text) <= limit:
        return [text]
    chunks: List[str] = []
    current: List[str] = []
    current_len = 0
    for line in text.splitlines(keepends=True):
        if len(line) > limit:
            if current:
                chunks.append("".join(current).rstrip())
                current, current_len = [], 0
            for start in range(0, len(line), limit):
                chunks.append(line[start : start + limit].rstrip())
            continue
        if current_len + len(line) > limit:
            chunks.append("".join(current).rstrip())
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current).rstrip())
    return [c for c in chunks if c]


def tg_request(token: str, method: str, payload: Optional[Dict] = None, timeout: int = 35) -> Dict:
    """Call a Telegram Bot API method using Python standard library."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_text(token: str, chat_id: str, text: str) -> None:
    """Send plain text to Telegram, automatically splitting long messages."""
    for chunk in split_chunks(text):
        tg_request(
            token,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            },
        )

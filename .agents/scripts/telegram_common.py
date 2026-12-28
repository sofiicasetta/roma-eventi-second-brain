"""Shared helpers for Roma Second Brain Telegram integration."""

import html
import json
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


def _inline_md_to_html(text: str) -> str:
    """Escape HTML and convert **bold**, *italic*, and `code` on a single line."""
    text = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", escaped)
    return escaped.replace("*", "")


def markdown_to_telegram_html(md: str) -> str:
    """Format a Markdown bulletin into clean, readable Telegram HTML."""
    out: List[str] = []
    for raw_line in md.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped == "---":
            if out and out[-1] != "":
                out.append("")
            continue
        if stripped.startswith("# "):
            out.append(f"🎭 <b>{_inline_md_to_html(stripped[2:].strip())}</b>")
            continue
        if stripped.startswith("## "):
            out.append("")
            out.append(f"📌 <b>{_inline_md_to_html(stripped[3:].strip().upper())}</b>")
            continue
        if stripped.startswith("### "):
            out.append("")
            out.append(f"🗓 <b><u>{_inline_md_to_html(stripped[4:].strip())}</u></b>")
            continue
        if stripped.startswith("> "):
            out.append(f"<i>{_inline_md_to_html(stripped[2:].strip())}</i>")
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        is_bullet = stripped.startswith(("* ", "- "))
        body = stripped[2:].strip() if is_bullet else stripped

        # Zone headers like "* **Trastevere (Zona Base):**"
        if is_bullet and indent < 2 and body.startswith("**") and body.endswith(":**"):
            zone_name = body[2:-3].strip()
            out.append(f"\n📍 <b>{_inline_md_to_html(zone_name)}</b>")
            continue
        if is_bullet and indent < 2 and body.endswith(":") and body.startswith("**"):
            zone_name = body.rstrip(":")
            out.append(f"\n📍 {_inline_md_to_html(zone_name)}")
            continue

        formatted = _inline_md_to_html(body)
        if is_bullet:
            out.append(f"• {formatted}")
        else:
            out.append(formatted)

    collapsed = "\n".join(out)
    collapsed = re.sub(r"\n{3,}", "\n\n", collapsed)
    return collapsed.strip()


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


def send_text(token: str, chat_id: str, text: str, parse_mode: Optional[str] = None) -> None:
    """Send text to Telegram, automatically splitting long messages and falling back on HTML errors."""
    for chunk in split_chunks(text):
        payload: Dict = {
            "chat_id": chat_id,
            "text": chunk,
            "disable_web_page_preview": True,
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode
        try:
            tg_request(token, "sendMessage", payload)
        except urllib.error.HTTPError:
            if parse_mode:
                payload.pop("parse_mode", None)
                payload["text"] = re.sub(r"</?(?:b|i|u|code)>", "", chunk)
                tg_request(token, "sendMessage", payload)
            else:
                raise

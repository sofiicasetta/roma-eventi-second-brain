#!/usr/bin/env python3
"""Fetch recent newsletters from Gmail via IMAP into raw/ (pure Python stdlib)."""

import datetime as dt
import email
import email.header
import email.utils
import html
import imaplib
import re
import sys
from pathlib import Path
from typing import List, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
from telegram_common import REPO_ROOT, load_env

SEEN_PATH = Path.home() / ".gemini" / "config" / "roma-gmail-seen.txt"
MAX_BODY_CHARS = 12000


def _decode_header(raw: str) -> str:
    if not raw:
        return ""
    parts = []
    for chunk, enc in email.header.decode_header(raw):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def _html_to_text(raw_html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw_html)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>|</h[1-6]>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in text.splitlines()]
    cleaned = "\n".join(l for l in lines if l)
    return re.sub(r"\n{3,}", "\n\n", cleaned)


def _extract_body(msg: email.message.Message) -> str:
    plain_parts: List[str] = []
    html_parts: List[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_disposition() == "attachment":
                continue
            ctype = part.get_content_type()
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                plain_parts.append(decoded)
            elif ctype == "text/html":
                html_parts.append(decoded)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                html_parts.append(decoded)
            else:
                plain_parts.append(decoded)

    if plain_parts:
        text = "\n\n".join(p.strip() for p in plain_parts if p.strip())
    elif html_parts:
        text = _html_to_text("\n\n".join(html_parts))
    else:
        text = ""
    return text[:MAX_BODY_CHARS].strip()


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return slug[:45] or "email"


def _load_seen() -> Set[str]:
    if not SEEN_PATH.exists():
        return set()
    return {l.strip() for l in SEEN_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}


def _save_seen(seen: Set[str]) -> None:
    SEEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    SEEN_PATH.write_text("\n".join(sorted(seen)) + "\n", encoding="utf-8")


def sync_newsletters(days_back: int = 7) -> int:
    try:
        env = load_env()
    except FileNotFoundError:
        return 0

    user = env.get("GMAIL_ADDRESS", "")
    app_pw = env.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if not user or not app_pw:
        return 0

    seen = _load_seen()
    since_date = (dt.date.today() - dt.timedelta(days=days_back)).strftime("%d-%b-%Y")
    saved_count = 0

    with imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30) as imap:
        imap.login(user, app_pw)
        imap.select("INBOX", readonly=True)
        status, data = imap.uid("search", None, f'(SINCE "{since_date}")')
        if status != "OK" or not data or not data[0]:
            return 0

        for uid_bytes in data[0].split():
            uid = uid_bytes.decode("ascii")
            if uid in seen:
                continue
            st, msg_data = imap.uid("fetch", uid_bytes, "(RFC822)")
            if st != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                continue

            msg = email.message_from_bytes(msg_data[0][1])
            subject = _decode_header(msg.get("Subject", "")) or "Senza oggetto"
            sender = _decode_header(msg.get("From", ""))
            date_hdr = msg.get("Date", "")
            try:
                parsed_dt = email.utils.parsedate_to_datetime(date_hdr)
                date_str = parsed_dt.strftime("%Y-%m-%d")
            except Exception:
                date_str = dt.date.today().strftime("%Y-%m-%d")

            body = _extract_body(msg)
            if not body:
                seen.add(uid)
                continue

            filename = f"newsletter_{date_str}_{uid}_{_slugify(subject)}.md"
            out_path = REPO_ROOT / "raw" / filename
            out_path.write_text(
                f"# {subject}\n\n"
                f"- **Da:** {sender}\n"
                f"- **Data:** {date_hdr}\n\n"
                f"{body}\n",
                encoding="utf-8",
            )
            seen.add(uid)
            saved_count += 1

    _save_seen(seen)
    return saved_count


if __name__ == "__main__":
    count = sync_newsletters()
    print(f"Nuove newsletter salvate: {count}")

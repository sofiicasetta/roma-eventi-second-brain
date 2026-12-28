#!/usr/bin/env python3
"""Interactive Telegram bot for Roma Second Brain with optional Gemini chat & flyer vision."""

import datetime as dt
import importlib.util
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain_ai import DEFAULT_GEMINI_MODEL, analyze_flyer_bytes, ask_brain_ai, load_venues, save_raw_note
from telegram_common import REPO_ROOT, clean_markdown, load_env, markdown_to_telegram_html, send_text, tg_request


def _load_newsletter_sync():
    path = Path(__file__).resolve().parent / "fetch-newsletters.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("fetch_newsletters", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.sync_newsletters


sync_newsletters = _load_newsletter_sync()
NEWSLETTER_SYNC_INTERVAL = 4 * 3600
GENRE_COMMANDS = {"jam", "standup", "jazz", "elettronica", "indie", "cultura"}

HELP_TEXT = (
    "Comandi disponibili:\n"
    "/bollettino - Eventi in programma (prossimi.md)\n"
    "/jam /standup /jazz /elettronica /indie /cultura - Locali per genere\n"
    "/cerca <parola> - Cerca tra eventi e schede dei locali\n"
    "/salva <testo> - Salva una nota o link dentro raw/\n"
    "/mail - Scarica ora le nuove newsletter da Gmail in raw/\n"
    "\n"
    "Puoi anche scrivermi domande normali (es. 'che faccio stasera vicino Trastevere?') "
    "oppure mandarmi la foto di un flyer visto in giro: lo salvo in raw/ e lo leggo subito!"
)

CHAT_HISTORY: List[Dict] = []


def list_venues_by_tag(tag: str) -> str:
    matches = [v for v in load_venues() if tag.lower() in v["tags"]]
    if not matches:
        return f"Nessun locale trovato per #{tag}."
    rows = []
    for v in matches:
        row = f"• {v['name']} ({v['zona']})" if v["zona"] else f"• {v['name']}"
        if v["sito"]:
            row += f"\n  {v['sito']}"
        rows.append(row)
    return f"Locali #{tag} ({len(rows)}):\n\n" + "\n".join(rows)


def search_brain(query: str) -> str:
    q = query.strip().lower()
    if not q:
        return "Scrivi cosa cercare, es: /cerca trastevere"

    hits: List[str] = []
    bulletin = REPO_ROOT / "wiki" / "eventi" / "prossimi.md"
    if bulletin.exists():
        b_lines = [clean_markdown(l) for l in bulletin.read_text(encoding="utf-8").splitlines() if q in l.lower()]
        if b_lines:
            hits.append("Nel bollettino:\n" + "\n".join(b_lines[:8]))

    venue_hits = []
    for v in load_venues():
        blob = " ".join([v["name"], v["zona"], v["tipo"], v["offre"], " ".join(v["tags"])]).lower()
        if q in blob:
            venue_hits.append(f"• {v['name']} ({v['zona']})" if v["zona"] else f"• {v['name']}")
    if venue_hits:
        hits.append("Schede locali:\n" + "\n".join(venue_hits[:12]))

    return "\n\n".join(hits) if hits else f"Nessun risultato trovato per '{query}'."


def save_raw_photo(token: str, file_id: str, caption: str = "") -> Path:
    info = tg_request(token, "getFile", {"file_id": file_id})
    file_path = info["result"]["file_path"]
    ext = Path(file_path).suffix or ".jpg"
    now = dt.datetime.now()
    filename = f"telegram_flyer_{now.strftime('%Y-%m-%d_%H%M%S')}{ext}"
    out_path = REPO_ROOT / "raw" / filename
    dl_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
    with urllib.request.urlopen(dl_url, timeout=30) as resp:
        out_path.write_bytes(resp.read())
    if caption.strip():
        out_path.with_suffix(".md").write_text(f"# Flyer Telegram ({filename})\n\n{caption.strip()}\n", encoding="utf-8")
    return out_path


def handle_message(token: str, chat_id: str, msg: Dict, gemini_key: str, gemini_model: str) -> None:
    if msg.get("photo"):
        largest = msg["photo"][-1]["file_id"]
        caption = msg.get("caption", "")
        saved_path = save_raw_photo(token, largest, caption)
        if not gemini_key:
            send_text(token, chat_id, f"Flyer salvato in raw/{saved_path.name}. Al prossimo aggiornamento lo integro nel Second Brain!")
            return
        try:
            mime = "image/png" if saved_path.suffix.lower() == ".png" else "image/jpeg"
            analysis = analyze_flyer_bytes(gemini_key, gemini_model, saved_path.read_bytes(), mime, caption)
            summary_path = saved_path.with_name(saved_path.stem + "_estratti.md")
            summary_path.write_text(f"# Estratto Flyer ({saved_path.name})\n\n{analysis}\n", encoding="utf-8")
            send_text(token, chat_id, f"Salvato in raw/{saved_path.name}\n\n{analysis}")
        except Exception as exc:
            send_text(token, chat_id, f"Flyer salvato in raw/{saved_path.name}, ma non sono riuscito a leggerlo con Gemini ({exc}).")
        return

    text = (msg.get("text") or "").strip()
    if not text:
        return

    if text.startswith("/"):
        parts = text.split(maxsplit=1)
        cmd = parts[0].lstrip("/").split("@")[0].lower()
        arg = parts[1] if len(parts) > 1 else ""

        if cmd in {"start", "aiuto", "help"}:
            send_text(token, chat_id, HELP_TEXT)
        elif cmd in {"bollettino", "oggi", "weekend"}:
            bulletin = REPO_ROOT / "wiki" / "eventi" / "prossimi.md"
            if bulletin.exists():
                html_body = markdown_to_telegram_html(bulletin.read_text(encoding="utf-8"))
                send_text(token, chat_id, html_body, parse_mode="HTML")
            else:
                send_text(token, chat_id, "Bollettino non ancora presente.")
        elif cmd in GENRE_COMMANDS:
            send_text(token, chat_id, list_venues_by_tag(cmd))
        elif cmd == "cerca":
            send_text(token, chat_id, search_brain(arg))
        elif cmd == "salva":
            if not arg.strip():
                send_text(token, chat_id, "Scrivi cosa salvare dopo /salva, es: /salva serata jazz al Zalib venerdì")
            else:
                saved = save_raw_note(arg.strip(), prefix="telegram")
                send_text(token, chat_id, f"Appunto salvato in raw/{saved}.")
        elif cmd == "reset":
            CHAT_HISTORY.clear()
            send_text(token, chat_id, "Memoria della conversazione azzerata.")
        elif cmd == "mail":
            if sync_newsletters is None:
                send_text(token, chat_id, "Modulo newsletter non disponibile.")
            else:
                try:
                    n = sync_newsletters()
                    send_text(token, chat_id, f"Controllo Gmail completato: {n} nuove newsletter salvate in raw/.")
                except Exception as exc:
                    send_text(token, chat_id, f"Errore lettura Gmail: {exc}")
        else:
            send_text(token, chat_id, "Comando non riconosciuto.\n\n" + HELP_TEXT)
        return

    if text.lower().startswith(("salva:", "nota:")):
        note_body = text.split(":", 1)[1].strip() or text
        saved = save_raw_note(note_body, prefix="telegram")
        send_text(token, chat_id, f"Appunto salvato in raw/{saved}.")
        return

    if not gemini_key:
        saved = save_raw_note(text, prefix="telegram")
        send_text(
            token,
            chat_id,
            f"Appunto salvato in raw/{saved}. (Per rispondere a domande libere aggiungi GEMINI_API_KEY in ~/.gemini/config/roma-telegram.env)",
        )
        return

    try:
        answer = ask_brain_ai(gemini_key, gemini_model, text, history=CHAT_HISTORY)
        send_text(token, chat_id, answer)
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")[:300]
        send_text(token, chat_id, f"Errore Gemini API ({exc.code}): {err_body}")
    except Exception as exc:
        send_text(token, chat_id, f"Errore durante la risposta AI: {exc}")


def main() -> int:
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    allowed_chat = str(env.get("TELEGRAM_CHAT_ID", ""))
    gemini_key = env.get("GEMINI_API_KEY", "")
    gemini_model = env.get("GEMINI_MODEL", "") or DEFAULT_GEMINI_MODEL

    if not token or not allowed_chat:
        print("Configura TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID in ~/.gemini/config/roma-telegram.env", file=sys.stderr)
        return 1

    print(f"Bot Telegram Roma Second Brain avviato (AI attiva: {'sì' if gemini_key else 'no'}).")
    offset = 0
    last_mail_sync = 0.0
    while True:
        try:
            now_ts = time.time()
            if sync_newsletters is not None and (now_ts - last_mail_sync) >= NEWSLETTER_SYNC_INTERVAL:
                last_mail_sync = now_ts
                try:
                    sync_newsletters()
                except Exception as exc:
                    print(f"Errore sync newsletter: {exc}", file=sys.stderr)

            res = tg_request(token, "getUpdates", {"offset": offset, "timeout": 25}, timeout=35)
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message")
                if not msg:
                    continue
                if str(msg["chat"]["id"]) != allowed_chat:
                    continue
                handle_message(token, allowed_chat, msg, gemini_key, gemini_model)
        except KeyboardInterrupt:
            print("\nBot fermato.")
            return 0
        except Exception as exc:
            print(f"Errore polling: {exc}", file=sys.stderr)
            time.sleep(5)


if __name__ == "__main__":
    raise SystemExit(main())

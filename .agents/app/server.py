#!/usr/bin/env python3
"""Local HTTP server for the Roma Second Brain desktop web app (127.0.0.1:8765)."""

import base64
import datetime as dt
import importlib.util
import json
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
from brain_ai import (
    DEFAULT_GEMINI_MODEL,
    analyze_flyer_bytes,
    ask_brain_ai,
    load_venues,
    save_raw_note,
    update_venue_note,
)
from telegram_common import REPO_ROOT, load_env

HOST = "127.0.0.1"
PORT = 8765
APP_DIR = Path(__file__).resolve().parent
INDEX_HTML = APP_DIR / "index.html"
ICON_PNG = APP_DIR / "icon.png"
ICON_SVG = APP_DIR / "icon.svg"
APP_HISTORY: List[Dict] = []


def _get_gemini_cfg() -> Tuple[str, str]:
    try:
        env = load_env()
    except FileNotFoundError:
        return "", DEFAULT_GEMINI_MODEL
    return env.get("GEMINI_API_KEY", ""), env.get("GEMINI_MODEL", "") or DEFAULT_GEMINI_MODEL


def _read_text(rel: str) -> str:
    p = REPO_ROOT / rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _list_raw_files() -> List[Dict]:
    raw_dir = REPO_ROOT / "raw"
    if not raw_dir.exists():
        return []
    files = [p for p in raw_dir.iterdir() if p.is_file() and p.name != "README.md"]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for p in files[:25]:
        st = p.stat()
        out.append(
            {
                "name": p.name,
                "size_kb": round(st.st_size / 1024, 1),
                "modified": dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            }
        )
    return out


def _run_sync_action(action: str) -> str:
    if action == "mail":
        path = SCRIPTS_DIR / "fetch-newsletters.py"
        spec = importlib.util.spec_from_file_location("fetch_newsletters", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        n = mod.sync_newsletters()
        return f"Gmail controllato: {n} nuove newsletter salvate in raw/."
    if action == "telegram":
        proc = subprocess.run(
            ["/usr/bin/python3", str(SCRIPTS_DIR / "telegram-notify.py")],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or "Errore invio Telegram")
        return "Bollettino inviato su Telegram."
    if action == "scrapers":
        runner = REPO_ROOT / ".agents" / "scrapers" / "run_scrapers.sh"
        proc = subprocess.run(
            ["/bin/sh", str(runner)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        return output or "Scraper completati."
    raise ValueError(f"Azione sconosciuta: {action}")


class BrainHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, status: int, payload: Dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 15 * 1024 * 1024:
            raise ValueError("Payload non valido o troppo grande.")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            html_bytes = INDEX_HTML.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)
            return

        if self.path in {"/icon.png", "/apple-touch-icon.png"} and ICON_PNG.exists():
            data = ICON_PNG.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if self.path == "/icon.svg" and ICON_SVG.exists():
            data = ICON_SVG.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if self.path == "/manifest.json":
            manifest = json.dumps(
                {
                    "name": "Roma Second Brain",
                    "short_name": "Roma Brain",
                    "start_url": "/",
                    "display": "standalone",
                    "background_color": "#0b0c10",
                    "theme_color": "#0b0c10",
                    "icons": [
                        {"src": "/icon.png", "sizes": "1024x1024", "type": "image/png"},
                        {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"},
                    ],
                }
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
            self.send_header("Content-Length", str(len(manifest)))
            self.end_headers()
            self.wfile.write(manifest)
            return

        if self.path == "/api/data":
            gemini_key, _ = _get_gemini_cfg()
            self._send_json(
                HTTPStatus.OK,
                {
                    "bulletin_md": _read_text("wiki/eventi/prossimi.md"),
                    "preferenze_md": _read_text("wiki/preferenze.md"),
                    "fonti_md": _read_text("wiki/fonti.md"),
                    "log_md": _read_text("wiki/log.md"),
                    "venues": load_venues(),
                    "raw_files": _list_raw_files(),
                    "ai_enabled": bool(gemini_key),
                },
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        try:
            body = self._read_json()
            if self.path == "/api/chat":
                if body.get("reset"):
                    APP_HISTORY.clear()
                    self._send_json(HTTPStatus.OK, {"reply": "Conversazione azzerata."})
                    return
                msg = (body.get("message") or "").strip()
                if not msg:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Messaggio vuoto."})
                    return
                key, model = _get_gemini_cfg()
                if not key:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "GEMINI_API_KEY non configurata in ~/.gemini/config/roma-telegram.env"})
                    return
                reply = ask_brain_ai(key, model, msg, history=APP_HISTORY)
                self._send_json(HTTPStatus.OK, {"reply": reply})
                return

            if self.path == "/api/flyer":
                b64_data = (body.get("image_base64") or "").split(",", 1)[-1]
                mime = body.get("mime") or "image/jpeg"
                caption = (body.get("caption") or "").strip()
                if not b64_data:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Nessuna immagine ricevuta."})
                    return
                img_bytes = base64.b64decode(b64_data)
                ext = ".png" if "png" in mime.lower() else ".jpg"
                now = dt.datetime.now()
                filename = f"app_flyer_{now.strftime('%Y-%m-%d_%H%M%S')}{ext}"
                out_path = REPO_ROOT / "raw" / filename
                out_path.write_bytes(img_bytes)

                key, model = _get_gemini_cfg()
                if not key:
                    self._send_json(HTTPStatus.OK, {"file": filename, "analysis": "Flyer salvato in raw/ (aggiungi GEMINI_API_KEY per leggerlo subito)."})
                    return
                analysis = analyze_flyer_bytes(key, model, img_bytes, mime, caption)
                out_path.with_name(out_path.stem + "_estratti.md").write_text(
                    f"# Estratto Flyer ({filename})\n\n{analysis}\n", encoding="utf-8"
                )
                self._send_json(HTTPStatus.OK, {"file": filename, "analysis": analysis})
                return

            if self.path == "/api/note":
                text = (body.get("text") or "").strip()
                if not text:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Nota vuota."})
                    return
                filename = save_raw_note(text, prefix="app")
                self._send_json(HTTPStatus.OK, {"file": filename})
                return

            if self.path == "/api/venue-note":
                venue_id = (body.get("id") or "").strip()
                note = body.get("note") or ""
                if not update_venue_note(venue_id, note):
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Locale non trovato."})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            if self.path == "/api/sync":
                action = (body.get("action") or "").strip()
                msg = _run_sync_action(action)
                self._send_json(HTTPStatus.OK, {"message": msg})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint non trovato."})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def main() -> int:
    server = ThreadingHTTPServer((HOST, PORT), BrainHandler)
    print(f"Roma Second Brain App attiva su http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

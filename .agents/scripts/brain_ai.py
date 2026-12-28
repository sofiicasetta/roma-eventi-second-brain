"""Shared AI, wiki parsing, and Gemini helpers for Roma Second Brain (bot & local app)."""

import base64
import datetime as dt
import json
import re
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from telegram_common import REPO_ROOT, clean_markdown

DEFAULT_GEMINI_MODEL = "gemini-3.6-flash"
GEMINI_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-latest",
]
RETRYABLE_HTTP_CODES = {404, 429, 500, 503}
MAX_HISTORY_TURNS = 8


def save_raw_note(text: str, prefix: str = "nota") -> str:
    now = dt.datetime.now()
    filename = f"{prefix}_{now.strftime('%Y-%m-%d_%H%M%S')}.md"
    out_path = REPO_ROOT / "raw" / filename
    out_path.write_text(f"# Nota ({now.strftime('%Y-%m-%d %H:%M')})\n\n{text}\n", encoding="utf-8")
    return filename


def load_venues() -> List[Dict]:
    """Parse all individual venue cards in wiki/locali/schede/ into structured dicts."""
    schede_dir = REPO_ROOT / "wiki" / "locali" / "schede"
    venues: List[Dict] = []
    if not schede_dir.exists():
        return venues
    for md in sorted(schede_dir.glob("*.md")):
        raw = md.read_text(encoding="utf-8")
        lines = raw.splitlines()
        body_start = 0
        if lines and lines[0].strip() == "---":
            for idx in range(1, min(len(lines), 25)):
                if lines[idx].strip() == "---":
                    body_start = idx + 1
                    break
        content_lines = [l for l in lines[body_start:] if l.strip()]
        lat = None
        lon = None
        if body_start > 0:
            for l in lines[1:body_start]:
                if l.startswith("lat:"):
                    try:
                        lat = float(l.split(":", 1)[1].strip())
                    except ValueError:
                        pass
                elif l.startswith("lon:"):
                    try:
                        lon = float(l.split(":", 1)[1].strip())
                    except ValueError:
                        pass
        title = md.stem
        for l in content_lines[:4]:
            if l.startswith("# "):
                title = l[2:].strip()
                break
        tags = []
        for l in content_lines[1:6]:
            if l.startswith("- "):
                continue
            found = re.findall(r"#([a-z0-9-]+)", l.lower())
            if found:
                tags = found
                break

        def _field(prefix: str) -> str:
            for l in content_lines:
                if l.startswith(prefix):
                    return clean_markdown(l[len(prefix) :].strip())
            return ""

        venues.append(
            {
                "id": md.stem,
                "file": str(md.relative_to(REPO_ROOT)),
                "name": title,
                "tags": tags,
                "zona": _field("- **Zona:**"),
                "tipo": _field("- **Tipo:**"),
                "offre": _field("- **Cosa offre:**"),
                "sito": _field("- **Sito:**") or _field("- **Fonti:**"),
                "note": _field("- **Note personali:**"),
                "lat": lat,
                "lon": lon,
            }
        )
    return venues


def update_venue_note(venue_id: str, new_note: str) -> bool:
    """Update the '- **Note personali:**' line inside a venue card."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", venue_id)
    md = REPO_ROOT / "wiki" / "locali" / "schede" / f"{safe_id}.md"
    if not md.exists():
        return False
    lines = md.read_text(encoding="utf-8").splitlines()
    clean_note = new_note.replace("\n", " ").strip() or "*(da compilare)*"
    replaced = False
    for idx, line in enumerate(lines):
        if line.startswith("- **Note personali:**"):
            lines[idx] = f"- **Note personali:** {clean_note}"
            replaced = True
            break
    if not replaced:
        lines.append(f"- **Note personali:** {clean_note}")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def build_wiki_context(include_venues: bool = True) -> str:
    parts: List[str] = [f"Data e ora attuale: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}"]
    for label, rel in [
        ("PREFERENZE UTENTE", "wiki/preferenze.md"),
        ("BOLLETTINO EVENTI ATTUALE (prossimi.md)", "wiki/eventi/prossimi.md"),
    ]:
        p = REPO_ROOT / rel
        if p.exists():
            parts.append(f"=== {label} ===\n{clean_markdown(p.read_text(encoding='utf-8'))}")

    if include_venues:
        schede_dir = REPO_ROOT / "wiki" / "locali" / "schede"
        if schede_dir.exists():
            venue_blocks = [clean_markdown(md.read_text(encoding="utf-8")) for md in sorted(schede_dir.glob("*.md"))]
            parts.append("=== SCHEDE LOCALI ROMA ===\n" + "\n\n".join(venue_blocks))
    return "\n\n".join(parts)


def _generation_config_for(model: str, include_thinking: bool = True) -> Dict:
    cfg: Dict = {"temperature": 0.4, "maxOutputTokens": 4096}
    if not include_thinking:
        return cfg
    lowered = model.lower()
    if any(tag in lowered for tag in ("gemini-3.6", "gemini-3.7", "gemini-3.8")):
        cfg["thinkingConfig"] = {"thinkingLevel": "low"}
    elif "gemini-2.5" in lowered and "lite" not in lowered:
        cfg["thinkingConfig"] = {"thinkingBudget": 512}
    return cfg


def _post_gemini(api_key: str, model: str, payload: Dict) -> Dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_gemini(
    api_key: str,
    model: str,
    system_text: str,
    user_parts: List[Dict],
    history: Optional[List[Dict]] = None,
) -> str:
    contents: List[Dict] = []
    if history:
        contents.extend(history[-(MAX_HISTORY_TURNS * 2) :])
    contents.append({"role": "user", "parts": user_parts})

    base_payload = {
        "systemInstruction": {"parts": [{"text": system_text}]},
        "contents": contents,
    }

    candidates_order = [model] + [m for m in GEMINI_FALLBACK_MODELS if m != model]
    data: Optional[Dict] = None
    last_err: Optional[Exception] = None

    for candidate_model in candidates_order:
        include_thinking = True
        for attempt in range(2):
            payload = dict(base_payload, generationConfig=_generation_config_for(candidate_model, include_thinking))
            try:
                data = _post_gemini(api_key, candidate_model, payload)
                break
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code == 400 and include_thinking:
                    include_thinking = False
                    continue
                if exc.code in RETRYABLE_HTTP_CODES:
                    if attempt == 0 and exc.code in {429, 503}:
                        time.sleep(1.5)
                        continue
                    break
                raise
            except (TimeoutError, socket.timeout, urllib.error.URLError) as exc:
                last_err = exc
                break
        if data is not None:
            break

    if data is None:
        if last_err is not None:
            raise last_err
        raise RuntimeError("Nessun modello Gemini disponibile al momento.")

    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Nessuna risposta restituita da Gemini.")
    reply_parts = candidates[0].get("content", {}).get("parts", [])
    reply_text = clean_markdown(
        "\n".join(p.get("text", "") for p in reply_parts if p.get("text") and not p.get("thought")).strip()
    )
    if not reply_text:
        raise RuntimeError("Risposta vuota da Gemini.")
    if candidates[0].get("finishReason") == "MAX_TOKENS":
        reply_text += "\n\n(Risposta troncata per lunghezza)"

    if history is not None:
        history.append({"role": "user", "parts": user_parts})
        history.append({"role": "model", "parts": [{"text": reply_text}]})
        if len(history) > MAX_HISTORY_TURNS * 2:
            del history[: len(history) - MAX_HISTORY_TURNS * 2]
    return reply_text


def ask_brain_ai(api_key: str, model: str, user_text: str, history: Optional[List[Dict]] = None) -> str:
    system_prompt = (
        "Sei l'assistente personale del Second Brain sugli eventi a Roma. "
        "Rispondi in italiano, in modo pratico, chiaro e diretto. "
        "Basati esclusivamente sulle preferenze, sul bollettino e sulle schede dei locali qui sotto. "
        "Se il bollettino non copre la data richiesta o un locale non ha programmazione certa nel testo, dillo chiaramente senza inventare eventi.\n\n"
        + build_wiki_context(include_venues=True)
    )
    return call_gemini(api_key, model, system_prompt, [{"text": user_text}], history=history)


def analyze_flyer_bytes(api_key: str, model: str, image_bytes: bytes, mime: str, caption: str = "") -> str:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        "Leggi questa locandina / foto di un evento ed estrai in italiano in modo ordinato: "
        "Titolo evento, Data e orario, Locale e quartiere, Genere/tipo di serata, Prezzo/tessera (se visibile), "
        "e se è in linea con le preferenze dell'utente."
    )
    if caption.strip():
        prompt += f"\nNota inviata dall'utente con la foto: {caption.strip()}"

    system_prompt = (
        "Sei l'assistente del Second Brain eventi di Roma. Estrai solo informazioni chiaramente leggibili nell'immagine, "
        "senza inventare dettagli mancanti.\n\n"
        + build_wiki_context(include_venues=False)
    )
    parts = [{"text": prompt}, {"inlineData": {"mimeType": mime, "data": b64}}]
    return call_gemini(api_key, model, system_prompt, parts, history=None)

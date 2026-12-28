#!/usr/bin/env python3
"""Geocode venue cards in wiki/locali/schede/ and store lat/lon in YAML frontmatter."""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain_ai import load_venues
from telegram_common import REPO_ROOT

# Verified neighborhood fallback centers (used only if street address search returns outside Rome)
ZONE_FALLBACKS = [
    ("trastevere", (41.8895, 12.4700)),
    ("portuense", (41.8725, 12.4675)),
    ("san lorenzo", (41.8985, 12.5135)),
    ("nomentano", (41.9300, 12.5230)),
    ("monte sacro", (41.9345, 12.5280)),
    ("mandrione", (41.8805, 12.5270)),
    ("pigneto", (41.8890, 12.5245)),
    ("ostiense", (41.8690, 12.4810)),
    ("garbatella", (41.8615, 12.4865)),
    ("portonaccio", (41.9015, 12.5365)),
    ("prenestina", (41.8940, 12.5430)),
    ("centocelle", (41.8855, 12.5625)),
    ("esquilino", (41.8905, 12.5110)),
    ("flaminio", (41.9295, 12.4745)),
    ("appia", (41.8565, 12.5150)),
]

# Known exact street overrides where venue name alone can be ambiguous
QUERY_OVERRIDES = {
    "alcazar-live": "Via Cardinale Merry del Val 14, Roma, Italia",
    "angelo-mai": "Viale delle Terme di Caracalla 55a, Roma, Italia",
    "auditorium-parco-della-musica": "Viale Pietro de Coubertin 30, Roma, Italia",
    "boogie-club": "Via Gaetano Astolfi 63, Roma, Italia",
    "brancaleone": "Via Levanna 11, Roma, Italia",
    "casa-del-jazz": "Viale di Porta Ardeatina 55, Roma, Italia",
    "casa-di-birillo": "San Lorenzo, Roma, Italia",
    "casetta-rossa": "Via Giovanni Battista Magnaghi 14, Roma, Italia",
    "cieloterra": "Via di Portonaccio 94, Roma, Italia",
    "cinema-troisi": "Via Girolamo Induno 1, Roma, Italia",
    "communia": "Viale dello Scalo San Lorenzo 33, Roma, Italia",
    "csoa-la-strada": "Via Francesco Passino 24, Roma, Italia",
    "esc-atelier": "Via dei Volsci 159, Roma, Italia",
    "ex-snia-viscosa": "Via Prenestina 175, Roma, Italia",
    "fanfulla-5a": "Via Fanfulla da Lodi 5a, Roma, Italia",
    "forte-prenestino": "Via Federico Delpino, Roma, Italia",
    "frisson": "Via Alberto da Giussano 69, Roma, Italia",
    "jey-club": "Via Ostiense 385, Roma, Italia",
    "l-antiquario": "San Lorenzo, Roma, Italia",
    "largo-venue": "Via Biordo Michelotti 2, Roma, Italia",
    "le-mura": "Via di Porta Labicana 24, Roma, Italia",
    "maison-rose": "Pigneto, Roma, Italia",
    "metro-core": "Via Guglielmo Albimonte 18c, Roma, Italia",
    "monk-roma": "Via Giuseppe Mirri 35, Roma, Italia",
    "na-cosetta": "Via Ettore Giovenale 54, Roma, Italia",
    "nuovo-cinema-aquila": "Via L'Aquila 68, Roma, Italia",
    "on-stage-pigneto": "Via Perugia 12, Roma, Italia",
    "pierrot-le-fou": "Via Macerata 58, Roma, Italia",
    "poppyficio": "Via degli Olivi 29, Roma, Italia",
    "pulp": "Piazza Giovanni da Triora, Roma, Italia",
    "rhizome": "Via Nuoro 10, Roma, Italia",
    "shamat": "Via delle Palme 108, Roma, Italia",
    "snodo-mandrione": "Via del Mandrione, Roma, Italia",
    "sparwasser": "Via del Pigneto 215, Roma, Italia",
    "spin-time-labs": "Via di Santa Croce in Gerusalemme 55, Roma, Italia",
    "trenta-formiche": "Via del Mandrione 3, Roma, Italia",
    "villetta-social-lab": "Via degli Armatori 3, Roma, Italia",
    "zalib": "Via della Penitenza 35, Roma, Italia",
}


def _in_rome(lat: float, lon: float) -> bool:
    return 41.78 <= lat <= 41.99 and 12.35 <= lon <= 12.66


def _photon_lookup(query: str) -> Optional[Tuple[float, float]]:
    url = (
        "https://photon.komoot.io/api/?q="
        + urllib.parse.quote(query)
        + "&limit=3&lat=41.89&lon=12.49"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "RomaSecondBrain/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    for feat in data.get("features", []):
        coords = feat.get("geometry", {}).get("coordinates", [])
        if len(coords) >= 2:
            lon, lat = float(coords[0]), float(coords[1])
            if _in_rome(lat, lon):
                return round(lat, 6), round(lon, 6)
    return None


def _nominatim_lookup(query: str) -> Optional[Tuple[float, float]]:
    url = (
        "https://nominatim.openstreetmap.org/search?format=json&limit=2&q="
        + urllib.parse.quote(query)
    )
    req = urllib.request.Request(url, headers={"User-Agent": "RomaSecondBrain/1.0 (sofiacasetta)"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        items = json.loads(resp.read().decode("utf-8"))
    for item in items:
        lat, lon = float(item["lat"]), float(item["lon"])
        if _in_rome(lat, lon):
            return round(lat, 6), round(lon, 6)
    return None


def _zone_fallback(zona: str) -> Tuple[float, float]:
    z = zona.lower()
    for key, coords in ZONE_FALLBACKS:
        if key in z:
            return coords
    return (41.8902, 12.4922)


def _update_frontmatter_coords(md_path: Path, lat: float, lon: float) -> None:
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return
    end_idx = None
    for idx in range(1, min(len(lines), 30)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return
    fm_lines = [l for l in lines[1:end_idx] if not l.startswith(("lat:", "lon:"))]
    fm_lines.append(f"lat: {lat}")
    fm_lines.append(f"lon: {lon}")
    new_lines = ["---"] + fm_lines + ["---"] + lines[end_idx + 1 :]
    md_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def main() -> int:
    venues = load_venues()
    geocoded = 0
    fallbacks = 0
    for idx, v in enumerate(venues):
        vid = v["id"]
        query = QUERY_OVERRIDES.get(vid, f"{v['name']}, {v['zona']}, Roma, Italia")
        coords = None
        for lookup in (_photon_lookup, _nominatim_lookup):
            try:
                coords = lookup(query)
                if coords is None and "," in query:
                    street_only = re.sub(r"\s+\d+[a-zA-Z]?\s*,", ",", query)
                    if street_only != query:
                        coords = lookup(street_only)
            except Exception:
                coords = None
            if coords is not None:
                break
            time.sleep(1.0)

        if coords is None:
            coords = _zone_fallback(v["zona"])
            offset = ((idx % 5) - 2) * 0.0007
            coords = (round(coords[0] + offset, 6), round(coords[1] - offset, 6))
            fallbacks += 1
        else:
            geocoded += 1

        _update_frontmatter_coords(REPO_ROOT / v["file"], coords[0], coords[1])
        time.sleep(0.5)

    print(f"Geocoded via OSM: {geocoded}, fallback zona: {fallbacks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

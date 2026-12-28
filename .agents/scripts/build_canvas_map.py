#!/usr/bin/env python3
"""Generate Obsidian's interactive 'wiki/Mappa di Roma.canvas' from all venue cards."""

import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain_ai import load_venues
from telegram_common import REPO_ROOT

CANVAS_PATH = REPO_ROOT / "wiki" / "Mappa di Roma.canvas"

# Obsidian Canvas preset colors: 1=red, 2=orange, 3=yellow, 4=green, 5=cyan, 6=purple
GENRE_COLOR = {
    "jam": "4",
    "standup": "3",
    "jazz": "5",
    "elettronica": "2",
    "indie": "6",
    "cultura": "1",
}

ZONES = [
    {
        "key": "trastevere",
        "label": "🏛 Trastevere & Portuense (Zona Base)",
        "color": "2",
        "x": -1080,
        "y": -220,
        "cols": 2,
        "match": lambda z: any(k in z for k in ("trastevere", "portuense")),
        "edge_from": "left",
        "edge_to": "right",
    },
    {
        "key": "flaminio",
        "label": "🎼 Flaminio & Nomentano",
        "color": "5",
        "x": -240,
        "y": -780,
        "cols": 2,
        "match": lambda z: any(k in z for k in ("flaminio", "nomentano", "monte sacro")),
        "edge_from": "top",
        "edge_to": "bottom",
    },
    {
        "key": "san_lorenzo",
        "label": "🎓 San Lorenzo & Esquilino",
        "color": "6",
        "x": 520,
        "y": -720,
        "cols": 2,
        "match": lambda z: any(k in z for k in ("san lorenzo", "esquilino")),
        "edge_from": "right",
        "edge_to": "left",
    },
    {
        "key": "pigneto",
        "label": "⚡ Pigneto & Mandrione",
        "color": "4",
        "x": 540,
        "y": -140,
        "cols": 3,
        "match": lambda z: any(k in z for k in ("pigneto", "mandrione")) and "portonaccio" not in z,
        "edge_from": "right",
        "edge_to": "left",
    },
    {
        "key": "centocelle",
        "label": "🏰 Portonaccio, Prenestina & Centocelle",
        "color": "1",
        "x": 1440,
        "y": -280,
        "cols": 2,
        "match": lambda z: any(k in z for k in ("portonaccio", "prenestina", "centocelle")),
        "edge_from": "right",
        "edge_to": "left",
    },
    {
        "key": "ostiense",
        "label": "🎸 Ostiense, Garbatella & Appia",
        "color": "3",
        "x": -340,
        "y": 480,
        "cols": 3,
        "match": lambda z: any(k in z for k in ("ostiense", "garbatella", "appia")),
        "edge_from": "bottom",
        "edge_to": "top",
    },
]


def _nid(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def build_canvas() -> Dict:
    venues = load_venues()
    buckets: Dict[str, List[Dict]] = {z["key"]: [] for z in ZONES}
    for v in venues:
        z_low = v["zona"].lower()
        placed = False
        for z in ZONES:
            if z["match"](z_low):
                buckets[z["key"]].append(v)
                placed = True
                break
        if not placed:
            buckets["pigneto"].append(v)

    nodes: List[Dict] = []
    edges: List[Dict] = []

    # Central Rome hub: map backdrop + bulletin + legend
    map_id = _nid("center-map")
    nodes.append(
        {
            "id": map_id,
            "type": "file",
            "file": "wiki/assets/mappa-roma.png",
            "x": -220,
            "y": -170,
            "width": 440,
            "height": 332,
        }
    )

    bulletin_id = _nid("center-bulletin")
    nodes.append(
        {
            "id": bulletin_id,
            "type": "file",
            "file": "wiki/eventi/prossimi.md",
            "x": -180,
            "y": 190,
            "width": 360,
            "height": 110,
            "color": "3",
        }
    )

    legend_id = _nid("center-legend")
    nodes.append(
        {
            "id": legend_id,
            "type": "text",
            "text": (
                "### 🗺 Cittadella Eventi Roma\n"
                "🟢 `#jam` · 🟡 `#standup` · 🔵 `#jazz`\n"
                "🟠 `#elettronica` · 🟣 `#indie` · 🔴 `#cultura`"
            ),
            "x": -180,
            "y": -300,
            "width": 360,
            "height": 105,
        }
    )

    edges.append(
        {
            "id": _nid("edge-map-bulletin"),
            "fromNode": map_id,
            "fromSide": "bottom",
            "toNode": bulletin_id,
            "toSide": "top",
        }
    )

    card_w, card_h = 250, 96
    gap_x, gap_y = 22, 20
    pad_x, pad_top, pad_bot = 28, 56, 28

    for zone in ZONES:
        items = buckets[zone["key"]]
        cols = zone["cols"]
        rows = max(1, (len(items) + cols - 1) // cols)
        gw = pad_x * 2 + cols * card_w + (cols - 1) * gap_x
        gh = pad_top + pad_bot + rows * card_h + (rows - 1) * gap_y
        gid = _nid(f"group-{zone['key']}")
        nodes.append(
            {
                "id": gid,
                "type": "group",
                "x": zone["x"],
                "y": zone["y"],
                "width": gw,
                "height": gh,
                "color": zone["color"],
                "label": zone["label"],
            }
        )
        edges.append(
            {
                "id": _nid(f"edge-center-{zone['key']}"),
                "fromNode": map_id,
                "fromSide": zone["edge_from"],
                "toNode": gid,
                "toSide": zone["edge_to"],
                "color": zone["color"],
            }
        )

        for idx, v in enumerate(items):
            col = idx % cols
            row = idx // cols
            vx = zone["x"] + pad_x + col * (card_w + gap_x)
            vy = zone["y"] + pad_top + row * (card_h + gap_y)
            primary_tag = v["tags"][0] if v["tags"] else "cultura"
            nodes.append(
                {
                    "id": _nid(f"venue-{v['id']}"),
                    "type": "file",
                    "file": v["file"],
                    "x": vx,
                    "y": vy,
                    "width": card_w,
                    "height": card_h,
                    "color": GENRE_COLOR.get(primary_tag, "1"),
                }
            )

    return {"nodes": nodes, "edges": edges}


def main() -> int:
    canvas = build_canvas()
    CANVAS_PATH.write_text(json.dumps(canvas, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Canvas generato: {len(canvas['nodes'])} nodi, {len(canvas['edges'])} collegamenti -> {CANVAS_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

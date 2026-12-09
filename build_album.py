#!/usr/bin/env python3
"""Build ``gallery-data.js`` from ``Imagenes/`` and optional ``memories.json``."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from media_utils import discover_media

DEFAULT_LETTER: dict[str, Any] = {
    "headline": "¡Feliz Cumpleaños, Carito!",
    "subtitle": "Un pequeño rincón hecho con todo mi amor para celebrar tu vida y cada momento juntos.",
    "letter_paragraphs": [
        "Hoy celebramos el día en que el mundo se volvió más bonito porque llegaste tú. Quise reunir estos recuerdos para recordarte cuánto iluminas mis días con tu sonrisa, tu ternura y esa manera única que tienes de hacer especial hasta el instante más sencillo.",
        "Cada foto y cada video de esta página guarda un pedacito de nuestra historia: nuestras risas, nuestras aventuras y la paz enorme que siento cuando estoy contigo.",
        "Deseo que este nuevo año de vida te regale sueños cumplidos, abrazos infinitos y muchísimos más momentos para seguir coleccionando juntos. Te amo muchísimo, hoy y siempre.",
    ],
    "closing_toast": "Por un año más lleno de amor, risas y magia juntos. ¡Feliz cumpleaños, mi amor!",
}

_IMAGE_CAPTIONS = [
    ("Instante Contigo", "Cada momento a tu lado se convierte en mi recuerdo favorito."),
    ("Tu Sonrisa", "Esa sonrisa tuya tiene el poder de alegrarme cualquier día."),
    ("Nuestra Historia", "Un pedacito de felicidad guardado para recordarlo siempre."),
    ("Magia Cotidiana", "Contigo hasta los días más simples se sienten extraordinarios."),
    ("Mi Lugar Favorito", "No importa el lugar, si estás tú ahí es donde quiero estar."),
]

_VIDEO_CAPTIONS = [
    ("Recuerdo en Movimiento", "Un instante vivo para volver a sonreír cada vez que lo veamos."),
    ("Risas que Se Quedan", "De esos momentos que quiero repetir mil veces contigo."),
]


def _default_analysis(item: dict[str, Any], index: int) -> dict[str, Any]:
    """Provide warm romantic fallback copy before Gemini API curation has run."""
    if item["kind"] == "video":
        title, caption = _VIDEO_CAPTIONS[index % len(_VIDEO_CAPTIONS)]
        mood = "celebracion"
        chapter = "Videos inolvidables"
    else:
        title, caption = _IMAGE_CAPTIONS[index % len(_IMAGE_CAPTIONS)]
        mood = ["ternura", "risas", "recuerdo", "aventura", "celebracion"][index % 5]
        chapter = "Nuestros recuerdos"

    return {
        "title": title,
        "caption": caption,
        "mood": mood,
        "chapter": chapter,
        "highlight_score": 8,
    }


def load_memories_payload(base_dir: Path) -> dict[str, Any]:
    """Combine live files in ``Imagenes/`` with ``memories.json`` when available."""
    media_items = discover_media(base_dir / "Imagenes", base_dir=base_dir)
    memories_path = base_dir / "memories.json"

    saved_payload: dict[str, Any] = {}
    if memories_path.exists():
        try:
            saved_payload = json.loads(memories_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved_payload = {}

    saved_by_name = {
        entry.get("filename"): entry
        for entry in saved_payload.get("items", [])
        if entry.get("filename")
    }

    merged_items: list[dict[str, Any]] = []
    for idx, item in enumerate(media_items):
        saved = saved_by_name.get(item["filename"], {})
        analysis = saved.get("analysis") or _default_analysis(item, idx)
        merged_items.append(
            {
                "filename": item["filename"],
                "rel_path": item["rel_path"],
                "kind": item["kind"],
                "mime_type": item["mime_type"],
                "analysis": analysis,
            }
        )

    assets = dict(saved_payload.get("assets") or {})
    if not assets.get("audio") and (base_dir / "assets" / "dedicatoria_carito.wav").exists():
        assets["audio"] = "assets/dedicatoria_carito.wav"
    if not assets.get("cover") and (base_dir / "assets" / "portada_carito.png").exists():
        assets["cover"] = "assets/portada_carito.png"

    return {
        "honoree": saved_payload.get("honoree") or "Carito",
        "generated_at": saved_payload.get("generated_at") or datetime.now(timezone.utc).isoformat(),
        "curated_with_gemini": bool(saved_payload.get("items")),
        "letter": saved_payload.get("letter") or DEFAULT_LETTER,
        "assets": assets,
        "items": merged_items,
    }


def build_album(base_dir: Path) -> Path:
    """Write ``gallery-data.js`` so ``index.html`` works both locally and in static hosting."""
    payload = load_memories_payload(base_dir)
    output_path = base_dir / "gallery-data.js"
    js_content = (
        "// Generado automáticamente por build_album.py. Puedes enriquecerlo con curate_memories.py.\n"
        f"window.BIRTHDAY_ALBUM_DATA = {json.dumps(payload, ensure_ascii=False, indent=2)};\n"
    )
    output_path.write_text(js_content, encoding="utf-8")
    return output_path


def main() -> int:
    base_dir = Path(__file__).resolve().parent
    out = build_album(base_dir)
    data = load_memories_payload(base_dir)
    print(f"Generado {out.name} con {len(data['items'])} recuerdos de Imagenes/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

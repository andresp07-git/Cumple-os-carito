#!/usr/bin/env python3
"""Curate birthday photos and videos in Imagenes/ using the Gemini Interactions API."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

from build_album import build_album
from media_utils import discover_media, load_dotenv, sanitize_error

TEXT_VISION_MODEL = "gemini-4-hydrogen"
TTS_MODEL = "gemini-3.8-flash-tts"
IMAGE_MODEL = "gemini-nano-banana-2.1"

INLINE_IMAGE_MAX_BYTES = 8 * 1024 * 1024

MEMORY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Título breve y emotivo en español (máximo 7 palabras).",
        },
        "caption": {
            "type": "string",
            "description": "Dedicatoria o descripción cálida en español de 1 a 2 frases.",
        },
        "mood": {
            "type": "string",
            "enum": ["celebracion", "risas", "ternura", "aventura", "recuerdo"],
        },
        "chapter": {
            "type": "string",
            "description": "Nombre corto de capítulo temático en español (ej. 'Momentos de alegría').",
        },
        "highlight_score": {
            "type": "integer",
            "minimum": 1,
            "maximum": 10,
        },
    },
    "required": ["title", "caption", "mood", "chapter", "highlight_score"],
}

LETTER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "subtitle": {"type": "string"},
        "letter_paragraphs": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 3,
            "maxItems": 4,
        },
        "closing_toast": {"type": "string"},
    },
    "required": ["headline", "subtitle", "letter_paragraphs", "closing_toast"],
}


def _import_genai() -> tuple[Any, Any, Any]:
    """Import google-genai lazily so unit tests and offline previews do not require it."""
    try:
        from google import genai
        from google.genai import errors, types

        return genai, types, errors
    except ImportError as exc:
        raise RuntimeError(
            "Falta el paquete 'google-genai'. Instálalo con: pip install -r requirements.txt"
        ) from exc


def _upload_and_wait(
    client: Any,
    types_mod: Any,
    file_path: Path,
    mime_type: str,
    max_attempts: int = 40,
) -> str:
    """Upload media via the Gemini Files API and wait until it becomes ACTIVE."""
    config = types_mod.UploadFileConfig(display_name=file_path.name, mime_type=mime_type)
    file_obj = client.files.upload(file=str(file_path), config=config)

    interval = 2.0
    for _ in range(max_attempts):
        current = client.files.get(name=file_obj.name)
        state = getattr(current, "state", None)
        state_name = state.name if hasattr(state, "name") else str(state)
        if state_name == "ACTIVE":
            return str(current.uri).split("?", 1)[0]
        if state_name == "FAILED":
            raise RuntimeError(f"El procesamiento del archivo '{file_path.name}' falló en Files API.")
        time.sleep(interval)
        interval = min(interval * 1.3, 10.0)

    raise TimeoutError(f"Tiempo de espera agotado para '{file_path.name}' en Files API.")


def _build_media_part(client: Any, types_mod: Any, item: dict[str, Any]) -> dict[str, Any]:
    """Build an Interactions API image or video content block for ``item``."""
    path = Path(item["abs_path"])
    if item["kind"] == "image" and item["size_bytes"] <= INLINE_IMAGE_MAX_BYTES:
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return {
            "type": "image",
            "data": encoded,
            "mime_type": item["mime_type"],
        }

    file_uri = _upload_and_wait(client, types_mod, path, item["mime_type"])
    return {
        "type": "video" if item["kind"] == "video" else "image",
        "uri": file_uri,
        "mime_type": item["mime_type"],
    }


def analyze_media_item(
    client: Any,
    types_mod: Any,
    item: dict[str, Any],
    honoree_name: str,
) -> dict[str, Any]:
    """Analyze one photo or video with Gemini 4 Hydrogen and return structured metadata."""
    media_part = _build_media_part(client, types_mod, item)
    prompt = (
        f"Estás creando un álbum de cumpleaños muy especial para {honoree_name}. "
        f"Observa este recuerdo ({'video' if item['kind'] == 'video' else 'foto'}: {item['filename']}) "
        "y escribe en español un título cálido, una descripción emotiva y personal sin inventar nombres "
        "propios de otras personas que no conozcas, elige el estado de ánimo que mejor encaje y sugiere un capítulo."
    )

    interaction = client.interactions.create(
        model=TEXT_VISION_MODEL,
        input=[media_part, {"type": "text", "text": prompt}],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": MEMORY_SCHEMA,
        },
        store=False,
    )
    if not interaction.output_text:
        raise RuntimeError(f"Gemini no devolvió texto para '{item['filename']}'.")
    return json.loads(interaction.output_text)


def generate_birthday_letter(
    client: Any,
    honoree_name: str,
    analyzed_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Synthesize a personalized birthday dedication letter from all analyzed memories."""
    summaries = "\n".join(
        f"- {item['filename']} [{item['analysis']['mood']} | {item['analysis']['chapter']}]: "
        f"{item['analysis']['title']} — {item['analysis']['caption']}"
        for item in analyzed_items
    )
    prompt = (
        f"Escribe una dedicatoria de cumpleaños inolvidable en español para {honoree_name}, "
        "inspirada en esta colección de recuerdos:\n"
        f"{summaries}\n\n"
        "Devuelve un titular festivo, un subtítulo breve, entre 3 y 4 párrafos cercanos y emotivos, "
        "y un brindis final."
    )

    interaction = client.interactions.create(
        model=TEXT_VISION_MODEL,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": LETTER_SCHEMA,
        },
        store=False,
    )
    if not interaction.output_text:
        raise RuntimeError("Gemini no devolvió la carta de cumpleaños.")
    return json.loads(interaction.output_text)


def generate_birthday_tts(
    client: Any,
    honoree_name: str,
    letter: dict[str, Any],
    output_path: Path,
) -> Path:
    """Generate a narrated WAV birthday dedication with Gemini 3.8 Flash TTS."""
    paragraphs = " ".join(letter.get("letter_paragraphs", []))
    script = f"¡Feliz cumpleaños, {honoree_name}! {paragraphs} {letter.get('closing_toast', '')}".strip()

    interaction = client.interactions.create(
        model=TTS_MODEL,
        input=[
            {
                "type": "text",
                "text": script,
                "annotations": [
                    {
                        "type": "speech_metadata",
                        "speaker": "Narrador",
                        "style": "Warm, joyful, affectionate birthday celebration in Spanish",
                    }
                ],
            }
        ],
        response_format={"type": "audio", "mime_type": "audio/wav"},
        store=False,
    )
    output_audio = getattr(interaction, "output_audio", None)
    if not output_audio or not getattr(output_audio, "data", None):
        raise RuntimeError("Gemini TTS no devolvió audio generado.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(base64.b64decode(output_audio.data))
    return output_path


def generate_birthday_cover(
    client: Any,
    honoree_name: str,
    letter: dict[str, Any],
    output_path: Path,
) -> Path:
    """Generate a celebratory cover illustration with Gemini Nano Banana 2.1."""
    prompt = (
        f"Warm editorial storybook illustration celebrating {honoree_name}'s birthday: "
        "golden candlelight, soft pastel florals, floating Polaroid frames, confetti sparkles, "
        f"and cozy celebratory atmosphere inspired by '{letter.get('headline', 'Feliz Cumpleaños')}'. "
        "No text or watermarks."
    )

    interaction = client.interactions.create(
        model=IMAGE_MODEL,
        input=prompt,
        response_format={"type": "image", "mime_type": "image/png"},
        store=False,
    )
    output_image = getattr(interaction, "output_image", None)
    if not output_image or not getattr(output_image, "data", None):
        raise RuntimeError("Gemini Image no devolvió una imagen de portada.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(base64.b64decode(output_image.data))
    return output_path


def _load_existing_cache(memories_path: Path) -> dict[str, dict[str, Any]]:
    """Index existing analyzed items by filename for incremental reuse."""
    if not memories_path.exists():
        return {}
    try:
        payload = json.loads(memories_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    cached: dict[str, dict[str, Any]] = {}
    for entry in payload.get("items", []):
        name = entry.get("filename")
        if name and entry.get("analysis"):
            cached[name] = entry
    return cached


def curate_project(
    base_dir: Path,
    honoree_name: str = "Carito",
    force: bool = False,
    skip_tts: bool = False,
    skip_cover: bool = False,
    limit: int | None = None,
    client: Any = None,
    types_mod: Any = None,
) -> dict[str, Any]:
    """Run the full Gemini curation workflow and rebuild ``album.html``."""
    load_dotenv(base_dir / ".env")
    if not os.environ.get("GEMINI_API_KEY") and client is None:
        raise RuntimeError(
            "GEMINI_API_KEY no está configurada. Crea un archivo .env o ejecuta: "
            "$env:GEMINI_API_KEY = 'tu_clave'"
        )

    if client is None or types_mod is None:
        genai_mod, sdk_types, _ = _import_genai()
        client = client or genai_mod.Client()
        types_mod = types_mod or sdk_types

    media_items = discover_media(base_dir / "Imagenes", base_dir=base_dir)
    if not media_items:
        raise RuntimeError(f"No se encontraron fotos ni videos en {base_dir / 'Imagenes'}.")

    if limit is not None and limit > 0:
        media_items = media_items[:limit]

    memories_path = base_dir / "memories.json"
    cache = {} if force else _load_existing_cache(memories_path)

    curated_items: list[dict[str, Any]] = []
    for idx, item in enumerate(media_items, start=1):
        cached = cache.get(item["filename"])
        is_fresh = (
            cached is not None
            and cached.get("size_bytes") == item["size_bytes"]
            and cached.get("mtime") == item["mtime"]
        )
        if is_fresh:
            print(f"[{idx}/{len(media_items)}] Caché reutilizada: {item['filename']}")
            analysis = cached["analysis"]
        else:
            print(f"[{idx}/{len(media_items)}] Analizando con {TEXT_VISION_MODEL}: {item['filename']}")
            analysis = analyze_media_item(client, types_mod, item, honoree_name)

        curated_items.append(
            {
                "filename": item["filename"],
                "rel_path": item["rel_path"],
                "kind": item["kind"],
                "mime_type": item["mime_type"],
                "size_bytes": item["size_bytes"],
                "mtime": item["mtime"],
                "analysis": analysis,
            }
        )

    print(f"Generando carta de cumpleaños con {TEXT_VISION_MODEL}...")
    letter = generate_birthday_letter(client, honoree_name, curated_items)

    assets_dir = base_dir / "assets"
    audio_rel: str | None = None
    cover_rel: str | None = None

    if not skip_tts:
        print(f"Generando narración de voz con {TTS_MODEL}...")
        try:
            audio_path = generate_birthday_tts(
                client, honoree_name, letter, assets_dir / "dedicatoria_carito.wav"
            )
            audio_rel = audio_path.relative_to(base_dir).as_posix()
        except Exception as exc:
            print(f"Aviso: no se pudo generar la narración TTS ({sanitize_error(exc)}).", file=sys.stderr)

    if not skip_cover:
        print(f"Generando portada ilustrada con {IMAGE_MODEL}...")
        try:
            cover_path = generate_birthday_cover(
                client, honoree_name, letter, assets_dir / "portada_carito.png"
            )
            cover_rel = cover_path.relative_to(base_dir).as_posix()
        except Exception as exc:
            print(f"Aviso: no se pudo generar la portada ({sanitize_error(exc)}).", file=sys.stderr)

    payload: dict[str, Any] = {
        "honoree": honoree_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "models": {
            "curation": TEXT_VISION_MODEL,
            "tts": None if skip_tts else TTS_MODEL,
            "cover": None if skip_cover else IMAGE_MODEL,
        },
        "letter": letter,
        "assets": {
            "audio": audio_rel,
            "cover": cover_rel,
        },
        "items": curated_items,
    }
    memories_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    album_path = build_album(base_dir)
    print(f"Listo: {memories_path.name} y {album_path.name} actualizados.")
    return payload


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cura recuerdos de Imagenes/ con Gemini API y actualiza gallery-data.js para index.html."
    )
    parser.add_argument("--name", default=os.environ.get("HONOREE_NAME", "Carito"), help="Nombre de la homenajeada.")
    parser.add_argument("--force", action="store_true", help="Reanaliza todas las fotos y videos.")
    parser.add_argument("--skip-tts", action="store_true", help="Omite la generación de audio TTS.")
    parser.add_argument("--skip-cover", action="store_true", help="Omite la generación de portada.")
    parser.add_argument("--limit", type=int, default=None, help="Procesa solo los primeros N archivos.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    base_dir = Path(__file__).resolve().parent
    try:
        curate_project(
            base_dir=base_dir,
            honoree_name=args.name,
            force=args.force,
            skip_tts=args.skip_tts,
            skip_cover=args.skip_cover,
            limit=args.limit,
        )
        return 0
    except Exception as exc:
        print(f"Error: {sanitize_error(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

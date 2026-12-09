"""Shared media discovery, environment loading, and secret redaction helpers."""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
import re
from typing import Any

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm"}

_MIME_OVERRIDES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
}


def detect_mime_type(file_path: Path) -> str:
    """Return a reliable MIME type for supported image and video files."""
    ext = file_path.suffix.lower()
    if ext in _MIME_OVERRIDES:
        return _MIME_OVERRIDES[ext]
    guessed, _ = mimetypes.guess_type(str(file_path))
    return guessed or "application/octet-stream"


def discover_media(media_dir: Path, base_dir: Path | None = None) -> list[dict[str, Any]]:
    """Scan ``media_dir`` and return sorted descriptors for photos and videos."""
    if not media_dir.exists() or not media_dir.is_dir():
        return []

    root = base_dir or media_dir.parent
    items: list[dict[str, Any]] = []
    for entry in sorted(media_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            kind = "image"
        elif ext in VIDEO_EXTENSIONS:
            kind = "video"
        else:
            continue

        stat = entry.stat()
        try:
            rel_path = entry.relative_to(root).as_posix()
        except ValueError:
            rel_path = entry.as_posix()

        items.append(
            {
                "filename": entry.name,
                "rel_path": rel_path,
                "abs_path": str(entry),
                "kind": kind,
                "mime_type": detect_mime_type(entry),
                "size_bytes": stat.st_size,
                "mtime": int(stat.st_mtime),
            }
        )

    return items


def load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a ``.env`` file without overriding existing env vars."""
    if not env_path.exists() or not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def sanitize_error(err: Exception | str, api_key: str | None = None) -> str:
    """Redact API keys, bearer tokens, and sensitive query parameters from errors."""
    text = str(err or "")
    active_key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY")
    if active_key and len(active_key) >= 8:
        text = text.replace(active_key, "[REDACTED_KEY]")

    text = re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "[REDACTED_KEY]", text)
    text = re.sub(r"AQ\.[0-9A-Za-z_\-]{20,}", "[REDACTED_KEY]", text)
    text = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.]+", "Bearer [REDACTED_TOKEN]", text, flags=re.IGNORECASE)
    text = re.sub(
        r"([?&](?:key|api_key|apiKey|access_token|auth|signature)=)[^&\s\"'<>()]+",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text[:500] + ("..." if len(text) > 500 else "")

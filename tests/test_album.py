"""Unit tests for media discovery, Gemini curation helpers, and gallery-data generation."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

import build_album
import curate_memories
import media_utils


class TestMediaUtils(unittest.TestCase):
    def test_discover_media_filters_and_sorts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            media_dir = Path(tmp) / "Imagenes"
            media_dir.mkdir()
            (media_dir / "b_photo.jpeg").write_bytes(b"jpgdata")
            (media_dir / "a_video.mp4").write_bytes(b"mp4data")
            (media_dir / "notes.txt").write_text("ignore", encoding="utf-8")

            items = media_utils.discover_media(media_dir, base_dir=Path(tmp))
            self.assertEqual([i["filename"] for i in items], ["a_video.mp4", "b_photo.jpeg"])
            self.assertEqual(items[0]["kind"], "video")
            self.assertEqual(items[0]["mime_type"], "video/mp4")
            self.assertEqual(items[1]["kind"], "image")
            self.assertEqual(items[1]["rel_path"], "Imagenes/b_photo.jpeg")

    def test_sanitize_error_redacts_keys(self) -> None:
        raw = "API error for AIzaSyFakeKey12345678901234567890?key=secret123"
        cleaned = media_utils.sanitize_error(raw, api_key="my_super_secret_key")
        self.assertNotIn("AIzaSyFakeKey", cleaned)
        self.assertNotIn("secret123", cleaned)
        self.assertIn("[REDACTED_KEY]", cleaned)
        self.assertIn("[REDACTED]", cleaned)


class TestBuildAlbum(unittest.TestCase):
    def test_build_album_generates_gallery_data_js_without_api(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            media_dir = base / "Imagenes"
            media_dir.mkdir()
            (media_dir / "foto1.png").write_bytes(b"pngbytes")
            (media_dir / "clip1.mp4").write_bytes(b"mp4bytes")

            out_path = build_album.build_album(base)
            self.assertTrue(out_path.exists())
            content = out_path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("//"))
            json_blob = content.split("window.BIRTHDAY_ALBUM_DATA = ", 1)[1].rstrip(";\n")
            data = json.loads(json_blob)

            self.assertEqual(data["honoree"], "Carito")
            self.assertFalse(data["curated_with_gemini"])
            self.assertEqual(len(data["items"]), 2)
            self.assertEqual(data["items"][0]["kind"], "video")
            self.assertEqual(data["items"][1]["kind"], "image")


class TestCurateMemories(unittest.TestCase):
    def test_curate_project_with_mock_gemini_client_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            media_dir = base / "Imagenes"
            media_dir.mkdir()
            (media_dir / "foto.png").write_bytes(b"fakepng")
            (media_dir / "video.mp4").write_bytes(b"fakevideo")

            mock_types = MagicMock()
            mock_client = MagicMock()

            uploaded_file = MagicMock()
            uploaded_file.name = "files/vid123"
            mock_client.files.upload.return_value = uploaded_file

            active_file = MagicMock()
            active_file.state = "ACTIVE"
            active_file.uri = "https://generativelanguage.googleapis.com/v1/files/vid123"
            mock_client.files.get.return_value = active_file

            photo_resp = MagicMock()
            photo_resp.output_text = json.dumps(
                {
                    "title": "Sonrisa dorada",
                    "caption": "Un instante lleno de luz.",
                    "mood": "ternura",
                    "chapter": "Momentos lindos",
                    "highlight_score": 9,
                }
            )
            video_resp = MagicMock()
            video_resp.output_text = json.dumps(
                {
                    "title": "Risas en vivo",
                    "caption": "Un recuerdo inolvidable juntos.",
                    "mood": "risas",
                    "chapter": "Celebración",
                    "highlight_score": 10,
                }
            )
            letter_resp = MagicMock()
            letter_resp.output_text = json.dumps(
                {
                    "headline": "¡Feliz Cumpleaños, Carito!",
                    "subtitle": "Para la persona que ilumina mi vida.",
                    "letter_paragraphs": ["Párrafo 1", "Párrafo 2", "Párrafo 3"],
                    "closing_toast": "¡Salud por ti!",
                }
            )
            tts_resp = MagicMock()
            tts_resp.output_audio = MagicMock(
                data=base64.b64encode(b"RIFFWAVEBYTES").decode("ascii"),
                mime_type="audio/wav",
            )
            cover_resp = MagicMock()
            cover_resp.output_image = MagicMock(
                data=base64.b64encode(b"PNGIMAGEBYTES").decode("ascii"),
                mime_type="image/png",
            )

            mock_client.interactions.create.side_effect = [
                photo_resp,
                video_resp,
                letter_resp,
                tts_resp,
                cover_resp,
            ]

            prev_key = os.environ.get("GEMINI_API_KEY")
            os.environ["GEMINI_API_KEY"] = "test-key-12345678"
            try:
                payload = curate_memories.curate_project(
                    base_dir=base,
                    honoree_name="Carito",
                    client=mock_client,
                    types_mod=mock_types,
                )
                self.assertEqual(len(payload["items"]), 2)
                self.assertEqual(payload["assets"]["audio"], "assets/dedicatoria_carito.wav")
                self.assertEqual(payload["assets"]["cover"], "assets/portada_carito.png")
                self.assertTrue((base / "assets" / "dedicatoria_carito.wav").exists())
                self.assertTrue((base / "assets" / "portada_carito.png").exists())
                self.assertTrue((base / "gallery-data.js").exists())

                # Second run should reuse cached per-item analyses (only letter + tts + cover = 3 calls)
                mock_client.interactions.create.reset_mock()
                mock_client.interactions.create.side_effect = [
                    letter_resp,
                    tts_resp,
                    cover_resp,
                ]
                curate_memories.curate_project(
                    base_dir=base,
                    honoree_name="Carito",
                    client=mock_client,
                    types_mod=mock_types,
                )
                self.assertEqual(mock_client.interactions.create.call_count, 3)
            finally:
                if prev_key is None:
                    os.environ.pop("GEMINI_API_KEY", None)
                else:
                    os.environ["GEMINI_API_KEY"] = prev_key


if __name__ == "__main__":
    unittest.main()

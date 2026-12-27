from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional


# A small curated list of voices useful for Indonesian kids/short-film content.
RECOMMENDED_VOICES = [
    "id-ID-GadisNeural",      # Indonesian female
    "id-ID-ArdiNeural",       # Indonesian male
    "en-US-AnaNeural",        # English child-like
    "en-US-JennyNeural",      # English female
    "en-GB-SoniaNeural",      # English British female
]


async def _generate_edge_tts(text: str, voice: str, rate: str, out_path: Path) -> None:
    import edge_tts  # lazy import

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def generate_tts(text: str, out_path: Path, voice: str = "id-ID-GadisNeural", rate: str = "+0%") -> Path:
    """Generate speech audio from text using edge-tts. Returns out_path.

    Raises RuntimeError with a friendly message if edge-tts is unavailable or fails.
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("Teks narasi kosong, tidak bisa membuat audio.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        asyncio.run(_generate_edge_tts(text, voice, rate, out_path))
    except ImportError as e:
        raise RuntimeError(
            "Paket 'edge-tts' belum terpasang. Jalankan: pip install edge-tts"
        ) from e
    except Exception as e:
        # Fallback: try pyttsx3 (offline, lower quality) if available
        try:
            import pyttsx3  # type: ignore

            engine = pyttsx3.init()
            engine.save_to_file(text, str(out_path))
            engine.runAndWait()
            if out_path.exists() and out_path.stat().st_size > 0:
                return out_path
        except Exception:
            pass
        raise RuntimeError(f"Gagal membuat TTS: {e}") from e

    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError("File audio TTS tidak terbentuk. Cek koneksi internet (edge-tts butuh internet).")
    return out_path


def list_voices_sync() -> list:
    """Return available edge-tts voices (may take a moment). Empty list on failure."""
    try:
        import edge_tts

        async def _list():
            return await edge_tts.list_voices()

        voices = asyncio.run(_list())
        # return simplified
        out = []
        for v in voices:
            out.append({
                "ShortName": v.get("ShortName"),
                "Locale": v.get("Locale"),
                "Gender": v.get("Gender"),
                "FriendlyName": v.get("FriendlyName"),
            })
        return out
    except Exception:
        return []

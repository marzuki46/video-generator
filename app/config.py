from __future__ import annotations

import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

APP_NAME = "Marzuki Video Generator"
APP_VERSION = "1.2.0"


def _resolve_root() -> Path:
    # When packaged by PyInstaller, use the folder containing the EXE (writable).
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # Dev mode: project root = parent of app/
    return Path(__file__).resolve().parent.parent


# Base paths
ROOT_DIR = _resolve_root()
APP_DIR = ROOT_DIR / "app"
PROJECTS_DIR = ROOT_DIR / "projects"
ASSETS_DIR = ROOT_DIR / "assets"
OUTPUT_DIR = ROOT_DIR / "output"
NOTEBOOKS_DIR = ROOT_DIR / "notebooks"
CONFIG_PATH = ROOT_DIR / "config.json"
TOKEN_PATH = ROOT_DIR / "token_google.json"  # local OAuth token, NEVER commit/share

# Ensure dirs exist
for _p in (PROJECTS_DIR, ASSETS_DIR, OUTPUT_DIR, NOTEBOOKS_DIR, ASSETS_DIR / "music", ASSETS_DIR / "images"):
    _p.mkdir(parents=True, exist_ok=True)


@dataclass
class AppSettings:
    # Google account email (label only, NOT a password). Used for display and Drive sync hints.
    google_account_email: str = ""
    # Optional: Google Drive folder name used for project sync
    drive_folder_name: str = "MarzukiVideoGenerator"
    # Default render settings
    default_width: int = 1280
    default_height: int = 720
    default_fps: int = 30
    # TTS
    tts_voice: str = "id-ID-GadisNeural"  # edge-tts voice
    tts_rate: str = "+0%"
    # Paths
    ffmpeg_path: str = "ffmpeg"  # assume on PATH; user can override
    # Colab notebook filename
    colab_notebook_name: str = "Video_Generator_Colab.ipynb"
    # AI connection (local only, gitignored). NO passwords/tokens stored.
    ai_provider: str = "gemini"  # gemini | chatgpt
    gemini_account_email: str = ""
    chatgpt_account_email: str = ""
    ai_connected: bool = False
    # Optional AI (OpenAI-compatible) for storyboard generation. Key stored locally in config.json (gitignored).
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    def save(self) -> None:
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls) -> "AppSettings":
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                # only keep known fields
                known = {f.name for f in cls.__dataclass_fields__.values()}
                return cls(**{k: v for k, v in data.items() if k in known})
            except Exception:
                return cls()
        return cls()

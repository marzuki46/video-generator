from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import List, Optional


def _new_id() -> str:
    return uuid.uuid4().hex[:10]


@dataclass
class Scene:
    id: str = field(default_factory=_new_id)
    title: str = "Scene"
    narration: str = ""  # text to speak / subtitle
    image_prompt: str = ""  # prompt for AI image generation (used in Colab)
    duration_sec: float = 5.0
    image_path: str = ""  # local path to image (optional)
    audio_path: str = ""  # local path to narration/audio (optional)
    background_music_path: str = ""  # optional per-scene override
    transition: str = "fade"  # fade | none | slideleft
    ken_burns: bool = True  # gentle zoom/pan motion

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Scene":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class RenderSettings:
    width: int = 1280
    height: int = 720
    fps: int = 30
    bg_color: str = "#1a1a2e"  # used when no image
    font_size: int = 48
    font_color: str = "#FFFFFF"
    subtitle_enabled: bool = True
    bgm_volume: float = 0.15  # 0..1
    narration_volume: float = 1.0
    voice: str = "id-ID-GadisNeural"
    tts_rate: str = "+0%"
    style: str = "anak"  # anak | film_pendek | umum

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "RenderSettings":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Project:
    name: str = "Proyek Baru"
    description: str = ""
    target_duration_min: float = 1.0
    render: RenderSettings = field(default_factory=RenderSettings)
    scenes: List[Scene] = field(default_factory=list)
    bgm_path: str = ""  # global background music
    version: str = "1.0"

    def total_duration_sec(self) -> float:
        return sum(max(0.0, s.duration_sec) for s in self.scenes)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["scenes"] = [s.to_dict() for s in self.scenes]
        d["render"] = self.render.to_dict()
        return d

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Project":
        data = json.loads(path.read_text(encoding="utf-8"))
        scenes = [Scene.from_dict(s) for s in data.get("scenes", [])]
        render = RenderSettings.from_dict(data.get("render", {}))
        return cls(
            name=data.get("name", "Proyek"),
            description=data.get("description", ""),
            target_duration_min=float(data.get("target_duration_min", 1.0)),
            render=render,
            scenes=scenes,
            bgm_path=data.get("bgm_path", ""),
            version=data.get("version", "1.0"),
        )

    @classmethod
    def new_sample(cls, name: str = "Lagu Anak - Contoh", target_min: float = 1.0) -> "Project":
        """Create a small sample project so the user can see the format."""
        p = cls(name=name, target_duration_min=target_min, description="Contoh proyek animasi anak.")
        p.render.style = "anak"
        p.scenes = [
            Scene(title="Pembuka", narration="Halo teman-teman! Mari kita bernyanyi bersama hari ini.", image_prompt="colorful cartoon kids waving hello, sunny park, bright colors, children's book illustration", duration_sec=6),
            Scene(title="Bait 1", narration="Lihatlah bintang di langit, bersinar terang di malam hari.", image_prompt="cute cartoon stars twinkling in night sky, moon smiling, children's illustration, soft colors", duration_sec=6),
            Scene(title="Bait 2", narration="Ayo belajar dan bermain, sambil tertawa riang gembira.", image_prompt="happy cartoon children playing in playground, colorful, cheerful, children's book style", duration_sec=6),
            Scene(title="Penutup", narration="Sampai jumpa teman-teman, sampai bertemu lagi!", image_prompt="cartoon kids waving goodbye, rainbow background, cheerful children's illustration", duration_sec=6),
        ]
        return p

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class Memo:
    id: str
    project: str
    text: str
    resolved: bool
    created_at: str
    updated_at: str
    resolved_at: str | None = None
    priority: str = "medium"

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "Memo":
        return cls(**{"priority": "medium", **value})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class WeeklyEntry:
    id: str
    project: str
    text: str
    week_start: str
    created_at: str
    updated_at: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "WeeklyEntry":
        return cls(**value)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AppConfig:
    x: int = 48
    y: int = 80
    visible: bool = True
    opacity: float = 0.82
    theme: str = "奶油纸"
    background: str = "#FFF8E7"
    foreground: str = "#263238"
    background_opacity: float = 1.0
    foreground_opacity: float = 1.0
    memo_spacing: int = 0
    overlay_width: int = 380
    overlay_min_height: int = 160
    hotkeys: dict[str, str] | None = None
    startup: bool = False
    projects: list[str] | None = None

    def normalize_appearance(self) -> None:
        self.memo_spacing = max(0, min(16, int(self.memo_spacing)))
        self.overlay_width = max(280, min(800, int(self.overlay_width)))
        self.overlay_min_height = max(160, min(900, int(self.overlay_min_height)))

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "AppConfig":
        known = {key: value[key] for key in cls.__dataclass_fields__ if key in value}
        config = cls(**known)
        config.projects = sorted(set(config.projects or []), key=str.casefold)
        config.normalize_appearance()
        return config

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

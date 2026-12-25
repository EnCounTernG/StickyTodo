from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any
from datetime import date
import math
import re


def bounded(value, low, high, default):
    try:
        number = float(value)
        return max(low, min(high, number)) if math.isfinite(number) else default
    except (TypeError, ValueError, OverflowError):
        return default


def valid_due(value):
    if value is None:
        return None
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("截止日请使用 YYYY-MM-DD")
    return value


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
    starred: bool = False
    due_date: str | None = None
    deleted_at: str | None = None

    def __post_init__(self):
        if not all(
            isinstance(v, str) and v.strip()
            for v in (
                self.id,
                self.project,
                self.text,
                self.created_at,
                self.updated_at,
            )
        ):
            raise ValueError("备忘字段缺失或类型错误")
        if not isinstance(self.resolved, bool) or not isinstance(self.starred, bool):
            raise ValueError("备忘状态必须是布尔值")
        if self.priority not in ("low", "medium", "high"):
            raise ValueError("无法识别的优先级")
        if self.deleted_at is not None and not isinstance(self.deleted_at, str):
            raise ValueError("无效的删除时间")
        valid_due(self.due_date)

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
    daily_digest: bool = False
    digest_sent: str | None = None
    projects: list[str] | None = None

    def normalize_appearance(self) -> None:
        for name, low, high in (
            ("memo_spacing", 0, 16),
            ("overlay_width", 280, 800),
            ("overlay_min_height", 160, 900),
            ("x", -100000, 100000),
            ("y", -100000, 100000),
        ):
            setattr(
                self,
                name,
                int(bounded(getattr(self, name), low, high, getattr(AppConfig, name))),
            )
        for name in ("opacity", "background_opacity", "foreground_opacity"):
            setattr(
                self,
                name,
                bounded(getattr(self, name), 0.2, 1.0, getattr(AppConfig, name)),
            )
        for name in ("foreground", "background"):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(getattr(self, name))):
                setattr(self, name, getattr(AppConfig, name))
        if not isinstance(self.theme, str):
            self.theme = AppConfig.theme

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "AppConfig":
        if not isinstance(value, dict):
            raise ValueError("配置文件应为 JSON 对象")
        known = {key: value[key] for key in cls.__dataclass_fields__ if key in value}
        config = cls(**known)
        if config.projects is not None and (
            not isinstance(config.projects, list)
            or not all(isinstance(p, str) for p in config.projects)
        ):
            raise ValueError("项目列表格式错误")
        if not isinstance(config.hotkeys, dict):
            config.hotkeys = None
        else:
            config.hotkeys = {
                k: v for k, v in config.hotkeys.items() if isinstance(v, str)
            }
        for name in ("visible", "startup", "daily_digest"):
            if not isinstance(getattr(config, name), bool):
                setattr(config, name, getattr(AppConfig, name))
        config.projects = sorted(set(config.projects or []), key=str.casefold)
        config.normalize_appearance()
        return config

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .models import WeeklyEntry
from .persistence import atomic_write_bytes, atomic_write_json, serialized


def monday_for(value: date) -> date:
    return value - timedelta(days=value.weekday())


def week_title(week_start: date) -> str:
    iso_year, iso_week, _ = monday_for(week_start).isocalendar()
    return f"{iso_year}年第{iso_week}周"


def week_range_label(week_start: date) -> str:
    start = monday_for(week_start)
    end = start + timedelta(days=6)
    return f"{start:%m月%d日}–{end:%m月%d日}"


class WeeklyStore:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "data" / "weekly_reports.json"
        self.load_errors: list[str] = []

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _load(self) -> list[WeeklyEntry]:
        self.load_errors = []
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeError) as error:
            self.load_errors.append(str(error))
            return []
        if not isinstance(raw, list):
            self.load_errors.append("weekly_reports.json must contain a JSON list")
            return []

        entries = []
        seen = set()
        for index, item in enumerate(raw):
            try:
                entry = WeeklyEntry.from_dict(item)
                if not all(
                    isinstance(v, str) and v.strip() for v in entry.to_dict().values()
                ):
                    raise ValueError("周报字段缺失或类型错误")
                if entry.id in seen:
                    raise ValueError("重复的周报 ID")
                parsed = date.fromisoformat(entry.week_start)
                entry.week_start = monday_for(parsed).isoformat()
                if monday_for(parsed) > date.max - timedelta(days=6):
                    raise ValueError("日期超出范围")
                seen.add(entry.id)
                entries.append(entry)
            except (TypeError, KeyError, ValueError) as error:
                self.load_errors.append(f"record {index}: {error}")
        return entries

    def _save(self, entries: list[WeeklyEntry]) -> None:
        if self.load_errors and self.path.exists():
            backup = self.path.with_suffix(".invalid.bak")
            if backup.exists():
                backup = self.path.with_suffix(f".{uuid.uuid4().hex}.invalid.bak")
            atomic_write_bytes(
                backup,
                self.path.read_bytes(),
            )
        atomic_write_json(self.path, [entry.to_dict() for entry in entries])

    def all(self) -> list[WeeklyEntry]:
        return sorted(
            self._load(),
            key=lambda item: (item.week_start, item.created_at),
            reverse=True,
        )

    def get(self, entry_id: str) -> WeeklyEntry:
        for entry in self._load():
            if entry.id == entry_id:
                return entry
        raise KeyError(f"Weekly entry not found: {entry_id}")

    def weeks(self, today: date | None = None) -> list[date]:
        current = monday_for(today or date.today())
        values = {current}
        values.update(date.fromisoformat(item.week_start) for item in self._load())
        return sorted(values, reverse=True)

    @staticmethod
    def _validated(project: str, text: str) -> tuple[str, str]:
        project, text = project.strip(), text.strip()
        if not project or not text:
            raise ValueError("Project and completed content are required")
        return project, text

    @serialized
    def add(self, project: str, text: str, week: date) -> WeeklyEntry:
        project, text = self._validated(project, text)
        now = self._now()
        entry = WeeklyEntry(
            str(uuid.uuid4()),
            project,
            text,
            monday_for(week).isoformat(),
            now,
            now,
        )
        entries = self._load()
        entries.append(entry)
        self._save(entries)
        return entry

    @serialized
    def update(
        self, entry_id: str, project: str, text: str, week: date, *, expected=None
    ) -> WeeklyEntry:
        project, text = self._validated(project, text)
        entries = self._load()
        for entry in entries:
            if entry.id == entry_id:
                if expected is not None and expected != entry.updated_at:
                    raise ValueError("该记录已在其他地方修改，请重新选择")
                entry.project = project
                entry.text = text
                entry.week_start = monday_for(week).isoformat()
                entry.updated_at = self._now()
                self._save(entries)
                return entry
        raise KeyError(f"Weekly entry not found: {entry_id}")

    @serialized
    def delete(self, entry_id: str, *, expected=None) -> None:
        entries = self._load()
        if expected is not None and any(
            e.id == entry_id and e.updated_at != expected for e in entries
        ):
            raise ValueError("记录已修改，请重新选择")
        kept = [entry for entry in entries if entry.id != entry_id]
        if len(kept) == len(entries):
            raise KeyError(f"Weekly entry not found: {entry_id}")
        self._save(kept)

    @serialized
    def rename_project(self, old: str, new: str) -> None:
        new = new.strip()
        if not new:
            raise ValueError("Project name is required")
        entries = self._load()
        for entry in entries:
            if entry.project == old:
                entry.project = new
                entry.updated_at = self._now()
        self._save(entries)

    def detach_project(self, name: str, move_to: str = "未分类") -> None:
        self.rename_project(name, move_to)

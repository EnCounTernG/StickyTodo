from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .models import AppConfig, Memo


class MemoStore:
    PRIORITIES = {"low", "medium", "high"}

    def __init__(self, root: Path):
        self.root = root
        self.data_dir = root / "data"
        self.memos_path = self.data_dir / "memos.json"
        self.config_path = root / "config.json"

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _atomic_write(path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temp_name = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as output:
                json.dump(value, output, ensure_ascii=False, indent=2)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temp_name, path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def _load_memos(self) -> list[Memo]:
        if not self.memos_path.exists():
            return []
        try:
            raw = json.loads(self.memos_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise ValueError("memos.json must contain a JSON list")
            return [Memo.from_dict(item) for item in raw]
        except (json.JSONDecodeError, TypeError, KeyError) as error:
            raise ValueError(f"Invalid memo data: {error}") from error

    def _save_memos(self, memos: list[Memo]) -> None:
        self._atomic_write(self.memos_path, [memo.to_dict() for memo in memos])

    def add(self, project: str, text: str, priority: str = "medium") -> Memo:
        project, text = project.strip(), text.strip()
        if not project:
            raise ValueError("Project is required")
        if not text:
            raise ValueError("Memo text is required")
        if priority not in self.PRIORITIES:
            raise ValueError(f"Invalid priority: {priority}")
        now = self._now()
        memo = Memo(str(uuid.uuid4()), project, text, False, now, now, priority=priority)
        memos = self._load_memos()
        memos.append(memo)
        self._save_memos(memos)
        return memo

    def ordered(self) -> list[Memo]:
        return sorted(self._load_memos(), key=lambda memo: (memo.resolved, memo.project.casefold(), memo.created_at))

    def get(self, memo_id: str) -> Memo:
        for memo in self._load_memos():
            if memo.id == memo_id:
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    def set_resolved(self, memo_id: str, resolved: bool) -> Memo:
        memos = self._load_memos()
        for memo in memos:
            if memo.id == memo_id:
                memo.resolved = resolved
                memo.updated_at = self._now()
                memo.resolved_at = memo.updated_at if resolved else None
                self._save_memos(memos)
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    def update(self, memo_id: str, project: str, text: str, priority: str | None = None) -> Memo:
        project, text = project.strip(), text.strip()
        if not project or not text:
            raise ValueError("Project and memo text are required")
        if priority is not None and priority not in self.PRIORITIES:
            raise ValueError(f"Invalid priority: {priority}")
        memos = self._load_memos()
        for memo in memos:
            if memo.id == memo_id:
                memo.project, memo.text, memo.updated_at = project, text, self._now()
                if priority is not None:
                    memo.priority = priority
                self._save_memos(memos)
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    def delete(self, memo_id: str) -> None:
        memos = self._load_memos()
        deleted = next((memo for memo in memos if memo.id == memo_id), None)
        if deleted is None:
            raise KeyError(f"Memo not found: {memo_id}")
        self.add_project(deleted.project)
        kept = [memo for memo in memos if memo.id != memo_id]
        self._save_memos(kept)

    def load_config(self) -> AppConfig:
        if not self.config_path.exists():
            return AppConfig()
        try:
            return AppConfig.from_dict(json.loads(self.config_path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, TypeError) as error:
            raise ValueError(f"Invalid config: {error}") from error

    def save_config(self, config: AppConfig) -> None:
        self._atomic_write(self.config_path, config.to_dict())

    def projects(self) -> list[str]:
        configured = self.load_config().projects or []
        memo_projects = [memo.project for memo in self._load_memos()]
        return sorted(set(configured + memo_projects + ["未分类"]), key=str.casefold)

    def add_project(self, name: str) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Project name is required")
        config = self.load_config()
        config.projects = sorted(set((config.projects or []) + [name]), key=str.casefold)
        self.save_config(config)

    def rename_project(self, old: str, new: str) -> None:
        new = new.strip()
        if not new: raise ValueError("Project name is required")
        memos = self._load_memos()
        for memo in memos:
            if memo.project == old: memo.project = new; memo.updated_at = self._now()
        self._save_memos(memos)
        config = self.load_config(); config.projects = [new if item == old else item for item in (config.projects or [])]
        self.save_config(config)

    def delete_project(self, name: str, move_to: str = "未分类") -> None:
        memos = self._load_memos()
        for memo in memos:
            if memo.project == name: memo.project = move_to; memo.updated_at = self._now()
        self._save_memos(memos)
        config = self.load_config(); config.projects = [item for item in (config.projects or []) if item != name]
        self.save_config(config)

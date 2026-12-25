from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .models import AppConfig, Memo, valid_due
from .persistence import atomic_write_json, serialized

_UNCHANGED = object()


class MemoStore:
    PRIORITIES = {"low", "medium", "high"}

    def __init__(self, root: Path):
        self.root = root
        self.data_dir = root / "data"
        self.memos_path = self.data_dir / "memos.json"
        self.config_path = root / "config.json"

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _atomic_write(path: Path, value: object) -> None:
        atomic_write_json(path, value)

    def _load_memos(self) -> list[Memo]:
        if not self.memos_path.exists():
            return []
        try:
            raw = json.loads(self.memos_path.read_text(encoding="utf-8-sig"))
            if not isinstance(raw, list):
                raise ValueError("memos.json must contain a JSON list")
            memos = [Memo.from_dict(item) for item in raw]
            if len({m.id for m in memos}) != len(memos):
                raise ValueError("存在重复备忘 ID，已停止写入")
            return memos
        except (json.JSONDecodeError, TypeError, KeyError) as error:
            raise ValueError(f"Invalid memo data: {error}") from error

    def _save_memos(self, memos: list[Memo]) -> None:
        self._atomic_write(self.memos_path, [memo.to_dict() for memo in memos])

    @serialized
    def add(
        self,
        project: str,
        text: str,
        priority: str = "medium",
        *,
        due_date=None,
        starred=False,
    ) -> Memo:
        project, text = project.strip(), text.strip()
        if not project:
            raise ValueError("Project is required")
        if not text:
            raise ValueError("Memo text is required")
        if priority not in self.PRIORITIES:
            raise ValueError(f"Invalid priority: {priority}")
        now = self._now()
        memo = Memo(
            str(uuid.uuid4()),
            project,
            text,
            False,
            now,
            now,
            priority=priority,
            due_date=valid_due(due_date),
            starred=starred,
        )
        memos = self._load_memos()
        memos.append(memo)
        self._save_memos(memos)
        return memo

    def ordered(self, *, trash=False) -> list[Memo]:
        items = [m for m in self._load_memos() if bool(m.deleted_at) == trash]
        if trash:
            return sorted(items, key=lambda m: m.deleted_at, reverse=True)
        return sorted(
            items,
            key=lambda m: (
                m.resolved,
                m.project.casefold(),
                m.project,
                not m.starred,
                m.due_date or "9999-12-31",
                {"high": 0, "medium": 1, "low": 2}[m.priority],
                m.created_at,
            ),
        )

    def get(self, memo_id: str) -> Memo:
        for memo in self._load_memos():
            if memo.id == memo_id and not memo.deleted_at:
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    @serialized
    def set_resolved(self, memo_id: str, resolved: bool) -> Memo:
        memos = self._load_memos()
        for memo in memos:
            if memo.id == memo_id and not memo.deleted_at:
                memo.resolved = resolved
                memo.updated_at = self._now()
                memo.resolved_at = memo.updated_at if resolved else None
                self._save_memos(memos)
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    @serialized
    def update(
        self,
        memo_id: str,
        project: str,
        text: str,
        priority: str | None = None,
        *,
        due_date=_UNCHANGED,
        starred=None,
        expected=None,
        resolved=None,
    ) -> Memo:
        project, text = project.strip(), text.strip()
        if not project or not text:
            raise ValueError("Project and memo text are required")
        if priority is not None and priority not in self.PRIORITIES:
            raise ValueError(f"Invalid priority: {priority}")
        memos = self._load_memos()
        for memo in memos:
            if memo.id == memo_id and not memo.deleted_at:
                if expected is not None and expected != memo.updated_at:
                    raise ValueError("这条待办已在其他地方修改，请先刷新列表。")
                if project != memo.project:
                    self.add_project(memo.project)
                if due_date is not _UNCHANGED:
                    memo.due_date = valid_due(due_date)
                if starred is not None:
                    memo.starred = bool(starred)
                memo.project, memo.text, memo.updated_at = project, text, self._now()
                if resolved is not None and resolved != memo.resolved:
                    memo.resolved = bool(resolved)
                    memo.resolved_at = memo.updated_at if resolved else None
                if priority is not None:
                    memo.priority = priority
                self._save_memos(memos)
                return memo
        raise KeyError(f"Memo not found: {memo_id}")

    @serialized
    def delete(self, memo_id: str, *, expected=None) -> None:
        memos = self._load_memos()
        deleted = next(
            (memo for memo in memos if memo.id == memo_id and not memo.deleted_at), None
        )
        if deleted is None:
            raise KeyError(f"Memo not found: {memo_id}")
        if expected is not None and expected != deleted.updated_at:
            raise ValueError("这条待办已修改，请刷新后再删除")
        self.add_project(deleted.project)
        deleted.deleted_at = deleted.updated_at = self._now()
        self._save_memos(memos)

    @serialized
    def restore_deleted(self, memo_id: str, *, permanent=False):
        memos = self._load_memos()
        for memo in memos:
            if memo.id == memo_id and memo.deleted_at:
                if permanent:
                    memos.remove(memo)
                else:
                    memo.deleted_at = None
                    memo.updated_at = self._now()
                self._save_memos(memos)
                return
        raise KeyError("找不到已删除的待办")

    def load_config(self) -> AppConfig:
        if not self.config_path.exists():
            return AppConfig()
        try:
            return AppConfig.from_dict(
                json.loads(self.config_path.read_text(encoding="utf-8-sig"))
            )
        except (json.JSONDecodeError, TypeError) as error:
            raise ValueError(f"Invalid config: {error}") from error

    @serialized
    def save_config(self, config: AppConfig) -> None:
        self._atomic_write(self.config_path, config.to_dict())

    @serialized
    def save_preferences(self, config):
        config.projects = list(self.load_config().projects or [])
        self.save_config(config)

    def projects(self) -> list[str]:
        configured = self.load_config().projects or []
        memo_projects = [memo.project for memo in self._load_memos()]
        return sorted(set(configured + memo_projects + ["未分类"]), key=str.casefold)

    @serialized
    def add_project(self, name: str) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Project name is required")
        config = self.load_config()
        config.projects = sorted(
            set((config.projects or []) + [name]), key=str.casefold
        )
        self.save_config(config)

    @serialized
    def rename_project(self, old: str, new: str) -> None:
        new = new.strip()
        if not new:
            raise ValueError("Project name is required")
        memos = self._load_memos()
        for memo in memos:
            if memo.project == old:
                memo.project = new
                memo.updated_at = self._now()
        self._save_memos(memos)
        config = self.load_config()
        config.projects = [
            new if item == old else item for item in (config.projects or [])
        ]
        self.save_config(config)

    @serialized
    def delete_project(self, name: str, move_to: str = "未分类") -> None:
        memos = self._load_memos()
        for memo in memos:
            if memo.project == name:
                memo.project = move_to
                memo.updated_at = self._now()
        self._save_memos(memos)
        config = self.load_config()
        config.projects = [item for item in (config.projects or []) if item != name]
        self.save_config(config)

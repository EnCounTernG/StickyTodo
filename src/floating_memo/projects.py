from __future__ import annotations

from .persistence import restore_files, snapshot_files, serialized
from .store import MemoStore
from .weekly import WeeklyStore


class ProjectService:
    def __init__(self, memos: MemoStore, weekly: WeeklyStore):
        self.root = memos.root
        self.memos = memos
        self.weekly = weekly

    def projects(self) -> list[str]:
        return sorted(
            set(self.memos.projects()).union(e.project for e in self.weekly.all()),
            key=str.casefold,
        )

    def add_project(self, name: str) -> None:
        self.memos.add_project(name)

    def _mutate(self, memo_operation, weekly_operation) -> None:
        paths = [self.memos.memos_path, self.memos.config_path, self.weekly.path]
        snapshot = snapshot_files(paths)
        try:
            memo_operation()
            weekly_operation()
        except Exception:
            restore_files(snapshot)
            raise

    @serialized
    def rename_project(self, old: str, new: str) -> None:
        if old == "未分类":
            raise ValueError("未分类为系统项目")
        if new.strip() != old and new.strip() in self.projects():
            raise ValueError("已存在同名项目，请使用其他名称")
        self._mutate(
            lambda: self.memos.rename_project(old, new),
            lambda: self.weekly.rename_project(old, new),
        )

    @serialized
    def delete_project(self, name: str, move_to: str = "未分类") -> None:
        if name == "未分类":
            raise ValueError("未分类为系统项目")
        self._mutate(
            lambda: self.memos.delete_project(name, move_to),
            lambda: self.weekly.detach_project(name, move_to),
        )

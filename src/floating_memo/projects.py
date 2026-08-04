from __future__ import annotations

from .persistence import restore_files, snapshot_files
from .store import MemoStore
from .weekly import WeeklyStore


class ProjectService:
    def __init__(self, memos: MemoStore, weekly: WeeklyStore):
        self.memos = memos
        self.weekly = weekly

    def projects(self) -> list[str]:
        return self.memos.projects()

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

    def rename_project(self, old: str, new: str) -> None:
        self._mutate(
            lambda: self.memos.rename_project(old, new),
            lambda: self.weekly.rename_project(old, new),
        )

    def delete_project(self, name: str, move_to: str = "未分类") -> None:
        self._mutate(
            lambda: self.memos.delete_project(name, move_to),
            lambda: self.weekly.detach_project(name, move_to),
        )

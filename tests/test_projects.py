import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from floating_memo.projects import ProjectService
from floating_memo.store import MemoStore
from floating_memo.weekly import WeeklyStore


class ProjectServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.memos = MemoStore(root)
        self.weekly = WeeklyStore(root)
        self.service = ProjectService(self.memos, self.weekly)

    def tearDown(self):
        self.temp.cleanup()

    def test_rename_updates_memos_config_and_weekly_history(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))

        self.service.rename_project("Old", "New")

        self.assertEqual(self.memos.get(memo.id).project, "New")
        self.assertEqual(self.weekly.get(weekly.id).project, "New")
        self.assertIn("New", self.service.projects())

    def test_delete_moves_both_record_types_to_uncategorized(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))

        self.service.delete_project("Old")

        self.assertEqual(self.memos.get(memo.id).project, "未分类")
        self.assertEqual(self.weekly.get(weekly.id).project, "未分类")

    def test_weekly_failure_restores_all_files(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))

        with patch.object(self.weekly, "rename_project", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.service.rename_project("Old", "New")

        self.assertEqual(self.memos.get(memo.id).project, "Old")
        self.assertEqual(self.weekly.get(weekly.id).project, "Old")

    def test_add_project_stays_shared_through_memo_configuration(self):
        self.service.add_project("Long Term")

        self.assertIn("Long Term", self.service.projects())

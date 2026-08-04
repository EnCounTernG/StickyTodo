import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from floating_memo.weekly import WeeklyStore, monday_for, week_range_label, week_title


class WeeklyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = WeeklyStore(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_natural_week_handles_year_boundary(self):
        self.assertEqual(monday_for(date(2027, 1, 1)), date(2026, 12, 28))
        self.assertEqual(week_title(date(2026, 12, 28)), "2026年第53周")
        self.assertEqual(week_range_label(date(2026, 12, 28)), "12月28日–01月03日")

    def test_crud_normalizes_week_to_monday(self):
        entry = self.store.add("Alpha", "Finished API", date(2026, 8, 9))
        self.assertEqual(entry.week_start, "2026-08-03")

        updated = self.store.update(entry.id, "Beta", "Finished UI", date(2026, 8, 12))

        self.assertEqual(
            (updated.project, updated.text, updated.week_start),
            ("Beta", "Finished UI", "2026-08-10"),
        )
        self.store.delete(entry.id)
        self.assertEqual(self.store.all(), [])

    def test_weeks_include_current_and_recorded_weeks_newest_first(self):
        self.store.add("Alpha", "Old", date(2026, 7, 20))

        self.assertEqual(
            self.store.weeks(today=date(2026, 8, 4)),
            [date(2026, 8, 3), date(2026, 7, 20)],
        )

    def test_project_mutations_update_history(self):
        entry = self.store.add("Alpha", "Done", date(2026, 8, 4))
        self.store.rename_project("Alpha", "Beta")
        self.assertEqual(self.store.get(entry.id).project, "Beta")

        self.store.detach_project("Beta")

        self.assertEqual(self.store.get(entry.id).project, "未分类")

    def test_valid_non_monday_is_normalized_and_malformed_record_is_skipped(self):
        self.store.path.parent.mkdir(parents=True)
        self.store.path.write_text(
            json.dumps(
                [
                    {
                        "id": "valid",
                        "project": "A",
                        "text": "B",
                        "week_start": "2026-08-05",
                        "created_at": "c",
                        "updated_at": "u",
                    },
                    {
                        "id": "broken",
                        "project": "A",
                        "text": "B",
                        "week_start": "not-a-date",
                        "created_at": "c",
                        "updated_at": "u",
                    },
                ]
            ),
            encoding="utf-8",
        )

        entries = self.store.all()

        self.assertEqual([(item.id, item.week_start) for item in entries], [("valid", "2026-08-03")])
        self.assertEqual(len(self.store.load_errors), 1)

    def test_invalid_json_is_reported_without_overwriting_source(self):
        self.store.path.parent.mkdir(parents=True)
        self.store.path.write_text("{broken", encoding="utf-8")
        before = self.store.path.read_bytes()

        self.assertEqual(self.store.all(), [])

        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(len(self.store.load_errors), 1)

    def test_write_after_invalid_data_preserves_original_backup(self):
        self.store.path.parent.mkdir(parents=True)
        original = b'[{"id": "broken"}]'
        self.store.path.write_bytes(original)

        self.store.add("Alpha", "Recovered entry", date(2026, 8, 4))

        backup = self.store.path.with_suffix(".invalid.bak")
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(len(self.store.all()), 1)

    def test_add_rejects_empty_project_and_content(self):
        with self.assertRaises(ValueError):
            self.store.add("", "Done", date(2026, 8, 4))
        with self.assertRaises(ValueError):
            self.store.add("Alpha", "  ", date(2026, 8, 4))

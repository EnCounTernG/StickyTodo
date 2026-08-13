import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from floating_memo.weekly import WeeklyStore
from floating_memo.weekly_ui import WeeklyAddDialog, WeeklyManagerDialog


class WeeklyUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_add_dialog_defaults_to_current_monday_and_returns_values(self):
        dialog = WeeklyAddDialog(["Alpha"], initial_week=date(2026, 8, 4))
        dialog.project.setCurrentText("Alpha")
        dialog.text.setText("Finished API")

        self.assertEqual(
            dialog.values(),
            ("Alpha", "Finished API", date(2026, 8, 3)),
        )
        self.assertTrue(bool(dialog.windowFlags() & Qt.WindowStaysOnTopHint))
        self.assertTrue(dialog.create.isDefault())
        dialog.close()

    def test_manager_lists_weeks_and_groups_entries_by_project(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            store.add("Beta", "B done", date(2026, 8, 4))
            store.add("Alpha", "A done", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "Beta", "未分类"],
                today=date(2026, 8, 4),
            )
            dialog.show()
            self.app.processEvents()

            self.assertEqual(dialog.weeks.count(), 1)
            self.assertEqual(
                [
                    dialog.entries.topLevelItem(index).text(0)
                    for index in range(dialog.entries.topLevelItemCount())
                ],
                ["Alpha", "Beta"],
            )
            self.assertEqual(
                dialog.entries.topLevelItem(0).child(0).text(0),
                "A done",
            )
            dialog.close()

    def test_week_rows_reserve_two_lines_and_visible_spacing(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            store.add("Alpha", "First", date(2026, 8, 3))
            store.add("Alpha", "Second", date(2026, 8, 10))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "未分类"],
                today=date(2026, 8, 10),
            )
            dialog.show()
            self.app.processEvents()

            line_height = dialog.weeks.fontMetrics().lineSpacing()
            self.assertEqual(dialog.weeks.spacing(), 6)
            self.assertGreaterEqual(
                dialog.weeks.item(0).sizeHint().height(),
                line_height * 2 + 12,
            )
            self.assertGreaterEqual(
                dialog.weeks.visualItemRect(dialog.weeks.item(1)).top()
                - dialog.weeks.visualItemRect(dialog.weeks.item(0)).bottom(),
                6,
            )
            dialog.close()

    def test_manager_can_move_entry_to_another_week(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            entry = store.add("Alpha", "Done", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "未分类"],
                today=date(2026, 8, 4),
            )
            dialog.select_entry(entry.id)
            dialog.editor_week.setDate(QDate(2026, 8, 10))

            dialog._save()

            self.assertEqual(store.get(entry.id).week_start, "2026-08-10")
            dialog.close()

    def test_manager_deletes_only_selected_entry_after_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            keep = store.add("Alpha", "Keep", date(2026, 8, 4))
            remove = store.add("Alpha", "Remove", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "未分类"],
                today=date(2026, 8, 4),
            )
            dialog.select_entry(remove.id)

            with patch(
                "floating_memo.weekly_ui.QMessageBox.question",
                return_value=QMessageBox.Yes,
            ):
                dialog._delete()

            self.assertEqual([entry.id for entry in store.all()], [keep.id])
            dialog.close()

    def test_project_parent_is_not_selectable_and_manager_stays_on_top(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            store.add("Alpha", "Done", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "未分类"],
                today=date(2026, 8, 4),
            )
            project_parent = dialog.entries.topLevelItem(0)

            self.assertFalse(bool(project_parent.flags() & Qt.ItemIsSelectable))
            self.assertTrue(bool(dialog.windowFlags() & Qt.WindowStaysOnTopHint))
            dialog.close()

    def test_manager_surfaces_malformed_record_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            store.path.parent.mkdir(parents=True)
            store.path.write_text("{broken", encoding="utf-8")

            dialog = WeeklyManagerDialog(
                store,
                lambda: ["未分类"],
                today=date(2026, 8, 4),
            )

            self.assertFalse(dialog.data_error.isHidden())
            self.assertTrue(dialog.data_error.text())
            dialog.close()

    def test_missing_project_falls_back_to_uncategorized_when_editing(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            entry = store.add("Gone", "Original", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Other", "未分类"],
                today=date(2026, 8, 4),
            )

            dialog.select_entry(entry.id)

            self.assertEqual(dialog.editor_project.currentText(), "未分类")
            dialog.editor_text.setPlainText("Edited")
            dialog._save()
            self.assertEqual(store.get(entry.id).project, "未分类")
            dialog.close()

    def test_save_failure_is_reported_inside_manager_dialog(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            entry = store.add("Alpha", "Original", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(
                store,
                lambda: ["Alpha", "未分类"],
                today=date(2026, 8, 4),
            )
            dialog.select_entry(entry.id)
            dialog.editor_text.setPlainText("Edited")

            with patch.object(store, "update", side_effect=OSError("disk full")), patch(
                "floating_memo.weekly_ui.QMessageBox.critical"
            ) as critical:
                dialog._save()

            critical.assert_called_once()
            self.assertIn("disk full", critical.call_args.args[2])
            self.assertEqual(store.get(entry.id).text, "Original")
            dialog.close()

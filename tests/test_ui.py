import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QLabel

from floating_memo.store import MemoStore
from floating_memo.ui import HotkeyDialog, ManageDialog, ProjectDialog, SettingsDialog
from floating_memo.app import MemoRow, Overlay


class ManageDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_overlay_renders_only_unresolved_memos_and_active_projects(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            completed = store.add("Finished Project", "Already done")
            store.set_resolved(completed.id, True)
            store.add("Active Project", "Still open")
            config = store.load_config()
            config.visible = True

            overlay = Overlay(store, config)
            self.app.processEvents()

            visible_text = []
            for index in range(overlay.layout.count()):
                widget = overlay.layout.itemAt(index).widget()
                if isinstance(widget, MemoRow):
                    visible_text.append(widget.memo.text)
                elif isinstance(widget, QLabel):
                    visible_text.append(widget.text())
            self.assertIn("ACTIVE PROJECT", visible_text)
            self.assertIn("Still open", visible_text)
            self.assertNotIn("FINISHED PROJECT", visible_text)
            self.assertNotIn("Already done", visible_text)
            overlay.close()

    def test_overlay_auto_hides_without_active_memos_and_reappears_on_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            memo = store.add("Project", "Task")
            config = store.load_config()
            config.visible = True
            overlay = Overlay(store, config)
            self.app.processEvents()
            self.assertTrue(overlay.isVisible())

            store.set_resolved(memo.id, True)
            overlay.reload()
            self.app.processEvents()
            self.assertFalse(overlay.isVisible())
            self.assertTrue(config.visible)

            store.set_resolved(memo.id, False)
            overlay.reload()
            self.app.processEvents()
            self.assertTrue(overlay.isVisible())
            overlay.close()

    def test_overlay_stays_hidden_when_user_visibility_preference_is_off(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            store.add("Project", "Task")
            config = store.load_config()
            config.visible = False

            overlay = Overlay(store, config)
            overlay.reload()
            self.app.processEvents()

            self.assertFalse(overlay.isVisible())
            overlay.close()

    def test_manage_dialog_keeps_completed_memos_visible(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            memo = store.add("Project", "Completed task")
            store.set_resolved(memo.id, True)

            dialog = ManageDialog(store, lambda: None)

            self.assertEqual(dialog.list.count(), 1)
            self.assertEqual(dialog.list.item(0).data(Qt.UserRole), memo.id)
            dialog.close()

    def test_selected_memo_can_be_edited_and_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            memo = store.add("项目甲", "旧内容")
            dialog = ManageDialog(store, lambda: None)
            dialog.list.setCurrentRow(0)
            self.app.processEvents()

            dialog.text.setPlainText("修改后的内容")
            dialog.priority.setCurrentIndex(dialog.priority.findData("high"))
            dialog._save()

            self.assertEqual(store.get(memo.id).text, "修改后的内容")
            self.assertEqual(store.get(memo.id).priority, "high")
            dialog.close()

    def test_hotkey_dialog_blocks_duplicate_shortcuts(self):
        dialog = HotkeyDialog({"add": "ctrl+x", "manage": "ctrl+x"})

        dialog.accept()

        self.assertEqual(dialog.result(), 0)
        self.assertFalse(dialog.errors["add"].isHidden())
        self.assertFalse(dialog.errors["manage"].isHidden())
        dialog.close()

    def test_starting_one_hotkey_capture_cancels_the_previous_row(self):
        dialog = HotkeyDialog({"add": "ctrl+a", "manage": "ctrl+m"})
        first = dialog.inputs["add"]
        second = dialog.inputs["manage"]
        first.start_capture()
        second.start_capture()

        QApplication.sendEvent(
            first,
            QKeyEvent(QEvent.KeyPress, Qt.Key_Y, Qt.ControlModifier),
        )

        self.assertEqual(first.shortcut(), "ctrl+a")
        dialog.close()

    def test_project_rename_failure_is_reported_inside_dialog(self):
        class Service:
            def projects(self):
                return ["Old"]

            def rename_project(self, old, new):
                raise OSError("disk full")

        dialog = ProjectDialog(Service(), lambda: None)
        dialog.list.setCurrentRow(0)

        with patch(
            "floating_memo.ui.QInputDialog.getText",
            return_value=("New", True),
        ), patch("floating_memo.ui.QMessageBox.critical") as critical:
            dialog.rename()

        critical.assert_called_once()
        self.assertIn("disk full", critical.call_args.args[2])
        dialog.close()

    def test_manage_rows_reserve_height_for_body_and_wrapping(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            store.add("Project", "Short memo")
            store.add("Project", "Long memo text " * 30)
            dialog = ManageDialog(store, lambda: None)
            dialog.show()
            self.app.processEvents()

            heights = [
                dialog.list.visualItemRect(dialog.list.item(index)).height()
                for index in range(dialog.list.count())
            ]
            line_height = dialog.list.fontMetrics().height()

            self.assertGreaterEqual(heights[0], line_height * 2 + 10)
            self.assertGreater(heights[1], heights[0])
            dialog.close()

    def test_manage_rows_are_not_clipped_by_production_item_padding(self):
        old_style = self.app.styleSheet()
        self.app.setStyleSheet(
            "QListWidget::item { padding: 10px 8px; margin: 1px 0; }"
        )
        try:
            with tempfile.TemporaryDirectory() as temp:
                store = MemoStore(Path(temp))
                store.add("Project", "Memo body")
                dialog = ManageDialog(store, lambda: None)
                dialog.show()
                self.app.processEvents()

                item = dialog.list.item(0)
                row = dialog.list.itemWidget(item)

                self.assertGreaterEqual(row.height(), row.sizeHint().height())
                self.assertGreaterEqual(
                    dialog.list.visualItemRect(item).height(),
                    row.sizeHint().height(),
                )
                dialog.close()
        finally:
            self.app.setStyleSheet(old_style)

    def test_settings_controls_emit_complete_preview(self):
        with tempfile.TemporaryDirectory() as temp:
            config = MemoStore(Path(temp)).load_config()
            dialog = SettingsDialog(config)
            previews = []
            dialog.preview_changed.connect(previews.append)

            dialog.memo_spacing.setValue(5)
            dialog.overlay_width.setValue(540)
            dialog.overlay_min_height.setValue(320)
            self.app.processEvents()

            self.assertGreaterEqual(len(previews), 3)
            self.assertEqual(
                set(previews[-1]),
                {
                    "theme",
                    "opacity",
                    "background_opacity",
                    "foreground_opacity",
                    "background",
                    "foreground",
                    "memo_spacing",
                    "overlay_width",
                    "overlay_min_height",
                },
            )
            self.assertEqual(previews[-1]["memo_spacing"], 5)
            self.assertEqual(previews[-1]["overlay_width"], 540)
            self.assertEqual(previews[-1]["overlay_min_height"], 320)
            dialog.close()

    def test_overlay_applies_configured_geometry_and_spacing(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            store.add("Project", "Memo")
            config = store.load_config()
            config.overlay_width = 520
            config.overlay_min_height = 310
            config.memo_spacing = 7

            overlay = Overlay(store, config)
            self.app.processEvents()
            first_row = overlay.layout.itemAt(1).widget()

            self.assertEqual(overlay.width(), 520)
            self.assertGreaterEqual(overlay.height(), 310)
            self.assertEqual(first_row.layout().contentsMargins().bottom(), 7)
            overlay.close()

    def test_overlay_spacing_is_extra_space_not_line_height(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            memo = store.add("Project", "Short memo")
            row_zero = MemoRow(memo, "#263238", spacing=0)
            row_sixteen = MemoRow(memo, "#263238", spacing=16)

            row_zero.set_available_width(292)
            row_sixteen.set_available_width(292)

            self.assertGreaterEqual(
                row_zero.height(),
                row_zero.text.fontMetrics().lineSpacing(),
            )
            self.assertEqual(row_sixteen.height() - row_zero.height(), 16)
            row_zero.close()
            row_sixteen.close()

    def test_overlay_long_text_and_project_titles_never_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            store.add(
                "A Project",
                "Long memo content that must wrap at the configured overlay width " * 5,
            )
            store.add("B Project", "Second project memo")
            config = store.load_config()
            config.memo_spacing = 0
            config.overlay_width = 380

            overlay = Overlay(store, config)
            self.app.processEvents()
            first_row = overlay.layout.itemAt(1).widget()
            second_title = overlay.layout.itemAt(2).widget()

            self.assertGreater(first_row.text.height(), first_row.text.fontMetrics().lineSpacing())
            self.assertGreaterEqual(
                first_row.height(),
                first_row.text.height(),
            )
            self.assertGreaterEqual(
                second_title.geometry().top(),
                first_row.geometry().bottom() + 1,
            )
            self.assertEqual(second_title.contentsMargins().top(), 6)
            overlay.close()

    def test_overlay_grows_beyond_minimum_height_for_content(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            for index in range(30):
                store.add("Project", f"Memo {index} with enough text to occupy a row")
            config = store.load_config()
            config.overlay_min_height = 160

            overlay = Overlay(store, config)
            self.app.processEvents()

            self.assertGreater(overlay.height(), config.overlay_min_height)
            overlay.close()

    def test_overlay_uses_compact_vertical_spacing(self):
        with tempfile.TemporaryDirectory() as temp:
            store = MemoStore(Path(temp))
            store.add("示例项目", "整理公开发布说明与功能截图")
            store.add("示例项目", "验证较长待办在列表中的自适应布局")
            overlay = Overlay(store, store.load_config())

            self.assertEqual(overlay.layout.spacing(), 0)
            self.assertLessEqual(overlay.layout.itemAt(1).widget().sizeHint().height(), 20)
            self.assertLessEqual(overlay.layout.itemAt(2).widget().sizeHint().height(), 20)

            overlay.close()

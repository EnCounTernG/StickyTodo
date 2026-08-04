import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from floating_memo.hotkeys import (
    DEFAULT_HOTKEYS,
    HotkeyCaptureButton,
    display_shortcut,
    merge_hotkeys,
    shortcut_from_event,
    validate_hotkeys,
)


class HotkeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_weekly_default_and_display_form(self):
        self.assertEqual(DEFAULT_HOTKEYS["weekly_add"], "ctrl+alt+w")
        self.assertEqual(display_shortcut("ctrl+alt+page up"), "Ctrl + Alt + Page Up")

    def test_qt_event_becomes_keyboard_registration_string(self):
        event = QKeyEvent(
            QEvent.KeyPress,
            Qt.Key_W,
            Qt.ControlModifier | Qt.AltModifier,
        )

        self.assertEqual(shortcut_from_event(event), "ctrl+alt+w")

    def test_validation_rejects_plain_keys_and_duplicates_but_allows_empty(self):
        errors = validate_hotkeys(
            {
                "add": "n",
                "manage": "ctrl+x",
                "toggle": "ctrl+x",
                "unused": "",
            }
        )

        self.assertIn("add", errors)
        self.assertIn("manage", errors)
        self.assertIn("toggle", errors)
        self.assertNotIn("unused", errors)

    def test_legacy_custom_shortcut_wins_over_new_weekly_default(self):
        merged = merge_hotkeys({"add": " Ctrl + Alt + W "})

        self.assertEqual(merged["add"], "ctrl+alt+w")
        self.assertEqual(merged["weekly_add"], "")

    def test_capture_accepts_combination_escape_restores_and_delete_clears(self):
        button = HotkeyCaptureButton("ctrl+a")
        button.start_capture()
        QApplication.sendEvent(
            button,
            QKeyEvent(
                QEvent.KeyPress,
                Qt.Key_W,
                Qt.ControlModifier | Qt.AltModifier,
            ),
        )
        self.assertEqual(button.shortcut(), "ctrl+alt+w")

        button.start_capture()
        QApplication.sendEvent(
            button,
            QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier),
        )
        self.assertEqual(button.shortcut(), "ctrl+alt+w")

        button.start_capture()
        QApplication.sendEvent(
            button,
            QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier),
        )
        self.assertEqual(button.shortcut(), "")
        button.close()

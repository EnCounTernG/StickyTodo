import unittest
import sys
import tempfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QStyle
import floating_memo.app as app_module
from floating_memo.app import (
    HotkeyRegistry,
    MemoApplication,
    RefreshGate,
    standard_tray_icon,
)
from floating_memo.models import AppConfig
from floating_memo.windows import set_startup


class FakeStyle:
    def __init__(self):
        self.received = None

    def standardIcon(self, value):
        self.received = value
        return "icon"


class AppTests(unittest.TestCase):
    def test_toggle_persists_user_visibility_preference_and_reloads_overlay(self):
        application = MemoApplication.__new__(MemoApplication)
        application.config = AppConfig(visible=True)
        application.overlay = Mock()
        application._save_config = Mock()

        application.toggle()

        self.assertFalse(application.config.visible)
        application.overlay.reload.assert_called_once_with()
        application._save_config.assert_called_once_with()

    def test_toggle_restores_visibility_when_config_save_fails(self):
        application = MemoApplication.__new__(MemoApplication)
        application.config = AppConfig(visible=True)
        application.overlay = Mock()
        application._save_config = Mock(side_effect=OSError("disk full"))

        with self.assertRaisesRegex(OSError, "disk full"):
            application.toggle()

        self.assertTrue(application.config.visible)
        application.overlay.reload.assert_called_once_with()

    def test_product_name_is_stickytodo(self):
        self.assertEqual(getattr(app_module, "PRODUCT_NAME", None), "StickyTodo")

    def test_startup_uses_new_name_and_removes_legacy_name(self):
        calls = []
        fake_key = object()
        fake_winreg = SimpleNamespace(
            HKEY_CURRENT_USER=object(),
            KEY_SET_VALUE=1,
            REG_SZ=1,
            OpenKey=lambda *args: fake_key,
            SetValueEx=lambda key, name, reserved, kind, value: calls.append(
                ("set", name, value)
            ),
            DeleteValue=lambda key, name: calls.append(("delete", name)),
            CloseKey=lambda key: None,
        )

        with patch.object(sys, "platform", "win32"), patch.dict(
            sys.modules, {"winreg": fake_winreg}
        ):
            set_startup(True, Path("StickyTodo.exe"))
            set_startup(False, Path("StickyTodo.exe"))

        self.assertEqual(calls[0][0:2], ("set", "StickyTodo"))
        self.assertEqual(
            [call[1] for call in calls if call[0] == "delete"],
            ["StickyTodo", "FloatingMemo"],
        )

    @staticmethod
    def _appearance_values(**overrides):
        values = {
            "theme": "奶油纸",
            "opacity": 0.7,
            "background_opacity": 0.8,
            "foreground_opacity": 0.9,
            "background": "#112233",
            "foreground": "#F0F0F0",
            "memo_spacing": 6,
            "overlay_width": 560,
            "overlay_min_height": 300,
        }
        values.update(overrides)
        return values

    @staticmethod
    def _application_for_settings():
        class Store:
            def __init__(self):
                self.saved = []

            def load_config(self):
                return AppConfig()

            def save_config(self, config):
                self.saved.append(config.to_dict())

        application = MemoApplication.__new__(MemoApplication)
        application.config = AppConfig()
        application.store = Store()
        application.rendered = []
        application.refresh = lambda: application.rendered.append(
            (
                application.config.background,
                application.config.overlay_width,
                application.config.memo_spacing,
            )
        )
        return application

    @staticmethod
    def _fake_settings_dialog(values, result):
        class PreviewSignal:
            def __init__(self):
                self.callback = None

            def connect(self, callback):
                self.callback = callback

            def emit(self, payload):
                if self.callback:
                    self.callback(payload)

        class FakeDialog:
            def __init__(self, config):
                self.preview_changed = PreviewSignal()

            def exec(self):
                self.preview_changed.emit(values)
                return result

            def values(self):
                return values

        return FakeDialog

    def test_settings_cancel_restores_preview_snapshot(self):
        application = self._application_for_settings()
        original = application.config.to_dict()
        values = self._appearance_values()
        fake_dialog = self._fake_settings_dialog(values, 0)

        with patch("floating_memo.app.SettingsDialog", fake_dialog):
            application.settings()

        self.assertEqual(application.config.to_dict(), original)
        self.assertIn(
            (values["background"], values["overlay_width"], values["memo_spacing"]),
            application.rendered,
        )
        self.assertEqual(application.rendered[-1], ("#FFF8E7", 380, 0))
        self.assertEqual(application.store.saved, [])

    def test_settings_save_persists_preview_once(self):
        application = self._application_for_settings()
        values = self._appearance_values(overlay_width=610)
        fake_dialog = self._fake_settings_dialog(values, 1)

        with patch("floating_memo.app.SettingsDialog", fake_dialog):
            application.settings()

        self.assertEqual(application.config.overlay_width, 610)
        self.assertEqual(application.config.background, values["background"])
        self.assertEqual(len(application.store.saved), 1)

    def test_tray_icon_uses_qstyle_standard_pixmap_enum(self):
        style = FakeStyle()
        self.assertEqual(standard_tray_icon(style), "icon")
        self.assertEqual(style.received, QStyle.StandardPixmap.SP_FileDialogDetailedView)

    def test_hotkey_registry_replaces_only_its_own_handles(self):
        class FakeKeyboard:
            def __init__(self):
                self.added = []
                self.removed = []

            def add_hotkey(self, shortcut, callback):
                handle = f"handle-{shortcut}"
                self.added.append((shortcut, callback))
                return handle

            def remove_hotkey(self, handle):
                self.removed.append(handle)

        keyboard = FakeKeyboard()
        registry = HotkeyRegistry(keyboard)
        registry.replace({"ctrl+a": lambda: None})
        registry.replace({"ctrl+b": lambda: None})

        self.assertEqual(keyboard.removed, ["handle-ctrl+a"])
        self.assertEqual([item[0] for item in keyboard.added], ["ctrl+a", "ctrl+b"])

    def test_hotkey_registry_failure_keeps_old_handles(self):
        class FakeKeyboard:
            def __init__(self):
                self.added = []
                self.removed = []

            def add_hotkey(self, shortcut, callback):
                if shortcut == "ctrl+bad":
                    raise ValueError("conflict")
                handle = f"handle-{shortcut}-{len(self.added)}"
                self.added.append(handle)
                return handle

            def remove_hotkey(self, handle):
                self.removed.append(handle)

        keyboard = FakeKeyboard()
        registry = HotkeyRegistry(keyboard)
        registry.replace({"ctrl+a": lambda: None})
        old_handles = list(registry.handles)

        with self.assertRaisesRegex(RuntimeError, "新增周报内容"):
            registry.replace(
                {"ctrl+b": lambda: None, "ctrl+bad": lambda: None},
                {"ctrl+b": "备忘管理", "ctrl+bad": "新增周报内容"},
            )

        self.assertEqual(registry.handles, old_handles)
        self.assertNotIn(old_handles[0], keyboard.removed)

    def test_command_bridge_exposes_weekly_add_signal(self):
        self.assertTrue(hasattr(app_module.CommandBridge, "weekly_add"))

    def test_hotkey_dialog_suspends_old_bindings_and_cancel_restores_them(self):
        application = MemoApplication.__new__(MemoApplication)
        application.config = AppConfig(hotkeys={"add": "ctrl+alt+n"})
        application.hotkey_registry = SimpleNamespace(suspend=Mock())
        application.register_hotkeys = Mock()
        application._exec_foreground = lambda dialog: 0

        with patch("floating_memo.app.HotkeyDialog"):
            application.hotkeys()

        application.hotkey_registry.suspend.assert_called_once_with()
        application.register_hotkeys.assert_called_once_with(
            {"add": "ctrl+alt+n"}
        )

    def test_add_weekly_closes_dialog_without_quitting_or_refreshing_overlay(self):
        application = MemoApplication.__new__(MemoApplication)
        application.weekly_store = SimpleNamespace(
            add=lambda *args: setattr(application, "added", args)
        )
        application.project_service = SimpleNamespace(
            projects=lambda: ["Alpha"],
            add_project=lambda project: setattr(application, "project_added", project),
        )
        application.qt = SimpleNamespace(
            quit=lambda: setattr(application, "quit_called", True)
        )
        application.quit_called = False
        application.refresh = Mock()

        class FakeDialog:
            def __init__(self, projects):
                self.projects = projects

            def exec(self):
                return 1

            def values(self):
                return "Alpha", "Done", date(2026, 8, 3)

        application._exec_foreground = lambda dialog: dialog.exec()
        with patch("floating_memo.app.WeeklyAddDialog", FakeDialog):
            application.add_weekly()

        self.assertEqual(application.added, ("Alpha", "Done", date(2026, 8, 3)))
        self.assertEqual(application.project_added, "Alpha")
        self.assertFalse(application.quit_called)
        application.refresh.assert_not_called()

    def test_saving_cached_preferences_preserves_new_project_configuration(self):
        with tempfile.TemporaryDirectory() as temp:
            store = app_module.MemoStore(Path(temp))
            application = MemoApplication.__new__(MemoApplication)
            application.store = store
            application.config = store.load_config()
            store.add_project("WeeklyOnly")
            application.config.opacity = 0.55

            application._save_config()

            loaded = store.load_config()
            self.assertIn("WeeklyOnly", loaded.projects)
            self.assertEqual(loaded.opacity, 0.55)

            store.rename_project("WeeklyOnly", "Renamed")
            application.config.opacity = 0.65
            application._save_config()
            self.assertIn("Renamed", store.load_config().projects)
            self.assertNotIn("WeeklyOnly", store.load_config().projects)

            store.delete_project("Renamed")
            application.config.opacity = 0.75
            application._save_config()
            self.assertNotIn("Renamed", store.load_config().projects)

    def test_refresh_gate_redraws_only_when_data_changes(self):
        revision = ["initial"]
        redraws = []
        gate = RefreshGate(lambda: revision[0], lambda: redraws.append("redraw"))

        self.assertFalse(gate.poll())
        self.assertFalse(gate.poll())
        revision[0] = "changed"
        self.assertTrue(gate.poll())
        self.assertFalse(gate.poll())

        self.assertEqual(redraws, ["redraw"])

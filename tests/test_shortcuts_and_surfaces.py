import os
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton
from floating_memo.app import MemoApplication, CommandBridge
from floating_memo.hotkeys import DEFAULT_HOTKEYS
from floating_memo.models import AppConfig
from floating_memo.overlay import Overlay
from floating_memo.store import MemoStore
from floating_memo.ui import HotkeyDialog, ManageDialog


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


def test_bad_config_isolated_and_reported(qt):
    app = MemoApplication.__new__(MemoApplication)
    app.commands = CommandBridge()
    app.config = AppConfig(hotkeys={"add": "ctrl+1", "weekly_add": "ctrl+1"})
    app.hotkey_registry = Mock()
    app.hotkey_registry.replace.return_value = {"ctrl+up": "已占用"}
    app.hotkey_action = Mock()
    app.tray = Mock()
    app.register_hotkeys()
    bindings = app.hotkey_registry.replace.call_args.args[0]
    assert "ctrl+1" not in bindings
    assert "ctrl+alt+m" in bindings
    assert set(app.hotkey_errors) == {"add", "weekly_add", "up"}
    assert "3" in app.hotkey_action.setText.call_args.args[0]


def test_os_conflict_prevents_dialog_save(qt):
    dialog = HotkeyDialog({})
    dialog.check_registration = lambda values: {"weekly_add": "已被占用"}
    dialog.accept()
    assert not dialog.result()
    assert "占用" in dialog.errors["weekly_add"].text()
    dialog.close()


def test_native_codes_and_release(qt):
    from floating_memo.native_hotkeys import NativeHotkeys, key_codes

    for shortcut in DEFAULT_HOTKEYS.values():
        assert key_codes(shortcut)[1]
    assert key_codes("ctrl+`") == (2, 0xC0)
    assert key_codes("ctrl+1") == (2, 0x31)
    assert key_codes("alt+ctrl+pgdn") == (3, 0x22)
    assert key_codes("ctrl+shift+f8") == (6, 0x77)
    api = Mock()
    api.register.side_effect = [1409, 0, 0]
    receiver = NativeHotkeys(api)
    called = []
    errors = receiver.replace(
        {"ctrl+1": Mock(), "ctrl+unknown": Mock(), "ctrl+`": lambda: called.append(1)}
    )
    assert set(errors) == {"ctrl+1", "ctrl+unknown"}
    assert "占用" in errors["ctrl+1"]
    token = api.register.call_args.args[1]
    assert not receiver.dispatch(token, 2 | (0x31 << 16))
    assert receiver.dispatch(token, 2 | (0xC0 << 16))
    assert receiver.dispatch(token, 0x4002 | (0xC0 << 16))
    assert called == [1, 1]
    receiver.suspend()
    assert not receiver.dispatch(token, 2 | (0xC0 << 16))
    assert receiver.probe({"manage": "ctrl+alt+m"}) == {}
    assert api.unregister.call_count == 2
    receiver.close()


def test_rounded_surface_and_close(qt, tmp_path):
    store = MemoStore(tmp_path)
    store.add("Demo", "Test")
    paper = Overlay(store, AppConfig(background_opacity=1.0))
    manager = ManageDialog(store, lambda: None)
    try:
        for window in (paper, manager):
            assert window.windowFlags() & Qt.FramelessWindowHint
            image = window.grab().toImage()
            scale = image.devicePixelRatio()
            assert image.pixelColor(int(8 * scale), int(8 * scale)).alpha() < 20
            assert image.pixelColor(image.width() // 2, int(10 * scale)).alpha() > 200
        manager.show()
        manager.findChild(QPushButton, "closeWindow").click()
        assert not manager.isVisible()
    finally:
        manager.close()
        paper.close()


def test_suspend_even_if_editing_fails(qt):
    from floating_memo.native_hotkeys import NativeHotkeys

    app = MemoApplication.__new__(MemoApplication)
    app.hotkey_registry = NativeHotkeys(Mock())
    app.register_hotkeys = Mock()
    dialog = Mock()
    dialog.exec.side_effect = RuntimeError("broken dialog")
    with pytest.raises(RuntimeError):
        app._run_dialog(dialog)
    app.register_hotkeys.assert_called_once()
    app.hotkey_registry.close()


def test_record_shifted_punctuation_and_numbers(qt, monkeypatch):
    monkeypatch.setattr("sys.platform", "win32")
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    from floating_memo.hotkeys import shortcut_from_event
    from floating_memo.native_hotkeys import key_codes

    for char, vk in [("!", 0x31), ("+", 0xBB), ("~", 0xC0), ("?", 0xBF)]:
        press = QKeyEvent(
            QEvent.KeyPress,
            ord(char),
            Qt.ControlModifier | Qt.ShiftModifier,
            0,
            vk,
            0,
            char,
        )
        shortcut = shortcut_from_event(press)
        assert key_codes(shortcut) == (6, vk)


def test_capture_release_on_cancel_and_save(qt):
    from floating_memo.native_hotkeys import NativeHotkeys

    app = MemoApplication.__new__(MemoApplication)
    app.commands = CommandBridge()
    app.config = AppConfig(hotkeys={"add": "ctrl+1"})
    api = Mock()
    api.register.return_value = 0
    app.hotkey_registry = NativeHotkeys(api)
    app.hotkey_action = Mock()
    app.tray = Mock()
    app._save_config = Mock()
    app.register_hotkeys()

    def save(dialog):
        assert not app.hotkey_registry.bindings
        dialog.inputs["add"].set_shortcut("ctrl+2")
        dialog.accept()
        return dialog.result()

    app._exec_foreground = save
    app.hotkeys()
    assert app.config.hotkeys["add"] == "ctrl+2"
    assert len(app.hotkey_registry.bindings) == 10
    app._exec_foreground = lambda dialog: 0
    app.hotkeys()
    assert len(app.hotkey_registry.bindings) == 10
    app.hotkey_registry.suspend()
    app.hotkey_registry.close()

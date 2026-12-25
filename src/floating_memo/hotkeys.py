from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QPushButton


WINDOWS_KEYS = {
    **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"},
    **{f"f{i}": 0x6F + i for i in range(1, 25)},
    "backspace": 8,
    "tab": 9,
    "enter": 13,
    "pause": 19,
    "escape": 27,
    "space": 32,
    "page up": 33,
    "page down": 34,
    "end": 35,
    "home": 36,
    "left": 37,
    "up": 38,
    "right": 39,
    "down": 40,
    "insert": 45,
    "delete": 46,
    ";": 0xBA,
    "=": 0xBB,
    ",": 0xBC,
    "-": 0xBD,
    ".": 0xBE,
    "/": 0xBF,
    "`": 0xC0,
    "[": 0xDB,
    "\\": 0xDC,
    "]": 0xDD,
    "'": 0xDE,
}
VK_NAMES = {v: k for k, v in WINDOWS_KEYS.items()}

DEFAULT_HOTKEYS = {
    "add": "ctrl+alt+n",
    "manage": "ctrl+alt+m",
    "toggle": "ctrl+alt+h",
    "up": "ctrl+up",
    "down": "ctrl+down",
    "left": "ctrl+left",
    "right": "ctrl+right",
    "opacity_up": "ctrl+alt+page up",
    "opacity_down": "ctrl+alt+page down",
    "weekly_add": "ctrl+alt+w",
}


def merge_hotkeys(configured: Mapping[str, str] | None) -> dict[str, str]:
    configured = {
        name: normalize_shortcut(value) for name, value in (configured or {}).items()
    }
    merged = {**DEFAULT_HOTKEYS, **configured}
    weekly_default = DEFAULT_HOTKEYS["weekly_add"]
    if "weekly_add" not in configured and any(
        value == weekly_default
        for name, value in configured.items()
        if name != "weekly_add" and value
    ):
        merged["weekly_add"] = ""
    return merged


HOTKEY_LABELS = {
    "add": "新建待办",
    "manage": "待办管理",
    "toggle": "显示/隐藏",
    "up": "向上移动",
    "down": "向下移动",
    "left": "向左移动",
    "right": "向右移动",
    "opacity_up": "更不透明",
    "opacity_down": "更透明",
    "weekly_add": "新增周报内容",
}

MODIFIER_KEYS = {Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta}
KEY_ALIASES = {
    "pgup": "page up",
    "pgdown": "page down",
    "esc": "escape",
    "del": "delete",
    "ins": "insert",
    "return": "enter",
}


def normalize_shortcut(shortcut: str) -> str:
    modifiers = ("ctrl", "alt", "shift", "windows")
    aliases = {**KEY_ALIASES, "control": "ctrl", "win": "windows", "pgdn": "page down"}
    parts = [p.strip().casefold() for p in shortcut.split("+") if p.strip()]
    keys = [aliases.get(p, p) for p in parts]
    return "+".join(
        [m for m in modifiers if m in keys] + [k for k in keys if k not in modifiers]
    )


def shortcut_from_event(event) -> str | None:
    if event.key() in MODIFIER_KEYS:
        return None
    parts = []
    modifiers = event.modifiers()
    for flag, name in (
        (Qt.ControlModifier, "ctrl"),
        (Qt.AltModifier, "alt"),
        (Qt.ShiftModifier, "shift"),
        (Qt.MetaModifier, "windows"),
    ):
        if modifiers & flag:
            parts.append(name)
    key = QKeySequence(event.key()).toString(QKeySequence.PortableText).casefold()
    if sys.platform == "win32" and event.nativeVirtualKey():
        # Qt may report '!' or '~' instead of the physical 1 or grave key.
        key = VK_NAMES.get(event.nativeVirtualKey(), key)
    key = KEY_ALIASES.get(key, key)
    return "+".join([*parts, key]) if key else None


def display_shortcut(shortcut: str) -> str:
    labels = {
        "ctrl": "Ctrl",
        "alt": "Alt",
        "shift": "Shift",
        "windows": "Win",
        "page up": "Page Up",
        "page down": "Page Down",
    }
    return " + ".join(
        labels.get(part, part.upper() if len(part) == 1 else part.title())
        for part in shortcut.split("+")
        if part
    )


def validate_hotkeys(values: Mapping[str, str]) -> dict[str, str]:
    normalized = {name: normalize_shortcut(value) for name, value in values.items()}
    counts = Counter(value for value in normalized.values() if value)
    errors = {}
    for name, value in normalized.items():
        parts = value.split("+")
        if value and not any(
            modifier in parts for modifier in ("ctrl", "alt", "shift", "windows")
        ):
            errors[name] = "全局快捷键必须包含 Ctrl、Alt、Shift 或 Win"
        elif (
            value
            and len([p for p in parts if p not in ("ctrl", "alt", "shift", "windows")])
            != 1
        ):
            errors[name] = "请按修饰键和一个普通键"
        elif value and counts[value] > 1:
            errors[name] = "该快捷键与其他功能重复"
    return errors


class HotkeyCaptureButton(QPushButton):
    capture_started = Signal()
    capture_finished = Signal(str)

    def __init__(self, shortcut: str = "", parent=None):
        super().__init__(parent)
        self._shortcut = normalize_shortcut(shortcut)
        self._before_capture = self._shortcut
        self._capturing = False
        self.clicked.connect(self.start_capture)
        self._refresh_text()

    def shortcut(self) -> str:
        return self._shortcut

    def set_shortcut(self, shortcut: str) -> None:
        self._shortcut = normalize_shortcut(shortcut)
        self._refresh_text()

    def start_capture(self) -> None:
        self._before_capture = self._shortcut
        self._capturing = True
        self.setText("请按组合键…")
        self.setFocus(Qt.OtherFocusReason)
        self.capture_started.emit()

    def cancel_capture(self) -> None:
        if self._capturing:
            self._shortcut = self._before_capture
            self._capturing = False
            self._refresh_text()

    def keyPressEvent(self, event) -> None:
        if not self._capturing:
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key_Escape:
            self._shortcut = self._before_capture
        elif event.key() in (Qt.Key_Backspace, Qt.Key_Delete):
            self._shortcut = ""
        else:
            shortcut = shortcut_from_event(event)
            if shortcut is None:
                event.accept()
                return
            self._shortcut = shortcut
        self._capturing = False
        self._refresh_text()
        self.capture_finished.emit(self._shortcut)
        event.accept()

    def _refresh_text(self) -> None:
        self.setText(
            display_shortcut(self._shortcut) if self._shortcut else "未设置 · 点击录入"
        )

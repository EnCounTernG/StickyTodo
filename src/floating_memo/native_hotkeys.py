"""Register only the configured shortcuts, on the Qt GUI thread."""

import ctypes
from ctypes import wintypes

from PySide6.QtWidgets import QWidget

from .hotkeys import normalize_shortcut, WINDOWS_KEYS


WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFIERS = {"ctrl": 2, "alt": 1, "shift": 4, "windows": 8}


def key_codes(shortcut):
    *mods, key = normalize_shortcut(shortcut).split("+")
    if not mods or any(m not in MODIFIERS for m in mods) or key not in WINDOWS_KEYS:
        raise ValueError("不支持此组合，请重新录入")
    return sum(MODIFIERS[m] for m in mods), WINDOWS_KEYS[key]


class WindowsAPI:
    def __init__(self):
        self.api = ctypes.WinDLL("user32", use_last_error=True)
        self.api.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        ]
        self.api.RegisterHotKey.restype = wintypes.BOOL
        self.api.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.api.UnregisterHotKey.restype = wintypes.BOOL

    def register(self, hwnd, token, mods, vk):
        if self.api.RegisterHotKey(hwnd, token, mods, vk):
            return 0
        return ctypes.get_last_error() or -1

    def unregister(self, hwnd, token):
        self.api.UnregisterHotKey(hwnd, token)


class NativeHotkeys(QWidget):
    """One permanent hidden HWND, independent of overlay visibility."""

    def __init__(self, api=None):
        super().__init__()
        self.api = api or WindowsAPI()
        self.bindings = {}
        self.token = 0
        self.hwnd = int(self.winId())

    def replace(self, shortcuts, *, repeat=()):
        self.suspend()
        failures = {}
        for shortcut, callback in shortcuts.items():
            if not shortcut:
                continue
            try:
                mods, vk = key_codes(shortcut)
            except ValueError as exc:
                failures[shortcut] = str(exc)
                continue
            # Don't reuse the last set of IDs: Windows may still have queued messages.
            self.token = self.token % 0xBFFF + 1
            flags = mods if shortcut in repeat else mods | MOD_NOREPEAT
            error = self.api.register(self.hwnd, self.token, flags, vk)
            if error:
                failures[shortcut] = (
                    "已被系统或其他程序占用，请换一个组合"
                    if error == 1409
                    else f"Windows 注册失败（{error}），请换一个组合"
                )
            else:
                self.bindings[self.token] = (mods | (vk << 16), callback)
        return failures

    def probe(self, values):
        # Only used while the shortcut editor has suspended existing bindings.
        try:
            errors = self.replace({key: lambda: None for key in values.values()})
            return {name: errors[key] for name, key in values.items() if key in errors}
        finally:
            self.suspend()

    def suspend(self):
        for token in self.bindings:
            self.api.unregister(self.hwnd, token)
        self.bindings.clear()

    def dispatch(self, token, keys):
        binding = self.bindings.get(token)
        if binding is None or binding[0] != (keys & ~MOD_NOREPEAT):
            return False
        binding[1]()
        return True

    def nativeEvent(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and self.dispatch(msg.wParam, msg.lParam):
                return True, 0
        return super().nativeEvent(event_type, message)

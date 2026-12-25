from __future__ import annotations
import sys
from pathlib import Path

STARTUP_NAME = "StickyTodo"
LEGACY_STARTUP_NAMES = ("FloatingMemo",)


def startup_command(executable: Path) -> str:
    return f'"{executable.resolve()}"'


def set_startup(enabled: bool, executable: Path) -> None:
    if sys.platform != "win32":
        return
    import winreg

    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE,
    )
    try:
        if enabled:
            winreg.SetValueEx(
                key, STARTUP_NAME, 0, winreg.REG_SZ, startup_command(executable)
            )
        else:
            for name in (STARTUP_NAME, *LEGACY_STARTUP_NAMES):
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
    finally:
        winreg.CloseKey(key)


def apply_click_through(widget) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    hwnd = ctypes.c_void_p(int(widget.winId()))
    GWL_EXSTYLE = -20
    WS_EX_TRANSPARENT = 0x20
    WS_EX_LAYERED = 0x80000
    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    ctypes.windll.user32.SetWindowLongW(
        hwnd, GWL_EXSTYLE, style | WS_EX_TRANSPARENT | WS_EX_LAYERED
    )


def startup_enabled(executable: Path) -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"
        ) as key:
            command = winreg.QueryValueEx(key, STARTUP_NAME)[0]
            return command.casefold() == startup_command(executable).casefold()
    except OSError:
        return False

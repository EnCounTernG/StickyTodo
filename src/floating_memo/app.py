from __future__ import annotations
import sys
from dataclasses import fields, replace
from pathlib import Path
from datetime import date
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon, QMessageBox
from .design import install_style, icon
from .overlay import MemoRow as MemoRow, Overlay
from .hotkeys import HOTKEY_LABELS, merge_hotkeys, validate_hotkeys
from .native_hotkeys import NativeHotkeys
from .projects import ProjectService
from .store import MemoStore
from .ui import AddDialog, HotkeyDialog, ManageDialog, ProjectDialog, SettingsDialog
from .weekly import WeeklyStore
from .weekly_ui import WeeklyAddDialog, WeeklyManagerDialog
from .windows import startup_enabled, set_startup

PRODUCT_NAME = "StickyTodo"


class CommandBridge(QObject):
    """Queue commands outside native message dispatch and any listener threads."""

    add = Signal()
    weekly_add = Signal()
    manage = Signal()
    toggle = Signal()
    move = Signal(int, int)
    opacity = Signal(float)


class RefreshGate:
    """Runs a redraw only after the observed data revision changes."""

    def __init__(self, revision, redraw):
        self.revision = revision
        self.redraw = redraw
        self.last_revision = revision()

    def poll(self):
        current = self.revision()
        if current == self.last_revision:
            return False
        self.redraw()
        self.last_revision = current
        return True

    def sync(self):
        self.last_revision = self.revision()


class HotkeyRegistry:
    """Owns only the hotkeys registered by this application."""

    def __init__(self, keyboard_module):
        self.keyboard = keyboard_module
        self.handles = []

    def replace(self, shortcuts, labels=None):
        labels = labels or {}
        new_handles = []
        try:
            for shortcut, callback in shortcuts.items():
                if shortcut:
                    new_handles.append(self.keyboard.add_hotkey(shortcut, callback))
        except Exception as error:
            for handle in new_handles:
                self.keyboard.remove_hotkey(handle)
            action = labels.get(shortcut, shortcut)
            raise RuntimeError(f"无法注册 {action}（{shortcut}）：{error}") from error
        old_handles = self.handles
        self.handles = new_handles
        for handle in old_handles:
            self.keyboard.remove_hotkey(handle)

    def suspend(self):
        for handle in self.handles:
            self.keyboard.remove_hotkey(handle)
        self.handles = []


def standard_tray_icon(style):
    """Return the tray icon using Qt 6's enum, not a QCommonStyle attribute."""
    return style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)


def copy_config_values(target, source):
    for field in fields(source):
        setattr(target, field.name, getattr(source, field.name))


class MemoApplication:
    def __init__(self, root: Path, *, smoke_test=False):
        self.qt = QApplication(sys.argv)
        self.qt.setApplicationName(PRODUCT_NAME)
        self.qt.setQuitOnLastWindowClosed(False)
        install_style(self.qt)
        self.root = root
        self.store = MemoStore(root)
        self.weekly_store = WeeklyStore(root)
        self.project_service = ProjectService(self.store, self.weekly_store)
        try:
            self.config = self.store.load_config()
            self.overlay = Overlay(self.store, self.config)
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                None,
                PRODUCT_NAME,
                f"无法读取配置或待办，原文件未改动。请检查程序目录内的 config.json 和 data/memos.json。\n{error}",
            )
            raise SystemExit(1) from error

        self._last_error = None
        self.refresh_gate = RefreshGate(
            self._revision,
            self.overlay.reload,
        )
        self.commands = CommandBridge()
        for signal, fn in (
            (self.commands.add, self.add),
            (self.commands.weekly_add, self.add_weekly),
            (self.commands.manage, self.manage),
            (self.commands.toggle, self.toggle),
            (self.commands.move, self.move),
            (self.commands.opacity, self.set_opacity),
        ):
            signal.connect(self.guarded(fn), Qt.QueuedConnection)
        self.tray = QSystemTrayIcon(icon("app"))
        self.tray.setToolTip("StickyTodo  ·  单击管理待办")
        self.menu = QMenu()
        for text, fn in [
            ("新建待办", self.add),
            ("待办管理", self.manage),
            ("项目管理", self.projects),
            (None, None),
            ("新增周报内容", self.add_weekly),
            ("周报管理", self.manage_weekly),
            (None, None),
            ("外观设置", self.settings),
            ("快捷键管理", self.hotkeys),
            ("显示 / 隐藏", self.toggle),
            ("找回便签", self.recover),
            ("移至下一显示器", self.next_screen),
        ]:
            if not text:
                self.menu.addSeparator()
                continue
            if fn == self.next_screen and len(self.qt.screens()) < 2:
                continue
            action = QAction(text, self.menu)
            if fn == self.hotkeys:
                self.hotkey_action = action
            action.triggered.connect(
                lambda _checked=False, operation=fn: self.guarded(operation)()
            )
            self.menu.addAction(action)
        self.startup_action = QAction("开机自启", self.menu)
        self.startup_action.setCheckable(True)
        self.startup_action.setChecked(startup_enabled(Path(sys.argv[0])))
        self.startup_action.triggered.connect(self.toggle_startup)
        self.digest_action = QAction("每日到期提醒", self.menu)
        self.digest_action.setCheckable(True)
        self.digest_action.setChecked(self.config.daily_digest)
        self.digest_action.triggered.connect(self.toggle_digest)
        self.menu.addAction(self.digest_action)
        self.menu.addAction(self.startup_action)
        self.menu.addSeparator()
        self.menu.addAction("退出", self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._tray_click)
        self.hotkey_errors = {}
        if smoke_test:
            return
        self.tray.show()
        self.qt.screenRemoved.connect(self.report_errors(self.overlay.reload))
        self.qt.screenAdded.connect(self.report_errors(self.overlay.reload))
        for screen in self.qt.screens():
            screen.availableGeometryChanged.connect(
                self.report_errors(self.overlay.reload)
            )
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_if_changed)
        self.timer.start(1500)
        self.digest_timer = QTimer()
        self.digest_timer.timeout.connect(self.report_errors(self.notify_due))
        self.digest_timer.start(60000)
        QTimer.singleShot(2500, self.report_errors(self.notify_due))
        try:
            self.register_hotkeys()
        except Exception as e:
            self.tray.showMessage(PRODUCT_NAME, f"快捷键不可用：{e}")
        if not self.store.config_path.exists() and not self.overlay.isVisible():
            QTimer.singleShot(0, self.report_errors(self.manage))

    def toggle_digest(self, checked):
        self.config.daily_digest = checked
        try:
            self._save_config()
        except (OSError, ValueError) as error:
            self.config.daily_digest = not checked
            self.digest_action.setChecked(not checked)
            self.tray.showMessage(PRODUCT_NAME, str(error))
            return
        self.report_errors(self.notify_due)()

    def notify_due(self):
        today = date.today().isoformat()
        if (
            not self.config.daily_digest
            or self.config.digest_sent == today
            or self.qt.activeModalWidget() is not None
            or not self.tray.supportsMessages()
        ):
            return
        count = sum(
            bool(m.due_date and m.due_date <= today)
            for m in self.overlay.active_memos()
        )
        if count:
            self.config.digest_sent = today
            self._save_config()
            self.tray.showMessage(
                PRODUCT_NAME, f"有 {count} 项待办今天到期或已逾期。打开「今天」查看。"
            )

    def _revision(self):
        try:
            stat = self.store.memos_path.stat()
            return stat.st_mtime_ns, stat.st_size, date.today()
        except FileNotFoundError:
            return None

    def _tray_click(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.guarded(self.manage)()

    def guarded(self, fn):
        def run(*args):
            modal = self.qt.activeModalWidget()
            if modal is not None:
                modal.raise_()
                modal.activateWindow()
                return
            return self.report_errors(lambda: fn(*args))()

        return run

    def next_screen(self):
        screens = self.qt.screens()
        current = self.qt.screenAt(self.overlay.pos()) or self.qt.primaryScreen()
        target = screens[(screens.index(current) + 1) % len(screens)]
        area = target.availableGeometry()
        self.config.x, self.config.y = area.left() + 36, area.top() + 48
        self.refresh()
        self._save_config()

    def recover(self):
        area = self.qt.primaryScreen().availableGeometry()
        self.config.x, self.config.y = area.left() + 36, area.top() + 48
        self.config.visible = True
        self.refresh()
        self._save_config()
        if not self.overlay.isVisible():
            self.manage()

    def refresh(self):
        revision = self._revision()
        self.overlay.reload()
        self.refresh_gate.last_revision = revision

    def _save_config(self):
        if isinstance(self.store, MemoStore):
            return self.store.save_preferences(self.config)
        latest = self.store.load_config()
        self.config.projects = list(latest.projects or [])
        self.store.save_config(self.config)

    def refresh_if_changed(self):
        try:
            self.refresh_gate.poll()
            self._last_error = None
        except (OSError, ValueError) as error:
            if self._last_error != str(error):
                self._last_error = str(error)
                self.tray.showMessage(
                    PRODUCT_NAME, "待办暂时无法读取，已保留原画面。" + str(error)
                )

    def move(self, x, y):
        previous = self.config.x, self.config.y
        self.config.x = self.overlay.x() + x
        self.config.y = self.overlay.y() + y
        self.overlay.position()
        self.config.x, self.config.y = self.overlay.x(), self.overlay.y()
        try:
            self._save_config()
        except Exception:
            self.config.x, self.config.y = previous
            self.overlay.position()
            raise

    def add(self):
        dialog = AddDialog(self.project_service.projects())
        while self._exec_foreground(dialog):
            try:
                self.store.add(
                    dialog.project.currentText(),
                    dialog.text.text(),
                    dialog.priority.currentData(),
                    **dialog.schedule.values(),
                )
            except Exception as error:
                QMessageBox.critical(dialog, "添加失败", str(error))
                continue
            self.refresh()
            break

    def manage(self):
        self._exec_foreground(
            ManageDialog(
                self.store,
                self.refresh,
                projects=self.project_service.projects,
                weekly=self.weekly_store,
            )
        )

    def projects(self):
        self._exec_foreground(ProjectDialog(self.project_service, self.refresh))

    def _exec_foreground(self, dialog):
        QTimer.singleShot(0, dialog.raise_)
        QTimer.singleShot(0, dialog.activateWindow)
        return self._run_dialog(dialog)

    def _run_dialog(self, dialog):
        registry = getattr(self, "hotkey_registry", None)
        if not isinstance(registry, NativeHotkeys) or isinstance(dialog, HotkeyDialog):
            return dialog.exec()
        # Release shortcuts while editing so Ctrl+Arrow still navigates words.
        registry.suspend()
        try:
            return dialog.exec()
        finally:
            self.register_hotkeys()

    def add_weekly(self):
        dialog = WeeklyAddDialog(self.project_service.projects())
        if self._exec_foreground(dialog):
            project, text, week = dialog.values()
            self.project_service.add_project(project)
            self.weekly_store.add(project, text, week)

    def manage_weekly(self):
        dialog = WeeklyManagerDialog(self.weekly_store, self.project_service.projects)
        self._exec_foreground(dialog)

    def toggle(self):
        previous = self.config.visible
        self.config.visible = not previous
        try:
            self._save_config()
        except Exception:
            self.config.visible = previous
            self.overlay.reload()
            raise
        self.overlay.reload()

    def settings(self):
        snapshot = replace(self.config)
        dialog = SettingsDialog(self.config)
        dialog.preview_changed.connect(self._apply_appearance_values)
        if self._run_dialog(dialog):
            self._apply_appearance_values(dialog.values())
            try:
                self._save_config()
            except Exception:
                copy_config_values(self.config, snapshot)
                self.refresh()
                raise
        else:
            copy_config_values(self.config, snapshot)
            self.refresh()

    def _apply_appearance_values(self, values):
        appearance_fields = (
            "theme",
            "opacity",
            "background_opacity",
            "foreground_opacity",
            "background",
            "foreground",
            "memo_spacing",
            "overlay_width",
            "overlay_min_height",
        )
        for name in appearance_fields:
            setattr(self.config, name, values[name])
        self.config.normalize_appearance()
        self.refresh()

    def set_opacity(self, delta):
        old = self.config.opacity
        self.config.opacity = max(0.2, min(1.0, round(old + delta, 2)))
        try:
            self._save_config()
        except Exception:
            self.config.opacity = old
            raise
        self.overlay.setWindowOpacity(self.config.opacity)

    def register_hotkeys(self, overrides=None):
        if not hasattr(self, "hotkey_registry"):
            if sys.platform == "win32":
                self.hotkey_registry = NativeHotkeys()
            else:
                import keyboard

                self.hotkey_registry = HotkeyRegistry(keyboard)
            self.qt.aboutToQuit.connect(self.hotkey_registry.suspend)
        configured = overrides if overrides is not None else (self.config.hotkeys or {})
        merged = merge_hotkeys(configured)
        keys = {name: merged[name] for name in HOTKEY_LABELS}
        errors = validate_hotkeys(keys)
        actions = {
            "add": self.commands.add.emit,
            "weekly_add": self.commands.weekly_add.emit,
            "manage": self.commands.manage.emit,
            "toggle": self.commands.toggle.emit,
            "up": lambda: self.commands.move.emit(0, -16),
            "down": lambda: self.commands.move.emit(0, 16),
            "left": lambda: self.commands.move.emit(-16, 0),
            "right": lambda: self.commands.move.emit(16, 0),
            "opacity_up": lambda: self.commands.opacity.emit(0.05),
            "opacity_down": lambda: self.commands.opacity.emit(-0.05),
        }
        shortcuts = {
            keys[name]: callback
            for name, callback in actions.items()
            if keys[name] and name not in errors
        }
        if isinstance(self.hotkey_registry, NativeHotkeys):
            repeat = {
                keys[k]
                for k in ("up", "down", "left", "right", "opacity_up", "opacity_down")
            }
            failures = self.hotkey_registry.replace(shortcuts, repeat=repeat)
        else:
            labels = {keys[name]: HOTKEY_LABELS[name] for name in actions if keys[name]}
            failures = self.hotkey_registry.replace(shortcuts, labels) or {}
        errors.update(
            {name: failures[key] for name, key in keys.items() if key in failures}
        )
        if errors and errors != getattr(self, "hotkey_errors", {}):
            names = "、".join(HOTKEY_LABELS[name] for name in errors)
            self.tray.showMessage(
                PRODUCT_NAME, f"{names} 无法启用，请打开「快捷键管理」查看。"
            )
        self.hotkey_errors = errors
        self.hotkey_action.setText(
            "快捷键管理" + (f"（{len(errors)} 项不可用）" if errors else "")
        )
        return errors

    def hotkeys(self):
        previous = dict(self.config.hotkeys or {})
        dialog = HotkeyDialog(previous)
        if not hasattr(self, "hotkey_registry"):
            self.register_hotkeys()
        self.hotkey_registry.suspend()
        try:
            if isinstance(self.hotkey_registry, NativeHotkeys):
                dialog.check_registration = self.hotkey_registry.probe
            dialog.show_errors(getattr(self, "hotkey_errors", {}))
            if not self._exec_foreground(dialog):
                self.register_hotkeys(previous)
                return
            values = dialog.values()
            if validate_hotkeys(values) or self.register_hotkeys(values):
                raise ValueError("快捷键注册失败，已恢复之前的设置")
            self.config.hotkeys = values
            self._save_config()
        except Exception:
            self.config.hotkeys = previous
            self.register_hotkeys(previous)
            raise

    def report_errors(self, operation):
        def wrapped(*_args):
            try:
                return operation()
            except Exception as error:
                self.tray.showMessage(PRODUCT_NAME, str(error))
                return None

        return wrapped

    def toggle_startup(self, checked=False):
        executable = Path(sys.argv[0])
        try:
            set_startup(checked, executable)
            self.config.startup = checked
            self._save_config()
        except (OSError, ValueError) as error:
            self.tray.showMessage(PRODUCT_NAME, str(error))
        finally:
            self.config.startup = startup_enabled(executable)
            self.startup_action.setChecked(self.config.startup)

    def quit(self):
        self.qt.quit()

    def run(self):
        return self.qt.exec()

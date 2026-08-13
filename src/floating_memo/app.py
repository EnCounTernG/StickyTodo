from __future__ import annotations
import sys
from dataclasses import fields, replace
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMenu, QStyle, QSystemTrayIcon, QVBoxLayout, QWidget
from .hotkeys import HOTKEY_LABELS, merge_hotkeys, validate_hotkeys
from .projects import ProjectService
from .store import MemoStore
from .ui import AddDialog, HotkeyDialog, ManageDialog, ProjectDialog, SettingsDialog, THEMES
from .weekly import WeeklyStore
from .weekly_ui import WeeklyAddDialog, WeeklyManagerDialog
from .windows import apply_click_through, set_startup

PRODUCT_NAME = "StickyTodo"

class CommandBridge(QObject):
    """Moves global-hotkey callbacks from keyboard's worker thread to Qt's UI thread."""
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
                    new_handles.append(
                        self.keyboard.add_hotkey(shortcut, callback)
                    )
        except Exception as error:
            for handle in new_handles:
                self.keyboard.remove_hotkey(handle)
            action = labels.get(shortcut, shortcut)
            raise RuntimeError(
                f"无法注册 {action}（{shortcut}）：{error}"
            ) from error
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

def rgba(hex_color, opacity):
    color=hex_color.lstrip('#'); return f"rgba({int(color[0:2],16)},{int(color[2:4],16)},{int(color[4:6],16)},{round(opacity*255)})"


def copy_config_values(target, source):
    for field in fields(source):
        setattr(target, field.name, getattr(source, field.name))


class MemoRow(QWidget):
    """Compact plain-text row without rich-text document margins."""

    def __init__(self, memo, foreground, parent=None, spacing=0):
        super().__init__(parent)
        self.memo = memo
        self.extra_spacing = spacing
        self.row_layout = QHBoxLayout(self)
        self.row_layout.setContentsMargins(14, 0, 0, spacing)
        self.row_layout.setSpacing(5)

        self.status = QLabel("✓" if memo.resolved else "•")
        self.status.setStyleSheet(
            f"color:{foreground}; background:transparent; border:none;"
        )
        self.row_layout.addWidget(self.status)

        priority_label = {"low": "低", "medium": "中", "high": "高"}[memo.priority]
        priority_color = {"low": "#2E7D32", "medium": "#B26A00", "high": "#C62828"}[memo.priority]
        self.priority = QLabel(f"[{priority_label}]")
        self.priority.setStyleSheet(
            f"color:{priority_color}; font-size:13px; font-weight:700;"
            "background:transparent; border:none; margin:0; padding:0;"
        )
        self.row_layout.addWidget(self.priority)

        self.text = QLabel(memo.text)
        self.text.setWordWrap(True)
        text_font = self.text.font()
        text_font.setPixelSize(13)
        text_font.setStrikeOut(memo.resolved)
        self.text.setFont(text_font)
        self.text.setStyleSheet(
            f"color:{'#887F64' if memo.resolved else foreground};"
            "background:transparent; border:none; margin:0; padding:0;"
        )
        self.row_layout.addWidget(self.text, 1)

        self.setStyleSheet("background:transparent; border:none;")

    def _text_width(self, width):
        margins = self.row_layout.contentsMargins()
        fixed_width = (
            margins.left()
            + margins.right()
            + self.status.sizeHint().width()
            + self.priority.sizeHint().width()
            + self.row_layout.spacing() * 2
        )
        return max(80, width - fixed_width)

    def required_content_height(self, width):
        self.ensurePolished()
        self.status.ensurePolished()
        self.priority.ensurePolished()
        self.text.ensurePolished()
        text_width = self._text_width(width)
        text_rect = self.text.fontMetrics().boundingRect(
            0,
            0,
            text_width,
            10000,
            Qt.TextWordWrap,
            self.memo.text,
        )
        text_height = max(
            self.text.fontMetrics().lineSpacing(),
            text_rect.height(),
        )
        return max(
            self.status.fontMetrics().lineSpacing(),
            self.priority.fontMetrics().lineSpacing(),
            text_height,
        )

    def set_available_width(self, width):
        text_width = self._text_width(width)
        content_height = self.required_content_height(width)
        text_rect = self.text.fontMetrics().boundingRect(
            0,
            0,
            text_width,
            10000,
            Qt.TextWordWrap,
            self.memo.text,
        )
        text_height = max(
            self.text.fontMetrics().lineSpacing(),
            text_rect.height(),
        )
        margins = self.row_layout.contentsMargins()
        self.setFixedWidth(width)
        self.text.setFixedSize(text_width, text_height)
        self.setFixedHeight(
            margins.top() + content_height + margins.bottom()
        )


class Overlay(QWidget):
    def __init__(self, store, config):
        super().__init__(); self.store, self.config = store, config
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool); self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.layout=QVBoxLayout(self)
        self.layout.setContentsMargins(22,16,22,16)
        self.layout.setSpacing(0)
        self.apply_appearance()
        self.move(config.x,config.y)
        self.reload()
        apply_click_through(self)

    def apply_appearance(self):
        self.config.normalize_appearance()
        self.setFixedWidth(self.config.overlay_width)
        self.setMinimumHeight(self.config.overlay_min_height)
        self.setWindowOpacity(self.config.opacity)

    def paintEvent(self, event):
        """Paint one continuous, colored text-box background."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        background = QColor(self.config.background)
        background.setAlphaF(self.config.background_opacity)
        accent_hex = THEMES.get(self.config.theme, THEMES["奶油纸"])[2]
        accent = QColor(accent_hex)
        accent.setAlphaF(max(0.35, self.config.background_opacity))
        painter.setBrush(background)
        painter.setPen(QPen(accent, 2))
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 14, 14)
    def active_memos(self):
        return [memo for memo in self.store.ordered() if not memo.resolved]

    def reload(self):
        self.setUpdatesEnabled(False)
        self.apply_appearance()
        while self.layout.count():
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        fg=rgba(self.config.foreground, self.config.foreground_opacity)
        memos = self.active_memos()
        current=None
        margins = self.layout.contentsMargins()
        row_width = (
            self.config.overlay_width - margins.left() - margins.right()
        )
        for memo in memos:
            if memo.project != current:
                current = memo.project
                title = QLabel(current.upper())
                title.setFont(QFont("Segoe UI", 14, QFont.Bold))
                title.setContentsMargins(0, 6, 0, 1)
                title.setMinimumHeight(title.fontMetrics().lineSpacing() + 7)
                title.setStyleSheet(
                    f"color:{fg}; letter-spacing: 1px;"
                    "background: transparent; border: none;"
                )
                self.layout.addWidget(title)
            row = MemoRow(
                memo,
                fg,
                self,
                spacing=self.config.memo_spacing,
            )
            row.set_available_width(row_width)
            self.layout.addWidget(row)
        self.layout.activate()
        natural_height = self.layout.sizeHint().height()
        self.resize(
            self.config.overlay_width,
            max(self.config.overlay_min_height, natural_height),
        )
        self.setUpdatesEnabled(True)
        self.update()
        self.setVisible(self.config.visible and bool(memos))

class MemoApplication:
    def __init__(self, root: Path):
        self.qt=QApplication(sys.argv)
        self.qt.setQuitOnLastWindowClosed(False)
        self.qt.setStyleSheet("""
            QDialog {
                background: #F8FAFC;
                color: #172033;
                font-family: "Segoe UI";
                font-size: 13px;
            }
            QLabel { color: #243447; }
            QLabel#dialogTitle {
                color: #172033;
                font-size: 23px;
                font-weight: 700;
                padding: 4px 0 2px 0;
            }
            QLabel#mutedText {
                color: #64748B;
                padding: 0 0 12px 0;
            }
            QLabel#statusChip {
                color: #1E40AF;
                background: #DBEAFE;
                border-radius: 9px;
                padding: 5px 10px;
                font-weight: 600;
            }
            QLineEdit, QTextEdit, QComboBox, QListWidget {
                color: #172033;
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 9px;
                padding: 8px 10px;
                selection-background-color: #BFDBFE;
            }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QListWidget:focus {
                border: 2px solid #3B82F6;
            }
            QListWidget::item {
                border-bottom: 1px solid #E2E8F0;
                padding: 10px 8px;
                margin: 1px 0;
            }
            QListWidget::item:selected {
                color: #1E3A8A;
                background: #DBEAFE;
                border-radius: 7px;
            }
            QPushButton {
                color: #FFFFFF;
                background: #2563EB;
                border: none;
                border-radius: 9px;
                padding: 9px 15px;
                font-weight: 600;
            }
            QPushButton:hover { background: #1D4ED8; }
            QPushButton:pressed { background: #1E40AF; }
            QPushButton#secondaryButton {
                color: #1E3A8A;
                background: #DBEAFE;
            }
            QPushButton#secondaryButton:hover { background: #BFDBFE; }
            QPushButton#dangerButton { background: #DC2626; }
            QPushButton#dangerButton:hover { background: #B91C1C; }
            QSlider::groove:horizontal {
                height: 6px;
                background: #CBD5E1;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 16px;
                margin: -5px 0;
                background: #2563EB;
                border-radius: 8px;
            }
            QDialogButtonBox QPushButton { min-width: 92px; }
        """)
        self.root = root
        self.store = MemoStore(root)
        self.weekly_store = WeeklyStore(root)
        self.project_service = ProjectService(self.store, self.weekly_store)
        self.config = self.store.load_config()
        self.overlay = Overlay(self.store, self.config)
        self.refresh_gate = RefreshGate(
            lambda: (
                (self.store.memos_path.stat().st_mtime_ns, self.store.memos_path.stat().st_size)
                if self.store.memos_path.exists()
                else None
            ),
            self.overlay.reload,
        )
        self.commands = CommandBridge()
        self.commands.add.connect(self.add)
        self.commands.weekly_add.connect(self.report_errors(self.add_weekly))
        self.commands.manage.connect(self.manage)
        self.commands.toggle.connect(self.toggle)
        self.commands.move.connect(self.move)
        self.commands.opacity.connect(self.set_opacity)
        self.tray = QSystemTrayIcon(standard_tray_icon(self.qt.style()))
        self.menu = QMenu()
        for text, fn in [
            ("添加条目", self.add),
            ("新增周报内容", self.add_weekly),
            ("项目管理", self.projects),
            ("管理条目", self.manage),
            ("周报管理", self.manage_weekly),
            ("外观设置", self.settings),
            ("快捷键管理", self.hotkeys),
            ("显示/隐藏", self.toggle),
        ]:
            action = QAction(text, self.menu)
            action.triggered.connect(self.report_errors(fn))
            self.menu.addAction(action)
        self.startup_action=QAction("开机自启",self.menu); self.startup_action.setCheckable(True); self.startup_action.setChecked(self.config.startup); self.startup_action.triggered.connect(self.toggle_startup); self.menu.addAction(self.startup_action)
        action=QAction("退出",self.menu); action.triggered.connect(self.quit); self.menu.addAction(action)
        self.tray.setContextMenu(self.menu); self.tray.show(); self.timer=QTimer(); self.timer.timeout.connect(self.refresh_if_changed); self.timer.start(1500)
        try:
            self.register_hotkeys()
        except Exception as e: self.tray.showMessage(PRODUCT_NAME,f'快捷键不可用：{e}')
    def refresh(self):
        self.overlay.reload()
        self.refresh_gate.sync()
    def _save_config(self):
        latest = self.store.load_config()
        self.config.projects = list(latest.projects or [])
        self.store.save_config(self.config)
    def refresh_if_changed(self): self.refresh_gate.poll()
    def move(self,x,y): self.config.x+=x; self.config.y+=y; self.overlay.move(self.config.x,self.config.y); self._save_config()
    def add(self):
        dialog=AddDialog(self.project_service.projects())
        if self._exec_foreground(dialog):
            project, text = dialog.project.currentText(), dialog.text.text()
            if project.strip() and text.strip(): self.project_service.add_project(project); self.store.add(project,text,dialog.priority.currentData()); self.refresh()
    def manage(self): ManageDialog(self.store,self.refresh).exec()
    def projects(self): ProjectDialog(self.project_service,self.refresh).exec()
    def _exec_foreground(self, dialog):
        QTimer.singleShot(0, dialog.raise_)
        QTimer.singleShot(0, dialog.activateWindow)
        return dialog.exec()
    def add_weekly(self):
        dialog = WeeklyAddDialog(self.project_service.projects())
        if self._exec_foreground(dialog):
            project, text, week = dialog.values()
            self.project_service.add_project(project)
            self.weekly_store.add(project, text, week)
    def manage_weekly(self):
        dialog = WeeklyManagerDialog(
            self.weekly_store, self.project_service.projects
        )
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
        if dialog.exec():
            self._apply_appearance_values(dialog.values())
            self._save_config()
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
        self.config.opacity=max(0.2,min(1.0,round(self.config.opacity+delta,2))); self.overlay.setWindowOpacity(self.config.opacity); self._save_config()
    def register_hotkeys(self, overrides=None):
        if not hasattr(self, "hotkey_registry"):
            import keyboard
            self.hotkey_registry = HotkeyRegistry(keyboard)
        configured = overrides if overrides is not None else (self.config.hotkeys or {})
        keys = merge_hotkeys(configured)
        errors = validate_hotkeys(keys)
        if errors:
            names = "、".join(HOTKEY_LABELS[name] for name in errors)
            raise ValueError(f"快捷键设置存在冲突：{names}")
        actions = {
            "add": self.commands.add.emit,
            "weekly_add": self.commands.weekly_add.emit,
            "manage": self.commands.manage.emit,
            "toggle": self.commands.toggle.emit,
            "up": lambda: self.commands.move.emit(0, -16),
            "down": lambda: self.commands.move.emit(0, 16),
            "left": lambda: self.commands.move.emit(-16, 0),
            "right": lambda: self.commands.move.emit(16, 0),
            "opacity_up": lambda: self.commands.opacity.emit(.05),
            "opacity_down": lambda: self.commands.opacity.emit(-.05),
        }
        shortcuts = {
            keys[name]: callback
            for name, callback in actions.items()
            if keys[name]
        }
        labels = {
            keys[name]: HOTKEY_LABELS[name]
            for name in actions
            if keys[name]
        }
        self.hotkey_registry.replace(shortcuts, labels)
    def hotkeys(self):
        previous = dict(self.config.hotkeys or {})
        dialog = HotkeyDialog(previous)
        self.hotkey_registry.suspend()
        if not self._exec_foreground(dialog):
            self.register_hotkeys(previous)
            return
        values = dialog.values()
        errors = validate_hotkeys(values)
        if errors:
            self.register_hotkeys(previous)
            raise ValueError("快捷键设置存在冲突")
        try:
            self.register_hotkeys(values)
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
    def toggle_startup(self, checked=False): self.config.startup=checked; set_startup(checked,Path(sys.argv[0])); self._save_config(); self.startup_action.setChecked(checked)
    def quit(self): self.qt.quit()
    def run(self): return self.qt.exec()

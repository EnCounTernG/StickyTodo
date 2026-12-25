"""One click-through sheet bounded by a real screen's usable geometry."""

from datetime import date
from itertools import groupby

from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QPainter,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .design import PRIORITY, due_label, icon, draw_sheet
from .ui import THEMES, PRIORITY_LABELS
from .windows import apply_click_through


def rgba(hex_color, opacity):
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{round(opacity * 255)})"


def plain_label(text, color, size, bold=False):
    label = QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setText(text)
    font = label.font()
    font.setPixelSize(size)
    font.setBold(bold)
    label.setFont(font)
    label.setStyleSheet(
        f"color:{color};background:transparent;border:none;padding:0;margin:0"
    )
    return label


class WrappedText(QLabel):
    """Use the same glyph layout for measuring and drawing unbroken text."""

    def __init__(self, text, color):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setText(text)
        f = self.font()
        f.setPixelSize(14)
        self.setFont(f)
        self.setStyleSheet(f"color:{color};background:transparent;")
        self.lines = None

    def reflow(self, width):
        self.ensurePolished()
        self.lines = QTextLayout(self.text().replace("\n", "\u2028"), self.font())
        opts = QTextOption()
        opts.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.lines.setTextOption(opts)
        self.lines.beginLayout()
        y = 0
        for index in range(4):
            line = self.lines.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0, y))
            y += max(self.fontMetrics().lineSpacing(), int(line.height() + 0.99))
        self.lines.endLayout()
        if self.lines.lineCount() == 4:
            last = self.lines.lineAt(3)
            if (
                last.textStart() + last.textLength()
                < len(self.lines.text().encode("utf-16-le")) // 2
            ):
                prefix = (
                    self.lines.text()
                    .encode("utf-16-le")[: last.textStart() * 2]
                    .decode("utf-16-le")
                )
                self.lines = QTextLayout(prefix + "…", self.font())
                self.lines.setTextOption(opts)
                self.lines.beginLayout()
                for i in range(4):
                    visible = self.lines.createLine()
                    if not visible.isValid():
                        break
                    visible.setLineWidth(width)
                    visible.setPosition(QPointF(0, i * y / 4))
                self.lines.endLayout()
        self.setFixedSize(width, y)

    def sizeHint(self):
        return self.size() if self.lines else super().sizeHint()

    def paintEvent(self, event):
        if self.lines:
            painter = QPainter(self)
            painter.setPen(self.palette().windowText().color())
            self.lines.draw(painter, QPointF(0, 0))


class MemoRow(QWidget):
    def __init__(self, memo, foreground, parent=None, spacing=0, alpha=1.0, dark=False):
        super().__init__(parent)
        self.memo = memo
        self.row_layout = QHBoxLayout(self)
        self.row_layout.setContentsMargins(13, 0, 0, spacing)
        self.row_layout.setSpacing(6)
        priority = QColor(PRIORITY[memo.priority])
        if dark:
            priority = priority.lighter(132)
        self.status = QLabel()
        priority.setAlphaF(alpha)
        self.status.setPixmap(
            icon("star" if memo.starred else "ring", priority).pixmap(15, 15)
        )
        self.status.setFixedSize(15, 19)
        self.status.setAlignment(Qt.AlignCenter)
        self.row_layout.addWidget(self.status, 0, Qt.AlignTop)
        self.text = WrappedText(memo.text, foreground)
        self.row_layout.addWidget(self.text, 1, Qt.AlignTop)
        detail = due_label(memo.due_date) or PRIORITY_LABELS[memo.priority]
        if memo.due_date and memo.due_date < date.today().isoformat():
            priority = QColor("#FA535B")
        self.priority = plain_label(detail, rgba(priority.name(), alpha), 12, True)
        self.priority.setFixedHeight(19)
        self.priority.setAlignment(Qt.AlignCenter)
        self.priority.setStyleSheet(
            f"color:{rgba(priority.name(), alpha)};background:{rgba(priority.name(), alpha * 0.11)};"
            "border:none; border-radius:9px; padding:0 7px;"
        )
        self.row_layout.addWidget(self.priority, 0, Qt.AlignTop)

    def set_available_width(self, width):
        self.ensurePolished()
        self.priority.ensurePolished()
        self.setFixedWidth(width)
        text_width = (
            width - 13 - self.status.width() - self.priority.sizeHint().width() - 12
        )
        self.text.reflow(max(60, text_width))
        self.setFixedHeight(
            max(19, self.text.height()) + self.row_layout.contentsMargins().bottom()
        )


class Overlay(QWidget):
    def __init__(self, store, config):
        super().__init__()
        self.store, self.config = store, config
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(25, 15, 25, 18)
        self.layout.setAlignment(Qt.AlignTop)
        self.layout.setSpacing(0)
        self.remaining = 0
        self.reload()
        if QGuiApplication.platformName() == "windows":
            apply_click_through(self)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        background = QColor(self.config.background)
        background.setAlphaF(self.config.background_opacity)
        draw_sheet(p, self.rect(), background, 34)
        if self.remaining:
            text = QColor(self.config.foreground)
            text.setAlphaF(self.config.foreground_opacity)
            p.setPen(text)
            p.drawText(
                self.rect().adjusted(20, 0, -20, -11),
                Qt.AlignBottom | Qt.AlignLeft,
                f"另有 {self.remaining} 项   ·   在待办管理中查看",
            )

    def active_memos(self):
        return [m for m in self.store.ordered() if not m.resolved]

    def work_area(self):
        screen = QGuiApplication.screenAt(QPoint(self.config.x, self.config.y))
        return (screen or QGuiApplication.primaryScreen()).availableGeometry()

    def position(self):
        area = self.work_area()
        x = max(area.left(), min(self.config.x, area.right() + 1 - self.width()))
        y = max(area.top(), min(self.config.y, area.bottom() + 1 - self.height()))
        self.move(x, y)

    def reload(self):
        memos = self.active_memos()
        self.config.normalize_appearance()
        self.setUpdatesEnabled(False)
        try:
            while self.layout.count():
                widget = self.layout.takeAt(0).widget()
                widget.hide()
                widget.deleteLater()
            self._fill(memos)
            self.position()
        finally:
            self.setUpdatesEnabled(True)
        self.setVisible(self.config.visible and bool(memos))
        self.update()

    def _fill(self, memos):
        config = self.config
        area = self.work_area()
        width = min(area.width(), config.overlay_width)
        self.setWindowOpacity(config.opacity)
        alpha = config.foreground_opacity
        fg = rgba(config.foreground, alpha)
        dark = QColor(config.background).lightness() < 125
        margins = self.layout.contentsMargins()
        row_width = width - margins.left() - margins.right()
        used = margins.top() + margins.bottom()
        accent = THEMES.get(config.theme, THEMES["奶油纸"])[2]
        self.remaining = len(memos)
        for project, group in groupby(memos, key=lambda m: m.project):
            tasks = list(group)
            title = plain_label(project.upper(), fg, 18, True)
            title.setContentsMargins(12, 6, 0, 4)
            title.setText(
                title.fontMetrics().elidedText(
                    title.text(), Qt.ElideRight, row_width - 62
                )
            )
            title.setFixedSize(row_width, title.fontMetrics().height() + 10)
            center = title.height() // 2 + 1
            marker = QLabel(title)
            marker.setStyleSheet(
                f"background:{rgba(accent, alpha * 0.78)};border-radius:3px;"
            )
            marker.setGeometry(0, center - 8, 6, 16)
            count = plain_label(
                str(len(tasks)), rgba(config.foreground, alpha * 0.65), 13, True
            )
            count.setParent(title)
            count.setAlignment(Qt.AlignCenter)
            count.setStyleSheet(
                f"background:{rgba(config.foreground, alpha * 0.08)};color:{rgba(config.foreground, alpha * 0.75)};"
                "border-radius:10px;"
            )
            badge_width = max(
                24, count.fontMetrics().horizontalAdvance(count.text()) + 10
            )
            count.setGeometry(
                20 + title.fontMetrics().horizontalAdvance(title.text()),
                center - 10,
                badge_width,
                20,
            )
            for index, memo in enumerate(tasks):
                row = MemoRow(
                    memo, fg, spacing=config.memo_spacing, alpha=alpha, dark=dark
                )
                row.set_available_width(row_width)
                needed = row.height() + (title.height() if index == 0 else 0)
                if used + needed + (22 if self.remaining > 1 else 0) > area.height():
                    self.setFixedSize(
                        width,
                        min(area.height(), max(config.overlay_min_height, used + 22)),
                    )
                    return
                if index == 0:
                    self.layout.addWidget(title)
                self.layout.addWidget(row)
                used += needed
                self.remaining -= 1
        self.setFixedSize(
            width, min(area.height(), max(config.overlay_min_height, used))
        )

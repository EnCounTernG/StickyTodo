"""Shared Qt controls and vector artwork for StickyTodo."""

from datetime import date, timedelta

from PySide6.QtCore import Qt, QRectF, QPointF, QSize, QDate
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QIcon, QPixmap, QPalette
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QDateEdit as DateEdit,
    QFrame,
    QDialogButtonBox,
    QDialog,
    QButtonGroup,
    QGridLayout,
    QVBoxLayout,
    QComboBox as ComboBox,
)

BLUE = "#007AFF"
RED = "#E33336"
GREEN = "#1DA863"
GRAY = "#697387"
PRIORITY = {"high": "#FF3B30", "medium": "#F58B00", "low": "#1AA673"}
STYLES = """
QDialog, QMessageBox { background: #F2F2F7; }
QDialog#sheet { background: transparent; }
QPushButton#closeWindow { background:#E4E5EC; min-height:32px; min-width:32px; padding:0; border:0; border-radius:16px; }
QPushButton#closeWindow:hover {background:#D7D9E2;}
QPushButton#closeWindow:pressed {background:#CACDD8;}
QLabel { color: #1C1C1E; background: transparent; }
QLabel#dialogTitle { font-size: 26px; font-weight: 700; color: #141416; }
QLabel#mutedText { color: #71717B; font-size: 13px; }
QLabel#statusChip { color: #0869C9; font-weight: 600; }
QLabel#section { color: #171B27; font-size: 18px; font-weight: 600; }
QFrame#paper, QListWidget, QTreeWidget { background: white; border: 1px solid #FFFFFF; border-radius: 23px; }
QPushButton { background: #007AFF; color: white; border-radius: 19px; padding: 0 17px;
    min-height: 36px; border: 1px solid transparent; font-weight: 600; }
QPushButton:hover { background: #086AD5; }
QPushButton:pressed { background: #0058BC; }
QPushButton:focus { border-color: rgba(0,122,255,66); }
QPushButton#secondaryButton { background: #E7F2FF; color: #006BD6; }
QPushButton#secondaryButton:hover { background: #D2E7FF; }
QPushButton#dangerButton { background: #FFF0F2; color: #D4283C; }
QPushButton#dangerButton:hover { background: #FFDCE0; }
QPushButton#quiet { background: transparent; color: #0872DB; padding: 0 7px; }
QPushButton#quiet:focus { border-color:transparent; color:#0057C4; }
QPushButton#quiet:hover { background: #E7F0FF; }
QPushButton#star { color: #697387; background: #F2F2F7; padding: 0 10px; }
QPushButton#star:checked { background: #FFF1CF; color: #9D5E00; }
QFrame#group {background:white; border:0; border-radius:22px;}
QFrame#group QComboBox, QFrame#group QDateEdit { background:transparent; border:none; padding:5px; color:#53535C; }
QFrame#group QComboBox:hover, QFrame#group QDateEdit:hover { background:#F2F2F7; }
QFrame#group QComboBox:focus, QFrame#group QDateEdit:focus { color:#007AFF; }
QFrame#divider {background:#E9E9EF; border:none; }
QPushButton#key { background: #F2F2F7; color: #0071E3; min-height: 30px; border-radius: 15px; }
QPushButton#key:focus { background: #E2EFFF; }
QPushButton:disabled, QPushButton#dangerButton:disabled, QPushButton#secondaryButton:disabled {
    color: #9AA3B5; background: #E9EBF2; }
QLineEdit, QTextEdit, QComboBox, QDateEdit { background: white; color: #1C1C1E; border: 1px solid transparent;
    border-radius: 14px; padding: 9px 13px; min-height: 22px; selection-background-color: #C7E2FF;
    selection-color: #132A4A; }
QLineEdit#capture { border-radius:23px; font-size: 18px; min-height: 37px; font-weight: 600; }
QLineEdit#search { background: #E6E6ED; border: 1px solid transparent; border-radius: 21px; }
QLineEdit:focus, QLineEdit#search:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus { border-color: #ACD5FF; }

QComboBox::drop-down, QDateEdit::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: white; color: #1C2231; selection-background-color: #DDEBFF;
    selection-color: #1769C3; outline: 0; }
QListWidget, QTreeWidget { padding: 5px; outline: none; selection-color: #0865CC; }
QListWidget::item, QTreeWidget::item { padding: 6px 10px; border-radius: 16px; border: none; }
QListWidget::item:hover, QTreeWidget::item:hover { background: #F4F7FD; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #E5F0FF; color: #075CBF; }
QSlider::groove:horizontal { height: 6px; border-radius: 3px; background: #D9DDE8; }
QSlider::sub-page:horizontal { background: #0780FF; border-radius: 3px; }
QSlider::handle:horizontal { width: 21px; margin: -8px 0; border-radius: 11px; background: white;
    border: 1px solid #C2C9D6; }
QSlider:horizontal { min-height: 24px; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 5px 1px; }
QScrollBar::handle:vertical { background: #C1C8D5; min-height: 26px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QMenu { background: white; color: #172033; padding: 6px; border: 1px solid #DBDFEA; }
QMenu::item { padding: 7px 24px 7px 30px; border-radius: 6px; }
QMenu::item:selected { background: #E6F2FF; color: #0066D0; }
QMenu::separator { background: #EBEDF3; height: 1px; margin: 5px; }
QToolTip { background: #202435; color: white; padding: 5px; border: 0; }
"""


def install_style(app):
    app.setStyle("Fusion")
    palette = app.style().standardPalette()
    palette.setColor(QPalette.Window, QColor("#F2F2F7"))
    palette.setColor(QPalette.PlaceholderText, QColor("#818A9C"))
    palette.setColor(QPalette.Highlight, QColor(BLUE))
    app.setPalette(palette)
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(14)
    app.setFont(font)
    app.setStyleSheet(STYLES)
    app.setWindowIcon(icon("app"))


def icon(name, color=BLUE):
    pm = QPixmap(96, 96)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(4, 4)
    p.setPen(QPen(QColor(color), 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    def line(x, y, xx, yy):
        p.drawLine(QPointF(x, y), QPointF(xx, yy))

    if name in ("app", "list"):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(0, 0, 24, 24), 6, 6)
        p.setPen(QPen(QColor("white"), 2, Qt.SolidLine, Qt.RoundCap))
        for y in (7, 12, 17):
            line(11, y, 18, y)
        line(4, 7, 5.5, 8.5)
        line(5.5, 8.5, 8, 5.5)
        for y in (12, 17):
            p.drawPoint(QPointF(6, y))
    elif name == "close":
        line(6, 6, 18, 18)
        line(18, 6, 6, 18)
    elif name == "ring":
        p.drawEllipse(QRectF(3, 3, 18, 18))
    elif name == "trash":
        line(3, 6, 21, 6)
        line(9, 3, 15, 3)
        line(6, 6, 7, 21)
        line(18, 6, 17, 21)
        line(7, 21, 17, 21)
        line(10, 10, 10, 17)
        line(14, 10, 14, 17)
    elif name == "flag":
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(5, 4, 14, 10), 1, 1)
        line(5, 4, 5, 21)
    elif name == "priority":
        for x, height in [(5, 5), (12, 10), (19, 15)]:
            line(x, 19, x, 19 - height)
    elif name == "star":
        from math import sin, cos, pi
        from PySide6.QtGui import QPolygonF

        p.setBrush(QColor(color))
        p.setPen(QPen(QColor(color), 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(12 + sin(i * pi / 5) * r, 12 - cos(i * pi / 5) * r)
                    for i, r in enumerate([9.8, 5.2] * 5)
                ]
            )
        )
    elif name == "inbox":
        for y in (5, 12, 19):
            line(4, y, 5, y)
            line(10, y, 20, y)
    elif name == "search":
        p.drawEllipse(QRectF(3, 3, 13, 13))
        line(14, 14, 21, 21)
    elif name == "plus":
        line(5, 12, 19, 12)
        line(12, 5, 12, 19)
    elif name == "check":
        line(4, 12, 10, 18)
        line(10, 18, 20, 6)
    elif name == "calendar":
        p.drawRoundedRect(QRectF(3, 5, 18, 16), 3, 3)
        line(3, 10, 21, 10)
        for x in (8, 16):
            line(x, 3, x, 7)
        line(8, 15, 12, 15)
    elif name == "folder":
        p.drawRoundedRect(QRectF(2, 7, 20, 13), 3, 3)
        line(3, 8, 3, 4)
        line(3, 4, 10, 4)
        line(10, 4, 13, 7)
    elif name == "copy":
        p.drawRoundedRect(QRectF(8, 8, 13, 13), 2, 2)
        line(4, 15, 4, 4)
        line(4, 4, 15, 4)
    elif name == "tune":
        for y, x in [(5, 15), (12, 8), (19, 13)]:
            line(3, y, x - 3, y)
            p.drawEllipse(QPointF(x, y), 2.5, 2.5)
            line(x + 3, y, 21, y)
    p.end()
    return QIcon(pm)


def label(text, role="mutedText"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(role)
    return widget


def button(text, callback=None, role="secondaryButton", art=None):
    result = QPushButton(text)
    result.setAutoDefault(False)
    result.setObjectName(role)
    if callback:
        result.clicked.connect(callback)
    if art:
        result.setIcon(icon(art, BLUE if role else "white"))
        result.setIconSize(QSize(17, 17))
    return result


def draw_sheet(painter, rect, color, radius=32):
    """A soft continuous surface; keep all four corners fully transparent."""
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    bounds = QRectF(rect).adjusted(5, 4, -5, -7)
    for blur in range(5, 0, -1):
        shade = QColor(30, 34, 61, round((6 - blur) * 1.45 * color.alphaF()))
        painter.setBrush(shade)
        painter.drawRoundedRect(
            bounds.adjusted(-blur, 2 - blur, blur, blur + 2),
            radius + blur,
            radius + blur,
        )
    painter.setBrush(color)
    painter.drawRoundedRect(bounds, radius, radius)


class SheetDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sheet")
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)

    def paintEvent(self, event):
        p = QPainter(self)
        draw_sheet(p, self.rect(), QColor("#F2F2F7"))
        p.end()

    def _edges(self, pos):
        x, y = pos.x(), pos.y()
        horizontal = (
            Qt.LeftEdge
            if x < 12
            else Qt.RightEdge
            if x >= self.width() - 12
            else Qt.Edge(0)
        )
        vertical = (
            Qt.TopEdge
            if y < 11
            else Qt.BottomEdge
            if y >= self.height() - 13
            else Qt.Edge(0)
        )
        return horizontal | vertical

    def mouseMoveEvent(self, event):
        edge = self._edges(event.position())
        if edge in (Qt.TopEdge | Qt.LeftEdge, Qt.BottomEdge | Qt.RightEdge):
            self.setCursor(Qt.SizeFDiagCursor)
        elif edge in (Qt.TopEdge | Qt.RightEdge, Qt.BottomEdge | Qt.LeftEdge):
            self.setCursor(Qt.SizeBDiagCursor)
        elif edge & (Qt.LeftEdge | Qt.RightEdge):
            self.setCursor(Qt.SizeHorCursor)
        elif edge:
            self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.windowHandle():
            edge = self._edges(event.position())
            if edge and self.windowHandle().startSystemResize(edge):
                return
            if event.position().y() < 68 and self.windowHandle().startSystemMove():
                return
        super().mousePressEvent(event)


def header(layout, title, art="list", color=BLUE):
    layout.setContentsMargins(27, 21, 27, 25)
    layout.setSpacing(16)
    bar = QHBoxLayout()
    bar.setSpacing(10)
    glyph = QLabel()
    glyph.setPixmap(
        badge("inbox" if art == "list" else art, color, 34, round_icon=True)
    )
    bar.addWidget(glyph)
    bar.addWidget(label(title, "dialogTitle"))
    bar.addStretch()
    line = QHBoxLayout()
    line.setSpacing(14)
    line.addLayout(bar, 1)
    close = button("", layout.parentWidget().reject, "closeWindow")
    close.setFixedSize(32, 32)
    close.setAccessibleName("关闭窗口")
    close.setToolTip("关闭 · Esc")
    close.setIcon(icon("close", "#686974"))
    close.setIconSize(QSize(20, 20))
    line.addWidget(close)
    layout.addLayout(line)
    return bar


def card():
    pane = QFrame()
    pane.setObjectName("paper")
    body = QVBoxLayout(pane)
    body.setContentsMargins(18, 16, 18, 16)
    body.setSpacing(12)
    return pane, body


def badge(art, color, size=28, *, round_icon=False):
    pm = QPixmap(size * 3, size * 3)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    radius = pm.width() * (0.5 if round_icon else 0.27)
    p.drawRoundedRect(QRectF(pm.rect()), radius, radius)
    side = round(size * 1.95)
    margin = (pm.width() - side) // 2
    p.drawPixmap(margin, margin, icon(art, "#FFFFFF").pixmap(side, side))
    p.end()
    pm.setDevicePixelRatio(3)
    return pm


class SmartLists(QWidget):
    OPTIONS = [
        ("all", "全部", "inbox", "#007AFF"),
        ("open", "待办", "ring", "#5856D6"),
        ("today", "今天", "calendar", "#FF3B30"),
        ("star", "星标", "star", "#FA9500"),
        ("done", "已完成", "check", "#25B96A"),
        ("trash", "回收站", "trash", "#767680"),
    ]

    def __init__(self, callback):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        self.group = QButtonGroup(self)
        self.controls = {}
        self.totals = {}
        for i, (key, text, art, color) in enumerate(self.OPTIONS):
            choice = button("", lambda _, k=key: callback(k), "tile")
            choice.setAccessibleName(text)
            choice.setCheckable(True)
            choice.setFixedHeight(44)
            choice.setStyleSheet(f"""
            QPushButton#tile {{background:white; border:0; padding:0; min-height:44px; max-height:44px; border-radius:22px;}}
            QPushButton#tile:hover {{background:#E6ECF5;}}
            QPushButton#tile:checked {{background:{color};}}
            """)
            box = QHBoxLayout(choice)
            box.setContentsMargins(9, 0, 13, 0)
            box.setSpacing(6)
            symbol = QLabel()
            symbol.setFixedSize(23, 23)
            symbol.setAlignment(Qt.AlignCenter)
            number = label("", "number")
            caption = label(text, "tileTitle")
            box.addWidget(symbol)
            box.addWidget(caption)
            box.addStretch()
            box.addWidget(number)
            for part in (symbol, number, caption):
                part.setAttribute(Qt.WA_TransparentForMouseEvents)

            def paint(on, n=number, c=caption, glyph=symbol, tint=color, name=art):
                n.setStyleSheet(
                    "font-size:15px;font-weight:700;color:"
                    + ("white" if on else "#161618")
                )
                c.setStyleSheet(
                    "font-size:13px;font-weight:600;color:"
                    + ("white" if on else "#686873")
                )
                glyph.setPixmap(
                    icon(name, "white").pixmap(23, 23)
                    if on
                    else badge(name, tint, 23, round_icon=True)
                )

            paint(False)
            choice.toggled.connect(paint)
            grid.addWidget(choice, i // 3, i % 3)
            self.group.addButton(choice)
            self.controls[key] = choice
            self.totals[key] = number
        self.controls["all"].setChecked(True)


class Group(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("group")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(14, 4, 12, 4)
        self.box.setSpacing(0)

    def add(self, art, color, caption, widget):
        if self.box.count():
            rule = QFrame()
            rule.setFixedHeight(1)
            rule.setObjectName("divider")
            inset = QHBoxLayout()
            inset.addSpacing(38)
            inset.addWidget(rule)
            self.box.addLayout(inset)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.setContentsMargins(0, 4, 0, 4)
        marker = QLabel()
        marker.setPixmap(badge(art, color, round_icon=True))
        row.addWidget(marker)
        title = label(caption, "fieldTitle")
        title.setMinimumWidth(62)
        row.addWidget(title)
        row.addWidget(widget, 1)
        self.box.addLayout(row)


def footer(dialog):
    buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Save).setText("保存")
    cancel = buttons.button(QDialogButtonBox.Cancel)
    cancel.setText("取消")
    cancel.setObjectName("secondaryButton")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


def due_label(due):
    if not due:
        return ""
    days = (date.fromisoformat(due) - date.today()).days
    if days < 0:
        return f"逾期 {-days} 天"
    if days <= 1:
        return ("今天", "明天")[days]
    return due[5:].replace("-", "/") if due.startswith(str(date.today().year)) else due


class Chevron:
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(GRAY), 1.6, Qt.SolidLine, Qt.RoundCap))
        x, y = self.width() - 16, self.height() // 2
        p.drawLine(x - 4, y - 2, x, y + 2)
        p.drawLine(x, y + 2, x + 4, y - 2)
        p.end()


class QDateEdit(Chevron, DateEdit):
    pass


class QComboBox(Chevron, ComboBox):
    pass


class Schedule(QWidget):
    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.choice = QComboBox()
        self.choice.addItems(["无截止日", "今天", "明天", "指定日期"])
        self.choice.setAccessibleName("截止日期")
        self.custom = QDateEdit(QDate.currentDate())
        self.custom.setMinimumDate(QDate(1, 1, 1))
        self.custom.setDisplayFormat("yyyy-MM-dd")
        self.custom.setCalendarPopup(True)
        self.custom.hide()
        self.choice.currentIndexChanged.connect(
            lambda index: self.custom.setVisible(index == 3)
        )
        self.star = button("☆  星标", role="star")
        self.star.setCheckable(True)
        self.star.toggled.connect(
            lambda on: self.star.setText("★  星标" if on else "☆  星标")
        )
        row.addWidget(self.choice, 1)
        row.addWidget(self.custom, 1)
        row.addWidget(self.star)

    def load(self, memo):
        self.star.setChecked(memo.starred)
        self.custom.setDate(
            QDate.fromString(memo.due_date, "yyyy-MM-dd")
            if memo.due_date
            else QDate.currentDate()
        )
        self.choice.setCurrentIndex(3 if memo.due_date else 0)

    def values(self):
        index = self.choice.currentIndex()
        due = None
        if index == 3:
            due = self.custom.date().toString("yyyy-MM-dd")
        elif index:
            due = (date.today() + timedelta(days=index - 1)).isoformat()
        return {"due_date": due, "starred": self.star.isChecked()}

from datetime import date

from PySide6.QtCore import Qt, Signal, QSize, QEvent, QSignalBlocker
from PySide6.QtGui import (
    QPainterPath,
    QKeySequence,
    QShortcut,
    QColor,
    QIcon,
    QPixmap,
    QPainter,
)
from PySide6.QtWidgets import (
    QApplication,
    QSizePolicy,
    QColorDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QStackedWidget,
    QButtonGroup,
    QScrollArea,
)
from .hotkeys import (
    DEFAULT_HOTKEYS,
    HOTKEY_LABELS,
    HotkeyCaptureButton,
    merge_hotkeys,
    validate_hotkeys,
)
from .design import (
    SheetDialog,
    QComboBox,
    BLUE,
    GRAY,
    GREEN,
    PRIORITY,
    RED,
    Schedule,
    button,
    card,
    due_label,
    footer,
    header,
    icon,
    label,
    Group,
    SmartLists,
    badge,
)

THEMES = {
    "奶油纸": ("#FFF8E7", "#263238", "#C98204"),
    "石墨夜": ("#202124", "#F8F9FA", "#8AB4F8"),
    "鼠尾草": ("#EEF5EC", "#253228", "#368464"),
    "雾蓝": ("#EFF6FC", "#243447", "#3779D8"),
    "瓷白": ("#FCFCFF", "#1C1D24", "#0879EE"),
    "晚樱": ("#FFF0F3", "#421F2F", "#D14973"),
    "暮紫": ("#F3EFFF", "#2D2548", "#795BD1"),
    "深海": ("#14243D", "#F3F7FF", "#72D2FF"),
}
PRIORITIES = (("低", "low"), ("中", "medium"), ("高", "high"))
PRIORITY_LABELS = {key: text for text, key in PRIORITIES}


def swatch(color):
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor("#20000000"))
    p.setBrush(QColor(color))
    p.drawEllipse(4, 4, 40, 40)
    p.end()
    return QIcon(pm)


def fill_priority_combo(combo, current="medium"):
    combo.clear()
    for text, key in PRIORITIES:
        combo.addItem(swatch(PRIORITY[key]), text + "优先级", key)
    combo.setCurrentIndex(combo.findData(current))


def task_details(dialog, projects=()):
    dialog.project = QComboBox()
    dialog.project.addItems(projects)
    dialog.priority = QComboBox()
    fill_priority_combo(dialog.priority)
    dialog.project.setAccessibleName("所属项目")
    dialog.priority.setAccessibleName("优先级")
    dialog.project.setMinimumContentsLength(5)
    dialog.project.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    dialog.schedule = Schedule()
    details = Group()
    details.add("folder", BLUE, "项目", dialog.project)
    details.add("priority", "#FF9500", "优先级", dialog.priority)
    details.add("calendar", "#FF3B30", "截止日", dialog.schedule)
    return details


class AddDialog(SheetDialog):
    def __init__(self, projects, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建待办")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(490)
        root = QVBoxLayout(self)
        bar = header(root, "新建待办")
        bar.addWidget(button("新建项目", self._new_project, "quiet", "folder"))
        self.text = QLineEdit()
        self.text.setObjectName("capture")
        self.text.setPlaceholderText("想记下什么？")
        self.text.setClearButtonEnabled(True)
        root.addWidget(self.text)
        root.addWidget(task_details(self, projects))
        actions = QHBoxLayout()
        self.hint = label("按 Enter 保存")
        actions.addWidget(self.hint)
        actions.addStretch()
        actions.addWidget(button("取消", self.reject, "quiet"))
        self.create = button("添加", self.accept, "", "plus")
        self.create.setDefault(True)
        actions.addWidget(self.create)
        root.addLayout(actions)
        self.text.setFocus()

    def accept(self):
        if not self.text.text().strip() or not self.project.currentText().strip():
            self.hint.setText("请填写内容并选择项目")
            self.hint.setStyleSheet("color: #D4283C")
            self.text.setFocus()
            return
        super().accept()

    def _new_project(self):
        name, ok = QInputDialog.getText(self, "新建项目", "项目名称")
        if ok and name.strip():
            if self.project.findText(name.strip()) < 0:
                self.project.addItem(name.strip())
            self.project.setCurrentText(name.strip())
            self.text.setFocus()


class ProjectDialog(SheetDialog):
    def __init__(self, store, on_change, parent=None):
        super().__init__(parent)
        self.store, self.on_change = store, on_change
        self.setWindowTitle("项目管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(460, 470)
        layout = QVBoxLayout(self)
        bar = header(layout, "我的项目", "folder")
        bar.addWidget(button("新建项目", self.add, "", "plus"))
        self.list = QListWidget()
        self.list.setIconSize(QSize(28, 28))
        self.list.setSpacing(4)
        layout.addWidget(self.list)
        layout.addWidget(label("删除项目后，待办和周报都会移至「未分类」。"))
        actions = QHBoxLayout()
        self.rename_button = button("重命名", self.rename)
        self.delete_button = button("删除项目", self.delete, "dangerButton")
        actions.addWidget(self.rename_button)
        actions.addStretch()
        actions.addWidget(self.delete_button)
        layout.addLayout(actions)
        self.list.currentRowChanged.connect(self._state)
        self.reload()

    def _state(self):
        enabled = bool(self.selected() and self.selected() != "未分类")
        self.rename_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def reload(self):
        self.list.clear()
        for i, name in enumerate(self.store.projects()):
            tint = [BLUE, "#AF52DE", "#30B66B", "#FF9500", "#FF2D55"][i % 5]
            self.list.addItem(QListWidgetItem(QIcon(badge("folder", tint)), name))
        self.list.setCurrentRow(0)
        self._state()

    def selected(self):
        return self.list.currentItem().text() if self.list.currentItem() else None

    def _mutate(self, operation):
        try:
            operation()
            self.reload()
            self.on_change()
        except Exception as error:
            QMessageBox.critical(self, "项目操作失败", str(error))

    def add(self):
        name, ok = QInputDialog.getText(self, "新建项目", "项目名称")
        if ok and name.strip():
            self._mutate(lambda: self.store.add_project(name))

    def rename(self):
        old = self.selected()
        if old and old != "未分类":
            name, ok = QInputDialog.getText(self, "重命名项目", "新名称", text=old)
            if ok and name.strip():
                self._mutate(lambda: self.store.rename_project(old, name))

    def delete(self):
        name = self.selected()
        if (
            name
            and name != "未分类"
            and QMessageBox.question(
                self,
                "删除项目",
                "将该项目下的全部待办和周报移至未分类？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self._mutate(lambda: self.store.delete_project(name))


class ManageMemoRow(QWidget):
    def __init__(self, memo, parent=None):
        super().__init__(parent)
        self.memo = memo
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(4)
        meta = QHBoxLayout()
        color = GREEN if memo.resolved else PRIORITY[memo.priority]
        priority = (
            "✓  已完成" if memo.resolved else "●  " + PRIORITY_LABELS[memo.priority]
        )
        badge = label(priority)
        badge.setStyleSheet(f"color:{color};font-weight:600;")
        meta.addWidget(badge)
        self.heading = label(memo.project)
        self.heading.setMinimumWidth(0)
        self.heading.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        meta.addWidget(self.heading, 1)
        if memo.starred:
            star = label("★")
            star.setStyleSheet("color:#D88B05")
            meta.addWidget(star)
        if memo.due_date and not memo.resolved:
            due = label(due_label(memo.due_date))
            due.setStyleSheet(
                "color:" + (RED if memo.due_date < date.today().isoformat() else BLUE)
            )
            meta.addWidget(due)
        layout.addLayout(meta)
        self.body = label("", "body")
        self.body.setWordWrap(False)
        self.body.setStyleSheet("font-size:15px;font-weight:500")
        layout.addWidget(self.body)

    def set_available_width(self, width):
        space = width - 24
        self.setFixedWidth(width)
        self.heading.setText(
            self.heading.fontMetrics().elidedText(
                self.memo.project, Qt.ElideRight, max(45, space - 155)
            )
        )
        fm = self.body.fontMetrics()
        text = " ".join(self.memo.text.split())
        first = fm.elidedText(text, Qt.ElideRight, space)
        if first != text:
            length = max(1, len(first.rstrip("…")))
            first = (
                text[:length]
                + "\n"
                + fm.elidedText(text[length:], Qt.ElideRight, space)
            )
        self.body.setText(first)
        self.body.setFixedWidth(space)
        height = fm.height() + (fm.lineSpacing() if "\n" in first else 0)
        self.body.setFixedHeight(height)
        self.layout().invalidate()
        self.setFixedHeight(self.sizeHint().height())


class ManageDialog(SheetDialog):
    PAGE_SIZE = 60

    def __init__(self, store, on_change, parent=None, projects=None, weekly=None):
        super().__init__(parent)
        self.store, self.on_change = store, on_change
        self.projects = projects or store.projects
        self.weekly = weekly
        self.filter = "all"
        self.current = None
        self.drafts = {}
        self.page = 0
        self.setWindowTitle("待办管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(956, min(714, self.screen().availableGeometry().height() - 64))
        root = QVBoxLayout(self)
        bar = header(root, "我的待办")
        self.count = label("")
        bar.insertWidget(2, self.count)
        bar.addWidget(button("刷新", self.reload, "quiet"))
        bar.addWidget(button("新建待办", self._new, "", "plus"))
        split = QHBoxLayout()
        split.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("搜索项目或待办    Ctrl + F")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search", GRAY), QLineEdit.LeadingPosition)
        left.addWidget(self.search)
        self.tabs = SmartLists(self.set_filter)
        left.addWidget(self.tabs)
        self.list = QListWidget()
        self.list.setObjectName("memoList")
        self.list.setStyleSheet("QListWidget#memoList::item { padding: 0; margin: 0; }")
        self.list.setMinimumWidth(330)
        self.list.viewport().installEventFilter(self)
        self.list.setSpacing(2)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._load_selected)
        left.addWidget(self.list, 1)
        self.pager = QWidget()
        nav = QHBoxLayout(self.pager)
        nav.setContentsMargins(0, 0, 0, 0)
        self.back = button("上一页", lambda: self._render(page=self.page - 1), "quiet")
        self.next = button("下一页", lambda: self._render(page=self.page + 1), "quiet")
        self.page_label = label("")
        nav.addWidget(self.back)
        nav.addStretch()
        nav.addWidget(self.page_label)
        nav.addStretch()
        nav.addWidget(self.next)
        left.addWidget(self.pager)
        split.addLayout(left, 4)
        self.stack = QStackedWidget()
        pane = QWidget()
        editor = QVBoxLayout(pane)
        editor.setContentsMargins(0, 0, 0, 0)
        editor.setSpacing(10)
        self.stack.addWidget(pane)
        top = QHBoxLayout()
        self.status = label("", "section")
        top.addWidget(self.status)
        top.addStretch()
        self.discard = button("撤销编辑", self._revert, "quiet")
        top.addWidget(self.discard)
        self.copy_button = button("复制内容", self._copy, "quiet", "copy")
        top.addWidget(self.copy_button)
        editor.addLayout(top)
        details = task_details(self)
        self.text = QTextEdit()
        self.text.setAcceptRichText(False)
        self.text.setPlaceholderText("输入待办内容")
        self.text.setMinimumHeight(88)
        self.text.setStyleSheet(
            "QTextEdit {font-size:18px; padding:17px; border-radius:19px;}"
        )
        editor.addWidget(self.text, 1)
        editor.addWidget(details)
        info = QHBoxLayout()
        self.note = label("")
        info.addWidget(self.note, 1)
        self.report_button = button("记入周报", self._report, "quiet", "calendar")
        info.addWidget(self.report_button)
        editor.addLayout(info)
        actions = QHBoxLayout()
        self.delete_button = button("删除", self._delete, "dangerButton")
        self.delete_button.setIcon(icon("trash", RED))
        self.toggle_button = button(
            "标记完成", self._toggle, "secondaryButton", "check"
        )
        self.save_button = button("保存修改", self._save, "")
        actions.addWidget(self.delete_button)
        actions.addStretch()
        actions.addWidget(self.toggle_button)
        actions.addWidget(self.save_button)
        editor.addLayout(actions)
        self.empty, box = card()
        box.addStretch()
        emblem = QLabel()
        emblem.setPixmap(icon("list", "#8EBFFA").pixmap(56, 56))
        box.addWidget(emblem, 0, Qt.AlignCenter)
        self.empty_text = label("", "section")
        box.addWidget(self.empty_text, 0, Qt.AlignCenter)
        box.addWidget(
            button("新建待办", self._new, "secondaryButton", "plus"), 0, Qt.AlignCenter
        )
        box.addStretch()
        self.stack.addWidget(self.empty)
        split.addWidget(self.stack, 5)
        root.addLayout(split, 1)
        self.search.textChanged.connect(self._render)
        for keys, fn in [
            ("Ctrl+F", self.search.setFocus),
            ("Ctrl+N", self._new),
            ("Ctrl+S", self._save),
            ("F5", self.reload),
        ]:
            QShortcut(QKeySequence(keys), self, activated=fn)
        self.reload()

    def set_filter(self, key):
        self.page = 0
        self.filter = key
        self.tabs.controls[key].setChecked(True)
        self.reload()

    def reload(self, *_):
        try:
            items = self.store.ordered()
            trash = self.store.ordered(trash=True)
            self.items = trash if self.filter == "trash" else items
            active = [m for m in items if not m.resolved]
            today = date.today().isoformat()
            counts = {
                "all": len(items),
                "open": len(active),
                "today": sum(1 for m in active if m.due_date and m.due_date <= today),
                "star": sum(m.starred for m in active),
                "done": len(items) - len(active),
                "trash": len(trash),
            }
            for key, total in counts.items():
                self.tabs.totals[key].setText(str(total))
            self.names = self.projects()
        except Exception as error:
            QMessageBox.critical(self, "无法读取待办", str(error))
            return
        self._render(page=self.page)

    def _render(self, *_, page=0):
        selected = self._memo_id()
        query = self.search.text().strip().casefold()
        today = date.today().isoformat()

        def matches(m):
            if query not in (m.project + " " + m.text).casefold():
                return False
            if self.filter == "today":
                return not m.resolved and m.due_date and m.due_date <= today
            if self.filter == "star":
                return m.starred and not m.resolved
            if self.filter == "done":
                return m.resolved
            return not m.resolved or self.filter != "open"

        matches = list(filter(matches, self.items))
        pages = max(1, (len(matches) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page = max(0, min(page, pages - 1))
        self.pager.setVisible(pages > 1)
        self.back.setEnabled(self.page > 0)
        self.next.setEnabled(self.page + 1 < pages)
        self.page_label.setText(f"{self.page + 1} / {pages}")
        start = self.page * self.PAGE_SIZE
        with QSignalBlocker(self.list):
            self.list.clear()
            for memo in matches[start : start + self.PAGE_SIZE]:
                item = QListWidgetItem()
                item.setData(Qt.UserRole, memo.id)
                item.setData(Qt.AccessibleTextRole, memo.project + " " + memo.text)
                self.list.addItem(item)
                self.list.setItemWidget(item, ManageMemoRow(memo, self.list))
                if memo.id == selected:
                    self.list.setCurrentItem(item)
            if self.list.count() and self.list.currentRow() < 0:
                self.list.setCurrentRow(0)
        self.count.setText(
            f"{len(matches)} 项" + ("  ·  含逾期" if self.filter == "today" else "")
        )
        self.empty_text.setText(
            "没有匹配的待办"
            if query
            else {
                "today": "今天没有到期事项",
                "trash": "回收站是空的",
                "star": "还没有星标待办",
                "done": "还没有完成记录",
            }.get(self.filter, "没有待办，享受此刻")
        )
        self._resize_rows()
        self._load_selected(self.list.currentItem())

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and obj == self.list.viewport():
            self._resize_rows()
        return super().eventFilter(obj, event)

    def _resize_rows(self):
        width = max(220, self.list.viewport().width() - 18)
        for index in range(self.list.count()):
            item = self.list.item(index)
            row = self.list.itemWidget(item)
            if row is not None:
                row.set_available_width(width)
                item.setSizeHint(QSize(width, row.height()))

    def _memo_id(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _load_selected(self, current, previous=None):
        self._remember()
        self.current = self.list.itemWidget(current).memo if current else None
        self.stack.setCurrentIndex(0 if current else 1)
        if not current:
            return
        m = self.current
        if not m.deleted_at and m.id in self.drafts:
            self.current, m = self.drafts[m.id]
        trash = bool(m.deleted_at)
        self.project.clear()
        self.project.addItems(self.names)
        if self.project.findText(m.project) < 0:
            self.project.addItem(m.project)
        self.project.setCurrentText(m.project)
        self.priority.setCurrentIndex(self.priority.findData(m.priority))
        self.text.setPlainText(m.text)
        self.schedule.load(m)
        for w in (self.priority, self.project, self.schedule):
            w.setEnabled(not trash)
        self.text.setReadOnly(trash)
        self.discard.setVisible(not trash)
        self.save_button.setVisible(not trash)
        self.status.setText(
            "已删除" if trash else "已完成" if m.resolved else "待办详情"
        )
        self.toggle_button.setText(
            "还原" if trash else "恢复待办" if m.resolved else "标记完成"
        )
        self.delete_button.setText("永久删除" if trash else "删除")
        self.report_button.setVisible(
            not trash and m.resolved and self.weekly is not None
        )
        self.note.setText(
            "保留原完成状态"
            if trash
            else "未保存的草稿"
            if m.id in self.drafts
            else "Ctrl + S 保存修改"
        )

    def _revert(self):
        if self.current:
            self.drafts.pop(self.current.id, None)
            self.current = None
            self.reload()

    def _remember(self):
        from dataclasses import replace

        m = self.current
        if m is None or m.deleted_at:
            return
        draft = replace(m)
        draft.text = self.text.toPlainText()
        draft.project = self.project.currentText()
        draft.priority = self.priority.currentData()
        for key, value in self.schedule.values().items():
            setattr(draft, key, value)
        if m != draft:
            self.drafts[m.id] = (m, draft)
        else:
            self.drafts.pop(m.id, None)

    def reject(self):
        self._remember()
        if (
            self.drafts
            and QMessageBox.question(
                self,
                "放弃修改",
                f"有 {len(self.drafts)} 条待办尚未保存。要放弃修改并关闭吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        super().reject()

    def _report(self):
        from datetime import datetime
        from .weekly_ui import WeeklyAddDialog

        week = date.today()
        if self.current.resolved_at:
            try:
                week = (
                    datetime.fromisoformat(self.current.resolved_at).astimezone().date()
                )
            except (ValueError, TypeError):
                pass
        dialog = WeeklyAddDialog(self.names, week, self)
        dialog.project.setCurrentText(self.project.currentText())
        dialog.text.setText(self.text.toPlainText().replace("\n", " "))
        if dialog.exec():
            try:
                self.weekly.add(*dialog.values())
                self.note.setText("已记入周报")
            except Exception as error:
                QMessageBox.critical(self, "无法写入周报", str(error))

    def _copy(self):
        QApplication.clipboard().setText(self.text.toPlainText())
        self.note.setText("已复制到剪贴板")

    def _apply(self, fn, *, keep=False):
        try:
            fn()
        except Exception as error:
            QMessageBox.critical(self, "操作未完成", str(error))
            return False
        if self.current and not keep:
            self.drafts.pop(self.current.id, None)
            self.current = None
        self.reload()
        self.on_change()
        return True

    def _new(self):
        dialog = AddDialog(self.names, self)
        if self.current:
            dialog.project.setCurrentText(self.current.project)
        while dialog.exec():
            added = []
            if self._apply(
                lambda: added.append(
                    self.store.add(
                        dialog.project.currentText(),
                        dialog.text.text(),
                        dialog.priority.currentData(),
                        **dialog.schedule.values(),
                    )
                ),
                keep=True,
            ):
                self.search.clear()
                self.set_filter("all")
                page = (
                    next(
                        (
                            idx
                            for idx, item in enumerate(self.items)
                            if item.id == added[0].id
                        ),
                        0,
                    )
                    // self.PAGE_SIZE
                )
                if page:
                    self._render(page=page)
                for i in range(self.list.count()):
                    if self.list.item(i).data(Qt.UserRole) == added[0].id:
                        self.list.setCurrentRow(i)
                        break
                return

    def _save(self):
        if self.current and not self.current.deleted_at and self._apply(self._write):
            self.note.setText("已保存")

    def _write(self, resolved=None):
        return self.store.update(
            self.current.id,
            self.project.currentText(),
            self.text.toPlainText(),
            self.priority.currentData(),
            resolved=resolved,
            expected=self.current.updated_at,
            **self.schedule.values(),
        )

    def _toggle(self):
        if not self.current:
            return
        if self.current.deleted_at:
            self._apply(lambda: self.store.restore_deleted(self.current.id))
            return
        self._apply(lambda: self._write(not self.current.resolved))

    def _delete(self):
        if not self.current:
            return
        permanent = bool(self.current.deleted_at)
        if (
            QMessageBox.question(
                self,
                "永久删除" if permanent else "删除待办",
                "永久删除后无法恢复，确定继续？"
                if permanent
                else "将这条待办移至回收站？项目会保留。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            if permanent:
                self._apply(
                    lambda: self.store.restore_deleted(self.current.id, permanent=True)
                )
            else:
                self._apply(
                    lambda: self.store.delete(
                        self.current.id, expected=self.current.updated_at
                    )
                )


class PaperPreview(QWidget):
    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog
        self.setFixedHeight(100)

    def paintEvent(self, event):
        values = self.dialog.values()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#D6DFEE"))
        p.drawRoundedRect(self.rect(), 16, 16)
        p.setBrush(QColor("#9BACD1"))
        path = QPainterPath()
        path.addRoundedRect(self.rect().toRectF(), 16, 16)
        p.setClipPath(path)
        p.drawEllipse(self.width() - 135, -16, 170, 154)
        p.setOpacity(values["opacity"])
        width = 236 + int((self.width() - 250) * (values["overlay_width"] - 280) / 520)
        x = (self.width() - width) // 2
        y = 11 - int((values["overlay_min_height"] - 160) / 125)
        color = QColor(values["background"])
        color.setAlphaF(values["background_opacity"])
        p.setBrush(color)
        p.drawRoundedRect(x, y, width, self.height() - 2 * y, 25, 25)
        fg = QColor(values["foreground"])
        fg.setAlphaF(values["foreground_opacity"])
        p.setPen(fg)
        font = self.font()
        font.setPixelSize(16)
        font.setBold(True)
        p.setFont(font)
        p.drawText(x + 15, y + 21, "生活清单")
        font.setPixelSize(13)
        font.setBold(False)
        p.setFont(font)
        p.drawText(x + 22, y + 42, "○  给薄荷浇水")
        p.drawText(x + 22, y + 60 + values["memo_spacing"] // 2, "○  选一束周末的鲜花")
        p.end()


class SettingsDialog(SheetDialog):
    preview_changed = Signal(dict)

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("外观设置")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(520)
        root = QVBoxLayout(self)
        bar = header(root, "外观设置", "tune")
        bar.addWidget(label("实时预览 · 取消可还原"))
        pane, box = card()
        root.addWidget(pane)
        layout = QFormLayout()
        layout.setVerticalSpacing(10)
        layout.setHorizontalSpacing(22)
        layout.setLabelAlignment(Qt.AlignVCenter)
        box.addLayout(layout)
        self.theme = QComboBox()
        for name, (bg, fg, accent) in THEMES.items():
            self.theme.addItem(swatch(accent), name)
        self.theme.setCurrentText(config.theme if config.theme in THEMES else "奶油纸")
        self.opacity = self._slider(20, 100, round(config.opacity * 100))
        self.bg_opacity = self._slider(20, 100, round(config.background_opacity * 100))
        self.fg_opacity = self._slider(20, 100, round(config.foreground_opacity * 100))
        self.memo_spacing = self._slider(0, 16, config.memo_spacing)
        self.overlay_width = self._slider(280, 800, config.overlay_width)
        self.overlay_min_height = self._slider(160, 900, config.overlay_min_height)
        self.color = QPushButton(config.background)
        self.foreground = QPushButton(config.foreground)

        self.theme.setParent(self)
        self.theme.hide()
        palette = QHBoxLayout()
        palette.setSpacing(8)
        self.palette_group = QButtonGroup(self)
        for name, (bg, fg, accent) in THEMES.items():
            tile = button(
                "✓" if name == self.theme.currentText() else "", role="palette"
            )
            tile.setCheckable(True)
            tile.setToolTip(name)
            tile.setAccessibleName(name)
            tile.setFixedSize(34, 34)
            tile.setStyleSheet(f"""
                QPushButton#palette {{background:{bg}; color:{fg}; padding:0; min-height:32px;
                    font-size:15px; border:1px solid #D8D8DD; border-radius:16px;}}
                QPushButton#palette:checked {{border:2px solid {BLUE}; min-height:30px;}}
                QPushButton#palette:hover {{border:2px solid {accent}; min-height:30px;}}
            """)
            tile.toggled.connect(
                lambda checked, b=tile: b.setText("✓" if checked else "")
            )
            tile.clicked.connect(lambda _, n=name: self._select_theme(n))
            self.palette_group.addButton(tile)
            tile.setChecked(name == self.theme.currentText())
            palette.addWidget(tile)
        self.theme_name = label(self.theme.currentText(), "fieldTitle")
        layout.addRow(self.theme_name, palette)
        colors = QHBoxLayout()
        colors.setSpacing(8)
        for caption, control in (("纸张", self.color), ("文字", self.foreground)):
            control.setObjectName("secondaryButton")
            control.setIcon(swatch(control.text()))
            colors.addWidget(label(caption))
            colors.addWidget(control, 1)
        layout.addRow("自定义", colors)
        for caption, slider, unit in (
            ("整体不透明度", self.opacity, "%"),
            ("纸张不透明度", self.bg_opacity, "%"),
            ("文字不透明度", self.fg_opacity, "%"),
            ("条目间距", self.memo_spacing, " px"),
            ("便签宽度", self.overlay_width, " px"),
            ("最小高度", self.overlay_min_height, " px"),
        ):
            row = QHBoxLayout()
            row.setSpacing(8)
            value = label(str(slider.value()) + unit)
            value.setFixedWidth(58)
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            slider.setAccessibleName(caption)
            slider.valueChanged.connect(
                lambda v, widget=value, u=unit: widget.setText(str(v) + u)
            )
            row.addWidget(slider, 1)
            row.addWidget(value)
            layout.addRow(caption, row)
        self.theme.currentTextChanged.connect(self._apply_theme)
        self.color.clicked.connect(self._pick)
        self.foreground.clicked.connect(self._pick_foreground)
        for slider in (
            self.opacity,
            self.bg_opacity,
            self.fg_opacity,
            self.memo_spacing,
            self.overlay_width,
            self.overlay_min_height,
        ):
            slider.valueChanged.connect(self._emit_preview)

        self.preview = PaperPreview(self)
        root.insertWidget(1, self.preview)
        root.addWidget(footer(self))

    @staticmethod
    def _slider(minimum, maximum, value):
        slider = QSlider(Qt.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        return slider

    def values(self):
        return {
            "theme": self.theme.currentText(),
            "opacity": self.opacity.value() / 100,
            "background_opacity": self.bg_opacity.value() / 100,
            "foreground_opacity": self.fg_opacity.value() / 100,
            "background": self.color.text(),
            "foreground": self.foreground.text(),
            "memo_spacing": self.memo_spacing.value(),
            "overlay_width": self.overlay_width.value(),
            "overlay_min_height": self.overlay_min_height.value(),
        }

    def _emit_preview(self, *_):
        for control in (self.color, self.foreground):
            control.setIcon(swatch(control.text()))
        self.preview.update()
        self.preview_changed.emit(self.values())

    def _pick(self):
        color = QColorDialog.getColor(QColor(self.color.text()), self, "纸张颜色")
        if color.isValid():
            self.color.setText(color.name())
            self._emit_preview()

    def _pick_foreground(self):
        color = QColorDialog.getColor(QColor(self.foreground.text()), self, "文字颜色")
        if color.isValid():
            self.foreground.setText(color.name())
            self._emit_preview()

    def _select_theme(self, name):
        if self.theme.currentText() == name:
            self._apply_theme(name)
        else:
            self.theme.setCurrentText(name)

    def _apply_theme(self, name):
        self.theme_name.setText(name)
        background, foreground, _ = THEMES[name]
        self.color.setText(background)
        self.foreground.setText(foreground)
        self._emit_preview()


class HotkeyDialog(SheetDialog):
    DEFAULTS = DEFAULT_HOTKEYS

    def __init__(self, hotkeys, parent=None):
        super().__init__(parent)
        self.setWindowTitle("快捷键管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(500)
        root = QVBoxLayout(self)
        bar = header(root, "快捷键", "tune")
        bar.addWidget(button("恢复默认", self.reset_keys, "quiet"))
        root.addWidget(
            label("点击按键录入组合键，Esc 取消，Delete 或 Backspace 清空。")
        )
        layout = QFormLayout()
        layout.setVerticalSpacing(6)
        layout.setHorizontalSpacing(20)
        layout.setLabelAlignment(Qt.AlignVCenter)
        panel, box = card()
        box.addLayout(layout)
        scroll = QScrollArea()
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent}")
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        scroll.setMinimumHeight(300)
        root.addWidget(scroll)
        self.resize(530, 590)
        self.check_registration = None
        self.inputs = {}
        self.errors = {}
        values = merge_hotkeys(hotkeys)
        for name in DEFAULT_HOTKEYS:
            field = HotkeyCaptureButton(values[name])
            field.setObjectName("key")
            field.setAutoDefault(False)
            error = QLabel()
            error.setStyleSheet("color:#DC2626")
            error.hide()
            container = QWidget()
            cell = QVBoxLayout(container)
            cell.setContentsMargins(0, 0, 0, 0)
            cell.setSpacing(3)
            cell.addWidget(field)
            cell.addWidget(error)
            self.inputs[name] = field
            self.errors[name] = error
            field.capture_started.connect(
                lambda current=name: self._keep_only_capture(current)
            )
            layout.addRow(HOTKEY_LABELS[name], container)

        root.addWidget(footer(self))

    def values(self):
        return {name: field.shortcut() for name, field in self.inputs.items()}

    def reset_keys(self):
        for name, field in self.inputs.items():
            field.cancel_capture()
            field.set_shortcut(DEFAULT_HOTKEYS[name])
            self.errors[name].hide()

    def _keep_only_capture(self, current):
        for name, field in self.inputs.items():
            if name != current:
                field.cancel_capture()

    def show_errors(self, errors):
        for name, error in self.errors.items():
            error.setText(errors.get(name, ""))
            error.setVisible(name in errors)

    def accept(self):
        values = self.values()
        errors = validate_hotkeys(values)
        if not errors and self.check_registration:
            errors = self.check_registration(values)
        self.show_errors(errors)
        if errors:
            self.inputs[next(iter(errors))].setFocus()
        else:
            super().accept()

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .design import (
    SheetDialog,
    QComboBox,
    QDateEdit,
    button,
    card,
    header,
    icon,
    label,
    GREEN,
    BLUE,
    RED,
    Group,
)
from .weekly import WeeklyStore, monday_for, week_range_label, week_title


def to_qdate(value: date) -> QDate:
    return QDate(value.year, value.month, value.day)


def from_qdate(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


class WeeklyAddDialog(SheetDialog):
    def __init__(
        self,
        projects: list[str],
        initial_week: date | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("新增周报内容")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(500)
        root = QVBoxLayout(self)
        header(root, "新增周报内容", "calendar", GREEN)
        layout = Group()
        root.addWidget(layout)
        self.week = QDateEdit()
        self.week.setCalendarPopup(True)
        self.week.setDisplayFormat("yyyy-MM-dd")
        self.week.setDate(to_qdate(monday_for(initial_week or date.today())))
        self.week_label = QLabel()
        self.week_label.setObjectName("statusChip")
        self.project = QComboBox()
        self.project.addItems(projects)
        self.text = QLineEdit()
        self.text.setPlaceholderText("本周完成的具体内容")
        self.error = QLabel()
        self.error.setStyleSheet("color:#DC2626")
        self.error.hide()

        self.text.setObjectName("capture")
        root.insertWidget(1, self.text)
        layout.add("folder", BLUE, "项目", self.project)
        layout.add("calendar", RED, "所属周", self.week)
        root.addWidget(self.week_label)
        root.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("secondaryButton")
        cancel.setAutoDefault(False)
        self.create = QPushButton("创建")
        self.create.setDefault(True)
        cancel.clicked.connect(self.reject)
        self.create.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(self.create)
        root.addLayout(buttons)

        self.week.dateChanged.connect(self._update_week_label)
        self._update_week_label()
        self.text.setFocus()

    def values(self) -> tuple[str, str, date]:
        chosen = monday_for(from_qdate(self.week.date()))
        return (
            self.project.currentText().strip(),
            self.text.text().strip(),
            chosen,
        )

    def _update_week_label(self, *_):
        chosen = monday_for(from_qdate(self.week.date()))
        self.week_label.setText(f"{week_title(chosen)} · {week_range_label(chosen)}")

    def accept(self):
        project, text, _ = self.values()
        if not project or not text:
            self.error.setText("请选择项目并填写完成内容")
            self.error.show()
            return
        super().accept()


class WeeklyManagerDialog(SheetDialog):
    def __init__(
        self,
        store: WeeklyStore,
        project_provider,
        parent=None,
        today: date | None = None,
    ):
        super().__init__(parent)
        self.store = store
        self.project_provider = project_provider
        self.today = today or date.today()
        self.editing = None
        self.drafts = {}
        self.setWindowTitle("周报管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(896, 612)
        root = QVBoxLayout(self)
        bar = header(root, "每周回顾", "calendar", GREEN)
        self.copy_button = button("复制整周", self._copy, "quiet", "copy")
        bar.addWidget(self.copy_button)
        self.new_button = button("新增记录", self._new, "", "plus")
        bar.addWidget(self.new_button)
        self.data_error = QLabel()
        self.data_error.setStyleSheet(
            "color:#991B1B;background:#FEE2E2;border-radius:8px;padding:7px"
        )
        self.data_error.setWordWrap(True)
        self.data_error.setTextFormat(Qt.PlainText)
        self.data_error.hide()
        root.addWidget(self.data_error)

        panes = QHBoxLayout()
        self.weeks = QListWidget()
        panes.setSpacing(14)
        self.weeks.setMinimumWidth(212)
        self.weeks.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.weeks.setStyleSheet("QListWidget::item {padding:0; margin:0}")
        self.weeks.setSpacing(6)
        self.weeks.currentItemChanged.connect(self.reload_entries)
        panes.addWidget(self.weeks, 1)

        right = QVBoxLayout()
        right.setSpacing(10)
        pane, overview = card()
        right.addWidget(pane, 1)
        self.selected_week_label = QLabel()
        self.selected_week_label.setObjectName("section")
        overview.addWidget(self.selected_week_label)

        self.entries = QTreeWidget()
        self.entries.setHeaderHidden(True)
        self.entries.setStyleSheet(
            "QTreeWidget { border:0; padding:0; } QTreeWidget::item {border-radius:6px;} QTreeWidget::branch:selected {background:white;}"
        )
        self.entries.setIndentation(17)
        self.entries.setWordWrap(True)
        self.entries.setTextElideMode(Qt.ElideNone)
        self.empty = label("本周还没有记录，点击「新增记录」开始。")
        overview.addWidget(self.empty)
        self.entries.currentItemChanged.connect(self._load_selected)
        overview.addWidget(self.entries, 2)

        form = Group()
        self.editor_project = QComboBox()
        self.editor_week = QDateEdit()
        self.editor_week.setCalendarPopup(True)
        self.editor_week.setDisplayFormat("yyyy-MM-dd")
        self.editor_text = QTextEdit()
        self.editor_text.setMinimumHeight(82)
        self.editor_text.setMaximumHeight(112)
        self.editor_text.setAcceptRichText(False)
        self.editor_text.setPlaceholderText("选择上方记录后编辑")
        form.add("folder", BLUE, "项目", self.editor_project)
        form.add("calendar", RED, "所属周", self.editor_week)
        right.addWidget(form)
        right.addWidget(self.editor_text)

        actions = QHBoxLayout()
        self.save_button = QPushButton("保存修改")
        self.delete_button = QPushButton("删除")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.setIcon(icon("trash", RED))
        self.save_button.clicked.connect(self._save)
        self.delete_button.clicked.connect(self._delete)
        actions.addWidget(self.delete_button)
        actions.addStretch()
        actions.addWidget(self.save_button)
        right.addLayout(actions)
        panes.addLayout(right, 3)
        root.addLayout(panes)

        self.reload_weeks(select_week=monday_for(self.today))

    def selected_week(self) -> date:
        item = self.weeks.currentItem()
        if item is None:
            return monday_for(self.today)
        return date.fromisoformat(item.data(Qt.UserRole))

    def selected_entry_id(self) -> str | None:
        item = self.entries.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def reload_weeks(self, select_week: date | None = None):
        desired = monday_for(select_week or self.selected_week())
        self.weeks.blockSignals(True)
        self.weeks.clear()
        selected_item = None
        for week in self.store.weeks(today=self.today):
            item = QListWidgetItem(f"{week_title(week)}\n{week_range_label(week)}")
            line_height = self.weeks.fontMetrics().lineSpacing()
            item.setSizeHint(QSize(0, line_height * 2 + 24))
            item.setData(Qt.UserRole, week.isoformat())
            self.weeks.addItem(item)
            item.setData(Qt.AccessibleTextRole, item.text())
            item.setText("")
            row = QWidget()
            row.setAttribute(Qt.WA_TransparentForMouseEvents)
            column = QVBoxLayout(row)
            column.setContentsMargins(12, 6, 12, 6)
            column.setSpacing(2)
            title = week_title(week)
            if week == monday_for(self.today):
                title += "  ·  本周"
            column.addWidget(label(title, "statusChip"))
            column.addWidget(label(week_range_label(week)))
            self.weeks.setItemWidget(item, row)
            if week == desired:
                selected_item = item
        self.weeks.setCurrentItem(selected_item or self.weeks.item(0))
        self.weeks.blockSignals(False)
        self.reload_entries()

    def reload_entries(self, *_):
        week = self.selected_week()
        self.selected_week_label.setText(
            f"{week_title(week)} · {week_range_label(week)}"
        )
        entries = self.store.all()
        self.data_error.setText("；".join(self.store.load_errors))
        self.data_error.setVisible(bool(self.store.load_errors))

        groups = {}
        for entry in entries:
            if entry.week_start == week.isoformat():
                groups.setdefault(entry.project, []).append(entry)

        self.groups = groups
        self.copy_button.setEnabled(bool(groups))
        self.copy_button.setText("复制整周")
        self.empty.setVisible(not groups)
        self._remember()
        self.editing = None
        self._enable_editor(False)
        self.entries.clear()
        for project in sorted(groups, key=str.casefold):
            parent = QTreeWidgetItem([project])
            font = parent.font(0)
            font.setBold(True)
            parent.setFont(0, font)
            parent.setFlags(parent.flags() & ~Qt.ItemIsSelectable)
            self.entries.addTopLevelItem(parent)
            for entry in groups[project]:
                child = QTreeWidgetItem([entry.text])
                child.setIcon(0, icon("check", GREEN))
                child.setData(0, Qt.UserRole, entry.id)
                parent.addChild(child)
            parent.setExpanded(True)

        self.editor_project.clear()
        self.editor_project.addItems(self.project_provider())
        self.editor_week.setDate(to_qdate(week))
        self.editor_text.clear()

    def _copy(self):
        lines = [self.selected_week_label.text()]
        for project in sorted(self.groups, key=str.casefold):
            lines.extend(["", project])
            lines.extend("- " + e.text for e in self.groups[project])
        QApplication.clipboard().setText("\n".join(lines))
        self.copy_button.setText("已复制")

    def _enable_editor(self, enabled):
        for field in (
            self.editor_project,
            self.editor_week,
            self.editor_text,
            self.save_button,
            self.delete_button,
        ):
            field.setEnabled(enabled)

    def _remember(self):
        if self.editing:
            values = (
                self.editor_project.currentText(),
                self.editor_text.toPlainText(),
                self.editor_week.date(),
            )
            if values != self.original:
                self.drafts[self.editing] = (self.revision, values)
            else:
                self.drafts.pop(self.editing, None)

    def reject(self):
        self._remember()
        if (
            self.drafts
            and QMessageBox.question(
                self,
                "周报未保存",
                "放弃尚未保存的周报修改并关闭吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        super().reject()

    def _load_selected(self, current, previous=None):
        self._remember()
        self.editing = None
        self._enable_editor(False)
        if current is None:
            return
        entry_id = current.data(0, Qt.UserRole)
        if not entry_id:
            return
        try:
            entry = self.store.get(entry_id)
        except (KeyError, OSError) as error:
            self.data_error.setText(str(error))
            self.data_error.show()
            return
        self._enable_editor(True)
        self.revision = entry.updated_at
        self.editor_project.clear()
        projects = list(self.project_provider())
        if "未分类" not in projects:
            projects.append("未分类")
        self.editor_project.addItems(projects)
        target_project = entry.project if entry.project in projects else "未分类"
        self.editor_project.setCurrentText(target_project)
        self.editor_week.setDate(to_qdate(date.fromisoformat(entry.week_start)))
        self.editor_text.setPlainText(entry.text)
        self.editing = entry_id
        self.original = (target_project, entry.text, self.editor_week.date())
        if entry_id in self.drafts:
            self.revision, (project, text, week) = self.drafts[entry_id]
            self.editor_project.setCurrentText(project)
            self.editor_text.setPlainText(text)
            self.editor_week.setDate(week)

    def select_entry(self, entry_id: str):
        for parent_index in range(self.entries.topLevelItemCount()):
            parent = self.entries.topLevelItem(parent_index)
            for child_index in range(parent.childCount()):
                child = parent.child(child_index)
                if child.data(0, Qt.UserRole) == entry_id:
                    self.entries.setCurrentItem(child)
                    return

    def _new(self):
        dialog = WeeklyAddDialog(self.project_provider(), self.selected_week(), self)
        if dialog.exec():
            try:
                project, text, week = dialog.values()
                entry = self.store.add(project, text, week)
                self.reload_weeks(select_week=week)
                self.select_entry(entry.id)
            except Exception as error:
                QMessageBox.critical(self, "新增失败", str(error))

    def _save(self):
        entry_id = self.selected_entry_id()
        text = self.editor_text.toPlainText().strip()
        if not entry_id or not text:
            return
        try:
            entry = self.store.update(
                entry_id,
                self.editor_project.currentText(),
                text,
                from_qdate(self.editor_week.date()),
                expected=self.revision,
            )
            self.editing = None
            self.drafts.pop(entry_id, None)
            target_week = date.fromisoformat(entry.week_start)
            self.reload_weeks(select_week=target_week)
            self.select_entry(entry.id)
        except Exception as error:
            QMessageBox.critical(self, "保存失败", str(error))

    def _delete(self):
        entry_id = self.selected_entry_id()
        if (
            entry_id
            and QMessageBox.question(
                self,
                "删除周报内容",
                "确定删除当前完成内容吗？",
            )
            == QMessageBox.Yes
        ):
            week = self.selected_week()
            try:
                self.store.delete(entry_id, expected=self.revision)
                self.editing = None
                self.drafts.pop(entry_id, None)
                self.reload_weeks(select_week=week)
            except Exception as error:
                QMessageBox.critical(self, "删除失败", str(error))

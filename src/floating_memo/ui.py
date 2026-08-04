from PySide6.QtCore import Qt, Signal
from .hotkeys import (
    DEFAULT_HOTKEYS,
    HOTKEY_LABELS,
    HotkeyCaptureButton,
    merge_hotkeys,
    validate_hotkeys,
)
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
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
)

THEMES = {
    "奶油纸": ("#FFF8E7", "#263238", "#D39E00"),
    "石墨夜": ("#202124", "#F8F9FA", "#8AB4F8"),
    "鼠尾草": ("#EEF5EC", "#253228", "#4F7D5A"),
    "雾蓝": ("#EFF6FC", "#243447", "#4F7CAC"),
}

PRIORITIES = (("低", "low"), ("中", "medium"), ("高", "high"))
PRIORITY_LABELS = dict((value, label) for label, value in PRIORITIES)


def fill_priority_combo(combo, current="medium"):
    combo.clear()
    for label, value in PRIORITIES:
        combo.addItem(label, value)
    combo.setCurrentIndex(combo.findData(current))


class AddDialog(QDialog):
    def __init__(self, projects, parent=None):
        super().__init__(parent); self.setWindowTitle("添加备忘")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True); self.setMinimumWidth(460); layout = QFormLayout(self)
        heading=QLabel("新建备忘"); heading.setObjectName("dialogTitle"); layout.addRow(heading)
        subtitle=QLabel("选择项目和优先级，然后写下需要解决的事项。"); subtitle.setObjectName("mutedText"); layout.addRow(subtitle)
        self.project = QComboBox(); self.project.addItems(projects); self.priority = QComboBox(); fill_priority_combo(self.priority); self.text = QLineEdit()
        new_project = QPushButton("新建项目"); new_project.setAutoDefault(False); new_project.clicked.connect(self._new_project)
        self.text.setPlaceholderText("待解决事项"); layout.addRow("项目", self.project); layout.addRow("", new_project); layout.addRow("优先级", self.priority); layout.addRow("内容", self.text)
        self.create = QPushButton("创建"); self.create.setDefault(True); close = QPushButton("关闭"); close.setAutoDefault(False); self.create.clicked.connect(self.accept); close.clicked.connect(self.reject); layout.addRow(self.create); layout.addRow(close)
    def _new_project(self):
        name, ok = QInputDialog.getText(self, "新建项目", "项目名称")
        if ok and name.strip(): self.project.addItem(name.strip()); self.project.setCurrentText(name.strip())

class ProjectDialog(QDialog):
    def __init__(self, store, on_change, parent=None):
        super().__init__(parent); self.store, self.on_change = store, on_change; self.setWindowTitle("项目管理"); self.setWindowFlag(Qt.WindowStaysOnTopHint, True); self.resize(360, 330)
        layout=QVBoxLayout(self)
        heading=QLabel("项目管理"); heading.setObjectName("dialogTitle"); layout.addWidget(heading)
        subtitle=QLabel("项目独立保存；删除项目时，其备忘和周报会迁移到“未分类”。"); subtitle.setObjectName("mutedText"); layout.addWidget(subtitle)
        self.list=QListWidget(); layout.addWidget(self.list)
        for text, fn in [("新建项目",self.add), ("重命名",self.rename), ("删除并迁移至未分类",self.delete)]:
            button=QPushButton(text); button.clicked.connect(fn); layout.addWidget(button)
        self.reload()
    def reload(self): self.list.clear(); self.list.addItems(self.store.projects())
    def selected(self): return self.list.currentItem().text() if self.list.currentItem() else None
    def _mutate(self, operation):
        try:
            operation()
            self.reload()
            self.on_change()
        except Exception as error:
            QMessageBox.critical(self, "项目操作失败", str(error))
    def add(self):
        name,ok=QInputDialog.getText(self,"新建项目","项目名称")
        if ok and name.strip():
            self._mutate(lambda: self.store.add_project(name))
    def rename(self):
        old=self.selected()
        if old:
            name,ok=QInputDialog.getText(self,"重命名项目","新名称",text=old)
            if ok and name.strip():
                self._mutate(lambda: self.store.rename_project(old,name))
    def delete(self):
        name=self.selected()
        if name and name != "未分类" and QMessageBox.question(self,"删除项目",f"将 {name} 的备忘迁移到未分类？") == QMessageBox.Yes:
            self._mutate(lambda: self.store.delete_project(name))

class ManageMemoRow(QWidget):
    def __init__(self, memo, parent=None):
        super().__init__(parent)
        self.memo = memo
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        self.heading = QLabel()
        self.heading.setStyleSheet(
            "font-weight: 600; background: transparent; border: none;"
        )
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setStyleSheet(
            "color: #475569; background: transparent; border: none;"
        )
        layout.addWidget(self.heading)
        layout.addWidget(self.body)
        self.set_memo(memo)

    def set_memo(self, memo):
        self.memo = memo
        state = "✓" if memo.resolved else "●"
        self.heading.setText(
            f"{state}  [{PRIORITY_LABELS[memo.priority]}] {memo.project}"
        )
        self.body.setText(memo.text)

    def set_available_width(self, width):
        content_width = max(120, width - 16)
        self.setFixedWidth(width)
        self.body.setFixedWidth(content_width)
        body_rect = self.body.fontMetrics().boundingRect(
            0,
            0,
            content_width,
            10000,
            Qt.TextWordWrap,
            self.memo.text,
        )
        self.body.setFixedHeight(
            max(self.body.fontMetrics().height(), body_rect.height())
        )
        self.adjustSize()


class ManageDialog(QDialog):
    def __init__(self, store, on_change, parent=None):
        super().__init__(parent)
        self.store, self.on_change = store, on_change
        self.setWindowTitle("管理备忘")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(820, 520)

        root = QVBoxLayout(self)
        heading = QLabel("备忘管理")
        heading.setObjectName("dialogTitle")
        subtitle = QLabel("选择一条备忘后，可修改内容、移动项目或切换完成状态。")
        subtitle.setObjectName("mutedText")
        root.addWidget(heading)
        root.addWidget(subtitle)

        content = QHBoxLayout()
        self.list = QListWidget()
        self.list.setObjectName("memoList")
        self.list.setStyleSheet(
            "QListWidget#memoList::item { padding: 0; margin: 0; }"
        )
        self.list.setMinimumWidth(310)
        self.list.currentItemChanged.connect(self._load_selected)
        content.addWidget(self.list, 2)

        editor = QVBoxLayout()
        form = QFormLayout()
        self.project = QComboBox()
        self.priority = QComboBox()
        fill_priority_combo(self.priority)
        self.text = QTextEdit()
        self.text.setPlaceholderText("输入备忘内容")
        self.text.setMinimumHeight(180)
        self.status = QLabel("请选择左侧备忘")
        self.status.setObjectName("statusChip")
        form.addRow("所属项目", self.project)
        form.addRow("优先级", self.priority)
        form.addRow("备忘内容", self.text)
        form.addRow("当前状态", self.status)
        editor.addLayout(form)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("保存修改")
        self.toggle_button = QPushButton("标记完成")
        self.toggle_button.setObjectName("secondaryButton")
        self.delete_button = QPushButton("删除备忘")
        self.delete_button.setObjectName("dangerButton")
        self.save_button.clicked.connect(self._save)
        self.toggle_button.clicked.connect(self._toggle)
        self.delete_button.clicked.connect(self._delete)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.toggle_button)
        buttons.addStretch()
        buttons.addWidget(self.delete_button)
        editor.addLayout(buttons)
        editor.addStretch()
        content.addLayout(editor, 3)
        root.addLayout(content)
        self.reload()

    def reload(self):
        selected_id = self._memo_id()
        self.list.clear()
        for memo in self.store.ordered():
            item = QListWidgetItem()
            item.setData(Qt.UserRole, memo.id)
            self.list.addItem(item)
            row = ManageMemoRow(memo, self.list)
            self.list.setItemWidget(item, row)
            if memo.id == selected_id:
                self.list.setCurrentItem(item)
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self.list.setSpacing(6)
        self._resize_rows()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_rows()

    def _resize_rows(self):
        width = max(240, self.list.viewport().width() - 12)
        for index in range(self.list.count()):
            item = self.list.item(index)
            row = self.list.itemWidget(item)
            if row is not None:
                row.set_available_width(width)
                item.setSizeHint(row.sizeHint())

    def _memo_id(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _load_selected(self, current, previous=None):
        if current is None:
            self.project.clear()
            self.text.clear()
            self.status.setText("请选择左侧备忘")
            return
        memo = self.store.get(current.data(Qt.UserRole))
        self.project.clear()
        self.project.addItems(self.store.projects())
        self.project.setCurrentText(memo.project)
        self.priority.setCurrentIndex(self.priority.findData(memo.priority))
        self.text.setPlainText(memo.text)
        self.status.setText("已完成" if memo.resolved else "未完成")
        self.toggle_button.setText("恢复未完成" if memo.resolved else "标记完成")

    def _save(self):
        memo_id = self._memo_id()
        text = self.text.toPlainText().strip()
        if not memo_id or not text:
            return
        self.store.add_project(self.project.currentText())
        self.store.update(
            memo_id,
            self.project.currentText(),
            text,
            self.priority.currentData(),
        )
        self.reload()
        self.on_change()

    def _toggle(self):
        memo_id = self._memo_id()
        if memo_id:
            memo = self.store.get(memo_id)
            self.store.set_resolved(memo_id, not memo.resolved)
            self.reload()
            self.on_change()

    def _delete(self):
        memo_id = self._memo_id()
        if memo_id and QMessageBox.question(
            self,
            "删除备忘",
            "仅删除当前备忘，所属项目会继续保留。确定删除吗？",
        ) == QMessageBox.Yes:
            self.store.delete(memo_id)
            self.reload()
            self.on_change()

class SettingsDialog(QDialog):
    preview_changed = Signal(dict)

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("外观设置")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(500)
        layout = QFormLayout(self)

        heading = QLabel("外观设置")
        heading.setObjectName("dialogTitle")
        layout.addRow(heading)
        subtitle = QLabel("调整时主便签会实时预览；取消可恢复原有外观。")
        subtitle.setObjectName("mutedText")
        layout.addRow(subtitle)

        self.theme = QComboBox()
        self.theme.addItems(THEMES)
        self.theme.setCurrentText(
            config.theme if config.theme in THEMES else "奶油纸"
        )
        self.opacity = self._slider(20, 100, round(config.opacity * 100))
        self.bg_opacity = self._slider(
            20, 100, round(config.background_opacity * 100)
        )
        self.fg_opacity = self._slider(
            20, 100, round(config.foreground_opacity * 100)
        )
        self.memo_spacing = self._slider(0, 16, config.memo_spacing)
        self.overlay_width = self._slider(280, 800, config.overlay_width)
        self.overlay_min_height = self._slider(
            160, 900, config.overlay_min_height
        )
        self.color = QPushButton(config.background)
        self.foreground = QPushButton(config.foreground)

        layout.addRow("配色", self.theme)
        layout.addRow("整体透明度", self.opacity)
        layout.addRow("背景透明度", self.bg_opacity)
        layout.addRow("自定义背景", self.color)
        layout.addRow("字体透明度", self.fg_opacity)
        layout.addRow("字体颜色", self.foreground)
        layout.addRow("备忘条目间距", self.memo_spacing)
        layout.addRow("便签宽度", self.overlay_width)
        layout.addRow("便签最小高度", self.overlay_min_height)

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

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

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
        self.preview_changed.emit(self.values())

    def _pick(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.color.setText(color.name())
            self._emit_preview()

    def _pick_foreground(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.foreground.setText(color.name())
            self._emit_preview()

    def _apply_theme(self, name):
        background, foreground, _ = THEMES[name]
        self.color.setText(background)
        self.foreground.setText(foreground)
        self._emit_preview()

class HotkeyDialog(QDialog):
    DEFAULTS = DEFAULT_HOTKEYS

    def __init__(self, hotkeys, parent=None):
        super().__init__(parent)
        self.setWindowTitle("快捷键管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(560)
        layout = QFormLayout(self)

        heading = QLabel("快捷键管理")
        heading.setObjectName("dialogTitle")
        layout.addRow(heading)
        subtitle = QLabel("点击录入后直接按组合键；Esc 取消，Delete/Backspace 清空。")
        subtitle.setObjectName("mutedText")
        layout.addRow(subtitle)

        self.inputs = {}
        self.errors = {}
        values = merge_hotkeys(hotkeys)
        for name in DEFAULT_HOTKEYS:
            field = HotkeyCaptureButton(values[name])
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

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self):
        return {name: field.shortcut() for name, field in self.inputs.items()}

    def _keep_only_capture(self, current):
        for name, field in self.inputs.items():
            if name != current:
                field.cancel_capture()

    def accept(self):
        errors = validate_hotkeys(self.values())
        for name, label in self.errors.items():
            label.setText(errors.get(name, ""))
            label.setVisible(name in errors)
        if not errors:
            super().accept()

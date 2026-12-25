"""Render actual Qt windows with synthetic data only."""

from datetime import date, timedelta
from pathlib import Path
import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from floating_memo.design import install_style
from floating_memo.ui import (
    AddDialog,
    ManageDialog,
    ProjectDialog,
    SettingsDialog,
    HotkeyDialog,
)
from floating_memo.overlay import Overlay
from floating_memo.store import MemoStore
from floating_memo.weekly import WeeklyStore
from floating_memo.weekly_ui import WeeklyManagerDialog, WeeklyAddDialog

app = QApplication([])
if not QFontDatabase.families():
    for font in ("msyh.ttc", "msyhbd.ttc", "seguisym.ttf", "segoeui.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font)
install_style(app)
out = Path(os.getenv("STICKY_PREVIEW", "outputs/preview"))
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as temp:
    store = MemoStore(Path(temp))
    weekly = WeeklyStore(Path(temp))
    today = date.today()
    for project, text, p, days, star in [
        ("产品设计", "整理本周访谈，标记三个最常见的问题", "high", 0, True),
        ("产品设计", "确认深色模式下的图标对比度", "medium", None, False),
        ("产品设计", "把新手引导原型发给体验小组", "low", 1, False),
        ("生活清单", "给阳台上的薄荷浇水", "low", None, False),
        ("生活清单", "预约周末的陶艺体验课", "medium", 3, False),
        (
            "阅读计划",
            "读完《设计心理学》第四章，记录两个值得尝试的交互细节",
            "medium",
            None,
            False,
        ),
    ]:
        store.add(
            project,
            text,
            p,
            starred=star,
            due_date=(today + timedelta(days=days)).isoformat()
            if days is not None
            else None,
        )
    for n in range(5):
        for project, text in [
            ("产品设计", "完成首页原型评审"),
            ("产品设计", "归纳访谈记录，梳理核心需求"),
            ("学习计划", "完成无障碍设计课程"),
        ]:
            weekly.add(project, text, today - timedelta(weeks=n))
    config = store.load_config()
    config.memo_spacing = 5
    projects = store.projects()
    for name, dialog in [
        ("main", Overlay(store, config)),
        ("manage", ManageDialog(store, lambda: None, weekly=weekly)),
        ("settings", SettingsDialog(config)),
        ("add", AddDialog(projects)),
        ("keys", HotkeyDialog({})),
        ("project", ProjectDialog(store, lambda: None)),
        ("weekly", WeeklyManagerDialog(weekly, store.projects)),
        ("weeklyadd", WeeklyAddDialog(projects)),
    ]:
        dialog.show()
        app.processEvents()
        app.processEvents()
        if name == "weekly":
            dialog.entries.setCurrentItem(dialog.entries.topLevelItem(0).child(0))
        dialog.grab().save(str(out / (name + ".png")))
        dialog.close()

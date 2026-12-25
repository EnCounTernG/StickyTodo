from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox
from floating_memo.app import MemoApplication


def main():
    if sys.argv[1:] == ["--self-test"]:
        import tempfile
        from floating_memo.store import MemoStore
        from floating_memo.ui import ManageDialog, SettingsDialog
        from floating_memo.weekly_ui import WeeklyManagerDialog

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            MemoStore(root).add("Demo", "Smoke test")
            app = MemoApplication(root, smoke_test=True)
            for dialog in (
                ManageDialog(app.store, app.refresh),
                SettingsDialog(app.config),
                WeeklyManagerDialog(app.weekly_store, app.store.projects),
            ):
                if dialog.grab().isNull():
                    return 2
            return 0 if app.overlay.isVisible() else 3
    root = (
        Path(sys.executable if getattr(sys, "frozen", False) else __file__)
        .resolve()
        .parent
    )
    lock = QLockFile(str(root / ".stickytodo.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        app = QApplication(sys.argv)
        message = (
            "已在运行，请单击托盘图标打开待办。"
            if lock.error() == QLockFile.LockFailedError
            else "目录无法写入，请解压到可写目录后运行。"
        )
        QMessageBox.information(None, "StickyTodo", message)
        app.quit()
        return 1
    try:
        return MemoApplication(root).run()
    finally:
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())

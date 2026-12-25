import json
import os
from datetime import date, timedelta
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from floating_memo.store import MemoStore
from floating_memo.weekly import WeeklyStore
from floating_memo.projects import ProjectService
from floating_memo.hotkeys import validate_hotkeys
from floating_memo.models import AppConfig
from floating_memo.ui import ManageDialog, AddDialog


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


def test_read_old_and_roundtrip_new_fields(tmp_path):
    store = MemoStore(tmp_path)
    memo = store.add("P", "legacy")
    data = memo.to_dict()
    for k in ("due_date", "starred", "deleted_at"):
        data.pop(k, None)
    store.memos_path.write_text(json.dumps([data]), encoding="utf8")
    assert not store.get(memo.id).starred
    store.update(memo.id, "P", "x", due_date="2027-01-01", starred=True)
    store.update(memo.id, "P", "CLI")
    assert store.get(memo.id).due_date == "2027-01-01"
    with pytest.raises(ValueError):
        store.add("P", "bad", due_date="2027-02-29")
    store.update(memo.id, "P", "x", due_date=None)
    assert store.get(memo.id).due_date is None


def test_trash_and_restore_across_project_change(tmp_path):
    store = MemoStore(tmp_path)
    memo = store.add("P", "legacy")
    store.delete(memo.id)
    assert not store.ordered()
    store.rename_project("P", "Q")
    store.restore_deleted(memo.id)
    assert store.ordered()[0].project == "Q"


def test_invalid_data_does_not_allow_overwrite(tmp_path):
    store = MemoStore(tmp_path)
    memo = store.add("P", "item")
    for invalid in [[memo.to_dict()] * 2, [dict(memo.to_dict(), resolved="false")]]:
        before = json.dumps(invalid)
        store.memos_path.write_text(before, encoding="utf8")
        with pytest.raises(ValueError):
            store.add("P", "next")
        assert store.memos_path.read_text(encoding="utf8") == before


def test_invalid_config_and_hotkeys():
    config = AppConfig.from_dict(
        dict(background="#...", opacity=-1, overlay_width=None)
    )
    assert config.background == "#FFF8E7"
    assert config.opacity >= 0.2
    assert set(
        validate_hotkeys({"a": "alt+ctrl+n", "b": "ctrl+alt+n", "c": "ctrl"})
    ) == {"a", "b", "c"}


def test_project_from_weekly_only(tmp_path):
    weekly = WeeklyStore(tmp_path)
    weekly.add("Weekly", "xx", date.today())
    service = ProjectService(MemoStore(tmp_path), weekly)
    assert "Weekly" in service.projects()
    with pytest.raises(ValueError):
        service.rename_project("未分类", "Other")


def test_add_empty_and_filter(qt, tmp_path):
    dialog = AddDialog(["P"])
    dialog.accept()
    assert not dialog.result()
    dialog.close()
    store = MemoStore(tmp_path)
    m = store.add(
        "P", "find ME", due_date=(date.today() - timedelta(days=1)).isoformat()
    )
    store.add("Q", "next")
    manager = ManageDialog(store, lambda: None)
    manager.search.setText("Find me")
    assert manager._memo_id() == m.id and manager.list.count() == 1
    manager.search.clear()
    manager.set_filter("today")
    assert manager._memo_id() == m.id and manager.list.count() == 1
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
        manager._delete()
    assert not manager.list.count()
    manager.set_filter("trash")
    manager._toggle()
    assert store.get(m.id).text == "find ME"
    manager.close()


def test_concurrent_writers(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    script = str(Path(__file__).resolve().parents[1] / "memoctl.py")
    writers = [
        subprocess.Popen(
            [
                sys.executable,
                script,
                "--data-root",
                str(tmp_path),
                "add",
                "--project",
                "Demo",
                "--text",
                str(i),
            ],
            stdout=subprocess.DEVNULL,
        )
        for i in range(8)
    ]
    assert [p.wait(timeout=20) for p in writers] == [0] * 8
    assert {m.text for m in MemoStore(tmp_path).ordered()} == {str(i) for i in range(8)}


def test_digest_is_opt_in_private_and_once_a_day(qt, tmp_path):
    from unittest.mock import Mock
    from floating_memo.app import MemoApplication

    app = MemoApplication.__new__(MemoApplication)
    app.config = AppConfig()
    app.store = MemoStore(tmp_path)
    app.qt = qt
    app.overlay, app.tray = Mock(), Mock()
    app.overlay.active_memos.return_value = [
        app.store.add("Private", "private", due_date=date.today().isoformat()),
        app.store.add(
            "Private", "later", due_date=(date.today() + timedelta(days=1)).isoformat()
        ),
    ]
    app.notify_due()
    app.tray.showMessage.assert_not_called()
    app.config.daily_digest = True
    app.notify_due()
    app.config = app.store.load_config()
    app.notify_due()
    app.tray.showMessage.assert_called_once()
    assert "private" not in str(app.tray.showMessage.call_args).lower()
    assert "1 项" in str(app.tray.showMessage.call_args)


def test_overlay_bounds_long_content(qt, tmp_path):
    from floating_memo.overlay import Overlay

    store = MemoStore(tmp_path)
    for i in range(12):
        store.add("Product" * 20, "<b>plain</b>" + "X" * 2500)
    window = Overlay(store, AppConfig(x=-90000, y=90000, overlay_width=280))
    qt.processEvents()
    assert window.remaining > 0
    assert qt.primaryScreen().availableGeometry().contains(window.geometry())
    assert window.layout.itemAt(1).widget().text.textFormat() == Qt.PlainText
    window.close()


def test_draft_survives_search_and_toggle_commits_it(qt, tmp_path):
    store = MemoStore(tmp_path)
    memo = store.add("A", "original")
    store.add("B", "second")
    dialog = ManageDialog(store, lambda: None)
    dialog.text.setPlainText("edited")
    dialog.search.setText("second")
    dialog.search.setText("original")
    assert dialog.text.toPlainText() == "edited"
    dialog._toggle()
    assert store.get(memo.id).resolved and store.get(memo.id).text == "edited"
    assert not dialog.drafts
    dialog.close()


def test_guard_stale_save_and_delete(tmp_path):
    store = MemoStore(tmp_path)
    memo = store.add("A", "original")
    store.update(memo.id, "A", "newer")
    with pytest.raises(ValueError):
        store.update(memo.id, "A", "stale", expected=memo.updated_at)
    with pytest.raises(ValueError):
        store.delete(memo.id, expected=memo.updated_at)
    assert store.get(memo.id).text == "newer"


def test_missing_weekly_fields_and_duplicate_ids_are_reported(tmp_path):
    store = WeeklyStore(tmp_path)
    m = store.add("A", "original", date.today())
    store.path.write_text(
        json.dumps([m.to_dict(), m.to_dict(), dict(m.to_dict(), project=1)]),
        encoding="utf8",
    )
    assert len(store.all()) == 1
    assert len(store.load_errors) == 2


def test_weekly_export_only_selected_week(qt, tmp_path):
    from floating_memo.weekly_ui import WeeklyManagerDialog

    store = WeeklyStore(tmp_path)
    store.add("A", "this week", date.today())
    store.add("A", "last week", date.today() - timedelta(days=7))
    dialog = WeeklyManagerDialog(store, lambda: ["A"])
    with patch("floating_memo.weekly_ui.QApplication.clipboard") as clipboard:
        dialog._copy()
        result = clipboard.return_value.setText.call_args.args[0]
    assert "this week" in result and "last week" not in result
    dialog.close()


def test_pagination_search_full_list(qt, tmp_path):
    from floating_memo.models import Memo

    store = MemoStore(tmp_path)
    store._save_memos(
        [Memo(str(i), "A", f"task {i}", False, "t", "t") for i in range(150)]
    )
    dialog = ManageDialog(store, lambda: None)
    assert dialog.list.count() == dialog.PAGE_SIZE
    dialog.next.click()
    assert dialog.page == 1
    dialog.search.setText("task 149")
    assert dialog.list.count() == 1 and dialog._memo_id() == "149"
    dialog.close()


def test_keyboard_enter_exactly_once(qt):
    from PySide6.QtTest import QTest

    dialog = AddDialog(["One"])
    dialog.show()
    dialog.text.setText("Task")
    accepted = []
    dialog.accepted.connect(lambda: accepted.append(True))
    QTest.keyClick(dialog.text, Qt.Key_Return)
    assert accepted == [True]


def test_wrong_revision_preserves_weekly(tmp_path):
    store = WeeklyStore(tmp_path)
    entry = store.add("Demo", "first", date.today())
    store.update(entry.id, "Demo", "new", date.today())
    with pytest.raises(ValueError):
        store.update(entry.id, "Demo", "stale", date.today(), expected=entry.updated_at)
    assert store.get(entry.id).text == "new"

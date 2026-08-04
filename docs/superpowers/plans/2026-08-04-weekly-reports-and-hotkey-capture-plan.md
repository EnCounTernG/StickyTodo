# Weekly Reports and Hotkey Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add manual, project-grouped natural-week reports and direct keyboard shortcut capture without changing what appears on the desktop memo overlay.

**Architecture:** Keep weekly records in a dedicated `data/weekly_reports.json` store and expose project-wide mutations through a coordinator that can restore all affected JSON files on failure. Isolate weekly-report widgets in their own UI module and shortcut parsing/capture in a hotkey module, while `MemoApplication` remains the composition root for tray actions, Qt-thread signals, and global registrations.

**Tech Stack:** Python 3.11+, PySide6 6.6+, `keyboard` 0.13+, JSON with atomic `os.replace`, `unittest`, PyInstaller onedir packaging.

## Global Constraints

- A reporting week runs from Monday through Sunday.
- Weekly records are manual only and must never appear on the desktop sticky overlay.
- Projects are shared with memos; rename propagates to weekly history and deletion migrates weekly records to `未分类`.
- Weekly records remain human-editable in `data/weekly_reports.json` so Codex and Claude Code can write them directly.
- Existing `data/memos.json` and `config.json` installations require no migration.
- The add-weekly-entry default shortcut is exactly `Ctrl + Alt + W` (`ctrl+alt+w` in persisted registration form).
- Empty shortcuts are allowed, but every non-empty global shortcut must contain Ctrl, Alt, Shift, or Win.
- No new runtime dependency is permitted.

## File Structure

- Create `src/floating_memo/persistence.py`: shared atomic JSON/byte writes and reversible file snapshots.
- Modify `src/floating_memo/store.py`: use shared persistence primitives; preserve current `MemoStore` API.
- Modify `src/floating_memo/models.py`: add the `WeeklyEntry` record.
- Create `src/floating_memo/weekly.py`: natural-week helpers and `WeeklyStore` CRUD.
- Create `src/floating_memo/projects.py`: coordinate memo/config/weekly project mutations with rollback.
- Create `src/floating_memo/hotkeys.py`: defaults, canonical shortcut conversion, validation, and Qt capture button.
- Modify `src/floating_memo/ui.py`: replace typed hotkey fields and let `ProjectDialog` consume the coordinator interface.
- Create `src/floating_memo/weekly_ui.py`: weekly add and two-pane manager dialogs.
- Modify `src/floating_memo/app.py`: compose new stores/services, tray commands, Qt signals, foreground dialogs, and transactional hotkey registration.
- Create `tests/test_persistence.py`, `tests/test_weekly.py`, `tests/test_projects.py`, and `tests/test_hotkeys.py`.
- Create `tests/test_weekly_ui.py`; modify `tests/test_app.py` and `tests/test_ui.py` for integration.
- Create `data/weekly_reports.example.json`; modify `build.ps1` and `README.md` for portable distribution and usage.

---

### Task 1: Shared Atomic Persistence and Recovery

**Files:**
- Create: `src/floating_memo/persistence.py`
- Modify: `src/floating_memo/store.py:1-38`
- Create: `tests/test_persistence.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Produces: `atomic_write_json(path: Path, value: object) -> None`
- Produces: `snapshot_files(paths: Iterable[Path]) -> dict[Path, bytes | None]`
- Produces: `restore_files(snapshot: Mapping[Path, bytes | None]) -> None`
- Preserves: `MemoStore._atomic_write(path: Path, value: object) -> None` as a compatibility wrapper for existing tests/callers.

- [ ] **Step 1: Write failing persistence tests**

```python
# tests/test_persistence.py
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from floating_memo.persistence import atomic_write_json, restore_files, snapshot_files


class PersistenceTests(unittest.TestCase):
    def test_atomic_write_replaces_complete_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.json"
            atomic_write_json(path, {"old": True})
            atomic_write_json(path, {"new": True})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"new": True})
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_snapshot_restore_recovers_existing_and_missing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            existing = Path(temp) / "existing.json"
            missing = Path(temp) / "missing.json"
            existing.write_bytes(b"before")
            snapshot = snapshot_files([existing, missing])
            existing.write_bytes(b"after")
            missing.write_bytes(b"created")
            restore_files(snapshot)
            self.assertEqual(existing.read_bytes(), b"before")
            self.assertFalse(missing.exists())

    def test_failed_replace_keeps_original_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.json"
            path.write_text('{"safe": true}', encoding="utf-8")
            with patch("floating_memo.persistence.os.replace", side_effect=OSError("disk")):
                with self.assertRaises(OSError):
                    atomic_write_json(path, {"unsafe": True})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"safe": True})
```

- [ ] **Step 2: Run the new tests and verify the missing module failure**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_persistence -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'floating_memo.persistence'`.

- [ ] **Step 3: Implement shared persistence primitives**

```python
# src/floating_memo/persistence.py
from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(handle, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def atomic_write_json(path: Path, value: object) -> None:
    payload = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    _atomic_write_bytes(path, payload)


def snapshot_files(paths: Iterable[Path]) -> dict[Path, bytes | None]:
    return {path: path.read_bytes() if path.exists() else None for path in paths}


def restore_files(snapshot: Mapping[Path, bytes | None]) -> None:
    for path, payload in snapshot.items():
        if payload is None:
            path.unlink(missing_ok=True)
        else:
            _atomic_write_bytes(path, payload)
```

Change `MemoStore._atomic_write` to delegate to the shared helper and remove now-unused `os`/`tempfile` imports:

```python
from .persistence import atomic_write_json

@staticmethod
def _atomic_write(path: Path, value: object) -> None:
    atomic_write_json(path, value)
```

- [ ] **Step 4: Run persistence and existing store tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_persistence tests.test_store -v`  
Expected: all tests PASS.

- [ ] **Step 5: Commit the atomic persistence refactor**

```powershell
git add src/floating_memo/persistence.py src/floating_memo/store.py tests/test_persistence.py
git commit -m "refactor: share atomic persistence helpers"
```

---

### Task 2: Weekly Domain Model and Store

**Files:**
- Modify: `src/floating_memo/models.py`
- Create: `src/floating_memo/weekly.py`
- Create: `tests/test_weekly.py`

**Interfaces:**
- Produces: `WeeklyEntry(id: str, project: str, text: str, week_start: str, created_at: str, updated_at: str)`
- Produces: `monday_for(value: date) -> date`
- Produces: `week_title(week_start: date) -> str`
- Produces: `week_range_label(week_start: date) -> str`
- Produces: `WeeklyStore(root: Path)` with `all()`, `get()`, `weeks()`, `add()`, `update()`, `delete()`, `rename_project()`, and `detach_project()`.

- [ ] **Step 1: Write failing weekly-store tests**

```python
# tests/test_weekly.py
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from floating_memo.weekly import WeeklyStore, monday_for, week_range_label, week_title


class WeeklyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = WeeklyStore(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_natural_week_handles_year_boundary(self):
        self.assertEqual(monday_for(date(2027, 1, 1)), date(2026, 12, 28))
        self.assertEqual(week_title(date(2026, 12, 28)), "2026年第53周")
        self.assertEqual(week_range_label(date(2026, 12, 28)), "12月28日–01月03日")

    def test_crud_normalizes_week_to_monday(self):
        entry = self.store.add("Alpha", "Finished API", date(2026, 8, 9))
        self.assertEqual(entry.week_start, "2026-08-03")
        updated = self.store.update(
            entry.id, "Beta", "Finished UI", date(2026, 8, 12)
        )
        self.assertEqual((updated.project, updated.text, updated.week_start),
                         ("Beta", "Finished UI", "2026-08-10"))
        self.store.delete(entry.id)
        self.assertEqual(self.store.all(), [])

    def test_weeks_include_current_and_recorded_weeks_newest_first(self):
        self.store.add("Alpha", "Old", date(2026, 7, 20))
        self.assertEqual(
            self.store.weeks(today=date(2026, 8, 4)),
            [date(2026, 8, 3), date(2026, 7, 20)],
        )

    def test_project_mutations_update_history(self):
        entry = self.store.add("Alpha", "Done", date(2026, 8, 4))
        self.store.rename_project("Alpha", "Beta")
        self.assertEqual(self.store.get(entry.id).project, "Beta")
        self.store.detach_project("Beta")
        self.assertEqual(self.store.get(entry.id).project, "未分类")

    def test_valid_non_monday_is_normalized_and_malformed_record_is_skipped(self):
        self.store.path.parent.mkdir(parents=True)
        self.store.path.write_text(json.dumps([
            {"id": "valid", "project": "A", "text": "B",
             "week_start": "2026-08-05", "created_at": "c", "updated_at": "u"},
            {"id": "broken", "project": "A", "text": "B",
             "week_start": "not-a-date", "created_at": "c", "updated_at": "u"},
        ]), encoding="utf-8")
        entries = self.store.all()
        self.assertEqual([(item.id, item.week_start) for item in entries],
                         [("valid", "2026-08-03")])
        self.assertEqual(len(self.store.load_errors), 1)

    def test_invalid_json_is_reported_without_overwriting_source(self):
        self.store.path.parent.mkdir(parents=True)
        self.store.path.write_text("{broken", encoding="utf-8")
        before = self.store.path.read_bytes()
        self.assertEqual(self.store.all(), [])
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(len(self.store.load_errors), 1)
```

- [ ] **Step 2: Run tests and verify the missing weekly module failure**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_weekly -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'floating_memo.weekly'`.

- [ ] **Step 3: Add the weekly record and natural-week helpers**

Append to `models.py`:

```python
@dataclass
class WeeklyEntry:
    id: str
    project: str
    text: str
    week_start: str
    created_at: str
    updated_at: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "WeeklyEntry":
        return cls(**value)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
```

Create the helpers in `weekly.py`:

```python
from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from .models import WeeklyEntry
from .persistence import atomic_write_json


def monday_for(value: date) -> date:
    return value - timedelta(days=value.weekday())


def week_title(week_start: date) -> str:
    iso_year, iso_week, _ = monday_for(week_start).isocalendar()
    return f"{iso_year}年第{iso_week}周"


def week_range_label(week_start: date) -> str:
    start = monday_for(week_start)
    end = start + timedelta(days=6)
    return f"{start:%m月%d日}–{end:%m月%d日}"
```

- [ ] **Step 4: Implement `WeeklyStore` CRUD and tolerant loading**

```python
class WeeklyStore:
    def __init__(self, root: Path):
        self.path = root / "data" / "weekly_reports.json"
        self.load_errors: list[str] = []

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    def _load(self) -> list[WeeklyEntry]:
        self.load_errors = []
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as error:
            self.load_errors.append(str(error))
            return []
        if not isinstance(raw, list):
            self.load_errors.append("weekly_reports.json must contain a JSON list")
            return []
        entries = []
        for index, item in enumerate(raw):
            try:
                entry = WeeklyEntry.from_dict(item)
                parsed = date.fromisoformat(entry.week_start)
                entry.week_start = monday_for(parsed).isoformat()
                if not entry.project.strip() or not entry.text.strip():
                    raise ValueError("project and text are required")
                entries.append(entry)
            except (TypeError, KeyError, ValueError) as error:
                self.load_errors.append(f"record {index}: {error}")
        return entries

    def _save(self, entries: list[WeeklyEntry]) -> None:
        atomic_write_json(self.path, [entry.to_dict() for entry in entries])

    def all(self) -> list[WeeklyEntry]:
        return sorted(self._load(), key=lambda item: (item.week_start, item.created_at), reverse=True)

    def get(self, entry_id: str) -> WeeklyEntry:
        for entry in self._load():
            if entry.id == entry_id:
                return entry
        raise KeyError(f"Weekly entry not found: {entry_id}")

    def weeks(self, today: date | None = None) -> list[date]:
        current = monday_for(today or date.today())
        values = {current, *(date.fromisoformat(item.week_start) for item in self._load())}
        return sorted(values, reverse=True)

    def add(self, project: str, text: str, week: date) -> WeeklyEntry:
        project, text = project.strip(), text.strip()
        if not project or not text:
            raise ValueError("Project and completed content are required")
        now = self._now()
        entry = WeeklyEntry(str(uuid.uuid4()), project, text, monday_for(week).isoformat(), now, now)
        entries = self._load(); entries.append(entry); self._save(entries)
        return entry

    def update(self, entry_id: str, project: str, text: str, week: date) -> WeeklyEntry:
        project, text = project.strip(), text.strip()
        if not project or not text:
            raise ValueError("Project and completed content are required")
        entries = self._load()
        for entry in entries:
            if entry.id == entry_id:
                entry.project, entry.text = project, text
                entry.week_start, entry.updated_at = monday_for(week).isoformat(), self._now()
                self._save(entries)
                return entry
        raise KeyError(f"Weekly entry not found: {entry_id}")

    def delete(self, entry_id: str) -> None:
        entries = self._load()
        kept = [entry for entry in entries if entry.id != entry_id]
        if len(kept) == len(entries):
            raise KeyError(f"Weekly entry not found: {entry_id}")
        self._save(kept)

    def rename_project(self, old: str, new: str) -> None:
        entries = self._load()
        for entry in entries:
            if entry.project == old:
                entry.project, entry.updated_at = new, self._now()
        self._save(entries)

    def detach_project(self, name: str, move_to: str = "未分类") -> None:
        self.rename_project(name, move_to)
```

- [ ] **Step 5: Run weekly and persistence tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_weekly tests.test_persistence -v`  
Expected: all tests PASS.

- [ ] **Step 6: Commit the weekly domain and store**

```powershell
git add src/floating_memo/models.py src/floating_memo/weekly.py tests/test_weekly.py
git commit -m "feat: add portable weekly report store"
```

---

### Task 3: Coordinated Shared-Project Mutations

**Files:**
- Create: `src/floating_memo/projects.py`
- Modify: `src/floating_memo/ui.py:54-77`
- Create: `tests/test_projects.py`
- Modify: `tests/test_ui.py`

**Interfaces:**
- Consumes: `MemoStore`, `WeeklyStore`, `snapshot_files()`, `restore_files()`.
- Produces: `ProjectService(memos: MemoStore, weekly: WeeklyStore)` with `projects()`, `add_project()`, `rename_project()`, and `delete_project()`.
- Changes: `ProjectDialog(service, on_change, parent=None)` consumes the service instead of assuming `MemoStore`.

- [ ] **Step 1: Write failing coordination and rollback tests**

```python
# tests/test_projects.py
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from floating_memo.projects import ProjectService
from floating_memo.store import MemoStore
from floating_memo.weekly import WeeklyStore


class ProjectServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.memos = MemoStore(root)
        self.weekly = WeeklyStore(root)
        self.service = ProjectService(self.memos, self.weekly)

    def tearDown(self):
        self.temp.cleanup()

    def test_rename_updates_memos_config_and_weekly_history(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))
        self.service.rename_project("Old", "New")
        self.assertEqual(self.memos.get(memo.id).project, "New")
        self.assertEqual(self.weekly.get(weekly.id).project, "New")
        self.assertIn("New", self.service.projects())

    def test_delete_moves_both_record_types_to_uncategorized(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))
        self.service.delete_project("Old")
        self.assertEqual(self.memos.get(memo.id).project, "未分类")
        self.assertEqual(self.weekly.get(weekly.id).project, "未分类")

    def test_weekly_failure_restores_all_files(self):
        memo = self.memos.add("Old", "Todo")
        weekly = self.weekly.add("Old", "Done", date(2026, 8, 4))
        before = [path.read_bytes() for path in (
            self.memos.memos_path, self.memos.config_path, self.weekly.path
        ) if path.exists()]
        with patch.object(self.weekly, "rename_project", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.service.rename_project("Old", "New")
        self.assertEqual(self.memos.get(memo.id).project, "Old")
        self.assertEqual(self.weekly.get(weekly.id).project, "Old")
```

- [ ] **Step 2: Run tests and verify the missing service failure**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_projects -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'floating_memo.projects'`.

- [ ] **Step 3: Implement the coordinating service**

```python
# src/floating_memo/projects.py
from __future__ import annotations

from .persistence import restore_files, snapshot_files
from .store import MemoStore
from .weekly import WeeklyStore


class ProjectService:
    def __init__(self, memos: MemoStore, weekly: WeeklyStore):
        self.memos = memos
        self.weekly = weekly

    def projects(self) -> list[str]:
        return self.memos.projects()

    def add_project(self, name: str) -> None:
        self.memos.add_project(name)

    def _mutate(self, memo_operation, weekly_operation) -> None:
        paths = [self.memos.memos_path, self.memos.config_path, self.weekly.path]
        snapshot = snapshot_files(paths)
        try:
            memo_operation()
            weekly_operation()
        except Exception:
            restore_files(snapshot)
            raise

    def rename_project(self, old: str, new: str) -> None:
        self._mutate(
            lambda: self.memos.rename_project(old, new),
            lambda: self.weekly.rename_project(old, new),
        )

    def delete_project(self, name: str, move_to: str = "未分类") -> None:
        self._mutate(
            lambda: self.memos.delete_project(name, move_to),
            lambda: self.weekly.detach_project(name, move_to),
        )
```

- [ ] **Step 4: Point `ProjectDialog` at the service contract**

Rename its `store` attribute to `service` and replace the four project calls exactly:

```python
self.service.projects()
self.service.add_project(name)
self.service.rename_project(old, name)
self.service.delete_project(name)
```

Add this UI test, which proves the dialog no longer bypasses weekly coordination:

```python
def test_project_dialog_uses_coordinated_service_for_rename(self):
    class Service:
        def __init__(self): self.calls = []
        def projects(self): return ["Old"]
        def add_project(self, name): self.calls.append(("add", name))
        def rename_project(self, old, new): self.calls.append(("rename", old, new))
        def delete_project(self, name): self.calls.append(("delete", name))

    service = Service()
    dialog = ProjectDialog(service, lambda: None)
    dialog.list.setCurrentRow(0)
    with patch("floating_memo.ui.QInputDialog.getText", return_value=("New", True)):
        dialog.rename()
    self.assertEqual(service.calls, [("rename", "Old", "New")])
    dialog.close()
```

Add `ProjectDialog` to the existing `floating_memo.ui` import and `patch` from `unittest.mock` in `tests/test_ui.py`.

- [ ] **Step 5: Run project, store, and UI tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_projects tests.test_store tests.test_ui -v`  
Expected: all tests PASS.

- [ ] **Step 6: Commit coordinated project behavior**

```powershell
git add src/floating_memo/projects.py src/floating_memo/ui.py tests/test_projects.py tests/test_ui.py
git commit -m "feat: coordinate projects across memo and weekly data"
```

---

### Task 4: Direct Keyboard Shortcut Capture

**Files:**
- Create: `src/floating_memo/hotkeys.py`
- Modify: `src/floating_memo/ui.py:379-389`
- Create: `tests/test_hotkeys.py`
- Modify: `tests/test_ui.py`

**Interfaces:**
- Produces: `DEFAULT_HOTKEYS: dict[str, str]` including `weekly_add: ctrl+alt+w`.
- Produces: `shortcut_from_event(event: QKeyEvent) -> str | None`.
- Produces: `display_shortcut(shortcut: str) -> str`.
- Produces: `validate_hotkeys(values: Mapping[str, str]) -> dict[str, str]`.
- Produces: `HotkeyCaptureButton` with `shortcut()`, `set_shortcut()`, `capture_started`, and `capture_finished`.
- Changes: `HotkeyDialog.values() -> dict[str, str]` returns normalized registration strings, never display strings.

- [ ] **Step 1: Write failing shortcut conversion and validation tests**

```python
# tests/test_hotkeys.py
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from floating_memo.hotkeys import (
    DEFAULT_HOTKEYS, display_shortcut, shortcut_from_event, validate_hotkeys,
)


class HotkeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_weekly_default_and_display_form(self):
        self.assertEqual(DEFAULT_HOTKEYS["weekly_add"], "ctrl+alt+w")
        self.assertEqual(display_shortcut("ctrl+alt+page up"), "Ctrl + Alt + Page Up")

    def test_qt_event_becomes_keyboard_registration_string(self):
        event = QKeyEvent(
            QEvent.KeyPress, Qt.Key_W,
            Qt.ControlModifier | Qt.AltModifier,
        )
        self.assertEqual(shortcut_from_event(event), "ctrl+alt+w")

    def test_validation_rejects_plain_keys_and_duplicates_but_allows_empty(self):
        errors = validate_hotkeys({"add": "n", "manage": "ctrl+x", "toggle": "ctrl+x", "unused": ""})
        self.assertIn("add", errors)
        self.assertIn("manage", errors)
        self.assertIn("toggle", errors)
        self.assertNotIn("unused", errors)
```

- [ ] **Step 2: Run tests and verify the missing hotkey module failure**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_hotkeys -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'floating_memo.hotkeys'`.

- [ ] **Step 3: Implement canonical conversion and validation**

```python
# src/floating_memo/hotkeys.py
from collections import Counter
from collections.abc import Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QPushButton

DEFAULT_HOTKEYS = {
    "add": "ctrl+alt+n", "manage": "ctrl+alt+m", "toggle": "ctrl+alt+h",
    "up": "ctrl+up", "down": "ctrl+down", "left": "ctrl+left", "right": "ctrl+right",
    "opacity_up": "ctrl+alt+page up", "opacity_down": "ctrl+alt+page down",
    "weekly_add": "ctrl+alt+w",
}
MODIFIER_KEYS = {Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta}
KEY_ALIASES = {"pgup": "page up", "pgdown": "page down", "esc": "escape", "del": "delete"}


def shortcut_from_event(event) -> str | None:
    if event.key() in MODIFIER_KEYS:
        return None
    parts = []
    modifiers = event.modifiers()
    for flag, name in (
        (Qt.ControlModifier, "ctrl"), (Qt.AltModifier, "alt"),
        (Qt.ShiftModifier, "shift"), (Qt.MetaModifier, "windows"),
    ):
        if modifiers & flag:
            parts.append(name)
    key = QKeySequence(event.key()).toString(QKeySequence.PortableText).casefold()
    key = KEY_ALIASES.get(key, key)
    return "+".join([*parts, key]) if key else None


def display_shortcut(shortcut: str) -> str:
    labels = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "windows": "Win",
              "page up": "Page Up", "page down": "Page Down"}
    return " + ".join(labels.get(part, part.upper() if len(part) == 1 else part.title())
                      for part in shortcut.split("+") if part)


def validate_hotkeys(values: Mapping[str, str]) -> dict[str, str]:
    normalized = {name: value.strip().casefold() for name, value in values.items()}
    counts = Counter(value for value in normalized.values() if value)
    errors = {}
    for name, value in normalized.items():
        if value and not any(mod in value.split("+") for mod in ("ctrl", "alt", "shift", "windows")):
            errors[name] = "全局快捷键必须包含 Ctrl、Alt、Shift 或 Win"
        elif value and counts[value] > 1:
            errors[name] = "该快捷键与其他功能重复"
    return errors
```

- [ ] **Step 4: Implement the capture button and rebuild `HotkeyDialog` rows**

```python
class HotkeyCaptureButton(QPushButton):
    capture_started = Signal()
    capture_finished = Signal(str)

    def __init__(self, shortcut: str = "", parent=None):
        super().__init__(parent)
        self._shortcut = shortcut
        self._before_capture = shortcut
        self._capturing = False
        self.clicked.connect(self.start_capture)
        self._refresh_text()

    def shortcut(self) -> str:
        return self._shortcut

    def set_shortcut(self, shortcut: str) -> None:
        self._shortcut = shortcut.strip().casefold()
        self._refresh_text()

    def start_capture(self) -> None:
        self._before_capture = self._shortcut
        self._capturing = True
        self.setText("请按组合键…")
        self.setFocus(Qt.OtherFocusReason)
        self.capture_started.emit()

    def keyPressEvent(self, event) -> None:
        if not self._capturing:
            return super().keyPressEvent(event)
        if event.key() == Qt.Key_Escape:
            self._shortcut = self._before_capture
        elif event.key() in (Qt.Key_Backspace, Qt.Key_Delete):
            self._shortcut = ""
        else:
            shortcut = shortcut_from_event(event)
            if shortcut is None:
                return
            self._shortcut = shortcut
        self._capturing = False
        self._refresh_text()
        self.capture_finished.emit(self._shortcut)

    def _refresh_text(self) -> None:
        self.setText(display_shortcut(self._shortcut) if self._shortcut else "未设置 · 点击录入")
```

Replace the old `QLineEdit` loop with this implementation:

```python
class HotkeyDialog(QDialog):
    DEFAULTS = DEFAULT_HOTKEYS

    def __init__(self, hotkeys, parent=None):
        super().__init__(parent)
        self.setWindowTitle("快捷键管理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(560)
        layout = QFormLayout(self)
        heading = QLabel("快捷键管理"); heading.setObjectName("dialogTitle")
        layout.addRow(heading)
        subtitle = QLabel("点击录入后直接按组合键；Esc 取消，Delete/Backspace 清空。")
        subtitle.setObjectName("mutedText"); layout.addRow(subtitle)
        self.inputs, self.errors = {}, {}
        values = {**DEFAULT_HOTKEYS, **hotkeys}
        for name, shortcut in values.items():
            field = HotkeyCaptureButton(shortcut)
            error = QLabel(); error.setStyleSheet("color:#DC2626"); error.hide()
            cell = QVBoxLayout(); cell.addWidget(field); cell.addWidget(error)
            self.inputs[name], self.errors[name] = field, error
            layout.addRow(name, cell)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self):
        return {name: field.shortcut() for name, field in self.inputs.items()}

    def accept(self):
        errors = validate_hotkeys(self.values())
        for name, label in self.errors.items():
            label.setText(errors.get(name, ""))
            label.setVisible(name in errors)
        if not errors:
            super().accept()
```

Because the dialog does not mutate `AppConfig` until accepted, Reject naturally preserves the complete initial shortcut snapshot.

- [ ] **Step 5: Add Qt tests for capture, clear, cancel, and duplicate blocking**

Add these exact capture assertions to `tests/test_hotkeys.py` and import `HotkeyCaptureButton`:

```python
button.start_capture()
QApplication.sendEvent(button, QKeyEvent(QEvent.KeyPress, Qt.Key_W,
    Qt.ControlModifier | Qt.AltModifier))
self.assertEqual(button.shortcut(), "ctrl+alt+w")

button.set_shortcut("ctrl+a")
button.start_capture()
QApplication.sendEvent(button, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
self.assertEqual(button.shortcut(), "ctrl+a")

button.start_capture()
QApplication.sendEvent(button, QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
self.assertEqual(button.shortcut(), "")
```

Add this duplicate-blocking assertion to `tests/test_ui.py`:

```python
def test_hotkey_dialog_blocks_duplicate_shortcuts(self):
    dialog = HotkeyDialog({"add": "ctrl+x", "manage": "ctrl+x"})
    dialog.accept()
    self.assertEqual(dialog.result(), 0)
    self.assertTrue(dialog.errors["add"].isVisibleTo(dialog))
    self.assertTrue(dialog.errors["manage"].isVisibleTo(dialog))
    dialog.close()
```

Add `HotkeyDialog` to the existing UI imports.

- [ ] **Step 6: Run hotkey and UI tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_hotkeys tests.test_ui -v`  
Expected: all tests PASS.

- [ ] **Step 7: Commit keyboard capture**

```powershell
git add src/floating_memo/hotkeys.py src/floating_memo/ui.py tests/test_hotkeys.py tests/test_ui.py
git commit -m "feat: capture shortcuts from keyboard input"
```

---

### Task 5: Weekly Add and Two-Pane Management UI

**Files:**
- Create: `src/floating_memo/weekly_ui.py`
- Create: `tests/test_weekly_ui.py`

**Interfaces:**
- Consumes: `WeeklyStore`, a project provider exposing `projects()`, and natural-week helpers.
- Produces: `WeeklyAddDialog(projects: list[str], initial_week: date | None = None, parent=None)` with `values() -> tuple[str, str, date]`.
- Produces: `WeeklyManagerDialog(store: WeeklyStore, projects, parent=None)` with `reload_weeks()`, `reload_entries()`, `_save()`, and `_delete()`.

- [ ] **Step 1: Write failing weekly-dialog tests**

```python
# tests/test_weekly_ui.py
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QApplication

from floating_memo.weekly import WeeklyStore
from floating_memo.weekly_ui import WeeklyAddDialog, WeeklyManagerDialog


class WeeklyUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_add_dialog_defaults_to_current_monday_and_returns_values(self):
        dialog = WeeklyAddDialog(["Alpha"], initial_week=date(2026, 8, 4))
        dialog.project.setCurrentText("Alpha")
        dialog.text.setText("Finished API")
        self.assertEqual(dialog.values(), ("Alpha", "Finished API", date(2026, 8, 3)))
        self.assertTrue(dialog.testWindowFlag(Qt.WindowStaysOnTopHint))
        dialog.close()

    def test_manager_lists_weeks_and_groups_entries_by_project(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            store.add("Beta", "B done", date(2026, 8, 4))
            store.add("Alpha", "A done", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(store, lambda: ["Alpha", "Beta"])
            dialog.show(); self.app.processEvents()
            self.assertGreaterEqual(dialog.weeks.count(), 1)
            self.assertEqual(
                [dialog.entries.topLevelItem(i).text(0) for i in range(dialog.entries.topLevelItemCount())],
                ["Alpha", "Beta"],
            )
            self.assertEqual(dialog.entries.topLevelItem(0).child(0).text(0), "A done")
            dialog.close()

    def test_manager_can_move_entry_to_another_week(self):
        with tempfile.TemporaryDirectory() as temp:
            store = WeeklyStore(Path(temp))
            entry = store.add("Alpha", "Done", date(2026, 8, 4))
            dialog = WeeklyManagerDialog(store, lambda: ["Alpha"])
            dialog.select_entry(entry.id)
            dialog.editor_week.setDate(QDate(2026, 8, 10))
            dialog._save()
            self.assertEqual(store.get(entry.id).week_start, "2026-08-10")
            dialog.close()
```

- [ ] **Step 2: Run tests and verify the missing UI module failure**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_weekly_ui -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'floating_memo.weekly_ui'`.

- [ ] **Step 3: Implement `WeeklyAddDialog`**

Implement the date selector with `QDateEdit`, `setCalendarPopup(True)`, a `QLineEdit` content field, and the following normalization/label methods:

```python
def values(self) -> tuple[str, str, date]:
    chosen = date(self.week.date().year(), self.week.date().month(), self.week.date().day())
    return self.project.currentText().strip(), self.text.text().strip(), monday_for(chosen)

def _update_week_label(self) -> None:
    _, _, chosen = self.values()
    self.week_label.setText(f"{week_title(chosen)} · {week_range_label(chosen)}")

def accept(self) -> None:
    if not self.project.currentText().strip() or not self.text.text().strip():
        self.error.setText("请选择项目并填写完成内容")
        self.error.show()
        return
    super().accept()
```

Set `Qt.WindowStaysOnTopHint`, make Create the default button, disable auto-default on Cancel, and reject when content is blank.

- [ ] **Step 4: Implement the two-pane `WeeklyManagerDialog`**

Build the selected A layout with the following stable widget fields:

```python
self.weeks = QListWidget()       # left pane; Qt.UserRole stores ISO Monday
self.entries = QTreeWidget()     # right pane; project parents and entry children
self.entries.setHeaderHidden(True)
```

For each selected week, group records deterministically:

```python
groups: dict[str, list[WeeklyEntry]] = {}
for entry in self.store.all():
    if entry.week_start == selected_week.isoformat():
        groups.setdefault(entry.project, []).append(entry)
for project in sorted(groups, key=str.casefold):
    parent = QTreeWidgetItem([project])
    parent.setFlags(parent.flags() & ~Qt.ItemIsSelectable)
    self.entries.addTopLevelItem(parent)
    for entry in groups[project]:
        child = QTreeWidgetItem([entry.text])
        child.setData(0, Qt.UserRole, entry.id)
        parent.addChild(child)
    parent.setExpanded(True)
```

After `store.all()`, update an error banner so malformed source records are visible without closing the manager:

```python
self.data_error.setText("；".join(self.store.load_errors))
self.data_error.setVisible(bool(self.store.load_errors))
```

Wire New, Save, and Delete through these concrete methods:

```python
def selected_week(self) -> date:
    item = self.weeks.currentItem()
    return date.fromisoformat(item.data(Qt.UserRole)) if item else monday_for(date.today())

def selected_entry_id(self) -> str | None:
    item = self.entries.currentItem()
    return item.data(0, Qt.UserRole) if item else None

def _new(self) -> None:
    dialog = WeeklyAddDialog(self.project_provider(), self.selected_week(), self)
    if dialog.exec():
        project, text, week = dialog.values()
        entry = self.store.add(project, text, week)
        self.reload_weeks(select_week=week)
        self.select_entry(entry.id)

def _save(self) -> None:
    entry_id = self.selected_entry_id()
    if not entry_id:
        return
    chosen = date(self.editor_week.date().year(), self.editor_week.date().month(), self.editor_week.date().day())
    entry = self.store.update(
        entry_id, self.editor_project.currentText(), self.editor_text.toPlainText(), chosen
    )
    self.reload_weeks(select_week=date.fromisoformat(entry.week_start))
    self.select_entry(entry.id)

def _delete(self) -> None:
    entry_id = self.selected_entry_id()
    if entry_id and QMessageBox.question(
        self, "删除周报内容", "确定删除当前完成内容吗？"
    ) == QMessageBox.Yes:
        week = self.selected_week()
        self.store.delete(entry_id)
        self.reload_weeks(select_week=week)

def select_entry(self, entry_id: str) -> None:
    for parent_index in range(self.entries.topLevelItemCount()):
        parent = self.entries.topLevelItem(parent_index)
        for child_index in range(parent.childCount()):
            child = parent.child(child_index)
            if child.data(0, Qt.UserRole) == entry_id:
                self.entries.setCurrentItem(child)
                return
```

`reload_weeks(select_week=None)` must rebuild from `store.weeks()`, store each ISO Monday in `Qt.UserRole`, select the requested/current row, then call `reload_entries()`. Connect `weeks.currentItemChanged` to `reload_entries` and `entries.currentItemChanged` to an editor-loading method that fills project, text, and week only for child records.

- [ ] **Step 5: Add edit/delete/focus tests**

Add these assertions to `tests/test_weekly_ui.py`:

```python
from unittest.mock import patch
from PySide6.QtWidgets import QMessageBox

def test_manager_deletes_only_selected_entry_after_confirmation(self):
    with tempfile.TemporaryDirectory() as temp:
        store = WeeklyStore(Path(temp))
        keep = store.add("Alpha", "Keep", date(2026, 8, 4))
        remove = store.add("Alpha", "Remove", date(2026, 8, 4))
        dialog = WeeklyManagerDialog(store, lambda: ["Alpha"])
        dialog.select_entry(remove.id)
        with patch("floating_memo.weekly_ui.QMessageBox.question", return_value=QMessageBox.Yes):
            dialog._delete()
        self.assertEqual([entry.id for entry in store.all()], [keep.id])
        dialog.close()

def test_dialog_defaults_and_project_parent_selection(self):
    add = WeeklyAddDialog(["Alpha"], initial_week=date(2026, 8, 4))
    self.assertTrue(add.create.isDefault())
    self.assertTrue(add.testWindowFlag(Qt.WindowStaysOnTopHint))
    add.close()
    with tempfile.TemporaryDirectory() as temp:
        store = WeeklyStore(Path(temp)); store.add("Alpha", "Done", date(2026, 8, 4))
        manager = WeeklyManagerDialog(store, lambda: ["Alpha"])
        project_parent = manager.entries.topLevelItem(0)
        self.assertFalse(bool(project_parent.flags() & Qt.ItemIsSelectable))
        self.assertTrue(manager.testWindowFlag(Qt.WindowStaysOnTopHint))
        manager.close()
```

- [ ] **Step 6: Run weekly domain and UI tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_weekly tests.test_weekly_ui -v`  
Expected: all tests PASS.

- [ ] **Step 7: Commit the weekly UI**

```powershell
git add src/floating_memo/weekly_ui.py tests/test_weekly_ui.py
git commit -m "feat: add weekly report dialogs"
```

---

### Task 6: Application, Tray, and Transactional Hotkey Integration

**Files:**
- Modify: `src/floating_memo/app.py:1-60,238-392`
- Modify: `tests/test_app.py`

**Interfaces:**
- Consumes: `ProjectService`, `WeeklyStore`, `WeeklyAddDialog`, `WeeklyManagerDialog`, `DEFAULT_HOTKEYS`.
- Adds: `CommandBridge.weekly_add = Signal()`.
- Adds: `MemoApplication.add_weekly()` and `MemoApplication.manage_weekly()`.
- Changes: `HotkeyRegistry.replace(shortcuts)` is transactional and skips empty shortcuts.

- [ ] **Step 1: Write failing registry rollback and command tests**

Extend `tests/test_app.py`:

```python
def test_hotkey_registry_failure_keeps_old_handles(self):
    class FakeKeyboard:
        def __init__(self): self.added, self.removed = [], []
        def add_hotkey(self, shortcut, callback):
            if shortcut == "ctrl+bad": raise ValueError("conflict")
            handle = f"handle-{shortcut}-{len(self.added)}"
            self.added.append(handle); return handle
        def remove_hotkey(self, handle): self.removed.append(handle)
    keyboard = FakeKeyboard(); registry = HotkeyRegistry(keyboard)
    registry.replace({"ctrl+a": lambda: None})
    old_handles = list(registry.handles)
    with self.assertRaisesRegex(RuntimeError, "weekly_add"):
        registry.replace(
            {"ctrl+b": lambda: None, "ctrl+bad": lambda: None},
            {"ctrl+b": "manage", "ctrl+bad": "weekly_add"},
        )
    self.assertEqual(registry.handles, old_handles)
    self.assertNotIn(old_handles[0], keyboard.removed)

def test_add_weekly_closes_dialog_but_does_not_quit_application(self):
    application = MemoApplication.__new__(MemoApplication)
    application.weekly_store = SimpleNamespace(add=lambda *args: setattr(application, "added", args))
    application.project_service = SimpleNamespace(projects=lambda: ["Alpha"])
    application.qt = SimpleNamespace(quit=lambda: setattr(application, "quit_called", True))
    application.quit_called = False
    application.refresh = Mock()
    class FakeDialog:
        def __init__(self, projects): self.projects = projects
        def raise_(self): pass
        def activateWindow(self): pass
        def exec(self): return 1
        def values(self): return ("Alpha", "Done", date(2026, 8, 3))
    application._exec_foreground = lambda dialog: dialog.exec()
    with patch("floating_memo.app.WeeklyAddDialog", FakeDialog):
        application.add_weekly()
    self.assertEqual(application.added, ("Alpha", "Done", date(2026, 8, 3)))
    self.assertFalse(application.quit_called)
    application.refresh.assert_not_called()

def test_command_bridge_exposes_weekly_add_signal(self):
    bridge = app_module.CommandBridge()
    self.assertTrue(hasattr(bridge, "weekly_add"))
```

Import `date` from `datetime` and `Mock` from `unittest.mock`. The existing `tests/test_hotkeys.py` default assertion verifies the exact weekly registration string; `refresh.assert_not_called()` verifies weekly creation is excluded from overlay redraws.

- [ ] **Step 2: Run app tests and verify failures**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_app -v`  
Expected: FAIL because weekly commands and transactional replacement do not exist.

- [ ] **Step 3: Make hotkey replacement transactional**

```python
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
```

- [ ] **Step 4: Compose weekly services and add tray/bridge actions**

In `MemoApplication.__init__`:

```python
self.store = MemoStore(root)
self.weekly_store = WeeklyStore(root)
self.project_service = ProjectService(self.store, self.weekly_store)
```

Connect `self.commands.weekly_add` to `self.add_weekly`. Add tray entries `新增周报内容` and `周报管理` next to memo creation/management. Change `projects()` to construct `ProjectDialog(self.project_service, self.refresh)`.

- [ ] **Step 5: Implement foreground-safe weekly commands**

```python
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
    dialog = WeeklyManagerDialog(self.weekly_store, self.project_service.projects)
    self._exec_foreground(dialog)
```

Do not call `refresh()` from either method; this is the assertion that keeps weekly mutations out of overlay redraws.

- [ ] **Step 6: Register the weekly action and save shortcut settings safely**

Build keys from `DEFAULT_HOTKEYS`, add:

```python
"weekly_add": self.commands.weekly_add.emit,
```

Refactor registration to accept explicit values and implement save rollback exactly:

```python
def register_hotkeys(self, overrides=None):
    if not hasattr(self, "hotkey_registry"):
        import keyboard
        self.hotkey_registry = HotkeyRegistry(keyboard)
    keys = {**DEFAULT_HOTKEYS, **(overrides if overrides is not None else (self.config.hotkeys or {}))}
    actions = {
        "add": self.commands.add.emit, "manage": self.commands.manage.emit,
        "toggle": self.commands.toggle.emit, "weekly_add": self.commands.weekly_add.emit,
        "up": lambda: self.commands.move.emit(0, -16), "down": lambda: self.commands.move.emit(0, 16),
        "left": lambda: self.commands.move.emit(-16, 0), "right": lambda: self.commands.move.emit(16, 0),
        "opacity_up": lambda: self.commands.opacity.emit(.05),
        "opacity_down": lambda: self.commands.opacity.emit(-.05),
    }
    shortcuts = {keys[name]: callback for name, callback in actions.items() if keys[name]}
    labels = {keys[name]: name for name in actions if keys[name]}
    self.hotkey_registry.replace(shortcuts, labels)

def hotkeys(self):
    previous = dict(self.config.hotkeys or {})
    dialog = HotkeyDialog(previous)
    if not self._exec_foreground(dialog):
        return
    values = dialog.values()
    errors = validate_hotkeys(values)
    if errors:
        raise ValueError("快捷键设置存在冲突")
    self.register_hotkeys(values)
    try:
        self.config.hotkeys = values
        self.store.save_config(self.config)
    except Exception:
        self.config.hotkeys = previous
        self.register_hotkeys(previous)
        raise
```

- [ ] **Step 7: Add an application command error boundary**

Introduce a small wrapper used by tray actions and bridge slots:

```python
def report_errors(self, operation):
    def wrapped(*args):
        try:
            return operation(*args)
        except Exception as error:
            self.tray.showMessage(PRODUCT_NAME, str(error))
            return None
    return wrapped
```

Connect both tray and bridge entry points through the wrapper:

```python
self.commands.weekly_add.connect(self.report_errors(self.add_weekly))

for text, fn in [
    ("添加条目", self.add), ("新增周报内容", self.add_weekly),
    ("项目管理", self.projects), ("管理条目", self.manage),
    ("周报管理", self.manage_weekly), ("外观设置", self.settings),
    ("快捷键管理", self.hotkeys), ("显示/隐藏", self.toggle),
]:
    action = QAction(text, self.menu)
    action.triggered.connect(self.report_errors(fn))
    self.menu.addAction(action)
```

Do not also connect `weekly_add` directly to `add_weekly`, which would execute the command twice.

- [ ] **Step 8: Run app and complete regression tests**

Run: `.\.venv\Scripts\python.exe -m unittest tests.test_app tests.test_ui tests.test_weekly_ui -v`  
Expected: all tests PASS, including the existing refresh-gate test.

- [ ] **Step 9: Commit application integration**

```powershell
git add src/floating_memo/app.py tests/test_app.py
git commit -m "feat: integrate weekly reports with tray and hotkeys"
```

---

### Task 7: Portable Packaging, Documentation, and End-to-End Verification

**Files:**
- Create: `data/weekly_reports.example.json`
- Modify: `build.ps1`
- Modify: `README.md`
- Test: all `tests/*.py`

**Interfaces:**
- Produces: an empty portable `data/weekly_reports.json` beside `data/memos.json` in `dist/StickyTodo`.
- Documents: tray commands, default shortcut, week rules, direct JSON schema, and upgrade behavior.

- [ ] **Step 1: Add the empty example and packaging copy**

Create `data/weekly_reports.example.json`:

```json
[]
```

Append beside the memo copy in `build.ps1`:

```powershell
Copy-Item .\data\weekly_reports.example.json .\dist\StickyTodo\data\weekly_reports.json -Force
```

- [ ] **Step 2: Document the feature and data contract**

Add README sections covering:

```markdown
## 周报管理

- 托盘菜单“新增周报内容”或 `Ctrl+Alt+W`：记录一条已完成内容。
- 周次按周一至周日计算，可选择历史周补录。
- 托盘菜单“周报管理”：按周和项目查看、修改、移动或删除条目。
- 周报只用于回顾，不显示在桌面便利贴中。

周报保存在 `data/weekly_reports.json`。项目与备忘共享；重命名会同步历史周报，删除项目会把相关内容迁移到“未分类”。程序关闭时可直接编辑该 UTF-8 JSON 文件，也可由 Codex 或 Claude Code 写入。

## 快捷键录入

在“快捷键管理”中点击“录入”后直接按组合键；Esc 取消，Delete/Backspace 清空。重复组合键或没有修饰键的组合不会被保存。
```

- [ ] **Step 3: Run the complete automated suite**

Run: `$env:QT_QPA_PLATFORM='offscreen'; .\.venv\Scripts\python.exe -m unittest discover -s tests -v`  
Expected: all tests PASS with zero errors/failures.

- [ ] **Step 4: Build the portable directory**

Run: `.\build.ps1`  
Expected: `dist\StickyTodo\StickyTodo.exe`, `dist\StickyTodo\data\memos.json`, and `dist\StickyTodo\data\weekly_reports.json` all exist.

- [ ] **Step 5: Perform Windows manual acceptance checks**

Run `dist\StickyTodo\StickyTodo.exe` and verify in this order:

1. Existing memos and projects still load; the overlay does not redraw every 1.5 seconds.
2. `Ctrl+Alt+W` opens the weekly add dialog above other windows with focus.
3. Enter creates one weekly entry, closes only the dialog, and leaves the tray icon alive.
4. The weekly manager shows the current week on the left and project-grouped entries on the right.
5. Backfill an earlier week, edit its content, move it to another week, and delete it after confirmation.
6. Rename a project and confirm memo plus weekly history both change; delete it and confirm both move to `未分类`.
7. Capture a new shortcut directly, cancel once to restore the old value, then save once and confirm it registers.
8. Try a duplicate shortcut and a plain letter; both remain unsaved with row-level explanations.
9. Confirm no weekly entry appears in the desktop overlay.
10. Exit and relaunch; all weekly data and shortcut settings persist.

- [ ] **Step 6: Commit packaging and documentation**

```powershell
git add data/weekly_reports.example.json build.ps1 README.md
git commit -m "docs: package and explain weekly reports"
```

- [ ] **Step 7: Record final verification state**

Run: `git status --short`  
Expected: no output. Record the full test count and the portable build path in the implementation handoff; do not claim completion if any manual acceptance check remains unverified.

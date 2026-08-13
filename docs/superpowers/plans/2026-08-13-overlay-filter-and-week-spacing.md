# Active Todo Overlay and Weekly Spacing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent weekly rows from overlapping, show only active todos on the desktop overlay, and automatically hide the overlay when no active todos remain without losing the user's portable data.

**Architecture:** Keep `MemoStore.ordered()` as the complete source for management and CLI consumers, and filter resolved memos only inside `Overlay.reload()`. Treat `AppConfig.visible` as the persisted user preference while actual overlay visibility is derived from that preference and whether active memos exist. Size weekly list items from the active font metrics so the two-line label remains correct under DPI and font changes.

**Tech Stack:** Python 3.12, PySide6/Qt Widgets, `unittest`, PyInstaller, PowerShell, JSON portable storage.

## Global Constraints

- Windows-only desktop application; do not add new runtime dependencies.
- Completed memos remain in `data/memos.json` and remain visible in `ManageDialog`.
- The desktop overlay renders only memos where `resolved is False`.
- If no unresolved memos exist, the overlay is hidden without changing `AppConfig.visible`.
- If `AppConfig.visible` is false, data changes must not show the overlay.
- Existing `dist/StickyTodo/data/memos.json`, `weekly_reports.json`, and `config.json` must survive rebuilding byte-for-byte.
- Personal data, migration backups, `dist/`, and `backups/` remain excluded from Git.

---

### Task 1: Give Weekly List Rows a Font-Aware Height

**Files:**
- Modify: `src/floating_memo/weekly_ui.py:147-149,202-217`
- Test: `tests/test_weekly_ui.py`

**Interfaces:**
- Consumes: `QListWidget.fontMetrics().lineSpacing()` and existing two-line week labels.
- Produces: `WeeklyManagerDialog.weeks` with `spacing() == 6` and each item `sizeHint().height()` large enough for two text lines plus vertical padding.

- [ ] **Step 1: Write the failing regression test**

Add this test to `WeeklyUiTests`:

```python
def test_week_rows_reserve_two_lines_and_visible_spacing(self):
    with tempfile.TemporaryDirectory() as temp:
        store = WeeklyStore(Path(temp))
        store.add("Alpha", "First", date(2026, 8, 3))
        store.add("Alpha", "Second", date(2026, 8, 10))
        dialog = WeeklyManagerDialog(
            store,
            lambda: ["Alpha", "未分类"],
            today=date(2026, 8, 10),
        )
        dialog.show()
        self.app.processEvents()

        line_height = dialog.weeks.fontMetrics().lineSpacing()
        self.assertEqual(dialog.weeks.spacing(), 6)
        self.assertGreaterEqual(
            dialog.weeks.item(0).sizeHint().height(),
            line_height * 2 + 12,
        )
        self.assertGreaterEqual(
            dialog.weeks.visualItemRect(dialog.weeks.item(1)).top()
            - dialog.weeks.visualItemRect(dialog.weeks.item(0)).bottom(),
            6,
        )
        dialog.close()
```

- [ ] **Step 2: Run the test and verify the current implementation fails**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_weekly_ui.WeeklyUiTests.test_week_rows_reserve_two_lines_and_visible_spacing -v
```

Expected: FAIL because `weeks.spacing()` is `0` and the item has no explicit two-line size hint.

- [ ] **Step 3: Implement font-aware row sizing**

Import `QSize` from `PySide6.QtCore`, configure the list once, and set each item height during reload:

```python
from PySide6.QtCore import QDate, QSize, Qt

# WeeklyManagerDialog.__init__
self.weeks = QListWidget()
self.weeks.setMinimumWidth(220)
self.weeks.setSpacing(6)

# WeeklyManagerDialog.reload_weeks, after QListWidgetItem creation
line_height = self.weeks.fontMetrics().lineSpacing()
item.setSizeHint(QSize(0, line_height * 2 + 12))
```

- [ ] **Step 4: Run weekly UI tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_weekly_ui -v
```

Expected: all weekly UI tests PASS.

- [ ] **Step 5: Commit the isolated fix**

```powershell
git add src/floating_memo/weekly_ui.py tests/test_weekly_ui.py
git commit -m "fix: space weekly manager rows"
```

---

### Task 2: Filter Completed Todos and Derive Overlay Visibility

**Files:**
- Modify: `src/floating_memo/app.py:193-256,383-415`
- Test: `tests/test_ui.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: `MemoStore.ordered() -> list[Memo]`, `Memo.resolved`, and `AppConfig.visible`.
- Produces: `Overlay.active_memos() -> list[Memo]`, `Overlay.reload() -> None`, and `MemoApplication.toggle() -> None` with persisted user visibility preference.

- [ ] **Step 1: Write failing overlay filtering tests**

Add the following tests to the existing Qt UI test class in `tests/test_ui.py`:

```python
def test_overlay_renders_only_unresolved_memos_and_active_projects(self):
    with tempfile.TemporaryDirectory() as temp:
        store = MemoStore(Path(temp))
        completed = store.add("Finished Project", "Already done")
        store.set_resolved(completed.id, True)
        store.add("Active Project", "Still open")
        config = store.load_config()
        config.visible = True

        overlay = Overlay(store, config)
        self.app.processEvents()

        visible_text = []
        for index in range(overlay.layout.count()):
            widget = overlay.layout.itemAt(index).widget()
            if isinstance(widget, QLabel):
                visible_text.append(widget.text())
            elif isinstance(widget, MemoRow):
                visible_text.append(widget.memo.text)
        self.assertIn("ACTIVE PROJECT", visible_text)
        self.assertIn("Still open", visible_text)
        self.assertNotIn("FINISHED PROJECT", visible_text)
        self.assertNotIn("Already done", visible_text)
        overlay.close()

def test_overlay_auto_hides_without_active_memos_and_reappears_on_restore(self):
    with tempfile.TemporaryDirectory() as temp:
        store = MemoStore(Path(temp))
        memo = store.add("Project", "Task")
        config = store.load_config()
        config.visible = True
        overlay = Overlay(store, config)
        self.app.processEvents()
        self.assertTrue(overlay.isVisible())

        store.set_resolved(memo.id, True)
        overlay.reload()
        self.app.processEvents()
        self.assertFalse(overlay.isVisible())
        self.assertTrue(config.visible)

        store.set_resolved(memo.id, False)
        overlay.reload()
        self.app.processEvents()
        self.assertTrue(overlay.isVisible())
        overlay.close()

def test_overlay_stays_hidden_when_user_visibility_preference_is_off(self):
    with tempfile.TemporaryDirectory() as temp:
        store = MemoStore(Path(temp))
        store.add("Project", "Task")
        config = store.load_config()
        config.visible = False

        overlay = Overlay(store, config)
        overlay.reload()
        self.app.processEvents()

        self.assertFalse(overlay.isVisible())
        overlay.close()
```

- [ ] **Step 2: Run the overlay tests and verify they fail for the intended reasons**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_overlay_renders_only_unresolved_memos_and_active_projects tests.test_ui.ManageDialogTests.test_overlay_auto_hides_without_active_memos_and_reappears_on_restore tests.test_ui.ManageDialogTests.test_overlay_stays_hidden_when_user_visibility_preference_is_off -v
```

Expected: FAIL because resolved rows are rendered, the empty state remains visible, and construction calls `show()` regardless of `config.visible`.

- [ ] **Step 3: Implement filtering and derived visibility in `Overlay`**

Add an explicit active-memo boundary and use it in `reload()`:

```python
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
    fg = rgba(self.config.foreground, self.config.foreground_opacity)
    memos = self.active_memos()
    current = None
    margins = self.layout.contentsMargins()
    row_width = self.config.overlay_width - margins.left() - margins.right()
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
```

In `Overlay.__init__`, remove the unconditional `self.show()` because `reload()` now owns actual visibility. Move the window before calling `reload()` so an enabled overlay cannot flash at the default screen position:

```python
self.layout = QVBoxLayout(self)
self.layout.setContentsMargins(22, 16, 22, 16)
self.layout.setSpacing(0)
self.apply_appearance()
self.move(config.x, config.y)
self.reload()
apply_click_through(self)
```

Remove the obsolete empty-state label because an empty overlay is never shown.

- [ ] **Step 4: Write a failing application toggle persistence test**

Add to `tests/test_app.py`:

```python
def test_toggle_persists_user_visibility_preference_and_reloads_overlay(self):
    application = MemoApplication.__new__(MemoApplication)
    application.config = AppConfig(visible=True)
    application.overlay = Mock()
    application._save_config = Mock()

    application.toggle()

    self.assertFalse(application.config.visible)
    application.overlay.reload.assert_called_once_with()
    application._save_config.assert_called_once_with()
```

- [ ] **Step 5: Run the toggle test and verify it fails**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_app.AppTests.test_toggle_persists_user_visibility_preference_and_reloads_overlay -v
```

Expected: FAIL because the current method toggles the widget directly and does not save `config.visible`.

- [ ] **Step 6: Persist the user preference in `MemoApplication.toggle()`**

Replace the direct widget toggle with:

```python
def toggle(self):
    self.config.visible = not self.config.visible
    self.overlay.reload()
    self._save_config()
```

This ensures auto-hide never mutates the preference, while explicit tray/hotkey toggles do.

- [ ] **Step 7: Prove management still includes completed memos**

Add to `tests/test_ui.py`:

```python
def test_manage_dialog_keeps_completed_memos_visible(self):
    with tempfile.TemporaryDirectory() as temp:
        store = MemoStore(Path(temp))
        memo = store.add("Project", "Completed task")
        store.set_resolved(memo.id, True)

        dialog = ManageDialog(store, lambda: None)

        self.assertEqual(dialog.list.count(), 1)
        self.assertEqual(
            dialog.list.item(0).data(Qt.UserRole),
            memo.id,
        )
        dialog.close()
```

- [ ] **Step 8: Run focused UI and application tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui tests.test_app -v
```

Expected: all UI and application tests PASS.

- [ ] **Step 9: Commit the overlay behavior**

```powershell
git add src/floating_memo/app.py tests/test_ui.py tests/test_app.py
git commit -m "feat: show only active desktop todos"
```

---

### Task 3: Verify Portable Data Migration and Build the Updated App

**Files:**
- Verify: `build.ps1`
- Verify: `scripts/portable_data.ps1`
- Verify ignored runtime files: `dist/StickyTodo/data/memos.json`, `dist/StickyTodo/data/weekly_reports.json`, `dist/StickyTodo/config.json`
- Create ignored backup directory: `backups/overlay-filter-migration-<timestamp>/`

**Interfaces:**
- Consumes: the current portable data files and `scripts/portable_data.ps1` backup/restore behavior.
- Produces: a rebuilt `dist/StickyTodo/StickyTodo.exe` with the exact pre-build memo, weekly-report, and configuration files restored.

- [ ] **Step 1: Confirm no StickyTodo process is writing the data files**

Run:

```powershell
$process = Get-Process -Name StickyTodo -ErrorAction SilentlyContinue
if ($process) { throw '请先关闭正在运行的 StickyTodo，再进行数据迁移构建。' }
```

Expected: no output and exit code `0`. If running, stop and ask the user to close it; do not terminate it automatically.

- [ ] **Step 2: Record a private pre-build manifest and backup**

Run:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backup = Join-Path '.\backups' "overlay-filter-migration-$stamp"
New-Item -ItemType Directory -Force -Path (Join-Path $backup 'data') | Out-Null
$files = @(
  '.\dist\StickyTodo\data\memos.json',
  '.\dist\StickyTodo\data\weekly_reports.json',
  '.\dist\StickyTodo\config.json'
)
foreach ($file in $files) {
  if (Test-Path -LiteralPath $file) {
    $relative = $file.Substring('.\dist\StickyTodo\'.Length)
    $target = Join-Path $backup $relative
    New-Item -ItemType Directory -Force -Path (Split-Path $target -Parent) | Out-Null
    Copy-Item -LiteralPath $file -Destination $target -Force
  }
}
Get-ChildItem -LiteralPath $backup -Recurse -File |
  Get-FileHash -Algorithm SHA256 |
  Select-Object Path, Hash |
  ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $backup 'manifest.json')
Set-Content -Encoding UTF8 '.\backups\latest-overlay-filter-migration.txt' $backup
```

Expected: an ignored timestamped backup containing only local portable data and its hash manifest.

- [ ] **Step 3: Record the current memo and weekly entry counts through production stores**

Run:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -c "from pathlib import Path; from floating_memo.store import MemoStore; from floating_memo.weekly import WeeklyStore; root=Path(r'dist\StickyTodo'); print('memos', len(MemoStore(root).ordered())); print('weekly', len(WeeklyStore(root).all()))"
```

Expected: valid non-negative counts; save the displayed values for post-build comparison.

- [ ] **Step 4: Run the full automated suite and syntax compilation**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q src main.py memoctl.py
git diff --check
```

Expected: all tests PASS, compilation exits `0`, and `git diff --check` prints no errors.

- [ ] **Step 5: Build the portable application with data preservation enabled**

Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Expected: exit code `0` and `Portable app: dist\StickyTodo\StickyTodo.exe`.

- [ ] **Step 6: Compare restored files byte-for-byte with the private backup**

Run:

```powershell
$backup = Get-Content -Raw -Encoding UTF8 '.\backups\latest-overlay-filter-migration.txt'
$backup = $backup.Trim()
$pairs = @(
  @((Join-Path $backup 'data\memos.json'), '.\dist\StickyTodo\data\memos.json'),
  @((Join-Path $backup 'data\weekly_reports.json'), '.\dist\StickyTodo\data\weekly_reports.json'),
  @((Join-Path $backup 'config.json'), '.\dist\StickyTodo\config.json')
)
foreach ($pair in $pairs) {
  if (Test-Path -LiteralPath $pair[0]) {
    $before = (Get-FileHash -LiteralPath $pair[0] -Algorithm SHA256).Hash
    $after = (Get-FileHash -LiteralPath $pair[1] -Algorithm SHA256).Hash
    if ($before -ne $after) { throw "迁移校验失败: $($pair[1])" }
  }
}
Write-Output 'portable_data_hashes_match=true'
```

Expected: `portable_data_hashes_match=true`.

- [ ] **Step 7: Re-read the rebuilt portable data with production stores**

Run the same count command from Step 3.

Expected: memo and weekly counts exactly match the values recorded before the build.

- [ ] **Step 8: Inspect Git scope and commit only source/test changes if any remain**

Run:

```powershell
git status --short
git check-ignore -v backups/ dist/StickyTodo/data/memos.json dist/StickyTodo/config.json
```

Expected: no personal data appears as tracked or untracked; `backups/` and `dist/` report matching `.gitignore` rules. If implementation commits from Tasks 1 and 2 already contain every source change, do not create an empty commit.

---

### Task 4: Final Review and User Handoff

**Files:**
- Review: all commits since `252257c`
- Deliver: `dist/StickyTodo/StickyTodo.exe`

**Interfaces:**
- Consumes: completed implementation commits and rebuilt portable package.
- Produces: verified handoff with exact executable path, test count, data counts, hashes, and any remaining manual checks.

- [ ] **Step 1: Review the final diff for scope and data leakage**

Run:

```powershell
git diff --stat 252257c..HEAD
git diff --check 252257c..HEAD
git status -sb
git ls-files backups dist data/memos.json config.json
```

Expected: only source, tests, and documentation are tracked; the final command returns no private runtime data paths.

- [ ] **Step 2: Run the final verification suite fresh**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q src main.py memoctl.py
```

Expected: all tests PASS and compilation exits `0`.

- [ ] **Step 3: Report the manual Windows checks still required**

Ask the user to double-click `dist\StickyTodo\StickyTodo.exe` and verify:

1. The weekly manager's left weeks have visible separation and no overlap.
2. Completed todos and fully completed projects are absent from the desktop overlay.
3. The management dialog still lists completed todos.
4. Completing the last active todo hides the overlay.
5. Restoring or adding an active todo shows it again unless the user explicitly selected “显示/隐藏” to hide it.

Do not claim these GUI interactions were manually verified unless they were actually exercised on the user's desktop.

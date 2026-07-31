# Floating Memo DPI-Safe Row Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate management-row clipping and overlay text/project overlap at every memo-spacing value by measuring the real styled and wrapped content height.

**Architecture:** Scope the management list item style so Qt does not subtract global item padding from custom widgets. Give `MemoRow` an explicit width-aware measurement method and make project-heading padding part of its size hint instead of stylesheet margins.

**Tech Stack:** Python 3.12, PySide6 Qt Widgets, `QFontMetrics`, `unittest`, Qt offscreen platform, PyInstaller.

## Global Constraints

- Memo spacing remains exactly 0–16px, increasing from left to right.
- 0px means no extra blank space and must retain a complete font line height.
- 16px adds exactly 16px beneath a memo row.
- Memo rows must never overlap one another or a project heading.
- Management rows must remain unclipped with the production `QListWidget::item` style active.
- Existing config fields, memo data, project behavior, priorities, completion state, window sizing, colors, transparency, hotkeys, and startup behavior remain unchanged.
- The workspace has no Git metadata, so commit checkpoints are skipped.

---

### Task 1: Production-styled management list geometry

**Files:**
- Modify: `tests/test_ui.py`
- Modify: `src/floating_memo/ui.py`

**Interfaces:**
- Produces: `ManageDialog.list` with object name `memoList`.
- Produces: `ManageDialog._resize_rows() -> None`.
- Consumes: existing `ManageMemoRow.set_available_width(width: int)`.

- [ ] **Step 1: Write a failing production-style regression test**

Apply the production list style before creating the dialog:

```python
self.app.setStyleSheet(
    "QListWidget::item { padding: 10px 8px; margin: 1px 0; }"
)
dialog = ManageDialog(store, lambda: None)
dialog.show()
self.app.processEvents()
item = dialog.list.item(0)
row = dialog.list.itemWidget(item)
self.assertGreaterEqual(row.height(), row.sizeHint().height())
self.assertGreaterEqual(
    dialog.list.visualItemRect(item).height(),
    row.sizeHint().height(),
)
```

Restore the prior application stylesheet in `finally`.

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_manage_rows_are_not_clipped_by_production_item_padding -v
```

Expected: FAIL because the item is 40px while its custom widget receives only 18px.

- [ ] **Step 3: Scope the management item style**

Set the object name immediately after creating the list:

```python
self.list.setObjectName("memoList")
self.list.setStyleSheet(
    "QListWidget#memoList::item { padding: 0; margin: 0; }"
)
```

Keep `self.list.setSpacing(6)`. Do not alter the global stylesheet used by ordinary lists.

- [ ] **Step 4: Centralize row resizing**

Extract:

```python
def _resize_rows(self):
    width = max(240, self.list.viewport().width() - 12)
    for index in range(self.list.count()):
        item = self.list.item(index)
        row = self.list.itemWidget(item)
        if row is not None:
            row.set_available_width(width)
            item.setSizeHint(row.sizeHint())
```

Call it after `reload()` has attached every widget and from `resizeEvent()`.

- [ ] **Step 5: Run focused and complete UI tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui -v
```

Expected: all UI tests PASS.

### Task 2: Width-aware memo row height and project separation

**Files:**
- Modify: `tests/test_ui.py`
- Modify: `src/floating_memo/app.py`

**Interfaces:**
- Produces: `MemoRow.set_available_width(width: int) -> None`.
- Produces: `MemoRow.required_content_height(width: int) -> int`.
- Consumes: `Overlay.config.overlay_width` and `Overlay.config.memo_spacing`.

- [ ] **Step 1: Write failing row-height and monotonic-spacing tests**

Build equal rows at spacing 0 and 16 and assert:

```python
row_zero.set_available_width(292)
row_sixteen.set_available_width(292)
self.assertGreaterEqual(
    row_zero.height(),
    row_zero.text.fontMetrics().lineSpacing(),
)
self.assertEqual(row_sixteen.height() - row_zero.height(), 16)
```

Use a long Chinese memo and assert its row height is greater than a short memo at the same width and spacing.

- [ ] **Step 2: Write a failing project-heading separation test**

Create two projects in one overlay and inspect layout geometries:

```python
first_project_last_row = overlay.layout.itemAt(2).widget()
second_title = overlay.layout.itemAt(3).widget()
self.assertGreaterEqual(
    second_title.geometry().top(),
    first_project_last_row.geometry().bottom() + 1,
)
```

Also assert the last row's text height fits within its row geometry at 0px spacing.

- [ ] **Step 3: Run focused tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_overlay_spacing_is_extra_space_not_line_height tests.test_ui.ManageDialogTests.test_overlay_long_text_and_project_titles_never_overlap -v
```

Expected: FAIL because `MemoRow` has no width-aware measurement API and project titles still use stylesheet margins.

- [ ] **Step 4: Implement explicit memo-row measurement**

Store the text label as `self.text`. Compute the remaining body width after fixed labels and layout spacing. Use:

```python
text_rect = self.text.fontMetrics().boundingRect(
    0,
    0,
    text_width,
    10000,
    Qt.TextWordWrap,
    self.memo.text,
)
text_height = max(self.text.fontMetrics().lineSpacing(), text_rect.height())
```

Set the text label width and height, then set the row height to the maximum child line height plus top/bottom margins. The configured `spacing` is only the bottom margin.

- [ ] **Step 5: Pass the available width from `Overlay.reload()`**

Compute:

```python
margins = self.layout.contentsMargins()
row_width = self.config.overlay_width - margins.left() - margins.right()
```

Call `row.set_available_width(row_width)` before adding each `MemoRow`.

- [ ] **Step 6: Replace title stylesheet margins with measured contents margins**

Use:

```python
title.setContentsMargins(0, 6, 0, 1)
title.setMinimumHeight(title.fontMetrics().lineSpacing() + 7)
```

Keep color, letter spacing, transparent background, and border styling, but remove `margin-top` and `margin-bottom`.

- [ ] **Step 7: Run complete tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: all tests PASS.

### Task 3: Verification and portable build

**Files:**
- Verify: `src/floating_memo/app.py`
- Verify: `src/floating_memo/ui.py`
- Verify: `tests/test_ui.py`
- Create: `outputs/FloatingMemo-v18/`

**Interfaces:**
- Consumes the corrected source tree and v17 user data.
- Produces a separate v18 portable directory.

- [ ] **Step 1: Compile source and tests**

Run:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m compileall -q src tests main.py memoctl.py
```

Expected: exit code 0.

- [ ] **Step 2: Build with the existing script**

Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

Expected: PyInstaller exits 0 and creates `dist/FloatingMemo/FloatingMemo.exe`.

- [ ] **Step 3: Create v18 without overwriting v17**

Copy `dist/FloatingMemo` to `outputs/FloatingMemo-v18`, then copy:

```text
outputs/FloatingMemo-v17/data/memos.json
outputs/FloatingMemo-v17/config.json
```

into the corresponding v18 paths.

- [ ] **Step 4: Verify synchronized data and final tests**

Load `MemoStore(Path("outputs/FloatingMemo-v18"))`, confirm it contains the same memo count as v17, and rerun:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Expected: all tests PASS and v18 contains the v17 memo count.

# Floating Memo Live Appearance and Spacing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix overlapping rows in memo management and add persistent, live-preview controls for overlay memo spacing, width, and minimum height with complete cancel rollback.

**Architecture:** Add bounded layout fields to `AppConfig`, render management entries through a dedicated multi-line widget, and make `Overlay` consume all geometry from configuration. `MemoApplication` owns a copied pre-dialog snapshot and applies dialog-emitted draft values for preview; save persists once, while every reject path restores the snapshot.

**Tech Stack:** Python 3.12, PySide6 Qt Widgets, `dataclasses`, `unittest`, Qt offscreen platform.

## Global Constraints

- Memo spacing range is exactly 0–16px and defaults to 0px.
- Overlay width range is exactly 280–800px and defaults to 380px.
- Overlay minimum height range is exactly 160–900px and defaults to 160px.
- Configured height is a minimum; content must always be fully visible.
- Management row gap is 6px and title-to-body gap is 4px.
- Preview changes must not write `config.json`.
- Save persists the final preview exactly once.
- Cancel, Esc, and window close restore the complete pre-dialog appearance.
- Existing memo data, project behavior, hotkeys, startup behavior, sorting, priority, and completion semantics remain unchanged.
- The repository currently has no `.git` directory; commit steps are documented but skipped unless the user later initializes Git.

---

### Task 1: Bounded layout configuration

**Files:**
- Modify: `src/floating_memo/models.py`
- Modify: `tests/test_store.py`

**Interfaces:**
- Produces: `AppConfig.memo_spacing: int`, `AppConfig.overlay_width: int`, and `AppConfig.overlay_min_height: int`.
- Produces: `AppConfig.normalize_appearance() -> None`, which clamps the three layout fields in place.
- Consumes: existing `AppConfig.from_dict()` and `MemoStore.save_config()`.

- [ ] **Step 1: Write failing default, persistence, and bounds tests**

Add tests that assert a new config has values `(0, 380, 160)`, that custom valid values survive `save_config()`/`load_config()`, and that loading JSON values `-1`, `5000`, and `20` produces `0`, `800`, and `160`.

```python
def test_config_has_layout_defaults_and_persists(self):
    config = self.store.load_config()
    self.assertEqual(
        (config.memo_spacing, config.overlay_width, config.overlay_min_height),
        (0, 380, 160),
    )
    config.memo_spacing = 9
    config.overlay_width = 520
    config.overlay_min_height = 310
    self.store.save_config(config)
    loaded = self.store.load_config()
    self.assertEqual(
        (loaded.memo_spacing, loaded.overlay_width, loaded.overlay_min_height),
        (9, 520, 310),
    )

def test_config_clamps_invalid_layout_values_on_load(self):
    self.store.config_path.write_text(
        '{"memo_spacing": -1, "overlay_width": 5000, "overlay_min_height": 20}',
        encoding="utf-8",
    )
    loaded = self.store.load_config()
    self.assertEqual(
        (loaded.memo_spacing, loaded.overlay_width, loaded.overlay_min_height),
        (0, 800, 160),
    )
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m unittest tests.test_store.MemoStoreTests.test_config_has_layout_defaults_and_persists tests.test_store.MemoStoreTests.test_config_clamps_invalid_layout_values_on_load -v
```

Expected: FAIL because `AppConfig` has no layout fields.

- [ ] **Step 3: Add fields and normalization**

Implement exact integer defaults and clamp them from `from_dict()`:

```python
memo_spacing: int = 0
overlay_width: int = 380
overlay_min_height: int = 160

def normalize_appearance(self) -> None:
    self.memo_spacing = max(0, min(16, int(self.memo_spacing)))
    self.overlay_width = max(280, min(800, int(self.overlay_width)))
    self.overlay_min_height = max(160, min(900, int(self.overlay_min_height)))
```

Call `config.normalize_appearance()` before returning from `from_dict()`.

- [ ] **Step 4: Run the focused tests and full store suite**

Run:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m unittest tests.test_store -v
```

Expected: all store tests PASS.

- [ ] **Step 5: Commit checkpoint**

If Git exists:

```powershell
git add src/floating_memo/models.py tests/test_store.py
git commit -m "feat: persist overlay layout settings"
```

Current workspace: skip because it is not a Git repository.

### Task 2: Self-sizing memo management rows

**Files:**
- Modify: `src/floating_memo/ui.py`
- Modify: `tests/test_ui.py`

**Interfaces:**
- Produces: `ManageMemoRow(QWidget)` with `set_memo(memo) -> None` and a layout-driven `sizeHint()`.
- Consumes: `Memo`, `PRIORITY_LABELS`, and the existing item ID stored in `Qt.UserRole`.
- `ManageDialog.reload()` continues preserving selection by memo ID.

- [ ] **Step 1: Write a failing geometry regression test**

Create short and long memo rows, show the dialog offscreen, process events, and assert:

```python
short_height = dialog.list.visualItemRect(dialog.list.item(0)).height()
long_height = dialog.list.visualItemRect(dialog.list.item(1)).height()
line_height = dialog.list.fontMetrics().height()
self.assertGreaterEqual(short_height, line_height * 2 + 10)
self.assertGreater(long_height, short_height)
```

Use a long memo containing repeated Chinese text so it wraps at the list width.

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_manage_rows_reserve_height_for_body_and_wrapping -v
```

Expected: FAIL because current two-line items remain approximately 24px tall and long text does not increase row height.

- [ ] **Step 3: Implement `ManageMemoRow`**

Build a vertical widget:

```python
class ManageMemoRow(QWidget):
    def __init__(self, memo, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        self.heading = QLabel()
        self.body = QLabel()
        self.body.setWordWrap(True)
        layout.addWidget(self.heading)
        layout.addWidget(self.body)
        self.set_memo(memo)

    def set_memo(self, memo):
        state = "✓" if memo.resolved else "●"
        self.heading.setText(
            f"{state}  [{PRIORITY_LABELS[memo.priority]}] {memo.project}"
        )
        self.body.setText(memo.text)
```

Use transparent child backgrounds so the existing selected item background remains visible.

- [ ] **Step 4: Attach widgets and explicit size hints in `reload()`**

For every item:

```python
row = ManageMemoRow(memo, self.list)
item = QListWidgetItem()
item.setData(Qt.UserRole, memo.id)
item.setSizeHint(row.sizeHint())
self.list.addItem(item)
self.list.setItemWidget(item, row)
```

Set list spacing to 6px. After setting the widget, recompute the size hint once at the current viewport width so wrapped body text has the correct height.

- [ ] **Step 5: Run focused and complete UI tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui -v
```

Expected: all UI tests PASS and the long row is taller than the short row.

- [ ] **Step 6: Commit checkpoint**

If Git exists:

```powershell
git add src/floating_memo/ui.py tests/test_ui.py
git commit -m "fix: size memo management rows to their content"
```

Current workspace: skip because it is not a Git repository.

### Task 3: Configurable overlay spacing and size

**Files:**
- Modify: `src/floating_memo/app.py`
- Modify: `tests/test_ui.py`

**Interfaces:**
- Produces: `Overlay.apply_appearance() -> None`.
- Consumes: normalized `AppConfig.memo_spacing`, `overlay_width`, and `overlay_min_height`.
- `Overlay.reload()` remains the content rebuild entry point.

- [ ] **Step 1: Write failing overlay geometry tests**

Test that an overlay using width 520, minimum height 310, and spacing 7 reports:

```python
self.assertEqual(overlay.width(), 520)
self.assertGreaterEqual(overlay.height(), 310)
self.assertEqual(first_row.layout().contentsMargins().bottom(), 7)
```

Add enough long memos with a small configured minimum height and assert the resulting overlay height is greater than the minimum.

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_overlay_applies_configured_geometry_and_spacing tests.test_ui.ManageDialogTests.test_overlay_grows_beyond_minimum_height_for_content -v
```

Expected: FAIL because width is fixed at 380 and no configurable row spacing is applied.

- [ ] **Step 3: Apply appearance through one overlay method**

Add:

```python
def apply_appearance(self):
    self.config.normalize_appearance()
    self.setFixedWidth(self.config.overlay_width)
    self.setMinimumHeight(self.config.overlay_min_height)
    self.setWindowOpacity(self.config.opacity)
```

Invoke it at construction and before rebuilding content.

- [ ] **Step 4: Separate memo spacing from project spacing**

Give `MemoRow` a `spacing` argument and apply it as its bottom content margin:

```python
left, top, right = 14, 0, 0
layout.setContentsMargins(left, top, right, spacing)
```

Project heading margins remain unchanged. Pass `config.memo_spacing` when constructing every row.

- [ ] **Step 5: Preserve content-driven height**

After rebuilding widgets:

```python
self.setMinimumHeight(self.config.overlay_min_height)
self.adjustSize()
natural_height = self.sizeHint().height()
self.resize(self.config.overlay_width, max(self.config.overlay_min_height, natural_height))
```

Do not set a fixed height or maximum height.

- [ ] **Step 6: Run focused and complete UI tests**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui -v
```

Expected: all UI tests PASS.

- [ ] **Step 7: Commit checkpoint**

If Git exists:

```powershell
git add src/floating_memo/app.py tests/test_ui.py
git commit -m "feat: configure overlay spacing and dimensions"
```

Current workspace: skip because it is not a Git repository.

### Task 4: Transactional real-time settings preview

**Files:**
- Modify: `src/floating_memo/ui.py`
- Modify: `src/floating_memo/app.py`
- Modify: `tests/test_ui.py`
- Modify: `tests/test_app.py`

**Interfaces:**
- Produces: `SettingsDialog.preview_changed = Signal(dict)`.
- Produces: `SettingsDialog.values() -> dict[str, object]`.
- Produces: `MemoApplication._apply_appearance_values(values: dict[str, object]) -> None`.
- Consumes: `dataclasses.replace()` for a complete shallow copy of `AppConfig`; nested mutable fields are not modified by appearance preview.

- [ ] **Step 1: Write failing dialog signal tests**

Instantiate `SettingsDialog`, connect a list to `preview_changed`, adjust each slider and theme, and assert the latest payload includes:

```python
{
    "theme": ...,
    "opacity": ...,
    "background_opacity": ...,
    "foreground_opacity": ...,
    "background": ...,
    "foreground": ...,
    "memo_spacing": ...,
    "overlay_width": ...,
    "overlay_min_height": ...,
}
```

Assert initial construction emits nothing.

- [ ] **Step 2: Run the dialog test and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_ui.ManageDialogTests.test_settings_controls_emit_complete_preview_without_initial_emission -v
```

Expected: FAIL because `SettingsDialog` has no preview signal or layout controls.

- [ ] **Step 3: Add controls, values, and signal wiring**

Declare `preview_changed = Signal(dict)`. Add three sliders with exact ranges and config values. Implement:

```python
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
```

Connect controls only after all initial values are assigned. Theme and successful color selection call `_emit_preview()` after updating button text.

- [ ] **Step 4: Write failing application transaction tests**

Extract a testable helper or construct `MemoApplication` without entering the event loop. Patch `SettingsDialog.exec()` in two tests:

- Preview changes config and overlay, then reject: original config object values and geometry return.
- Preview then accept: final values remain and `save_config()` is called exactly once.

Use a temporary root so tests never touch real `config.json`.

- [ ] **Step 5: Run transaction tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest tests.test_app.AppTests.test_settings_cancel_restores_preview_snapshot tests.test_app.AppTests.test_settings_save_persists_preview_once -v
```

Expected: FAIL because settings are applied only after accept and rejection has no rollback.

- [ ] **Step 6: Implement snapshot, preview, save, and rollback**

Use:

```python
from dataclasses import fields, replace

def _copy_config_values(target, source):
    for field in fields(source):
        setattr(target, field.name, getattr(source, field.name))
```

In `settings()`:

```python
snapshot = replace(self.config)
dialog = SettingsDialog(self.config)
dialog.preview_changed.connect(self._apply_appearance_values)
if dialog.exec():
    self._apply_appearance_values(dialog.values())
    self.store.save_config(self.config)
else:
    _copy_config_values(self.config, snapshot)
    self.refresh()
```

`_apply_appearance_values()` assigns only the nine appearance fields, normalizes them, sets window opacity, and calls `refresh()` without saving.

- [ ] **Step 7: Run focused and full test suites**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: every test PASS with no exceptions or warnings from application logic.

- [ ] **Step 8: Commit checkpoint**

If Git exists:

```powershell
git add src/floating_memo/ui.py src/floating_memo/app.py tests/test_ui.py tests/test_app.py
git commit -m "feat: preview appearance settings transactionally"
```

Current workspace: skip because it is not a Git repository.

### Task 5: Runtime and packaged-build verification

**Files:**
- Modify only if a discovered defect requires a tested correction.
- Verify: `README.md`, `build.ps1`, `FloatingMemo.spec`.

**Interfaces:**
- Consumes the completed application and existing build workflow.
- Produces a tested local version directory without modifying existing memo data.

- [ ] **Step 1: Run syntax compilation**

Run:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m compileall -q src tests main.py memoctl.py
```

Expected: exit code 0.

- [ ] **Step 2: Run the complete automated suite again**

Run:

```powershell
$env:PYTHONPATH='src'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: all tests PASS.

- [ ] **Step 3: Perform offscreen lifecycle smoke test**

Construct the application against a temporary directory, open an overlay and settings dialog, change all new controls, reject the dialog, and close Qt objects.

Expected: exit code 0 and restored geometry/config assertions pass.

- [ ] **Step 4: Build the next portable version**

Use the existing build script only after source verification:

```powershell
.\build.ps1
```

Expected: a new `outputs/FloatingMemo-vNN` directory with `FloatingMemo.exe`, `config.json`, and `data`.

- [ ] **Step 5: Inspect packaged output**

Launch the generated executable manually and verify:

1. Management entries never overlap at 100%, 125%, and 150% Windows display scaling.
2. All appearance controls update the overlay while the dialog remains open.
3. Cancel, Esc, and window close restore the old appearance.
4. Save survives application restart.
5. A small minimum height grows when content requires more space.

- [ ] **Step 6: Commit checkpoint**

If Git exists:

```powershell
git add README.md
git commit -m "docs: describe adjustable memo appearance"
```

Current workspace: skip because it is not a Git repository.

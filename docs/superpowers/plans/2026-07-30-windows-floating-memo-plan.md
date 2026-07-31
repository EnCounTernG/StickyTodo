# Windows Floating Memo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a portable Windows floating memo app with transparent click-through overlay, tray control, shortcuts, durable project notes, and an automation CLI.

**Architecture:** A small Python package separates JSON persistence and ordering rules from Qt presentation. The GUI refreshes from the shared store; `memoctl` writes through the same atomic API. Windows-specific modules apply startup registration and click-through window styles.

**Tech Stack:** Python 3.11+, PySide6, keyboard, portalocker, pytest, PyInstaller.

## Global Constraints

- Target Windows only; package as a portable PyInstaller directory.
- Persist all user data beside the executable in `data/memos.json` and `config.json`.
- Use atomic JSON replacement and a shared local lock for all mutations.
- Overlay is always topmost and ignores ordinary mouse clicks; dialogs remain clickable.
- Support built-in color themes plus custom background color and opacity.

---

### Task 1: Create testable memo storage and configuration

**Files:**
- Create: `requirements.txt`, `src/floating_memo/__init__.py`, `src/floating_memo/models.py`, `src/floating_memo/store.py`, `tests/test_store.py`

**Interfaces:**
- Produces: `MemoStore(root: Path)`, `add(project: str, text: str) -> Memo`, `set_resolved(id: str, value: bool) -> Memo`, `ordered() -> list[Memo]`, `load_config() -> AppConfig`, `save_config(config: AppConfig) -> None`.

- [ ] **Step 1: Write failing tests** for project validation, unresolved-first ordering, resolve timestamps, and config defaults.
- [ ] **Step 2: Run** `python -m pytest tests/test_store.py -v`; expect import/attribute failures.
- [ ] **Step 3: Implement** immutable memo/config data classes and a locked, atomic JSON store.
- [ ] **Step 4: Run** `python -m pytest tests/test_store.py -v`; expect all tests passing.

### Task 2: Add agent-facing command-line interface

**Files:**
- Create: `src/floating_memo/cli.py`, `memoctl.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `MemoStore` from Task 1.
- Produces: `main(argv: Sequence[str] | None = None) -> int`; commands `add`, `list`, `resolve`, `restore`, `delete`, and `edit`.

- [ ] **Step 1: Write failing tests** that call `main` with a temporary data root and assert JSON list output and mutations.
- [ ] **Step 2: Run** `python -m pytest tests/test_cli.py -v`; expect missing-module failure.
- [ ] **Step 3: Implement** `argparse` commands with nonzero error exits and JSON output.
- [ ] **Step 4: Run** `python -m pytest tests/test_cli.py -v`; expect all tests passing.

### Task 3: Implement Windows startup and overlay style helpers

**Files:**
- Create: `src/floating_memo/windows.py`, `tests/test_windows.py`

**Interfaces:**
- Produces: `startup_command(executable: Path) -> str`, `set_startup(enabled: bool, executable: Path) -> None`, `apply_click_through(widget: QWidget) -> None`.

- [ ] **Step 1: Write failing test** for correctly quoted startup commands.
- [ ] **Step 2: Run** `python -m pytest tests/test_windows.py -v`; expect missing-module failure.
- [ ] **Step 3: Implement** command generation and guarded Windows registry/style operations.
- [ ] **Step 4: Run** `python -m pytest tests/test_windows.py -v`; expect all tests passing.

### Task 4: Build the Qt tray app, overlay, dialogs, and themes

**Files:**
- Create: `src/floating_memo/app.py`, `src/floating_memo/ui.py`, `main.py`, `tests/test_themes.py`

**Interfaces:**
- Consumes: Tasks 1 and 3.
- Produces: `THEMES`, `Overlay`, `AddDialog`, `ManageDialog`, `SettingsDialog`, `MemoApplication`.

- [ ] **Step 1: Write failing theme test** asserting every supplied theme exposes name, background, foreground, and accent.
- [ ] **Step 2: Run** `python -m pytest tests/test_themes.py -v`; expect missing-module failure.
- [ ] **Step 3: Implement** transparent mouse-through overlay, tray menu, settings, dialogs, keyboard movements, periodic store reload, and all required shortcuts.
- [ ] **Step 4: Run** `python -m pytest -v`; expect all tests passing.

### Task 5: Package and document portable deployment

**Files:**
- Create: `build.ps1`, `README.md`, `data/memos.json`

**Interfaces:**
- Consumes: `main.py` and `memoctl.py`.
- Produces: `dist/FloatingMemo/` after `powershell -ExecutionPolicy Bypass -File build.ps1`.

- [ ] **Step 1: Add** a build script that creates the portable folder with `FloatingMemo.exe`, `memoctl.exe`, data defaults, and README.
- [ ] **Step 2: Document** installation, startup, keys, theme configuration, CLI usage for Codex/Claude Code, migration, and GitHub publishing steps.
- [ ] **Step 3: Run** `python -m pytest -v` and `python memoctl.py list`; expect passing tests and `[]` JSON output.

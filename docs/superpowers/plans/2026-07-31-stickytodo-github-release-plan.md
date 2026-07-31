# StickyTodo GitHub Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish the Windows desktop application as the public `EnCounTernG/StickyTodo` repository with privacy-safe source code, Chinese documentation, screenshots, and a portable Windows release.

**Architecture:** Keep the existing Python package name `floating_memo` to avoid a needless internal migration, while changing the user-facing product and executable name to `StickyTodo`. Git tracks source, tests, documentation, and sanitized defaults; generated environments, build products, user data, and personal settings remain untracked. A versioned ZIP built from an empty data file is attached to a GitHub Release after repository creation.

**Tech Stack:** Python 3.12, PySide6, keyboard, PyInstaller, pytest, Git, GitHub

## Global Constraints

- Repository name: `StickyTodo`.
- GitHub owner: `EnCounTernG`.
- Visibility: public.
- Documentation language: Simplified Chinese.
- Include complete source, feature introduction, screenshots, and a portable Windows build.
- Never commit the user's `data/memos.json`, settings, generated build directories, virtual environment, caches, or historical output versions.
- Keep the existing Python import package `floating_memo`.
- User handles GitHub login and any two-factor authentication.

---

### Task 1: Privacy-Safe Repository Structure and Product Naming

**Files:**
- Create: `.gitignore`
- Create: `data/memos.example.json`
- Modify: `build.ps1`
- Modify: `FloatingMemo.spec`
- Modify: `src/floating_memo/windows.py`
- Modify: `src/floating_memo/cli.py`
- Modify: `src/floating_memo/app.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: Existing `MemoApplication`, startup registration helpers, and PyInstaller layout.
- Produces: A `StickyTodo.exe` build whose bundled `data/memos.json` starts as `[]`, while retaining existing `floating_memo` Python imports.

- [ ] **Step 1: Add failing product-name tests**

Add assertions that the tray error title and Windows startup registry value use `StickyTodo`, while startup disabling also removes the legacy `FloatingMemo` value for upgrade compatibility.

- [ ] **Step 2: Run the focused tests and verify failure**

Run: `.\.venv\Scripts\python.exe -m pytest tests\test_app.py -q`

Expected: at least one assertion fails because current user-facing strings still use `FloatingMemo`.

- [ ] **Step 3: Add privacy exclusions and an empty data template**

Create `.gitignore` with:

```gitignore
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
build/
dist/
outputs/
work/
data/memos.json
*.spec.bak
```

Create `data/memos.example.json` containing:

```json
[]
```

- [ ] **Step 4: Rename user-facing build and startup identifiers**

Change the PyInstaller output name and build paths from `FloatingMemo` to `StickyTodo`, update UI/CLI labels to `StickyTodo`, and preserve cleanup of the old startup registry value during migration.

- [ ] **Step 5: Make portable builds start with empty private data**

Update `build.ps1` so it copies `data/memos.example.json` to `dist\StickyTodo\data\memos.json`; do not copy the user's live `data\memos.json`.

- [ ] **Step 6: Run all tests**

Run: `.\.venv\Scripts\python.exe -m pytest -q`

Expected: `25 passed`.

### Task 2: Public README and Screenshot Assets

**Files:**
- Modify: `README.md`
- Create: `docs/images/stickytodo-main.png`
- Create: `docs/images/stickytodo-manage.png`
- Create: `docs/images/stickytodo-settings.png`

**Interfaces:**
- Consumes: Verified v18 screenshots and the existing feature set.
- Produces: A GitHub landing page describing installation, shortcuts, project and priority management, appearance controls, portability, startup behavior, and Codex/Claude Code CLI integration.

- [ ] **Step 1: Select privacy-safe screenshots**

Use the existing v18 main-window and management previews plus the current appearance-settings screenshot. Crop or replace any image only if it exposes information unrelated to demonstration data.

- [ ] **Step 2: Add stable screenshot assets**

Copy the selected PNG files into `docs/images/` with the exact names listed above.

- [ ] **Step 3: Rewrite README in valid UTF-8**

Use `# StickyTodo` as the title and “Windows 桌面待办便签” as the subtitle. Include feature highlights, three screenshots, portable download instructions, default shortcuts, project/priority/completion behavior, appearance customization, startup toggle, data migration, source development, building, and `memoctl.py` examples for Codex/Claude Code.

- [ ] **Step 4: Verify documentation links and encoding**

Run:

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; text=Path('README.md').read_text(encoding='utf-8'); assert '# StickyTodo' in text; assert all((Path('docs/images')/name).exists() for name in ['stickytodo-main.png','stickytodo-manage.png','stickytodo-settings.png'])"
```

Expected: exit code `0`.

### Task 3: Clean Portable Build and Release Archive

**Files:**
- Create: `outputs/StickyTodo-v1.0.0/`
- Create: `outputs/StickyTodo-v1.0.0-windows-x64.zip`

**Interfaces:**
- Consumes: Task 1 build script and empty data template.
- Produces: A portable Windows x64 ZIP suitable for a GitHub Release without personal data.

- [ ] **Step 1: Build the renamed executable**

Run: `powershell -ExecutionPolicy Bypass -File .\build.ps1`

Expected: `dist\StickyTodo\StickyTodo.exe` exists.

- [ ] **Step 2: Verify the build contains no user memos**

Run:

```powershell
.\.venv\Scripts\python.exe -c "import json; from pathlib import Path; p=Path('dist/StickyTodo/data/memos.json'); assert json.loads(p.read_text(encoding='utf-8')) == []"
```

Expected: exit code `0`.

- [ ] **Step 3: Smoke-test portable startup**

Launch `dist\StickyTodo\StickyTodo.exe`, verify the tray icon and empty sticky note appear, open and close the add/manage/settings windows, then exit through the tray menu.

- [ ] **Step 4: Create the versioned ZIP**

Copy the clean `dist\StickyTodo` directory to `outputs\StickyTodo-v1.0.0`, then compress that directory as `outputs\StickyTodo-v1.0.0-windows-x64.zip`.

- [ ] **Step 5: Inspect archive contents**

Verify the archive contains `StickyTodo.exe`, `_internal`, `README.md`, and an empty `data/memos.json`, with no `.venv`, source cache, or personal memo content.

### Task 4: Git Initialization and GitHub Publication

**Files:**
- Create: `.git/`
- Create remotely: `https://github.com/EnCounTernG/StickyTodo`
- Create remotely: GitHub Release `v1.0.0`

**Interfaces:**
- Consumes: Tasks 1–3 source tree, README assets, and portable ZIP.
- Produces: A public GitHub repository and downloadable Windows release.

- [ ] **Step 1: Initialize and audit local Git tracking**

Run:

```powershell
git init
git branch -M main
git add .
git status --short
```

Expected: source, tests, documentation, and `data/memos.example.json` are staged; `.venv`, `build`, `dist`, `outputs`, `work`, and `data/memos.json` are absent.

- [ ] **Step 2: Scan staged files for personal memo text**

Run `git diff --cached --name-only` and inspect every staged text/data file. Remove any private content before committing.

- [ ] **Step 3: Create the initial commit**

Run:

```powershell
git commit -m "feat: publish StickyTodo desktop app"
```

Expected: one clean initial commit on `main`.

- [ ] **Step 4: Create the public GitHub repository**

Open GitHub’s new-repository page, let the user complete login or two-factor authentication if prompted, then create `EnCounTernG/StickyTodo` as an empty public repository without generated README, license, or `.gitignore`.

- [ ] **Step 5: Push the source**

Set `origin` to `git@github.com:EnCounTernG/StickyTodo.git` if the local private SSH key works; otherwise use the authenticated HTTPS URL. Push `main` and verify the GitHub README and images render.

- [ ] **Step 6: Publish release `v1.0.0`**

Create a release titled `StickyTodo v1.0.0`, summarize the primary desktop sticky-note features, attach `outputs\StickyTodo-v1.0.0-windows-x64.zip`, publish it, and verify that the asset downloads successfully.

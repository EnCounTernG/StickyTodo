# StickyTodo Weekly Reports and Hotkey Capture Design

Date: 2026-08-04  
Status: Approved for planning

## Objective

Add a weekly-report workflow that records completed work independently from the desktop memo overlay, and replace typed shortcut strings with direct keyboard capture. The feature must preserve StickyTodo's portable, file-based storage model and keep existing installations compatible.

## Confirmed Product Decisions

- A reporting week runs from Monday through Sunday.
- New weekly entries default to the current natural week and may be backfilled into another week.
- Weekly entries are created manually. Completing a normal memo never creates a weekly entry automatically.
- Weekly entries share the existing project list with memos.
- Renaming a project updates historical weekly entries. Deleting a project moves its weekly entries to `未分类`.
- Weekly entries support editing their text, project, and week, and support deletion with confirmation.
- Weekly entries never appear in the desktop sticky overlay.
- The weekly manager uses a two-pane layout: weeks on the left, selected-week contents on the right.
- Weekly data is stored in a separate portable JSON file.

## User Experience

### Tray Menu

Add two entries to the existing tray menu:

1. `新增周报内容` opens the focused weekly-entry dialog.
2. `周报管理` opens the weekly manager.

The existing shortcut-management command remains and gains one additional configurable action, `新增周报内容`.

### Add Weekly Entry Dialog

The dialog contains:

- a week selector showing the natural-week number and Monday–Sunday date range;
- a project selector populated from the shared project list;
- one content editor for the completed work;
- create and cancel actions.

The current week is selected by default. The user can select an earlier or later week for correction or backfill. Pressing Enter submits a valid entry; Escape closes without saving. After a successful creation, the dialog closes while the tray application remains running. The window is raised, activated, and kept above ordinary windows when invoked from the tray or global shortcut.

### Weekly Manager

The selected layout has two panes:

- The left pane lists weeks newest-first. Each row displays an ISO-style week label and its Monday–Sunday date range. The current week is always present even when empty; other empty weeks need not be generated.
- The right pane displays the selected week and groups entries by project, with entry text indented below the project heading.

The right pane provides actions to create and edit entries. Editing may change text, project, and week. Deletion requires a confirmation dialog. Moving an entry to another week immediately refreshes both affected week views and preserves the user's meaningful selection where possible.

### Hotkey Capture

Replace editable shortcut text fields with capture controls. Each action row displays the current normalized shortcut and a `录入` button.

Capture behavior:

- Clicking `录入` places that row into capture mode and displays `请按组合键…`.
- Modifier and key presses are read from Qt keyboard events and rendered in a canonical form such as `Ctrl + Alt + W`.
- Escape cancels capture and restores that row's previous value.
- Backspace or Delete clears the shortcut.
- A global shortcut must include at least one of Ctrl, Alt, Shift, or Win to avoid intercepting ordinary typing.
- Duplicate shortcuts inside StickyTodo are rejected before save and both conflicting actions are identified.
- Failure to register a shortcut with Windows is reported against the affected action; previously working settings remain active.
- Cancelling the dialog restores the complete shortcut snapshot from when the dialog opened.

The default shortcut for `新增周报内容` is `Ctrl + Alt + W`.

## Data Model and Persistence

Weekly data lives in `data/weekly_reports.json`, separate from `data/memos.json`.

Each record contains:

```json
{
  "id": "stable-unique-id",
  "project": "CSGHUB",
  "text": "完成同步仓库创建界面",
  "week_start": "2026-08-03",
  "created_at": "2026-08-04T10:00:00+08:00",
  "updated_at": "2026-08-04T10:00:00+08:00"
}
```

`week_start` is always normalized to a Monday in local calendar time. The displayed week end is calculated as six days after `week_start`; it is not persisted redundantly.

The store exposes load, list, add, update, delete, project-rename, and project-detach operations. Writes use a temporary file followed by atomic replacement. A missing file is treated as an empty collection and created on first write. Malformed records are skipped with a visible diagnostic while the original file is preserved or backed up before recovery; a malformed weekly file must not terminate the tray process.

Keeping weekly data separate was selected over:

- adding heterogeneous records to `memos.json`, which would increase migration and accidental-edit risk;
- moving all data to SQLite, which would enlarge this change and make direct editing by Codex or Claude Code less convenient.

## Application Integration

Add a weekly-entry model and store without changing the memo model's meaning. The application owns one weekly store alongside the existing memo store.

The command bridge gains a signal for opening the weekly-entry dialog. The hotkey registrar maps the new configurable action to that signal. Tray actions call the same application-level commands so behavior is identical regardless of invocation source.

Project rename and deletion paths update both stores as one coordinated application operation. Before either write, the coordinator keeps snapshots of both datasets. If the second write fails, it attempts to restore the first file from its snapshot, reports the failure, and leaves recoverable source data intact rather than silently discarding entries. A later implementation plan should centralize this coordination so every project-management entry point uses the same operation.

Weekly-store mutations refresh only weekly-report windows. They do not call memo overlay rendering or alter the overlay's polling inputs, preventing weekly activity from causing desktop flicker.

## Compatibility and Migration

- Existing `config.json` files receive the new hotkey through the current default-merging behavior.
- Existing memo data is unchanged.
- Existing projects remain the source of truth for both memo and weekly dialogs.
- The weekly file travels inside the existing portable data directory and therefore moves with the application package/data folder.
- A release built from this design must keep the current shared-data discovery rules so existing user content remains visible after upgrading.

## Error Handling

- Empty weekly content cannot be submitted.
- A missing selected project falls back to `未分类` rather than crashing.
- Dates supplied by the UI are normalized to their Monday before storage. Persisted `week_start` values that are malformed are skipped and diagnosed; valid non-Monday persisted dates are normalized on load and corrected on the next successful write.
- Shortcut conflicts are displayed inline and block saving.
- OS-level hotkey registration failures leave the prior registration active when possible and show a clear action-specific message.
- Dialog creation or persistence errors are caught at the application command boundary so the tray process remains alive.

## Verification

Automated tests should cover:

- Monday–Sunday normalization, including month and year boundaries;
- date-range and week-label formatting;
- weekly entry create, read, edit, move, and delete behavior;
- project rename propagation and deletion migration to `未分类`;
- missing, empty, and malformed weekly data files;
- atomic-write failure handling;
- confirmation that weekly entries are excluded from overlay rendering;
- keyboard capture normalization, Escape rollback, Delete clearing, modifier requirements, and duplicate detection;
- default-config merging for `Ctrl + Alt + W`;
- tray and global-hotkey commands opening an active, topmost weekly-entry dialog;
- successful entry creation closing only the dialog, not the application.

Manual verification should include invoking every new action from the tray and shortcut, switching several weeks, backfilling an entry, renaming and deleting a shared project, cancelling shortcut edits, and confirming the desktop overlay does not flicker or show weekly content.

## Out of Scope

- Automatic conversion of completed memos into weekly entries.
- Displaying weekly entries on the desktop sticky overlay.
- Weekly report export, templates, statistics, or cloud synchronization.
- Replacing all JSON storage with a database.

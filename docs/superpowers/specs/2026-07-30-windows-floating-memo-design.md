# Windows Floating Memo Design

## Goal

Deliver a portable Windows desktop memo application that stays in the system tray, can start with the current user, overlays the desktop transparently without receiving normal mouse clicks, and stores project-scoped unresolved and resolved notes.

## User Experience

The always-on-top overlay is borderless, translucent, and mouse-transparent. It groups notes by project. Within each project, unresolved notes appear first; resolved notes follow below with muted styling and a check mark.

Global shortcuts apply while the application is running:

| Shortcut | Action |
| --- | --- |
| `Ctrl+Up`, `Ctrl+Down`, `Ctrl+Left`, `Ctrl+Right` | Move the overlay by a fixed pixel increment |
| `Ctrl+Alt+N` | Open the clickable add-note dialog |
| `Ctrl+Alt+M` | Open the clickable management dialog |
| `Ctrl+Alt+H` | Toggle overlay visibility |

The tray menu also exposes Show/Hide, Add note, Manage notes, Enable/Disable startup, and Exit.

## Components

- `memo_app`: starts the Qt event loop, registers shortcuts, initializes the tray, and coordinates refreshes.
- `overlay`: renders transparent project groups and uses Windows click-through window styles.
- `dialogs`: clickable add and management windows. Management supports edit, resolve/restore, and delete.
- `store`: validates memo data, supplies ordered views, performs atomic JSON writes, and detects file changes.
- `memoctl`: a command-line interface for automated agents to add, edit, resolve, restore, delete, and list notes.
- `startup`: manages a current-user Windows Run registry value that points to the portable executable.

## Data Contract

All portable state lives beside the executable:

- `data/memos.json`: schema-versioned memo list. Every memo has a stable UUID, project, text, resolved flag, timestamps, and optional resolved timestamp.
- `config.json`: overlay location, visibility, opacity, and startup preference.

`memoctl` and the GUI use the same store. Writes are serialized with a local lock and committed by writing a temporary file followed by atomic replacement. The app watches the memo file and reloads external changes; invalid external data leaves the last known good view in place and reports an actionable error.

Example automation interface:

```text
memoctl add --project "Client" --text "Fix login issue"
memoctl resolve --id <uuid>
memoctl list --open
```

This interface lets Codex and Claude Code add or update notes without interacting with the mouse-transparent overlay.

## Packaging and Migration

PyInstaller produces a portable Windows directory bundle. Copying the complete directory to another Windows computer retains all data and settings. Startup is registered for the current user only. On launch, the application updates the registry target to its current executable location, allowing a moved bundle to repair its startup entry automatically.

## Errors and Testing

The application surfaces shortcut registration, file validation, and startup-registration failures through the tray notification area. Tests cover ordering, validation, atomic update behavior, command parsing, and startup command generation. GUI behavior is verified manually on Windows for transparency, click-through, tray, hotkeys, startup, and portable relocation.

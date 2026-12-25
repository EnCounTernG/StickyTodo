from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .store import MemoStore


def _print(value: object) -> None:
    if isinstance(value, list):
        value = [item.to_dict() for item in value]
    elif hasattr(value, "to_dict"):
        value = value.to_dict()
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage StickyTodo data")
    parser.add_argument(
        "--data-root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("--project", required=True)
    add.add_argument("--text", required=True)
    add.add_argument("--priority", choices=("low", "medium", "high"), default="medium")
    add.add_argument("--due", dest="due_date")
    add.add_argument("--star", action="store_true")
    commands.add_parser("list")
    commands.add_parser("trash")
    for name in ("resolve", "restore", "delete", "undelete"):
        command = commands.add_parser(name)
        command.add_argument("--id", required=True)
    edit = commands.add_parser("edit")
    edit.add_argument("--id", required=True)
    edit.add_argument("--project", required=True)
    edit.add_argument("--text", required=True)
    args = parser.parse_args(argv)
    store = MemoStore(args.data_root)
    try:
        if args.command == "add":
            _print(
                store.add(
                    args.project,
                    args.text,
                    args.priority,
                    due_date=args.due_date,
                    starred=args.star,
                )
            )
        elif args.command == "list":
            _print(store.ordered())
        elif args.command == "trash":
            _print(store.ordered(trash=True))
        elif args.command == "undelete":
            store.restore_deleted(args.id)
            _print(store.get(args.id))
        elif args.command == "resolve":
            _print(store.set_resolved(args.id, True))
        elif args.command == "restore":
            _print(store.set_resolved(args.id, False))
        elif args.command == "delete":
            store.delete(args.id)
            _print({"deleted": args.id})
        elif args.command == "edit":
            _print(store.update(args.id, args.project, args.text))
        return 0
    except (KeyError, ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

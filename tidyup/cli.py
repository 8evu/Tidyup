"""Command-line interface for TidyUp."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path
from typing import List, Optional

from . import __version__, history, organizer


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tidyup",
        description="Organize a messy folder by file type or date. Every run can be undone.",
    )
    p.add_argument("--version", action="version", version=f"tidyup {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    org = sub.add_parser("organize", help="sort the files in a folder into subfolders")
    org.add_argument("folder", help="folder to organize (only its top-level files are moved)")
    org.add_argument("--by", choices=organizer.MODES, default="type",
                     help="type: Images/, Documents/...  date: 2026-12/  type-date: Images/2026-12/ (default: type)")
    org.add_argument("--dry-run", action="store_true", help="show what would happen, change nothing")
    org.add_argument("--ignore", action="append", default=[], metavar="PATTERN",
                     help="skip files matching this glob, e.g. '*.iso' (repeatable)")

    und = sub.add_parser("undo", help="put files back where they were")
    und.add_argument("folder")
    und.add_argument("--run", metavar="ID", help="undo this run instead of the latest (see 'history')")
    und.add_argument("--dry-run", action="store_true", help="show what would be restored, change nothing")

    his = sub.add_parser("history", help="list past runs in a folder")
    his.add_argument("folder")
    return p


def _folder(arg: str) -> Optional[Path]:
    path = Path(arg).expanduser()
    if not path.is_dir():
        print(f"tidyup: not a folder: {arg}", file=sys.stderr)
        return None
    return path


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def cmd_organize(args: argparse.Namespace) -> int:
    folder = _folder(args.folder)
    if folder is None:
        return 1
    root = folder.resolve()
    moves = organizer.plan(root, args.by, args.ignore)
    if not moves:
        print("Nothing to organize.")
        return 0

    if args.dry_run:
        print(f"Dry run: {len(moves)} file(s) would move. Nothing was changed.\n")
        for m in moves:
            print(f"  {_rel(root, m.src)}  ->  {_rel(root, m.dst)}")
        return 0

    result = organizer.apply(root, moves, args.by)
    counts = Counter(_rel(root, m.dst.parent) for m in result.done)
    print(f"Moved {len(result.done)} file(s):")
    for name, n in sorted(counts.items()):
        print(f"  {name + '/':<28}{n}")
    for move, reason in result.errors:
        print(f"  could not move {_rel(root, move.src)}: {reason}", file=sys.stderr)
    if result.run_id:
        print(f"\nRun {result.run_id} saved. To undo:  tidyup undo \"{args.folder}\"")
    return 2 if result.errors else 0


def cmd_undo(args: argparse.Namespace) -> int:
    folder = _folder(args.folder)
    if folder is None:
        return 1
    root = folder.resolve()
    result = organizer.undo(root, args.run, args.dry_run)
    if result.run_id is None:
        print("Nothing to undo." if not args.run else f"tidyup: no run with id {args.run}", file=sys.stderr)
        return 0 if not args.run else 1
    verb = "Would restore" if args.dry_run else "Restored"
    print(f"{verb} {len(result.restored)} file(s) from run {result.run_id}.")
    for dst, target in result.restored:
        print(f"  {_rel(root, dst)}  ->  {_rel(root, target)}")
    if result.removed_dirs:
        print("Removed empty folders: " + ", ".join(sorted(result.removed_dirs)))
    for name, reason in result.skipped:
        print(f"  skipped {name}: {reason}", file=sys.stderr)
    return 2 if result.skipped else 0


def cmd_history(args: argparse.Namespace) -> int:
    folder = _folder(args.folder)
    if folder is None:
        return 1
    runs = history.list_runs(folder.resolve())
    if not runs:
        print("No runs recorded for this folder.")
        return 0
    for run in runs:
        state = "undone" if run.get("undone") else "active"
        print(f"{run['id']}  {run['created']}  by={run['by']:<9} files={len(run['moves']):<5} {state}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"organize": cmd_organize, "undo": cmd_undo, "history": cmd_history}
    try:
        return handlers[args.command](args)
    except BrokenPipeError:
        # e.g. `tidyup organize X --dry-run | head`: the reader closed early, not an error
        try:
            sys.stdout = open(os.devnull, "w")
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())

"""Core logic: plan moves, apply them safely, and undo them."""

from __future__ import annotations

import fnmatch
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Set, Tuple

from . import history
from .categories import category_for

MODES = ("type", "date", "type-date")
# Files that are probably still being downloaded or written: leave them alone.
INCOMPLETE_SUFFIXES = {".crdownload", ".part", ".tmp", ".download", ".partial"}


@dataclass
class Move:
    src: Path
    dst: Path


@dataclass
class ApplyResult:
    run_id: Optional[str] = None
    done: List[Move] = field(default_factory=list)
    errors: List[Tuple[Move, str]] = field(default_factory=list)


@dataclass
class UndoResult:
    run_id: Optional[str] = None
    restored: List[Tuple[Path, Path]] = field(default_factory=list)
    skipped: List[Tuple[str, str]] = field(default_factory=list)
    removed_dirs: List[str] = field(default_factory=list)


def unique_destination(dst: Path, taken: Set[Path]) -> Path:
    """Return dst, or 'name (1).ext', 'name (2).ext'... so nothing is overwritten."""
    if not dst.exists() and dst not in taken:
        return dst
    n = 1
    while True:
        candidate = dst.with_name(f"{dst.stem} ({n}){dst.suffix}")
        if not candidate.exists() and candidate not in taken:
            return candidate
        n += 1


def _target_subdir(entry: Path, by: str) -> Path:
    month = datetime.fromtimestamp(entry.stat().st_mtime).strftime("%Y-%m")
    if by == "type":
        return Path(category_for(entry))
    if by == "date":
        return Path(month)
    return Path(category_for(entry)) / month


def plan(root: Path, by: str = "type", ignore: Sequence[str] = ()) -> List[Move]:
    """Work out what would move where. Touches nothing on disk."""
    if by not in MODES:
        raise ValueError(f"unknown mode {by!r}; choose from {', '.join(MODES)}")
    root = root.resolve()
    moves: List[Move] = []
    taken: Set[Path] = set()
    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        name = entry.name
        if name.startswith("."):
            continue  # hidden files and our own .tidyup state folder
        if entry.is_symlink() or not entry.is_file():
            continue  # only plain files directly inside root
        if entry.suffix.lower() in INCOMPLETE_SUFFIXES:
            continue
        if any(fnmatch.fnmatch(name, pattern) for pattern in ignore):
            continue
        dst = unique_destination(root / _target_subdir(entry, by) / name, taken)
        taken.add(dst)
        moves.append(Move(entry, dst))
    return moves


def _missing_dirs(root: Path, dst_parent: Path) -> List[Path]:
    """Directories between root and dst_parent that do not exist yet (outermost first)."""
    missing: List[Path] = []
    current = dst_parent
    while current != root and not current.exists():
        missing.append(current)
        current = current.parent
    return list(reversed(missing))


def apply(root: Path, moves: Sequence[Move], by: str = "type") -> ApplyResult:
    """Perform the moves. The manifest is written even if a move fails midway."""
    root = root.resolve()
    result = ApplyResult()
    created: List[str] = []
    try:
        for move in moves:
            try:
                for folder in _missing_dirs(root, move.dst.parent):
                    folder.mkdir()
                    created.append(folder.relative_to(root).as_posix())
                shutil.move(str(move.src), str(move.dst))
                result.done.append(move)
            except OSError as exc:
                result.errors.append((move, exc.strerror or str(exc)))
    finally:
        if result.done:
            result.run_id = history.new_run_id(root)
            history.save(
                root,
                result.run_id,
                by,
                [{"src": m.src.relative_to(root).as_posix(), "dst": m.dst.relative_to(root).as_posix()}
                 for m in result.done],
                created,
            )
    return result


def _inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root)
        return True
    except ValueError:
        return False


def undo(root: Path, run_id: Optional[str] = None, dry_run: bool = False) -> UndoResult:
    """Reverse a recorded run (the latest one by default)."""
    root = root.resolve()
    manifest = history.load(root, run_id)
    result = UndoResult()
    if manifest is None:
        return result
    result.run_id = manifest["id"]

    for item in reversed(manifest["moves"]):
        src, dst = root / item["src"], root / item["dst"]
        if not (_inside(root, src) and _inside(root, dst)):
            result.skipped.append((item["dst"], "path outside the folder; ignored"))
            continue
        if not dst.exists():
            result.skipped.append((item["dst"], "no longer there (moved or deleted since)"))
            continue
        target = unique_destination(src, set()) if src.exists() else src
        if not dry_run:
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(target))
            except OSError as exc:
                result.skipped.append((item["dst"], exc.strerror or str(exc)))
                continue
        result.restored.append((dst, target))

    for rel in sorted(manifest.get("created_dirs", []), key=lambda r: r.count("/"), reverse=True):
        folder = root / rel
        if not _inside(root, folder) or not folder.is_dir():
            continue
        if dry_run:
            continue
        try:
            folder.rmdir()  # only succeeds when empty
            result.removed_dirs.append(rel)
        except OSError:
            pass

    if not dry_run:
        history.mark_undone(root, manifest["id"])
    return result

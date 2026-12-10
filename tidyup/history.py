"""Run manifests: every organize run is recorded so it can be undone."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

STATE_DIR = ".tidyup"


def history_dir(root: Path) -> Path:
    return root / STATE_DIR / "history"


def new_run_id(root: Path) -> str:
    """Sortable id: timestamp plus a fixed-width counter, so order == creation order."""
    base = datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 1
    while (history_dir(root) / f"{base}-{n:02d}.json").exists():
        n += 1
    return f"{base}-{n:02d}"


def save(root: Path, run_id: str, by: str, moves: List[Dict[str, str]], created_dirs: List[str]) -> Path:
    folder = history_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": run_id,
        "created": datetime.now().isoformat(timespec="seconds"),
        "by": by,
        "moves": moves,
        "created_dirs": created_dirs,
        "undone": False,
    }
    path = folder / f"{run_id}.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


def list_runs(root: Path) -> List[dict]:
    folder = history_dir(root)
    if not folder.is_dir():
        return []
    runs = []
    for path in sorted(folder.glob("*.json"), key=lambda p: p.stem):
        try:
            runs.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return runs


def load(root: Path, run_id: Optional[str] = None) -> Optional[dict]:
    """Load a run by id, or the most recent run that has not been undone."""
    runs = list_runs(root)
    if run_id is not None:
        return next((r for r in runs if r.get("id") == run_id), None)
    pending = [r for r in runs if not r.get("undone")]
    return pending[-1] if pending else None


def mark_undone(root: Path, run_id: str) -> None:
    path = history_dir(root) / f"{run_id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["undone"] = True
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")

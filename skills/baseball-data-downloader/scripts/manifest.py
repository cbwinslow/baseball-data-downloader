"""Shared, dependency-free manifest helper for resumable downloads.

Every source script in this skill uses this to record what's already been
fetched, so re-running a download after an interruption (network drop, rate
limit, killed process) skips completed files instead of re-fetching
everything. Portable by design: stdlib only, one manifest.json per output
directory, no database or external service required.

Mirrors the pattern in cbwinslow/mlb-baseball's own mlb_baseball/manifest.py
(disk-persisted downloads with a per-source JSON manifest) -- generalized
here to be usable standalone, without that project's own package installed.
"""

import json
import os
from pathlib import Path
from typing import Any


def load(output_dir: Path) -> dict[str, Any]:
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text())
    return {"completed": {}}


def save(output_dir: Path, manifest: dict[str, Any]) -> None:
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))


def is_done(manifest: dict[str, Any], key: str) -> bool:
    return key in manifest.get("completed", {})


def mark_done(output_dir: Path, manifest: dict[str, Any], key: str, **meta: Any) -> None:
    manifest.setdefault("completed", {})[key] = meta
    save(output_dir, manifest)


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def dir_size(path: Path) -> int:
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for f in filenames:
            fp = Path(dirpath) / f
            if fp.is_file():
                total += fp.stat().st_size
    return total

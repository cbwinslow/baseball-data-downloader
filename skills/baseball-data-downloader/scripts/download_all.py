#!/usr/bin/env python3
"""Orchestrates a full-history download across all four sources in one
command: Retrosheet (CSV+raw+register), pybaseball (Statcast+bref), MLB
Stats API (schedule+standings), and Lahman (manual-or-fallback).

This is a genuinely long-running job -- realistically hours, driven mostly
by Statcast's full 2008-present pull (cbwinslow/mlb-baseball measured their
own equivalent at "several hours" in production). Safe to interrupt and
re-run: every underlying script is resumable via its own manifest.json, so
a killed process picks back up close to where it left off rather than
starting over.

Sources run sequentially, not concurrently with each other -- see SKILL.md's
Speed & concurrency section for why (this project already tried more
aggressive concurrency once and hit a real, unexplained deadlock in a
closely related pipeline). Each source script already paces its own
requests appropriately; running multiple sources' request loops
interleaved would multiply concurrent load on unrelated servers for no
proven benefit.

Logs every source's full output to <output-dir>/logs/<source>.log in
addition to the console, so a run kicked off in the background (nohup,
tmux, systemd) has a durable record to check later -- see status.py for a
quick summary without reading the logs directly.

Usage:
  python download_all.py --output-dir ./baseball_data
  python download_all.py --output-dir ./baseball_data --sources retrosheet,lahman
  python download_all.py --output-dir ./baseball_data --retrosheet-parallel 3
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
ALL_SOURCES = ["retrosheet", "lahman", "mlb_api", "pybaseball"]  # cheapest/fastest first


def _run_source(source: str, output_dir: Path, log_dir: Path, extra_args: list[str]) -> bool:
    script = SCRIPT_DIR / f"download_{source}.py"
    log_path = log_dir / f"{source}.log"
    cmd = [sys.executable, str(script), "--output-dir", str(output_dir / source)]
    if source != "lahman":  # lahman.py has no --full-history flag -- it's a single fetch, not chunked
        cmd.append("--full-history")
    cmd.extend(extra_args)

    print(f"\n{'=' * 60}\n{source} -- starting (log: {log_path})\n{'=' * 60}")
    start = time.time()
    with log_path.open("w") as log_file:
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in process.stdout:
            print(f"[{source}] {line}", end="")
            log_file.write(line)
            log_file.flush()
        process.wait()
    elapsed = time.time() - start
    ok = process.returncode == 0
    status = "OK" if ok else f"FAILED (exit {process.returncode})"
    print(f"{source}: {status} in {elapsed / 60:.1f} min")
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data"))
    parser.add_argument(
        "--sources",
        default=",".join(ALL_SOURCES),
        help=f"comma-separated subset to run, default all: {','.join(ALL_SOURCES)}",
    )
    parser.add_argument(
        "--retrosheet-parallel", type=int, default=1, help="pass-through to download_retrosheet.py's --parallel"
    )
    args = parser.parse_args()

    sources = [s.strip() for s in args.sources.split(",")]
    unknown = set(sources) - set(ALL_SOURCES)
    if unknown:
        parser.error(f"unknown source(s): {unknown} -- choose from {ALL_SOURCES}")

    log_dir = args.output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    print(f"Full-history download: {sources}")
    print(f"Output: {args.output_dir}")
    print("This will take a while -- Statcast alone is realistically hours. Safe to Ctrl-C and re-run; every")
    print("source resumes from its own manifest.json rather than starting over.\n")

    overall_start = time.time()
    results = {}
    for source in sources:
        extra = ["--parallel", str(args.retrosheet_parallel)] if source == "retrosheet" else []
        results[source] = _run_source(source, args.output_dir, log_dir, extra)

    elapsed = time.time() - overall_start
    print(f"\n{'=' * 60}\nSummary ({elapsed / 60:.1f} min total)\n{'=' * 60}")
    for source, ok in results.items():
        print(f"  {source}: {'OK' if ok else 'FAILED -- check logs/' + source + '.log'}")

    if not all(results.values()):
        sys.exit(1)

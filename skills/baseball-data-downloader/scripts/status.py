#!/usr/bin/env python3
"""Reports how much of each source's full history is actually on disk, by
reading the manifest.json files the download scripts already maintain --
no re-fetching, no guessing, just counting what's actually recorded done.

Meant to be the one command you run to check on a long-running
download_all.py job (from another terminal, after a restart, whenever) --
answers "is this done yet, and if not, what's left" without reading logs
or re-deriving expected ranges by hand.

Usage:
  python status.py --output-dir ./baseball_data
"""

import argparse
from datetime import date
from pathlib import Path

import manifest as m

FIRST_CSV_YEAR = 1898
DECADES = [1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020]
FIRST_STATCAST_YEAR = 2008
FIRST_BREF_YEAR = 2008
FIRST_SCHEDULE_YEAR = 1901
FIRST_STANDINGS_YEAR = 1969


def _completed_count(manifest_dir: Path) -> int:
    if not manifest_dir.exists():
        return 0
    manifest = m.load(manifest_dir)
    return len(manifest.get("completed", {}))


def _report_line(label: str, done: int, expected: int) -> None:
    pct = (done / expected * 100) if expected else 0
    bar_width = 20
    filled = int(bar_width * done / expected) if expected else 0
    bar = "#" * filled + "-" * (bar_width - filled)
    status = "DONE" if done >= expected else f"{done}/{expected}"
    print(f"  {label:<24} [{bar}] {pct:5.1f}%  {status}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data"))
    args = parser.parse_args()
    current_year = date.today().year

    print(f"Full-history status: {args.output_dir}\n")

    print("Retrosheet:")
    _report_line("CSV product", _completed_count(args.output_dir / "retrosheet" / "csv"), current_year - FIRST_CSV_YEAR + 1)
    _report_line("Raw event decades", _completed_count(args.output_dir / "retrosheet" / "raw_events"), len(DECADES))
    _report_line("Register files", _completed_count(args.output_dir / "retrosheet" / "register"), 19)

    print("\nLahman:")
    lahman_dir = args.output_dir / "lahman"
    has_manual = bool(list(lahman_dir.glob("lahman*.zip"))) if lahman_dir.exists() else False
    lahman_manifest = m.load(lahman_dir) if lahman_dir.exists() else {"completed": {}}
    has_fallback = m.is_done(lahman_manifest, "network-fallback")
    print(f"  {'Database':<24} {'present (manual)' if has_manual else 'present (fallback mirror)' if has_fallback else 'MISSING -- run download_lahman.py'}")

    print("\nMLB Stats API:")
    _report_line("Schedule (years)", _completed_count(args.output_dir / "mlb_api" / "schedule"), current_year - FIRST_SCHEDULE_YEAR + 1)
    _report_line("Standings (years)", _completed_count(args.output_dir / "mlb_api" / "standings"), current_year - FIRST_STANDINGS_YEAR + 1)

    print("\npybaseball:")
    # Statcast weekly chunks per season vary slightly (season length, leap-year-ish
    # edge cases at the boundaries) -- ~44 is the real per-season count this
    # project's own code measured, used here as an estimate, not an exact target.
    estimated_statcast_chunks = (current_year - FIRST_STATCAST_YEAR + 1) * 44
    _report_line("Statcast (~weekly chunks)", _completed_count(args.output_dir / "pybaseball" / "statcast"), estimated_statcast_chunks)
    _report_line("Bref batting (years)", _completed_count(args.output_dir / "pybaseball" / "bref_batting"), current_year - FIRST_BREF_YEAR + 1)
    _report_line("Bref pitching (years)", _completed_count(args.output_dir / "pybaseball" / "bref_pitching"), current_year - FIRST_BREF_YEAR + 1)

    print("\nFor per-item detail (exactly what's downloaded, file sizes, timestamps),")
    print("read the manifest.json in each subdirectory directly.")

#!/usr/bin/env python3
"""Download Statcast pitch-level tracking data and Baseball-Reference season
stats via pybaseball (PyPI: pybaseball).

Verified live (2026-08-08):
  - pybaseball.statcast(start_dt, end_dt) -> 119 columns, real pitch-level rows
  - pybaseball.batting_stats_bref(year) -> real season batting lines

Statcast batching and pacing here directly copies cbwinslow/mlb-baseball's
own already-proven-in-production pattern (mlb_baseball/connectors/statcast.py),
not a new design: weekly chunks (measured ~2.6s/day when batched vs. ~53s/day
alone), one 1-second pause between chunks (baseballsavant.mlb.com publishes
no rate limit, but this is cheap insurance -- that project's own run history
has zero 429s from this source specifically), and retry-with-backoff on every
call (net.py) since the sheer call volume across full history makes at least
one transient failure close to certain, not a maybe.

Each pybaseball.statcast() call already parallelizes *internally* within its
own date range (bounded to that range's days, via pybaseball's own
ThreadPoolExecutor -- see pybaseball/statcast.py). This script does not add
a second layer of concurrency across weeks/seasons on top of that -- see
SKILL.md's Speed & concurrency section for why that boundary matters.

Requires: pip install pybaseball

Usage:
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --statcast 2024-04-01:2024-04-07
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --bref-batting 2024
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --bref-pitching 2024
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --full-history
"""

import argparse
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import manifest as m
import net

try:
    import pybaseball as pb
except ImportError:
    print("Missing dependency: pip install pybaseball", file=sys.stderr)
    raise

pb.cache.enable()  # pybaseball's own on-disk cache -- avoids re-hitting Savant for repeat calls

# Real values, not guessed: FIRST_STATCAST_YEAR matches
# cbwinslow/mlb-baseball's own confirmed-via-direct-testing constant
# (mlb_baseball/connectors/statcast.py). Baseball-Reference stats via
# pybaseball are hard-limited to 2008+ in the library itself (confirmed,
# see docs/DATA_SOURCES.md ADR-018) -- not a scoping choice made here.
FIRST_STATCAST_YEAR = 2008
FIRST_BREF_YEAR = 2008
CHUNK_PAUSE_SECONDS = 1.0


def _season_week_ranges(season: int) -> list[tuple[date, date]]:
    """Weekly chunks covering the MLB season window (Feb-Dec, spring training
    through the World Series) -- identical logic to cbwinslow/mlb-baseball's
    own _season_date_ranges, the exact batching confirmed fast in real
    production use."""
    start = date(season, 2, 1)
    end = min(date(season, 12, 1), date.today())
    if start > end:
        return []
    ranges = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=6), end)
        ranges.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return ranges


def download_statcast(output_dir: Path, start_dt: str, end_dt: str) -> None:
    out = m.ensure_dir(output_dir / "statcast")
    manifest = m.load(out)
    key = f"statcast-{start_dt}-{end_dt}"
    if m.is_done(manifest, key):
        print(f"  [skip] statcast {start_dt}..{end_dt} already downloaded")
        return
    df = net.call_with_retry(pb.statcast, start_dt=start_dt, end_dt=end_dt, verbose=False)
    dest = out / f"statcast_{start_dt}_{end_dt}.csv"
    df.to_csv(dest, index=False)
    m.mark_done(out, manifest, key, file=str(dest), rows=len(df), columns=len(df.columns))
    print(f"  [ok]   statcast {start_dt}..{end_dt}: {len(df)} rows, {len(df.columns)} columns")


def download_statcast_full_history(output_dir: Path) -> None:
    current_year = date.today().year
    for season in range(FIRST_STATCAST_YEAR, current_year + 1):
        ranges = _season_week_ranges(season)
        print(f"  Statcast {season}: {len(ranges)} weekly chunks")
        for i, (start, end) in enumerate(ranges):
            download_statcast(output_dir, start.isoformat(), end.isoformat())
            if i < len(ranges) - 1:
                time.sleep(CHUNK_PAUSE_SECONDS)


def download_bref_batting(output_dir: Path, season: int) -> None:
    out = m.ensure_dir(output_dir / "bref_batting")
    manifest = m.load(out)
    key = f"bref-batting-{season}"
    if m.is_done(manifest, key):
        print(f"  [skip] bref batting {season} already downloaded")
        return
    df = net.call_with_retry(pb.batting_stats_bref, season)
    dest = out / f"batting_{season}.csv"
    df.to_csv(dest, index=False)
    m.mark_done(out, manifest, key, file=str(dest), rows=len(df))
    print(f"  [ok]   bref batting {season}: {len(df)} rows")


def download_bref_pitching(output_dir: Path, season: int) -> None:
    out = m.ensure_dir(output_dir / "bref_pitching")
    manifest = m.load(out)
    key = f"bref-pitching-{season}"
    if m.is_done(manifest, key):
        print(f"  [skip] bref pitching {season} already downloaded")
        return
    df = net.call_with_retry(pb.pitching_stats_bref, season)
    dest = out / f"pitching_{season}.csv"
    df.to_csv(dest, index=False)
    m.mark_done(out, manifest, key, file=str(dest), rows=len(df))
    print(f"  [ok]   bref pitching {season}: {len(df)} rows")


def download_bref_full_history(output_dir: Path) -> None:
    current_year = date.today().year
    for season in range(FIRST_BREF_YEAR, current_year + 1):
        download_bref_batting(output_dir, season)
        download_bref_pitching(output_dir, season)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/pybaseball"))
    parser.add_argument("--statcast", help="START:END dates, YYYY-MM-DD:YYYY-MM-DD -- keep ranges short (days-weeks), see docstring")
    parser.add_argument("--bref-batting", type=int, help="season year")
    parser.add_argument("--bref-pitching", type=int, help="season year")
    parser.add_argument(
        "--full-history",
        action="store_true",
        help=f"download everything: Statcast {FIRST_STATCAST_YEAR}-present (weekly chunks) and bref batting+pitching {FIRST_BREF_YEAR}-present",
    )
    args = parser.parse_args()

    if not (args.statcast or args.bref_batting or args.bref_pitching or args.full_history):
        parser.error("pass at least one of --statcast, --bref-batting, --bref-pitching, --full-history")

    if args.full_history:
        print(f"Full history: Statcast {FIRST_STATCAST_YEAR}-present, bref batting+pitching {FIRST_BREF_YEAR}-present")
        print("This is a multi-hour pull -- see SKILL.md's Speed & concurrency section for real timing estimates.")
        print("Statcast:")
        download_statcast_full_history(args.output_dir)
        print("Baseball-Reference:")
        download_bref_full_history(args.output_dir)
    else:
        if args.statcast:
            start, end = args.statcast.split(":", 1)
            download_statcast(args.output_dir, start, end)
        if args.bref_batting:
            download_bref_batting(args.output_dir, args.bref_batting)
        if args.bref_pitching:
            download_bref_pitching(args.output_dir, args.bref_pitching)

#!/usr/bin/env python3
"""Download Statcast pitch-level tracking data and Baseball-Reference season
stats via pybaseball (PyPI: pybaseball).

Verified live (2026-08-08):
  - pybaseball.statcast(start_dt, end_dt) -> 119 columns, real pitch-level rows
  - pybaseball.batting_stats_bref(year) -> real season batting lines

Statcast is high-volume -- full history (2008-present) is a multi-hour pull.
This script batches by date range you control; for a large historical pull,
call it repeatedly with weekly chunks rather than one huge range (confirmed
~2.6s/day when batched, per cbwinslow/mlb-baseball's own ADR-017 finding).

Requires: pip install pybaseball

Usage:
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --statcast 2024-04-01:2024-04-07
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --bref-batting 2024
  python download_pybaseball.py --output-dir ./baseball_data/pybaseball --bref-pitching 2024
"""

import argparse
import sys
from pathlib import Path

import manifest as m

try:
    import pybaseball as pb
except ImportError:
    print("Missing dependency: pip install pybaseball", file=sys.stderr)
    raise

pb.cache.enable()  # pybaseball's own on-disk cache -- avoids re-hitting Savant for repeat calls


def download_statcast(output_dir: Path, start_dt: str, end_dt: str) -> None:
    out = m.ensure_dir(output_dir / "statcast")
    manifest = m.load(out)
    key = f"statcast-{start_dt}-{end_dt}"
    if m.is_done(manifest, key):
        print(f"  [skip] statcast {start_dt}..{end_dt} already downloaded")
        return
    df = pb.statcast(start_dt=start_dt, end_dt=end_dt)
    dest = out / f"statcast_{start_dt}_{end_dt}.csv"
    df.to_csv(dest, index=False)
    m.mark_done(out, manifest, key, file=str(dest), rows=len(df), columns=len(df.columns))
    print(f"  [ok]   statcast {start_dt}..{end_dt}: {len(df)} rows, {len(df.columns)} columns")


def download_bref_batting(output_dir: Path, season: int) -> None:
    out = m.ensure_dir(output_dir / "bref_batting")
    manifest = m.load(out)
    key = f"bref-batting-{season}"
    if m.is_done(manifest, key):
        print(f"  [skip] bref batting {season} already downloaded")
        return
    df = pb.batting_stats_bref(season)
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
    df = pb.pitching_stats_bref(season)
    dest = out / f"pitching_{season}.csv"
    df.to_csv(dest, index=False)
    m.mark_done(out, manifest, key, file=str(dest), rows=len(df))
    print(f"  [ok]   bref pitching {season}: {len(df)} rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/pybaseball"))
    parser.add_argument("--statcast", help="START:END dates, YYYY-MM-DD:YYYY-MM-DD -- keep ranges short (days-weeks), see docstring")
    parser.add_argument("--bref-batting", type=int, help="season year")
    parser.add_argument("--bref-pitching", type=int, help="season year")
    args = parser.parse_args()

    if not (args.statcast or args.bref_batting or args.bref_pitching):
        parser.error("pass at least one of --statcast, --bref-batting, --bref-pitching")

    if args.statcast:
        start, end = args.statcast.split(":", 1)
        download_statcast(args.output_dir, start, end)
    if args.bref_batting:
        download_bref_batting(args.output_dir, args.bref_batting)
    if args.bref_pitching:
        download_bref_pitching(args.output_dir, args.bref_pitching)

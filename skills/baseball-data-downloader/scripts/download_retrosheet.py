#!/usr/bin/env python3
"""Download Retrosheet's pre-parsed CSV product, raw event-file archives, and
the Chadwick Bureau player-ID register crosswalk.

Verified live (2026-08-08):
  - CSV product:  https://www.retrosheet.org/downloads/{year}/{year}csvs.zip -> 200
  - Raw events:   https://www.retrosheet.org/events/{decade}seve.zip -> 200
  - Register:     https://raw.githubusercontent.com/chadwickbureau/register/master/data/{file} -> 200

This script only downloads and organizes raw files -- it does not parse
raw event files (that needs cwevent/cwgame/cwbox; see the chadwick-tools
skill for install + usage) and does not load anything into a database.

No official rate limit is published for retrosheet.org. cbwinslow/mlb-baseball's
own production bootstrap DID hit a real ConnectionError under sustained
load, though -- this script retries transient failures (net.py) and pauses
briefly between sequential requests as cheap insurance, same posture that
project settled on. --parallel is available for the whole-file downloads
below (independent GETs, no shared write state) but capped low and off by
default -- see SKILL.md's Speed & concurrency section for why, including a
real deadlock this project's own code hit trying something more aggressive.

Usage:
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2020-2024
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --raw-decades 2020
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --register
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --full-history
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --full-history --parallel 3
"""

import argparse
import concurrent.futures
import sys
import time
from datetime import date
from pathlib import Path

import manifest as m
import net
import requests

CSV_URL = "https://www.retrosheet.org/downloads/{year}/{year}csvs.zip"
RAW_DECADE_URL = "https://www.retrosheet.org/events/{decade}seve.zip"
REGISTER_BASE = "https://raw.githubusercontent.com/chadwickbureau/register/master/data"
# Confirmed sharded 0-15 (16 files) plus these single files, by listing the repo's
# data/ directory directly -- not guessed from a naming convention.
REGISTER_FILES = ["names.csv", "links.csv", "countries.csv"] + [f"people-{i}.csv" for i in range(16)]

# Real values from cbwinslow/mlb-baseball's own connectors, not guessed:
# retrosheet.py's FIRST_YEAR (CSV product coverage) and retrosheet_event.py's
# ARCHIVE_TO_YEARS decade map (raw event file coverage).
FIRST_CSV_YEAR = 1898
DECADES = [1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020]

REQUEST_PAUSE_SECONDS = 1.0  # cheap politeness between sequential requests -- see module docstring


def _download(url: str, dest: Path) -> int:
    resp = net.get_with_retry(url, stream=True)
    resp.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with dest.open("wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            f.write(chunk)
            total += len(chunk)
    return total


def _download_batch(
    out: Path, manifest: dict, items: list[tuple[str, str, Path]], parallel: int
) -> None:
    """Shared download loop for a batch of (key, url, dest) items -- sequential
    with a pause by default (matches cbwinslow/mlb-baseball's own proven
    pattern), or a small bounded thread pool if --parallel > 1 was passed.
    Independent whole-file GETs only -- never used for per-day/per-season API
    polling, see SKILL.md's Speed & concurrency section for why that
    distinction matters."""

    def _one(item: tuple[str, str, Path]) -> tuple[str, str, int | None, Exception | None]:
        key, url, dest = item
        try:
            size = _download(url, dest)
            return key, str(dest), size, None
        except requests.exceptions.RequestException as exc:
            return key, str(dest), None, exc

    pending = [item for item in items if not m.is_done(manifest, item[0])]
    skipped = len(items) - len(pending)
    if skipped:
        print(f"  [skip] {skipped} already downloaded")

    if parallel > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=parallel) as pool:
            for key, dest_str, size, exc in pool.map(_one, pending):
                if exc is not None:
                    print(f"  [fail] {key}: {exc}", file=sys.stderr)
                    continue
                m.mark_done(out, manifest, key, file=dest_str, bytes=size)
                print(f"  [ok]   {key} ({m.human_size(size)})")
    else:
        for i, item in enumerate(pending):
            key, dest_str, size, exc = _one(item)
            if exc is not None:
                print(f"  [fail] {key}: {exc}", file=sys.stderr)
            else:
                m.mark_done(out, manifest, key, file=dest_str, bytes=size)
                print(f"  [ok]   {key} ({m.human_size(size)})")
            if i < len(pending) - 1:
                time.sleep(REQUEST_PAUSE_SECONDS)


def download_csv_years(output_dir: Path, years: range, parallel: int = 1) -> None:
    out = m.ensure_dir(output_dir / "csv")
    manifest = m.load(out)
    items = [(f"csv-{y}", CSV_URL.format(year=y), out / f"{y}csvs.zip") for y in years]
    _download_batch(out, manifest, items, parallel)


def download_raw_decades(output_dir: Path, decades: list[int], parallel: int = 1) -> None:
    out = m.ensure_dir(output_dir / "raw_events")
    manifest = m.load(out)
    items = [(f"decade-{d}", RAW_DECADE_URL.format(decade=d), out / f"{d}seve.zip") for d in decades]
    _download_batch(out, manifest, items, parallel)


def download_register(output_dir: Path, parallel: int = 1) -> None:
    out = m.ensure_dir(output_dir / "register")
    manifest = m.load(out)
    items = [(f"register-{f}", f"{REGISTER_BASE}/{f}", out / f) for f in REGISTER_FILES]
    _download_batch(out, manifest, items, parallel)


def _parse_year_range(spec: str) -> range:
    if "-" in spec:
        start, end = spec.split("-", 1)
        return range(int(start), int(end) + 1)
    year = int(spec)
    return range(year, year + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/retrosheet"))
    parser.add_argument("--csv-years", help="e.g. 2024 or 2020-2024 -- Retrosheet's pre-parsed CSV product")
    parser.add_argument("--raw-decades", help="comma-separated decades, e.g. 2020 or 2000,2010,2020 -- raw event files")
    parser.add_argument("--register", action="store_true", help="download the Chadwick player-ID crosswalk")
    parser.add_argument(
        "--full-history",
        action="store_true",
        help=f"download everything: CSV product {FIRST_CSV_YEAR}-present, all raw-event decades ({DECADES[0]}s-present), and the register",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=1,
        metavar="N",
        help="bounded concurrent downloads for whole-file GETs (default 1 = sequential; keep this low, see SKILL.md)",
    )
    args = parser.parse_args()

    if not (args.csv_years or args.raw_decades or args.register or args.full_history):
        parser.error("pass at least one of --csv-years, --raw-decades, --register, --full-history")

    if args.full_history:
        current_year = date.today().year
        print(f"Full history: CSV product {FIRST_CSV_YEAR}-{current_year}, decades {DECADES}, register")
        print("CSV product:")
        download_csv_years(args.output_dir, range(FIRST_CSV_YEAR, current_year + 1), args.parallel)
        print("Raw event files:")
        download_raw_decades(args.output_dir, DECADES, args.parallel)
        print("Chadwick register:")
        download_register(args.output_dir, args.parallel)
    else:
        if args.csv_years:
            print("CSV product:")
            download_csv_years(args.output_dir, _parse_year_range(args.csv_years), args.parallel)
        if args.raw_decades:
            print("Raw event files:")
            download_raw_decades(args.output_dir, [int(d) for d in args.raw_decades.split(",")], args.parallel)
        if args.register:
            print("Chadwick register:")
            download_register(args.output_dir, args.parallel)

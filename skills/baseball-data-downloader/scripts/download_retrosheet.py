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

Usage:
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2020-2024
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --raw-decades 2020
  python download_retrosheet.py --output-dir ./baseball_data/retrosheet --register
"""

import argparse
import sys
from pathlib import Path

import manifest as m
import requests

CSV_URL = "https://www.retrosheet.org/downloads/{year}/{year}csvs.zip"
RAW_DECADE_URL = "https://www.retrosheet.org/events/{decade}seve.zip"
REGISTER_BASE = "https://raw.githubusercontent.com/chadwickbureau/register/master/data"
# Confirmed sharded 0-15 (16 files) plus these single files, by listing the repo's
# data/ directory directly -- not guessed from a naming convention.
REGISTER_FILES = ["names.csv", "links.csv", "countries.csv"] + [
    f"people-{i}.csv" for i in range(16)
]


def _download(url: str, dest: Path) -> int:
    resp = requests.get(url, timeout=60, stream=True)
    resp.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with dest.open("wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            f.write(chunk)
            total += len(chunk)
    return total


def download_csv_years(output_dir: Path, years: range) -> None:
    out = m.ensure_dir(output_dir / "csv")
    manifest = m.load(out)
    for year in years:
        key = f"csv-{year}"
        if m.is_done(manifest, key):
            print(f"  [skip] {year} CSV product already downloaded")
            continue
        url = CSV_URL.format(year=year)
        dest = out / f"{year}csvs.zip"
        try:
            size = _download(url, dest)
        except requests.HTTPError as exc:
            print(f"  [fail] {year}: {exc}", file=sys.stderr)
            continue
        m.mark_done(out, manifest, key, file=str(dest), bytes=size)
        print(f"  [ok]   {year} CSV product ({m.human_size(size)})")


def download_raw_decades(output_dir: Path, decades: list[int]) -> None:
    out = m.ensure_dir(output_dir / "raw_events")
    manifest = m.load(out)
    for decade in decades:
        key = f"decade-{decade}"
        if m.is_done(manifest, key):
            print(f"  [skip] {decade}s raw events already downloaded")
            continue
        url = RAW_DECADE_URL.format(decade=decade)
        dest = out / f"{decade}seve.zip"
        try:
            size = _download(url, dest)
        except requests.HTTPError as exc:
            print(f"  [fail] {decade}s: {exc}", file=sys.stderr)
            continue
        m.mark_done(out, manifest, key, file=str(dest), bytes=size)
        print(f"  [ok]   {decade}s raw events ({m.human_size(size)})")


def download_register(output_dir: Path) -> None:
    out = m.ensure_dir(output_dir / "register")
    manifest = m.load(out)
    for filename in REGISTER_FILES:
        key = f"register-{filename}"
        if m.is_done(manifest, key):
            print(f"  [skip] register/{filename} already downloaded")
            continue
        url = f"{REGISTER_BASE}/{filename}"
        dest = out / filename
        try:
            size = _download(url, dest)
        except requests.HTTPError as exc:
            print(f"  [fail] {filename}: {exc}", file=sys.stderr)
            continue
        m.mark_done(out, manifest, key, file=str(dest), bytes=size)
        print(f"  [ok]   register/{filename} ({m.human_size(size)})")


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
    args = parser.parse_args()

    if not (args.csv_years or args.raw_decades or args.register):
        parser.error("pass at least one of --csv-years, --raw-decades, --register")

    if args.csv_years:
        print("CSV product:")
        download_csv_years(args.output_dir, _parse_year_range(args.csv_years))
    if args.raw_decades:
        print("Raw event files:")
        download_raw_decades(args.output_dir, [int(d) for d in args.raw_decades.split(",")])
    if args.register:
        print("Chadwick register:")
        download_register(args.output_dir)

#!/usr/bin/env python3
"""Handle the Lahman Database's manual-download requirement, with an
automatic network fallback.

SABR distributes the current Lahman release only through a Box.com folder
with no stable, scriptable direct-download URL (Box's API returns 401
without an app-registered OAuth token; confirmed the shared-folder link
itself only 301-redirects to an interactive web UI, not a file). There is
no way to script this step -- it needs a human with a browser.

This script:
  1. Checks --output-dir for an already-downloaded zip (glob lahman*.zip).
  2. If missing, prints the manual-download instructions and, unless
     --no-fallback is passed, downloads a fallback mirror instead so you
     have something to work with immediately.

The fallback used by default here is cbwinslow/lahman-database-csv -- an
unofficial but properly-licensed (CC BY-SA 3.0, matching SABR's own terms)
GitHub mirror of SABR's actual current release (the 1871-2025 CSV release,
uploaded 2026-08-09), created specifically to fix the "no stable download
URL" problem this script exists to work around. Unlike a random old fork,
this one carries correct attribution to SABR/Sean Lahman and states clearly
it's an unedited re-post -- see that repo's own README. It won't
auto-update when SABR publishes a new annual release, though, so if you
need the very latest data, do the manual download instead or check whether
the mirror has been refreshed. If you don't want to depend on this mirror
at all, pass --fallback-url with your own choice, or just do the manual
download.

Usage:
  python download_lahman.py --output-dir ./baseball_data/lahman
  python download_lahman.py --output-dir ./baseball_data/lahman --no-fallback
  python download_lahman.py --output-dir ./baseball_data/lahman --fallback-url https://github.com/<you>/lahman-mirror/archive/refs/heads/main.zip
"""

import argparse
from pathlib import Path

import manifest as m
import requests

MANUAL_INSTRUCTIONS = """
Lahman Database -- manual download required
=============================================
SABR only distributes the current release via an interactive Box.com folder:

  1. Open: https://sabr.box.com/s/y1prhc795jk8zvmelfd3jq7tl389y6cd
     (linked from https://sabr.org/lahman-database/)
  2. Download the whole folder as a zip (top-right download icon).
  3. Save it into: {output_dir}/lahman_<whatever>.zip
     (filename doesn't matter -- this skill globs lahman*.zip)

Re-run this script after saving the file and it'll pick it up.
"""

DEFAULT_FALLBACK_URL = "https://github.com/cbwinslow/lahman-database-csv/archive/refs/heads/main.zip"


def find_local_zip(output_dir: Path) -> Path | None:
    matches = sorted(output_dir.glob("lahman*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None


def download_fallback(output_dir: Path, fallback_url: str) -> None:
    out = m.ensure_dir(output_dir)
    manifest = m.load(out)
    if m.is_done(manifest, "network-fallback"):
        print("  [skip] network fallback already downloaded")
        return
    resp = requests.get(fallback_url, timeout=120, stream=True)
    resp.raise_for_status()
    # Deliberately does NOT start with "lahman" -- find_local_zip()'s glob
    # (lahman*.zip) exists to detect a *manually* downloaded file; this
    # fallback file matching that pattern was a real bug found in testing
    # (status.py and find_local_zip both misreported it as "manual").
    dest = out / "fallback_mirror.zip"
    total = 0
    with dest.open("wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            f.write(chunk)
            total += len(chunk)
    m.mark_done(out, manifest, "network-fallback", file=str(dest), bytes=total, source_url=fallback_url)
    print(f"  [ok]   network fallback downloaded ({m.human_size(total)}) -- properly-licensed mirror of SABR's actual current release")
    print(f"         source: {fallback_url}")
    print("         (unzips to <root>/data/*.csv -- see that repo's README for what's inside)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/lahman"))
    parser.add_argument("--no-fallback", action="store_true", help="don't auto-download the fallback mirror if no manual zip is present")
    parser.add_argument("--fallback-url", default=DEFAULT_FALLBACK_URL, help="override the fallback mirror URL")
    args = parser.parse_args()

    m.ensure_dir(args.output_dir)
    local = find_local_zip(args.output_dir)
    manifest = m.load(args.output_dir)
    if local:
        print(f"  [ok]   found manually-downloaded zip: {local.name}")
    elif m.is_done(manifest, "network-fallback"):
        print("  [skip] no manual zip present, but the fallback mirror is already downloaded -- nothing to do.")
        print("         Do the manual download above if you specifically need a newer release than the mirror has.")
    else:
        print(MANUAL_INSTRUCTIONS.format(output_dir=args.output_dir))
        if not args.no_fallback:
            print("No local zip found -- downloading the fallback mirror so there's something to work with:")
            download_fallback(args.output_dir, args.fallback_url)

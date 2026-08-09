# Lahman Database

Season-level batting/pitching/fielding/team/awards/salary/Hall-of-Fame stats, 1871–present. License: CC BY-SA.

## Why this one can't be fully scripted

SABR distributes the current release only through a Box.com folder with **no stable, scriptable direct-download URL**. Confirmed directly, not assumed: Box's API returns 401 without an app-registered OAuth token, and the shared-folder link itself (`https://sabr.box.com/s/y1prhc795jk8zvmelfd3jq7tl389y6cd`) only 301-redirects into an interactive web UI — there's no file to `curl` at the end of that redirect chain. This is a real constraint of how SABR hosts it, not a shortcut this skill is taking.

## The manual step

1. Open <https://sabr.box.com/s/y1prhc795jk8zvmelfd3jq7tl389y6cd> (linked from <https://sabr.org/lahman-database/>).
2. Download the whole folder as a zip (top-right download icon in Box's UI).
3. Save it into your output directory as `lahman_<anything>.zip` — `scripts/download_lahman.py` globs `lahman*.zip` and picks the most recently modified match, so the exact name doesn't matter.
4. Re-run `download_lahman.py` — it'll find the local zip and stop trying the fallback.

**An AI agent cannot do this step itself** — it requires a human with a browser session. If you're an agent running this skill unattended, the right move is to tell the user this step exists and wait, not to try to work around it (e.g. don't attempt to scrape Box's web UI — that's fragile, likely against Box's ToS, and the fallback below already covers the "I need something now" case).

## The automatic fallback

If no local zip is found, `download_lahman.py` downloads a mirror instead, so a fresh setup isn't blocked entirely:

```
https://github.com/cbwinslow/lahman-database-csv/archive/refs/heads/main.zip
```

**What this actually is**: a purpose-built mirror repo (`cbwinslow/lahman-database-csv`), created specifically to solve this script's own "no stable download URL" problem, hosting SABR's actual current release (the 1871-2025 CSV release) — not a stale, years-old fork left over from something else. It carries a real README with full attribution to SABR/Sean Lahman, states plainly it's an unedited re-post, and is licensed CC BY-SA 3.0 matching SABR's own terms (see that repo's README/LICENSE for the full text). Verified directly (2026-08-09): downloads correctly, unzips to `<root>/data/*.csv` with SABR's own `readme2025.txt` included.

Caveats, so you're not taking this on faith:
- **It won't auto-update.** SABR publishes a new release annually; this mirror reflects whatever release was current when it was last refreshed (check its commit history for the date). If you need this year's very latest release and the mirror hasn't caught up, do the manual download instead.
- **It depends on one person's (cbwinslow's) GitHub account staying up**, same structural caveat as any single-maintainer mirror. If you're building something that needs to be robust independent of that, pass your own `--fallback-url`, or do the manual download.

```bash
python download_lahman.py --output-dir ./baseball_data/lahman --fallback-url https://github.com/<someone-else>/lahman-mirror/archive/refs/heads/main.zip
```

## Loading the zip once you have it

Both the manual download and the fallback are zip archives of CSV files (Lahman's own `Batting.csv`, `Pitching.csv`, `Fielding.csv`, `People.csv`, `Teams.csv`, `AwardsPlayers.csv`, `HallOfFame.csv`, etc. — table names and columns are Lahman's own well-known, stable schema, unchanged across releases for years). This skill stops at "you have the zip on disk" — unzip and load with plain `zipfile`/`pandas.read_csv` as needed for whatever you're building; there's nothing source-specific left to figure out once the file is local. Note the fallback's internal path is `<repo>-main/data/*.csv` (one extra `data/` level versus the manual download's flat layout) — account for that if you're scripting the unzip step.

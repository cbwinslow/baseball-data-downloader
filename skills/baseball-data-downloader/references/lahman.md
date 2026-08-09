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

If no local zip is found, `download_lahman.py` downloads a frozen snapshot instead, so a fresh setup isn't blocked entirely:

```
https://github.com/cbwinslow/baseballdatabank/archive/refs/heads/master.zip
```

**Be clear-eyed about what this actually is**: this is one specific person's (cbwinslow's) preserved GitHub fork, not an official or canonical source. Verified directly (2026-08-08): the *original* `chadwickbureau/baseballdatabank` repo this presumably descended from now returns a plain **404** — it's been deleted upstream. cbwinslow's fork is a real, reachable substitute (confirmed 302 redirect to a real archive download, 9.3MB, downloaded and verified successfully), but:

- **The data is stale**, frozen at whatever that fork's last update was — not current-season data.
- **It depends on one person's GitHub account staying up.** If you're building something you want to be robust/portable for others, consider searching GitHub for other `baseballdatabank` forks and passing your own choice via `--fallback-url`, or just doing the manual download instead — don't take this default on faith for anything that matters.

```bash
python download_lahman.py --output-dir ./baseball_data/lahman --fallback-url https://github.com/<someone-else>/baseballdatabank/archive/refs/heads/master.zip
```

## Loading the zip once you have it

Both the manual download and the fallback are zip archives of CSV files (Lahman's own `Batting.csv`, `Pitching.csv`, `Fielding.csv`, `People.csv`, `Teams.csv`, `AwardsPlayers.csv`, `HallOfFame.csv`, etc. — table names and columns are Lahman's own well-known, stable schema, unchanged across releases for years). This skill stops at "you have the zip on disk" — unzip and load with plain `zipfile`/`pandas.read_csv` as needed for whatever you're building; there's nothing source-specific left to figure out once the file is local.

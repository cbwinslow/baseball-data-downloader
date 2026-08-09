---
name: baseball-data-downloader
description: "Download and organize free MLB/baseball data from pybaseball (Statcast, Baseball-Reference), the MLB Stats API, the Lahman Database, and Retrosheet (CSV product, raw event files, Chadwick player-ID register) into resumable, manifest-tracked local directories. Use whenever the user wants to download, fetch, bootstrap, or bulk-collect baseball/MLB data; asks about Statcast, pybaseball, MLB Stats API, Lahman, or Retrosheet data collection; is setting up a new baseball data project or pipeline; or needs historical or current-season baseball data files organized on disk before loading them anywhere. This skill only downloads and organizes raw files -- it does not create a database or load data into one; pair it with a separate ingestion step for that. For parsing Retrosheet's raw event/box-score files with cwevent/cwgame/cwbox specifically, see the companion chadwick-tools skill."
---

# Baseball Data Downloader

Downloads free, public MLB/baseball data from four source families and lands it as organized files on disk, tracked by a per-directory `manifest.json` so an interrupted run resumes instead of re-fetching everything. No database, no ingestion logic, no dependency on any specific downstream project — just get real data onto disk in a predictable layout.

**Every command and field claim in this skill was tested live against the real APIs/URLs on 2026-08-08**, not copied from documentation — see each reference file for what was actually verified.

## When to reach for this vs. writing something from scratch

If you're about to hand-write a `requests.get()` loop against Statcast, the MLB Stats API, or Retrosheet, stop — this skill's scripts already handle resumability (via `manifest.py`), correct URLs/endpoints (verified, not guessed), and the real gotchas each source has (see the per-source reference files). Read the matching reference file, then either run the bundled script or adapt its pattern.

## Setup

```bash
pip install requests pybaseball MLB-StatsAPI
```

All three are free, unauthenticated, actively-maintained PyPI packages — no API keys, no signup, for any of the four sources. (Lahman is the one exception: it needs one manual human step, not a package — see `references/lahman.md`.)

## The four sources, at a glance

| Source | What it gives you | Auth needed | Script |
|---|---|---|---|
| **pybaseball** | Statcast pitch-level tracking (119 cols, 2008+), Baseball-Reference season batting/pitching stats | None | `scripts/download_pybaseball.py` |
| **MLB Stats API** | Schedule, standings, rosters, live game state — via the `statsapi` package | None | `scripts/download_mlb_stats_api.py` |
| **Lahman Database** | Season-level batting/pitching/fielding/team/awards stats, 1871–present | None, but needs a manual browser download step | `scripts/download_lahman.py` |
| **Retrosheet** | Pre-parsed CSV product + raw event files + the Chadwick player-ID crosswalk | None | `scripts/download_retrosheet.py` |

Read the matching `references/*.md` file before using a source for anything beyond the basic examples below — each one documents real gotchas (rate limits, what a "full" pull actually means, known-broken functions to avoid) found by testing directly, not assumed.

## Quick start

```bash
cd skills/baseball-data-downloader/scripts

# Retrosheet: current season's pre-parsed CSVs + the player-ID crosswalk
python download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2024 --register

# MLB Stats API: a week of schedule data
python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --schedule 2024-04-01:2024-04-07

# pybaseball: one day of Statcast (see references/pybaseball.md before pulling more than a
# few days at once -- full history is a multi-hour job)
python download_pybaseball.py --output-dir ./baseball_data/pybaseball --statcast 2024-04-01:2024-04-01

# Lahman: prints manual-download instructions, auto-downloads a properly-licensed mirror in the meantime
python download_lahman.py --output-dir ./baseball_data/lahman
```

Every script:
- Takes `--output-dir` (default `./baseball_data/<source>`) — fully configurable, nothing hardcoded to any specific machine or project.
- Is idempotent — re-run the same command and already-downloaded files are skipped (checked against `manifest.json` in each output directory), not re-fetched.
- Prints `[ok]`/`[skip]`/`[fail]` per item so a long run's progress is legible, not a silent wall of output.

## Output layout

```
baseball_data/
├── pybaseball/
│   ├── statcast/          statcast_<start>_<end>.csv + manifest.json
│   ├── bref_batting/       batting_<year>.csv + manifest.json
│   └── bref_pitching/      pitching_<year>.csv + manifest.json
├── mlb_api/
│   ├── schedule/           schedule_<start>_<end>.json + manifest.json
│   ├── standings/          standings_<year>.json + manifest.json
│   └── rosters/            roster_<team_id>_<year>.json + manifest.json
├── lahman/
│   └── lahman_*.zip (manual) or lahman_database_csv_fallback.zip (auto) + manifest.json
└── retrosheet/
    ├── csv/                <year>csvs.zip + manifest.json
    ├── raw_events/         <decade>seve.zip + manifest.json
    └── register/            people-0..15.csv, names.csv, links.csv, countries.csv + manifest.json
```

Each subdirectory's `manifest.json` is a flat `{"completed": {"<key>": {"file": ..., "bytes": ...}}}` map — read it directly if you need to check what's already on disk without re-parsing filenames.

## What this skill deliberately does not do

- **No database, no ORM, no ingestion.** Files land on disk as CSV/JSON/zip, exactly as the source provides them (or close to it — Statcast/Baseball-Reference go through pybaseball's own DataFrame layer, which is the standard way to consume them). Loading these into Postgres/SQLite/whatever is a separate, deliberately different concern — don't conflate download reliability with schema design.
- **No raw-event parsing.** Retrosheet's raw `.EVA`/`.EVN` files need `cwevent`/`cwgame`/`cwbox` to turn into structured data — that's the companion `chadwick-tools` skill's job, not this one's. This skill only fetches the zip; it doesn't unzip or parse it.
- **No full-historical-bootstrap orchestration.** Pulling everything back to 1871/2008/whenever is a real, multi-hour-to-multi-day undertaking depending on the source (Statcast especially — see `references/pybaseball.md`). This skill gives you the building blocks (a script per source, resumable); deciding how much history to actually pull, and orchestrating that as a single long-running job, is a deliberate choice for whoever's using this, not something to do by default.

## Reference files

- `references/pybaseball.md` — Statcast batching strategy, known-broken functions to avoid, real column counts
- `references/mlb-stats-api.md` — endpoint shapes, what's free vs. rate-limited, live-game caveats
- `references/lahman.md` — the manual-download step in full, and the fallback's real provenance
- `references/retrosheet.md` — CSV product vs. raw events vs. register, and how this connects to `chadwick-tools`

---
name: baseball-data-downloader
description: "Download and organize free MLB/baseball data from pybaseball (Statcast, Baseball-Reference), MLB Stats API, Lahman, and Retrosheet into resumable, manifest-tracked local directories -- including full historical depth via --full-history, orchestrated with download_all.py and monitored with status.py. Use whenever the user wants to download, fetch, bootstrap, or bulk-collect baseball/MLB data (a sample range or complete history); asks about Statcast, pybaseball, MLB Stats API, Lahman, or Retrosheet data collection; is setting up a new baseball data project; or needs baseball data files organized on disk before loading them anywhere. Downloads and organizes raw files only -- no database, no ingestion; pair with a separate step for that. For parsing Retrosheet's raw event/box-score files with cwevent/cwgame/cwbox, see the companion chadwick-tools skill."
---

# Baseball Data Downloader

Downloads free, public MLB/baseball data from four source families and lands it as organized files on disk, tracked by a per-directory `manifest.json` so an interrupted run resumes instead of re-fetching everything. No database, no ingestion logic, no dependency on any specific downstream project — just get real data onto disk in a predictable layout, from a single day's worth up to each source's complete history.

**Every command, field claim, rate-limit finding, and coverage-year figure in this skill was tested live or pulled from a verified, already-in-production connector (cbwinslow/mlb-baseball) — not copied from documentation and not guessed.** See each reference file for what was actually verified.

## When to reach for this vs. writing something from scratch

If you're about to hand-write a `requests.get()` loop against Statcast, the MLB Stats API, or Retrosheet, stop — this skill's scripts already handle resumability (via `manifest.py`), retry-with-backoff (`net.py`), correct URLs/endpoints and coverage years (verified, not guessed), and the real gotchas each source has (see the per-source reference files). Read the matching reference file, then either run the bundled script or adapt its pattern.

## Setup

```bash
pip install requests pybaseball MLB-StatsAPI
```

All three are free, unauthenticated, actively-maintained PyPI packages — no API keys, no signup, for any of the four sources. (Lahman is the one exception: it needs one manual human step, not a package — see `references/lahman.md`.)

## The four sources, at a glance

| Source | What it gives you | Full history | Script |
|---|---|---|---|
| **pybaseball** | Statcast pitch-level tracking (119 cols), Baseball-Reference season batting/pitching stats | 2008–present (both) | `scripts/download_pybaseball.py` |
| **MLB Stats API** | Schedule, standings, rosters, live game state | Schedule/rosters 1901–present, standings 1969–present | `scripts/download_mlb_stats_api.py` |
| **Lahman Database** | Season-level batting/pitching/fielding/team/awards stats | 1871–present (one download, not chunked) | `scripts/download_lahman.py` |
| **Retrosheet** | Pre-parsed CSV product + raw event files + Chadwick player-ID crosswalk | CSV 1898–present, raw events 1910s–present | `scripts/download_retrosheet.py` |

None of the four sources publish an official rate limit — see "Rate limits" below for what's actually known instead. Read the matching `references/*.md` file before using a source for anything beyond the basic examples below.

## Quick start (small ranges)

```bash
cd skills/baseball-data-downloader/scripts

python download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2024 --register
python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --schedule 2024-04-01:2024-04-07
python download_pybaseball.py --output-dir ./baseball_data/pybaseball --statcast 2024-04-01:2024-04-01
python download_lahman.py --output-dir ./baseball_data/lahman
```

## Full history, one source at a time

Every script (except `download_lahman.py`, which is a single fetch already covering full history) takes `--full-history` — no need to hand-compute date ranges or decade lists, the real coverage years are baked in and verified (see the table above):

```bash
python download_retrosheet.py --output-dir ./baseball_data/retrosheet --full-history
python download_pybaseball.py --output-dir ./baseball_data/pybaseball --full-history   # realistically hours -- see Speed below
python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --full-history
```

`--full-history` for MLB Stats API deliberately excludes team rosters — full roster history needs per-franchise team-ID history (teams relocate/rename over 125 years), a genuinely separate, harder problem this skill doesn't solve. Pull specific team/season rosters individually with `--team-roster`/`--season` instead.

## Full history, everything, one command

```bash
python download_all.py --output-dir ./baseball_data
```

Runs all four sources' full-history pulls in sequence (cheapest/fastest first: Retrosheet, Lahman, MLB Stats API, then Statcast last since it dominates total time), logging each source's full output to `<output-dir>/logs/<source>.log` as well as the console. **This is a genuinely long-running job — realistically hours**, driven almost entirely by Statcast's full 2008–present pull. Safe to interrupt (Ctrl-C) and re-run: every underlying script resumes from its own `manifest.json` rather than starting over. Run a subset with `--sources retrosheet,lahman` if you don't want everything at once.

For a real background run (so it survives closing your terminal):
```bash
nohup python download_all.py --output-dir ./baseball_data > /dev/null 2>&1 &
```

## Monitoring a long-running download

```bash
python status.py --output-dir ./baseball_data
```

Reads every source's `manifest.json` directly (no re-fetching, no network calls) and reports a progress bar per category against each source's known full-history size — answers "is this done, and if not, what's left" without reading logs or babysitting a terminal. Check `<output-dir>/logs/<source>.log` for the full detail behind any source's current state, especially after a `[fail]` line — every script prints failures inline (not just successes) so a partial run is visible, not silently incomplete.

Each subdirectory's own `manifest.json` is a flat `{"completed": {"<key>": {"file": ..., "bytes": ...}}}` map if you need per-item detail (exact files, sizes, timestamps) beyond `status.py`'s summary.

## Rate limits — what's actually known, not guessed

**None of the four sources publish an official rate limit.** That doesn't mean unlimited — real production runs against these exact sources (cbwinslow/mlb-baseball's own full-history bootstrap) hit real transient failures under sustained load:

- **MLB Stats API**: real `503` ("first byte timeout") errors on 5 of 126 historical season pulls during a real full-history bootstrap.
- **Retrosheet**: a real bootstrap hit `ConnectionError` ("Remote end closed connection without response") after sustained repeated requests.
- **Baseball Savant (Statcast)**: no observed 429s in that project's own run history, and `robots.txt` has no `Crawl-delay`/`Disallow` — but a 1-second pause between weekly chunks is kept anyway as cheap insurance (adds minutes, not hours, to a multi-hour run).
- **Lahman (GitHub)**: a single whole-file download, not a sustained request pattern — no special handling needed beyond the same retry wrapper.

Every script in this skill wraps its requests in `net.py`'s retry-with-backoff (honors a server's `Retry-After` header when present, distinguishes retryable 5xx/429/408/425 from permanent 4xx which is never retried) — the same pattern `cbwinslow/mlb-baseball`'s own `net.py` uses in production against these exact sources, not a new design.

## Speed & concurrency

**The short version: bounded, source-appropriate concurrency where it's proven safe; strictly sequential where it isn't.** This isn't a guess — it follows a real, hard-won lesson from `cbwinslow/mlb-baseball`'s own history:

> That project once tried a bounded thread pool (`ThreadPoolExecutor(max_workers=4)`) inside a single connector's per-year fetch loop (Retrosheet). It worked in testing, then **hung in real production** — 44 threads frozen in the kernel's `futex_wait_queue`, no network or disk activity, after progressing normally for 100+ iterations first. No profiler was available to root-cause it further; they reverted to sequential and moved all concurrency to the *outer* level instead — running independent connectors (different servers) in parallel with each other, never parallelizing *inside* one connector's own request loop.

This skill follows the same boundary:

- **`pybaseball.statcast()` already parallelizes internally**, bounded to whatever single date range you pass it (its own `ThreadPoolExecutor`, one thread per day within that range) — already the library's own proven-safe default. This skill's weekly-chunking (`download_statcast_full_history`) does **not** add a second layer of concurrency across weeks/seasons on top of that.
- **MLB Stats API and Retrosheet's per-year/per-decade loops are strictly sequential** by default — same shape as the code that deadlocked, so no risk taken there without evidence it's actually safe here.
- **`download_retrosheet.py --parallel N`** is the one place this skill offers explicit concurrency beyond a single library call: independent whole-file zip downloads (decades, CSV years) have no shared write state and no per-item request-loop coupling — a structurally different, lower-risk shape than the pattern that deadlocked. Capped low (a handful, not dozens) and off by default (`--parallel 1`) — verified live with `--parallel 3` across 3 real decade files with no issues, but "worked once in testing" was exactly what preceded the real deadlock above, so treat this as a real trade of some risk for speed, not a free win.
- **`download_all.py` runs its four sources sequentially**, not concurrently with each other — a deliberate choice (unlike `cbwinslow/mlb-baseball`'s own outer-level connector concurrency, which is safe because those connectors hit genuinely different servers): interleaving this skill's own request loops across sources multiplies concurrent load on unrelated third-party servers for no proven benefit, when the dominant cost (Statcast) doesn't shrink from it anyway.

If you want to push further than this, treat it as a real experiment with real risk — watch for the exact deadlock signature above (`ps`/`/proc/<pid>/status` showing many more threads than expected, all blocked, with zero I/O for sustained periods), not just "it seems to be taking a while."

## Output layout

```
baseball_data/
├── logs/                    <source>.log (written by download_all.py)
├── pybaseball/
│   ├── statcast/            statcast_<start>_<end>.csv + manifest.json
│   ├── bref_batting/        batting_<year>.csv + manifest.json
│   └── bref_pitching/       pitching_<year>.csv + manifest.json
├── mlb_api/
│   ├── schedule/            schedule_<start>_<end>.json + manifest.json
│   ├── standings/           standings_<year>.json + manifest.json
│   └── rosters/             roster_<team_id>_<year>.json + manifest.json
├── lahman/
│   └── lahman_*.zip (manual) or fallback_mirror.zip (auto) + manifest.json
└── retrosheet/
    ├── csv/                 <year>csvs.zip + manifest.json
    ├── raw_events/          <decade>seve.zip + manifest.json
    └── register/            people-0..15.csv, names.csv, links.csv, countries.csv + manifest.json
```

## What this skill deliberately does not do

- **No database, no ORM, no ingestion.** Files land on disk as CSV/JSON/zip, exactly as the source provides them (or close to it — Statcast/Baseball-Reference go through pybaseball's own DataFrame layer, which is the standard way to consume them). Loading these into Postgres/SQLite/whatever is a separate, deliberately different concern — don't conflate download reliability with schema design.
- **No raw-event parsing.** Retrosheet's raw `.EVA`/`.EVN` files need `cwevent`/`cwgame`/`cwbox` to turn into structured data — that's the companion `chadwick-tools` skill's job, not this one's. This skill only fetches the zip; it doesn't unzip or parse it.
- **No full roster history.** See the `--full-history` note above — team-ID/franchise history over 125 years is a genuinely separate problem, not solved here.

## Reference files

- `references/pybaseball.md` — Statcast batching strategy, known-broken functions to avoid, real column counts
- `references/mlb-stats-api.md` — endpoint shapes, coverage-year boundaries, live-game caveats
- `references/lahman.md` — the manual-download step in full, and the fallback's real provenance
- `references/retrosheet.md` — CSV product vs. raw events vs. register, and how this connects to `chadwick-tools`

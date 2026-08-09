# Retrosheet (+ the Chadwick player-ID register)

Three genuinely different things live under "Retrosheet" here — know which one you actually need before downloading.

## 1. Pre-parsed CSV product — the fast path, no parsing tool needed

```
https://www.retrosheet.org/downloads/{year}/{year}csvs.zip
```
Verified live (2026-08-08): 200 OK for 2024. One zip per year, seven properly-headered CSVs inside (play-by-play + per-game/per-player batting/pitching/fielding/team stats, game info, rosters). Coverage starts at **1898** for this specific product. This is Retrosheet's own official pre-parsed output — no `cwevent`/`cwgame` needed, just unzip and read CSVs directly.

```bash
python scripts/download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2020-2024
```

## 2. Raw event files — the source-of-record, needs Chadwick's CLI tools to parse

```
https://www.retrosheet.org/events/{decade}seve.zip
```
Verified live (2026-08-08): 200 OK for the 2020s. Multi-year decade zips of Retrosheet's own raw `.EVA`/`.EVN`/`.EVF`/`.EVR` (+ `.EDA`/`.EDN` deduced) files — the format Retrosheet itself treats as authoritative, full play-by-play back to **1910**. This skill only fetches the zip; **turning these into structured rows needs `cwevent`/`cwgame`/`cwbox`, which is a separate concern — see the companion `chadwick-tools` skill for installing those tools and using them correctly** (including real gotchas like the working-directory requirement and field-count bugs that skill already found and fixed). Don't duplicate that instruction set here; read it there once you have the zip downloaded.

```bash
python scripts/download_retrosheet.py --output-dir ./baseball_data/retrosheet --raw-decades 2020
# then: unzip, and hand off to chadwick-tools for parsing
```

Why both #1 and #2 exist in the same pipeline: the CSV product is Retrosheet's own *generated* output — fast to use, but you're trusting their generation choices. The raw event files are the actual source-of-record; re-parsing them yourself with Chadwick avoids permanent dependence on Retrosheet's CSV-generation pipeline specifically. Most projects want #1 for speed and #2 for anything where source-fidelity matters — not an either/or choice.

## 3. Chadwick player-ID register — the crosswalk you need to join across sources

```
https://raw.githubusercontent.com/chadwickbureau/register/master/data/{filename}
```
Verified live (2026-08-08): confirmed the real file layout by listing the repo's `data/` directory directly rather than guessing — it's **sharded**: `people-0.csv` through `people-15.csv` (16 files, ~4MB each), plus single files `names.csv`, `links.csv`, `countries.csv`. (A single `people.csv` at the repo root does **not** exist — an easy, confirmed-wrong guess to make from the repo name alone.)

This is the canonical crosswalk between Retrosheet IDs, MLBAM IDs, Baseball-Reference IDs, and FanGraphs IDs for the same player — needed to join data pulled from different sources in this skill (Retrosheet uses its own IDs, MLB Stats API uses MLBAM IDs, Baseball-Reference/pybaseball use bbref IDs). Download this early if you're combining sources at all.

```bash
python scripts/download_retrosheet.py --output-dir ./baseball_data/retrosheet --register
```

## Other Retrosheet products this skill doesn't cover (yet)

Retrosheet also publishes box-score-only files (`cwbox`-only coverage for 1871-1874/1898-1909/Negro League games), game logs (`gl{year}.zip`, one row per game back to 1871), reference files (ballpark codes, team ID history, biographical data), rosters, schedules, and a transaction database (frozen Nov 2021). All follow the same "static/per-year zip, no auth" pattern as #1/#2 above — not built into `download_retrosheet.py` yet because the four sources named for this skill's first version didn't call for them specifically. Adding one is a small, mechanical extension of the existing script's pattern (see `download_csv_years`/`download_raw_decades` for the shape to copy) if you need one of these.

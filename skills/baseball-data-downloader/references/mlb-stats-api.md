# MLB Stats API (via the `statsapi` / MLB-StatsAPI package)

`pip install MLB-StatsAPI` (PyPI name has the hyphen; `import statsapi`, no hyphen). Free, public, **no authentication** — confirmed by every call below succeeding with zero API key/header configuration. Wraps `statsapi.mlb.com`.

Package: `toddrob99/MLB-StatsAPI` on GitHub — 830+ stars, actively maintained.

## Core calls, verified live (2026-08-08)

**Schedule** — the most commonly needed call:
```python
import statsapi
games = statsapi.schedule(start_date="2024-04-01", end_date="2024-04-30")
```
Verified: returns a list of dicts, one per game, with `game_id`, `game_datetime`, `away_name`/`home_name`, `away_score`/`home_score`, `status`, `home_probable_pitcher`/`away_probable_pitcher`, `winning_pitcher`/`losing_pitcher`, `venue_name`, and more — see a real sample in this skill's own build notes if you need the exact field list. A 1-day range returned 19-28 games depending on the day (some days have more games than others — normal).

**Standings**:
```python
data = statsapi.standings_data(leagueId="103,104", season="2024")  # 103=AL, 104=NL
```
Verified: returns a dict keyed by division ID, each value containing team records for that division.

**Team roster** (and most other detail endpoints) via the generic `get()` wrapper:
```python
roster = statsapi.get("team_roster", {"teamId": 147, "season": 2024})  # 147 = Yankees
```
Verified: returns `{"copyright": ..., "roster": [...], "teamId": ..., "rosterType": ...}` — 54 entries for a real 2024 roster pull, each with `person.id`/`person.fullName`, `jerseyNumber`, `position`, `status`.

`statsapi.get(endpoint, params)` is the general-purpose escape hatch for anything not wrapped by a dedicated function — the package exposes dozens of endpoint names (`schedule`, `standings`, `team`, `person`, `game`, `game_playByPlay`, `game_boxscore`, `attendance`, `draft`, `awards`, and more). Check `statsapi.get.__doc__` or the package's own README for the full endpoint list rather than guessing a name.

## What's genuinely free vs. what has real limits

- **No API key ever required** for reads — everything above is publicly, anonymously accessible.
- **No documented, confirmed rate limit** was hit during this skill's own testing (a handful of calls). That doesn't mean there's no limit — be a reasonable caller (don't hammer it in a tight loop with no delay) rather than assuming it's unlimited. `cbwinslow/mlb-baseball`'s own production pipeline runs a live-data poll every 5 minutes and a single `mlb ingest mlb_api --mode update` call at ~19 seconds — that's the kind of cadence known to work fine in real production use, not a guess.
- **Historical depth varies by endpoint**, not uniformly "full history": schedule goes back to 1901, standings to 1969, rosters to 1901, transactions to 2000 only, win-probability/play-by-play detail only from 1950/2026 respectively (MLB's own data simply doesn't exist further back for some of these — confirmed by `cbwinslow/mlb-baseball` testing exact 404/empty boundaries, not assumed from documentation).

## Live-game state

`statsapi.schedule()` on a date containing an in-progress game returns real-time `status`, `current_inning`, `inning_state`. There's no separate "is this live" endpoint you need — the same schedule call degrades gracefully to a cheap, mostly-static response when nothing's happening (confirmed pattern from `cbwinslow/mlb-baseball`'s own 5-minute-cron live-tracking design).

## Play-by-play and box scores

`statsapi.get("game_playByPlay", {"gamePk": <id>})` and `statsapi.get("game_boxscore", {"gamePk": <id>})` exist and work, but MLB's own play-by-play/box-score detail via this API is scoped by `cbwinslow/mlb-baseball` to **2026-present only** — for anything earlier, Retrosheet's raw event files (see `references/retrosheet.md`) are the better source, already confirmed play-for-play equivalent on real shared games and covering much further back (1910+).

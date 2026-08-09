# pybaseball (Statcast + Baseball-Reference)

`pip install pybaseball`. No API key, no signup — it wraps public Baseball Savant/Baseball-Reference endpoints directly.

## Statcast — pitch-level tracking data

```python
import pybaseball as pb
pb.cache.enable()  # writes to ~/.pybaseball-cache -- avoids re-hitting Savant on repeat calls
df = pb.statcast(start_dt="2024-04-01", end_dt="2024-04-01")
```

**Verified live**: one day (2024-04-01) returned 4,190 rows × **119 columns**. This matches `cbwinslow/mlb-baseball`'s own already-verified figure (their `docs/DATA_SOURCES.md`: "119 columns vs. ~20" for MLB Stats API's own pitch data) — Statcast is a strict superset, which is why any pipeline pulling both should treat Statcast as the pitch-level source of record, not MLB Stats API.

**A real, harmless warning you'll see on every call**: `FutureWarning: errors='ignore' is deprecated ... in postprocessing.py`. This comes from inside pybaseball's own code (a pandas `.apply(pd.to_datetime, errors="ignore")` call), not your code — confirmed by triggering it directly. Safe to ignore or filter (`warnings.filterwarnings("ignore", category=FutureWarning)`) unless you specifically want to track when pybaseball fixes it upstream.

**Batching strategy — don't pull huge date ranges in one call.** Full history (2008–present) is a genuinely multi-hour job even batched well. `cbwinslow/mlb-baseball` confirmed ~2.6s/day when pulling in **weekly** chunks — that's the known-good granularity. Pulling a full year in one `statcast()` call risks a very long-running single request with no incremental progress; loop weekly instead:

```python
import datetime as dt
start = dt.date(2024, 4, 1)
end = dt.date(2024, 10, 1)
current = start
while current < end:
    chunk_end = min(current + dt.timedelta(days=6), end)
    df = pb.statcast(start_dt=str(current), end_dt=str(chunk_end))
    # ... save df, e.g. via download_pybaseball.py's pattern ...
    current = chunk_end + dt.timedelta(days=1)
```

`scripts/download_pybaseball.py --statcast START:END` takes one range per invocation deliberately — call it in a loop from your own orchestration (shell loop, cron, whatever) rather than the script trying to be clever about "full history" itself.

## Baseball-Reference season stats

```python
df = pb.batting_stats_bref(2024)   # verified live: 654 rows, 28 columns
df = pb.pitching_stats_bref(2024)  # verified live: 855 rows, 41 columns
```

Coverage: **2008–present only** — a hard limit in pybaseball itself (not a scoping choice on this skill's part; `cbwinslow/mlb-baseball` confirmed this directly, see their ADR-018).

For **WAR** specifically (not in the season-stats functions above): `pb.bwar_bat()` / `pb.bwar_pitch()` return Baseball-Reference's own WAR calculation, **full history back to 1871**, in one call each — no season parameter exists for these two. `cbwinslow/mlb-baseball` confirmed 126,418 / 57,686 real rows from these calls.

## Known-broken functions — don't use these, confirmed failing, not just flaky

Verified directly by `cbwinslow/mlb-baseball` (their ADR-018/ADR-024), not assumed:

| Function | Status | Why |
|---|---|---|
| `pb.batting_stats()` / `pb.pitching_stats()` (the FanGraphs ones, not `*_bref`) | **Broken** | `fangraphs.com` sits behind Cloudflare, blocks pybaseball's scraper: `HTTPError: ... Received status code 403`. Every call fails identically — not a rate limit, not occasional. No FanGraphs data is reachable through pybaseball at all right now. |
| `pb.team_batting_bref()` / `pb.team_pitching_bref()` | **Broken** | `IndexError` in the installed version. Team-level aggregates are derivable from pitch/play-level data instead if you need them. |
| `pb.top_prospects()` | **Broken** | Confirmed bug in pybaseball itself. |
| `pb.get_splits()` | Works, but no bulk form | Per-player-per-year only — fine for a single lookup, impractical for bulk collection (would mean one call per player per season). |

If a future pybaseball release fixes FanGraphs access, that's worth revisiting — but as of this writing, treat `*_bref` functions as the reliable season-stats path and skip the FanGraphs-backed ones entirely.

## Savant leaderboards (sprint speed, catcher framing, OAA, etc.)

Not covered by the bundled `download_pybaseball.py` script (18 separate leaderboard functions — `pb.statcast_sprint_speed()`, `pb.statcast_catcher_poptime()`, `pb.statcast_outs_above_average()`, etc., each its own API call). Coverage starts at **2015** for all of them (confirmed: 0 rows for 2014). If you need these, call the specific `pb.statcast_*` leaderboard function directly for the season you need — same `pb.cache.enable()` pattern applies.

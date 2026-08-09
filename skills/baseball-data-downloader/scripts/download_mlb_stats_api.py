#!/usr/bin/env python3
"""Download schedule/standings/roster data from MLB's free, unauthenticated
Stats API via the MLB-StatsAPI package (PyPI: MLB-StatsAPI, import name:
statsapi -- github.com/toddrob99/MLB-StatsAPI).

Verified live (2026-08-08): statsapi.schedule() returns real games with
real fields (game_id, teams, score, probable pitchers, etc.).

No official rate limit is published. cbwinslow/mlb-baseball's own production
full-history bootstrap (126 seasons) DID hit real transient 503s ("first
byte timeout") on 5 of them, though -- confirmed, not hypothetical. This
script retries transient failures via net.py and paces one season at a time
sequentially for --full-history, matching that project's own real,
already-proven approach rather than guessing at a safer one.

Requires: pip install MLB-StatsAPI

Usage:
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --schedule 2024-04-01:2024-04-30
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --standings 2024
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --team-roster 147 --season 2024
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --full-history
"""

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import manifest as m
import net

try:
    import statsapi
except ImportError:
    print("Missing dependency: pip install MLB-StatsAPI", file=sys.stderr)
    raise

# Real values from cbwinslow/mlb-baseball's own connector (confirmed via
# direct testing against the real API, not guessed): schedule/rosters go
# back to 1901, standings only to 1969 (a real MLB Stats API gap, not a
# scoping choice -- pre-1969 standings come from Lahman instead in that
# project's own pipeline).
FIRST_SCHEDULE_YEAR = 1901
FIRST_STANDINGS_YEAR = 1969
REQUEST_PAUSE_SECONDS = 0.5


def download_schedule(output_dir: Path, start_date: str, end_date: str) -> None:
    out = m.ensure_dir(output_dir / "schedule")
    manifest = m.load(out)
    key = f"schedule-{start_date}-{end_date}"
    if m.is_done(manifest, key):
        print(f"  [skip] schedule {start_date}..{end_date} already downloaded")
        return
    games = net.call_with_retry(statsapi.schedule, start_date=start_date, end_date=end_date)
    dest = out / f"schedule_{start_date}_{end_date}.json"
    dest.write_text(json.dumps(games, indent=2, default=str))
    m.mark_done(out, manifest, key, file=str(dest), rows=len(games))
    print(f"  [ok]   schedule {start_date}..{end_date}: {len(games)} games")


def download_standings(output_dir: Path, season: int) -> None:
    out = m.ensure_dir(output_dir / "standings")
    manifest = m.load(out)
    key = f"standings-{season}"
    if m.is_done(manifest, key):
        print(f"  [skip] standings {season} already downloaded")
        return
    # leagueId 103=AL, 104=NL -- both major leagues, confirmed via statsapi.get('league', {}) reference data.
    data = net.call_with_retry(statsapi.standings_data, leagueId="103,104", season=str(season))
    dest = out / f"standings_{season}.json"
    dest.write_text(json.dumps(data, indent=2, default=str))
    m.mark_done(out, manifest, key, file=str(dest))
    print(f"  [ok]   standings {season}")


def download_team_roster(output_dir: Path, team_id: int, season: int) -> None:
    out = m.ensure_dir(output_dir / "rosters")
    manifest = m.load(out)
    key = f"roster-{team_id}-{season}"
    if m.is_done(manifest, key):
        print(f"  [skip] team {team_id} roster {season} already downloaded")
        return
    roster = net.call_with_retry(statsapi.get, "team_roster", {"teamId": team_id, "season": season})
    dest = out / f"roster_{team_id}_{season}.json"
    dest.write_text(json.dumps(roster, indent=2, default=str))
    m.mark_done(out, manifest, key, file=str(dest))
    print(f"  [ok]   team {team_id} roster {season}")


def download_schedule_full_history(output_dir: Path) -> None:
    current_year = date.today().year
    years = list(range(FIRST_SCHEDULE_YEAR, current_year + 1))
    for i, year in enumerate(years):
        download_schedule(output_dir, f"{year}-01-01", f"{year}-12-31")
        if i < len(years) - 1:
            time.sleep(REQUEST_PAUSE_SECONDS)


def download_standings_full_history(output_dir: Path) -> None:
    current_year = date.today().year
    years = list(range(FIRST_STANDINGS_YEAR, current_year + 1))
    for i, year in enumerate(years):
        download_standings(output_dir, year)
        if i < len(years) - 1:
            time.sleep(REQUEST_PAUSE_SECONDS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/mlb_api"))
    parser.add_argument("--schedule", help="START:END dates, YYYY-MM-DD:YYYY-MM-DD")
    parser.add_argument("--standings", type=int, help="season year")
    parser.add_argument("--team-roster", type=int, help="MLB team ID (e.g. 147 = Yankees)")
    parser.add_argument("--season", type=int, help="season year, required with --team-roster")
    parser.add_argument(
        "--full-history",
        action="store_true",
        help=(
            f"download schedule {FIRST_SCHEDULE_YEAR}-present (one call per year) and standings "
            f"{FIRST_STANDINGS_YEAR}-present. Does NOT include --team-roster -- full roster history "
            "needs per-franchise team-ID history (teams relocate/rename), a genuinely separate, harder "
            "problem this skill doesn't solve; pull specific team/season rosters individually instead."
        ),
    )
    args = parser.parse_args()

    if not (args.schedule or args.standings or args.team_roster or args.full_history):
        parser.error("pass at least one of --schedule, --standings, --team-roster, --full-history")

    if args.full_history:
        print(f"Full history: schedule {FIRST_SCHEDULE_YEAR}-present, standings {FIRST_STANDINGS_YEAR}-present")
        print("Team rosters are NOT included in --full-history -- see --help for why.")
        print("Schedule:")
        download_schedule_full_history(args.output_dir)
        print("Standings:")
        download_standings_full_history(args.output_dir)
    else:
        if args.schedule:
            start, end = args.schedule.split(":", 1)
            download_schedule(args.output_dir, start, end)
        if args.standings:
            download_standings(args.output_dir, args.standings)
        if args.team_roster:
            if not args.season:
                parser.error("--team-roster requires --season")
            download_team_roster(args.output_dir, args.team_roster, args.season)

#!/usr/bin/env python3
"""Download schedule/standings/roster data from MLB's free, unauthenticated
Stats API via the MLB-StatsAPI package (PyPI: MLB-StatsAPI, import name:
statsapi -- github.com/toddrob99/MLB-StatsAPI).

Verified live (2026-08-08): statsapi.schedule() returns real games with
real fields (game_id, teams, score, probable pitchers, etc.).

Requires: pip install MLB-StatsAPI

Usage:
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --schedule 2024-04-01:2024-04-30
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --standings 2024
  python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --team-roster 147 --season 2024
"""

import argparse
import json
import sys
from pathlib import Path

import manifest as m

try:
    import statsapi
except ImportError:
    print("Missing dependency: pip install MLB-StatsAPI", file=sys.stderr)
    raise


def download_schedule(output_dir: Path, start_date: str, end_date: str) -> None:
    out = m.ensure_dir(output_dir / "schedule")
    manifest = m.load(out)
    key = f"schedule-{start_date}-{end_date}"
    if m.is_done(manifest, key):
        print(f"  [skip] schedule {start_date}..{end_date} already downloaded")
        return
    games = statsapi.schedule(start_date=start_date, end_date=end_date)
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
    data = statsapi.standings_data(leagueId="103,104", season=str(season))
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
    roster = statsapi.get("team_roster", {"teamId": team_id, "season": season})
    dest = out / f"roster_{team_id}_{season}.json"
    dest.write_text(json.dumps(roster, indent=2, default=str))
    m.mark_done(out, manifest, key, file=str(dest))
    print(f"  [ok]   team {team_id} roster {season}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path("./baseball_data/mlb_api"))
    parser.add_argument("--schedule", help="START:END dates, YYYY-MM-DD:YYYY-MM-DD")
    parser.add_argument("--standings", type=int, help="season year")
    parser.add_argument("--team-roster", type=int, help="MLB team ID (e.g. 147 = Yankees)")
    parser.add_argument("--season", type=int, help="season year, required with --team-roster")
    args = parser.parse_args()

    if not (args.schedule or args.standings or args.team_roster):
        parser.error("pass at least one of --schedule, --standings, --team-roster")

    if args.schedule:
        start, end = args.schedule.split(":", 1)
        download_schedule(args.output_dir, start, end)
    if args.standings:
        download_standings(args.output_dir, args.standings)
    if args.team_roster:
        if not args.season:
            parser.error("--team-roster requires --season")
        download_team_roster(args.output_dir, args.team_roster, args.season)

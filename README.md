# baseball-data-downloader

A [Claude Code](https://claude.com/claude-code) plugin/skill that downloads and organizes free MLB/baseball data from four source families into resumable, manifest-tracked local directories:

- **[pybaseball](https://github.com/jldbc/pybaseball)** — Statcast pitch-level tracking, Baseball-Reference season stats
- **MLB Stats API** — schedule, standings, rosters, live game state (via [MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI))
- **Lahman Database** — season-level batting/pitching/fielding/team stats, 1871–present
- **Retrosheet** — pre-parsed CSV product, raw event files, and the Chadwick player-ID register

No database, no ingestion logic, no API keys required for three of the four sources (Lahman needs one manual browser download step — see `skills/baseball-data-downloader/references/lahman.md`). Every command and field claim in this skill was tested live against the real APIs/URLs, not copied from documentation.

## Install

As a Claude Code plugin:
```bash
claude plugin marketplace add cbwinslow/baseball-data-downloader
claude plugin install baseball-data-downloader
```

Or just copy `skills/baseball-data-downloader/` into your own `~/.claude/skills/`.

## Usage

See `skills/baseball-data-downloader/SKILL.md` for the full guide. Quick version:

```bash
pip install -r skills/baseball-data-downloader/requirements.txt
cd skills/baseball-data-downloader/scripts

python download_retrosheet.py --output-dir ./baseball_data/retrosheet --csv-years 2024 --register
python download_mlb_stats_api.py --output-dir ./baseball_data/mlb_api --schedule 2024-04-01:2024-04-07
python download_pybaseball.py --output-dir ./baseball_data/pybaseball --statcast 2024-04-01:2024-04-01
python download_lahman.py --output-dir ./baseball_data/lahman
```

## Related

For parsing Retrosheet's raw event/box-score files with `cwevent`/`cwgame`/`cwbox` once downloaded, see the companion `chadwick-tools` skill (install instructions for Linux/macOS/Windows, plus real usage gotchas) — not yet published as its own repo; ask whoever gave you this one for a copy, or it may show up at `github.com/cbwinslow/chadwick-tools` later.

## License

MIT — see `LICENSE`.

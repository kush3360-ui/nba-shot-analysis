"""Extract: pull every regular-season shot attempt from the NBA Stats API.

The league-wide shot chart request (TeamID=0) times out, so we pull one
team-season at a time and cache each response as a parquet file in
data/raw/. Re-running the script skips anything already downloaded, so an
interrupted pull can simply be restarted.
"""
from __future__ import annotations

import argparse
import logging
import random
import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import shotchartdetail
from nba_api.stats.static import teams

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]

log = logging.getLogger("extract")


def fetch_team_season(team_id: int, season: str, retries: int = 4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (shots, league_averages) for one team-season, retrying with backoff."""
    for attempt in range(1, retries + 1):
        try:
            resp = shotchartdetail.ShotChartDetail(
                team_id=team_id,
                player_id=0,
                season_nullable=season,
                season_type_all_star="Regular Season",
                context_measure_simple="FGA",  # FGA = makes AND misses
                timeout=60,
            )
            shots, league_avg = resp.get_data_frames()[:2]
            return shots, league_avg
        except Exception as exc:  # network errors, empty bodies, rate limits
            wait = 2 ** attempt + random.random()
            log.warning("team %s %s attempt %d failed (%s); retrying in %.0fs",
                        team_id, season, attempt, type(exc).__name__, wait)
            time.sleep(wait)
    raise RuntimeError(f"Giving up on team {team_id} season {season}")


def main(seasons: list[str], pause: float) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    all_teams = teams.get_teams()
    for season in seasons:
        for t in all_teams:
            out = RAW_DIR / f"shots_{season}_{t['abbreviation']}.parquet"
            if out.exists():
                continue
            shots, league_avg = fetch_team_season(t["id"], season)
            shots.to_parquet(out, index=False)
            la_out = RAW_DIR / f"league_avg_{season}.parquet"
            if not la_out.exists() and not league_avg.empty:
                league_avg.to_parquet(la_out, index=False)
            log.info("%s %s: %d shots", season, t["abbreviation"], len(shots))
            time.sleep(pause)  # be polite to stats.nba.com


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--seasons", nargs="+", default=DEFAULT_SEASONS)
    p.add_argument("--pause", type=float, default=1.0)
    a = p.parse_args()
    main(a.seasons, a.pause)

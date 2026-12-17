"""Export: run the SQL analyses and write clean CSVs for Power BI and R.

exports/analysis/  one CSV per query in sql/analysis/
exports/powerbi/   star-schema tables + pre-aggregated tables for the dashboard
exports/r/         shot-level and summary tables for hypothesis testing in R
"""
from __future__ import annotations

import logging
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "nba_shots.duckdb"
EXPORTS = ROOT / "exports"

log = logging.getLogger("export")

POWERBI = {
    "fact_shots": "SELECT * FROM fact_shots",
    "dim_player": "SELECT * FROM dim_player",
    "dim_team": "SELECT * FROM dim_team",
    "dim_game": "SELECT * FROM dim_game",
    "dim_zone": "SELECT * FROM dim_zone",
    "agg_player_season": """
        SELECT season, player_id, player_name, team_abbr,
               count(*) AS fga, sum(shot_made) AS fgm, sum(is_three) AS fg3a,
               sum(shot_made * is_three) AS fg3m, sum(points) AS pts,
               round(avg(shot_made), 4) AS fg_pct,
               round((sum(shot_made) + 0.5 * sum(shot_made * is_three)) / count(*), 4) AS efg_pct,
               round(avg(points), 4) AS pts_per_shot
        FROM v_shots GROUP BY ALL""",
    "agg_team_season_zone": """
        SELECT season, team_abbr, zone_group,
               count(*) AS fga, sum(shot_made) AS fgm, sum(points) AS pts,
               round(avg(shot_made), 4) AS fg_pct, round(avg(points), 4) AS pts_per_shot
        FROM v_shots GROUP BY ALL""",
}

R_EXPORTS = {
    # One row per shot, only the columns the tests need (keeps the file small).
    "shots_for_testing": """
        SELECT shot_id, season, game_id, game_date, player_id, player_name, team_abbr,
               zone_group, shot_family, distance_bucket, shot_distance_ft, period, seconds_left_in_period,
               is_late_game, is_home, is_three, shot_made, points
        FROM v_shots""",
    "player_season_summary": "SELECT * FROM ({q})".format(q=POWERBI["agg_player_season"]),
}


def write(con: duckdb.DuckDBPyConnection, sql: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY ({sql}) TO '{path}' (HEADER, DELIMITER ',')")
    n = con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]
    log.info("%-45s %9d rows", path.relative_to(ROOT), n)


def main() -> None:
    con = duckdb.connect(str(DB), read_only=True)
    for f in sorted((ROOT / "sql" / "analysis").glob("*.sql")):
        sql = f.read_text().strip().rstrip(";")
        write(con, sql, EXPORTS / "analysis" / f"{f.stem}.csv")
    for name, sql in POWERBI.items():
        write(con, sql, EXPORTS / "powerbi" / f"{name}.csv")
    for name, sql in R_EXPORTS.items():
        write(con, sql, EXPORTS / "r" / f"{name}.csv")
    con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()

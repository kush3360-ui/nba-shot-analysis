"""Export: run the SQL analyses and write clean CSVs for Tableau and R.

exports/analysis/  one CSV per query in sql/analysis/
exports/tableau/   one wide shot-level CSV for the Tableau Public dashboard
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

AGG_PLAYER_SEASON = """
    SELECT season, player_id, player_name, team_abbr,
           count(*) AS fga, sum(shot_made) AS fgm, sum(is_three) AS fg3a,
           sum(shot_made * is_three) AS fg3m, sum(points) AS pts,
           round(avg(shot_made), 4) AS fg_pct,
           round((sum(shot_made) + 0.5 * sum(shot_made * is_three)) / count(*), 4) AS efg_pct,
           round(avg(points), 4) AS pts_per_shot
    FROM v_shots GROUP BY ALL"""

# Tableau Public reads CSVs and handles the full 1M-row shot table, so it gets
# one wide, denormalised row per shot (Tableau's preferred shape), with the
# league-average expected points already attached for "points over expected".
TABLEAU = {
    "nba_shots": """
        WITH league_zone AS (
            SELECT season, zone_group, avg(points) AS lg_pps FROM v_shots GROUP BY ALL
        )
        SELECT s.shot_id, s.season, s.game_id, s.game_date,
               s.player_id, s.player_name, s.team_abbr, s.team_name, s.opponent_abbr,
               CASE WHEN s.is_home = 1 THEN 'Home' ELSE 'Away' END AS venue,
               CASE WHEN s.is_late_game = 1 THEN 'Last 5 min Q4/OT' ELSE 'Rest of game' END AS game_phase,
               s.period, s.seconds_left_in_period,
               least(11, floor(s.seconds_left_in_period / 60))::INT AS minutes_left_in_period,
               s.zone_group,
               CASE s.zone_group WHEN 'Rim (Restricted Area)' THEN 1 WHEN 'Paint (Non-RA)' THEN 2
                    WHEN 'Mid-Range' THEN 3 WHEN 'Corner 3' THEN 4 ELSE 5 END AS zone_sort,
               s.zone_area, s.distance_bucket, s.shot_distance_ft, s.shot_family, s.action_type,
               s.loc_x, s.loc_y, s.shot_value, s.is_three, s.shot_made, s.points,
               round(lz.lg_pps, 4) AS expected_points
        FROM v_shots s JOIN league_zone lz USING (season, zone_group)
        ORDER BY s.game_date, s.game_id, s.game_event_id""",
}

R_EXPORTS = {
    # One row per shot, only the columns the tests need (keeps the file small).
    "shots_for_testing": """
        SELECT shot_id, season, game_id, game_date, player_id, player_name, team_abbr,
               zone_group, shot_family, distance_bucket, shot_distance_ft, period, seconds_left_in_period,
               is_late_game, is_home, is_three, shot_made, points
        FROM v_shots""",
    "player_season_summary": "SELECT * FROM ({q})".format(q=AGG_PLAYER_SEASON),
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
    for name, sql in TABLEAU.items():
        write(con, sql, EXPORTS / "tableau" / f"{name}.csv")
    for name, sql in R_EXPORTS.items():
        write(con, sql, EXPORTS / "r" / f"{name}.csv")
    con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()

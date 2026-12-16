"""Load: build the DuckDB star schema from the cleaned parquet files."""
from __future__ import annotations

import logging
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "nba_shots.duckdb"
SHOTS = ROOT / "data" / "processed" / "shots_clean.parquet"
LEAGUE = ROOT / "data" / "processed" / "league_averages.parquet"

log = logging.getLogger("load")


def main() -> None:
    # Rebuild from scratch each run so the database always matches the parquet files.
    DB.unlink(missing_ok=True)
    con = duckdb.connect(str(DB))
    con.execute((ROOT / "sql" / "schema.sql").read_text())

    con.execute(f"CREATE TEMP VIEW stg AS SELECT * FROM read_parquet('{SHOTS}')")

    con.execute("""
        INSERT INTO dim_team
        SELECT team_id, any_value(team_abbr), any_value(team_name) FROM stg GROUP BY team_id
    """)
    # A player's name is taken from his most recent shot (handles name changes).
    con.execute("""
        INSERT INTO dim_player
        SELECT player_id, arg_max(player_name, game_date) FROM stg GROUP BY player_id
    """)
    con.execute("""
        INSERT INTO dim_game
        SELECT game_id, any_value(season), any_value(game_date),
               any_value(home_team), any_value(away_team)
        FROM stg GROUP BY game_id
    """)
    con.execute("""
        INSERT INTO dim_zone
        SELECT row_number() OVER (ORDER BY zone_group, zone_basic, zone_area, zone_range),
               zone_basic, zone_area, zone_range, zone_group, max(shot_value)
        FROM stg GROUP BY zone_basic, zone_area, zone_range, zone_group
    """)
    con.execute("""
        INSERT INTO fact_shots
        SELECT s.shot_id, s.game_id, s.game_event_id, s.season, s.season_start_year, s.game_date,
               s.player_id, s.team_id, s.opponent_abbr, s.is_home, z.zone_id,
               s.period, s.seconds_left_in_period, s.game_seconds_elapsed, s.is_late_game,
               s.action_type, s.shot_family, s.shot_distance_ft, s.distance_bucket,
               s.loc_x, s.loc_y, s.shot_value, s.is_three, s.shot_made, s.points,
               s.flag_heave, s.flag_3pt_distance_mismatch
        FROM stg s
        JOIN dim_zone z USING (zone_basic, zone_area, zone_range, zone_group)
    """)
    con.execute(f"""
        INSERT INTO league_averages
        SELECT season, zone_basic, zone_area, zone_range, fga, fgm, fg_pct
        FROM read_parquet('{LEAGUE}')
    """)

    for t in ["dim_team", "dim_player", "dim_game", "dim_zone", "fact_shots", "league_averages"]:
        log.info("%-16s %10d rows", t, con.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
    staged = con.execute("SELECT count(*) FROM stg").fetchone()[0]
    loaded = con.execute("SELECT count(*) FROM fact_shots").fetchone()[0]
    assert staged == loaded, f"row count mismatch: staged {staged}, loaded {loaded}"
    con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()

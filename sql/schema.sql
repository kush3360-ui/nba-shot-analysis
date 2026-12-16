-- Star schema for the NBA shot database (DuckDB).
-- fact_shots holds one row per field-goal attempt; dimensions describe players,
-- teams, games and court zones. Rebuilt from scratch on every pipeline run.

CREATE OR REPLACE TABLE dim_team (
    team_id     BIGINT PRIMARY KEY,
    team_abbr   VARCHAR NOT NULL,
    team_name   VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE dim_player (
    player_id   BIGINT PRIMARY KEY,
    player_name VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE dim_game (
    game_id     VARCHAR PRIMARY KEY,
    season      VARCHAR NOT NULL,
    game_date   DATE    NOT NULL,
    home_team   VARCHAR NOT NULL,
    away_team   VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE dim_zone (
    zone_id     INTEGER PRIMARY KEY,
    zone_basic  VARCHAR NOT NULL,
    zone_area   VARCHAR NOT NULL,
    zone_range  VARCHAR NOT NULL,
    zone_group  VARCHAR NOT NULL,
    shot_value  TINYINT NOT NULL
);

CREATE OR REPLACE TABLE fact_shots (
    shot_id                    VARCHAR PRIMARY KEY,
    game_id                    VARCHAR NOT NULL REFERENCES dim_game (game_id),
    game_event_id              INTEGER NOT NULL,
    season                     VARCHAR NOT NULL,
    season_start_year          SMALLINT NOT NULL,
    game_date                  DATE    NOT NULL,
    player_id                  BIGINT  NOT NULL REFERENCES dim_player (player_id),
    team_id                    BIGINT  NOT NULL REFERENCES dim_team (team_id),
    opponent_abbr              VARCHAR NOT NULL,
    is_home                    TINYINT NOT NULL,
    zone_id                    INTEGER NOT NULL REFERENCES dim_zone (zone_id),
    period                     TINYINT NOT NULL,
    seconds_left_in_period     SMALLINT NOT NULL,
    game_seconds_elapsed       SMALLINT NOT NULL,
    is_late_game               TINYINT NOT NULL,
    action_type                VARCHAR NOT NULL,
    shot_family                VARCHAR NOT NULL,
    shot_distance_ft           SMALLINT NOT NULL,
    distance_bucket            VARCHAR NOT NULL,
    loc_x                      SMALLINT NOT NULL,
    loc_y                      SMALLINT NOT NULL,
    shot_value                 TINYINT NOT NULL,
    is_three                   TINYINT NOT NULL,
    shot_made                  TINYINT NOT NULL,
    points                     TINYINT NOT NULL,
    flag_heave                 TINYINT NOT NULL,
    flag_3pt_distance_mismatch TINYINT NOT NULL
);

CREATE OR REPLACE TABLE league_averages (
    season      VARCHAR,
    zone_basic  VARCHAR,
    zone_area   VARCHAR,
    zone_range  VARCHAR,
    fga         INTEGER,
    fgm         INTEGER,
    fg_pct      DOUBLE
);

-- Denormalised view most analyses start from (heaves excluded by default).
CREATE OR REPLACE VIEW v_shots AS
SELECT f.*, p.player_name, t.team_abbr, t.team_name,
       z.zone_basic, z.zone_area, z.zone_range, z.zone_group
FROM fact_shots f
JOIN dim_player p USING (player_id)
JOIN dim_team   t USING (team_id)
JOIN dim_zone   z USING (zone_id)
WHERE f.flag_heave = 0;

-- Q6. Hot and cold streaks: each qualified player's game-by-game eFG% with a
-- 10-game rolling average and the gap from his own season average.
-- (Filtered to the latest season to keep the output readable.)
WITH latest AS (SELECT max(season) AS season FROM v_shots),
player_game AS (
    SELECT s.season, s.player_id, s.player_name, s.game_id, s.game_date,
           count(*)                         AS fga,
           sum(s.shot_made)                 AS fgm,
           sum(s.shot_made * s.is_three)    AS fg3m
    FROM v_shots s
    JOIN latest USING (season)
    GROUP BY ALL
),
qualified AS (
    SELECT *, sum(fga) OVER (PARTITION BY player_id) AS season_fga
    FROM player_game
    QUALIFY season_fga >= 800
)
SELECT season, player_name, game_date, fga,
       round((fgm + 0.5 * fg3m) / fga, 3)                                         AS game_efg,
       round(sum(fgm + 0.5 * fg3m) OVER last10 / sum(fga) OVER last10, 3)        AS efg_rolling_10g,
       round(sum(fgm + 0.5 * fg3m) OVER last10 / sum(fga) OVER last10
             - sum(fgm + 0.5 * fg3m) OVER whole / sum(fga) OVER whole, 3)        AS rolling_vs_season_avg,
       row_number() OVER (PARTITION BY player_id ORDER BY game_date)             AS game_number
FROM qualified
WINDOW last10 AS (PARTITION BY player_id ORDER BY game_date ROWS BETWEEN 9 PRECEDING AND CURRENT ROW),
       whole  AS (PARTITION BY player_id)
ORDER BY player_name, game_date;

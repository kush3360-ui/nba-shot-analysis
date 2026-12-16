-- Q4. League shot-profile trend: monthly 3-point attempt rate and rim rate,
-- with a 3-month rolling average and a running season-to-date figure.
WITH monthly AS (
    SELECT season,
           date_trunc('month', game_date)                         AS month,
           count(*)                                               AS fga,
           sum(is_three)                                          AS fg3a,
           sum(CASE WHEN zone_group = 'Rim (Restricted Area)' THEN 1 ELSE 0 END) AS rim_fga,
           sum(CASE WHEN zone_group = 'Mid-Range' THEN 1 ELSE 0 END)             AS mid_fga
    FROM v_shots
    GROUP BY ALL
)
SELECT season,
       strftime(month, '%Y-%m')                                               AS month,
       fga,
       round(fg3a::DOUBLE / fga, 3)                                           AS three_rate,
       round(rim_fga::DOUBLE / fga, 3)                                        AS rim_rate,
       round(mid_fga::DOUBLE / fga, 3)                                        AS midrange_rate,
       round(sum(fg3a) OVER rolling3 / sum(fga) OVER rolling3, 3)             AS three_rate_3mo_rolling,
       round(sum(fg3a) OVER std / sum(fga) OVER std, 3)                       AS three_rate_season_to_date
FROM monthly
WINDOW rolling3 AS (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
       std      AS (PARTITION BY season ORDER BY month ROWS UNBOUNDED PRECEDING)
ORDER BY month;

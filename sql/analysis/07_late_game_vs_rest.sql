-- Q7. Setup for the A/B-style test in R: is shooting worse late in games?
-- Group A = last 5 min of 4th quarter + overtime, Group B = rest of the game.
-- Compares FG% within each zone so a change in shot mix doesn't masquerade
-- as a change in accuracy. The formal test (two-proportion z-test /
-- chi-square / logistic regression) is done in R from exports/r/.
WITH grouped AS (
    SELECT zone_group,
           CASE WHEN is_late_game = 1 THEN 'A_late_game' ELSE 'B_rest_of_game' END AS grp,
           count(*)          AS fga,
           sum(shot_made)    AS fgm
    FROM v_shots
    GROUP BY ALL
),
pivoted AS (
    SELECT zone_group,
           sum(fga) FILTER (WHERE grp = 'A_late_game')    AS fga_late,
           sum(fgm) FILTER (WHERE grp = 'A_late_game')    AS fgm_late,
           sum(fga) FILTER (WHERE grp = 'B_rest_of_game') AS fga_rest,
           sum(fgm) FILTER (WHERE grp = 'B_rest_of_game') AS fgm_rest
    FROM grouped
    GROUP BY zone_group
)
SELECT zone_group,
       fga_late, round(fgm_late::DOUBLE / fga_late, 3) AS fg_pct_late,
       fga_rest, round(fgm_rest::DOUBLE / fga_rest, 3) AS fg_pct_rest,
       round(fgm_late::DOUBLE / fga_late - fgm_rest::DOUBLE / fga_rest, 4) AS diff_late_minus_rest,
       -- quick z-score preview; the R script does the proper test
       round((fgm_late::DOUBLE / fga_late - fgm_rest::DOUBLE / fga_rest)
             / sqrt(((fgm_late + fgm_rest)::DOUBLE / (fga_late + fga_rest))
                    * (1 - (fgm_late + fgm_rest)::DOUBLE / (fga_late + fga_rest))
                    * (1.0 / fga_late + 1.0 / fga_rest)), 2) AS z_score_preview
FROM pivoted
ORDER BY zone_group;

# Run every hypothesis test and write one summary table.
#   cd ~/nba-shot-analysis && Rscript analysis_r/run_all.R
source("analysis_r/00_setup.R")
source("analysis_r/01_late_game_three_point_drop.R")
source("analysis_r/02_corner3_vs_midrange.R")
source("analysis_r/03_home_court_and_shot_mix.R")

summary_tbl <- rbindlist(results)
fwrite(summary_tbl, "exports/stats/hypothesis_test_results.csv")
cat("\n== Summary ==\n")
print(summary_tbl[, .(test_id, method, metric, value_a = round(value_a, 4), value_b = round(value_b, 4),
                      diff = round(diff, 4), ci_low = round(ci_low, 4), ci_high = round(ci_high, 4),
                      p_value = signif(p_value, 3), effect = round(effect_size, 3))])

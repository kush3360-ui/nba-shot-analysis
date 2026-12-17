# Shared setup for the hypothesis tests. Source from the project root:
#   Rscript analysis_r/run_all.R
.libPaths(c("~/Library/R/library", .libPaths()))
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(broom)
})
set.seed(42)
options(width = 120, scipen = 6)

shots <- fread("exports/r/shots_for_testing.csv", showProgress = FALSE)
shots[, season := factor(season)]
shots[, zone_group := relevel(factor(zone_group), ref = "Mid-Range")]

dir.create("exports/stats", showWarnings = FALSE, recursive = TRUE)
dir.create("figures", showWarnings = FALSE)

# Every test appends one tidy row here; run_all.R writes it to CSV at the end.
results <- list()
add_result <- function(test_id, question, method, group_a, group_b, metric,
                       value_a, value_b, n_a, n_b, diff, ci_low, ci_high,
                       p_value, effect_size = NA_real_, effect_size_name = NA_character_) {
  results[[length(results) + 1]] <<- data.table(
    test_id, question, method, group_a, group_b, metric,
    value_a, value_b, n_a, n_b, diff, ci_low, ci_high, p_value,
    effect_size, effect_size_name,
    significant_at_05 = p_value < 0.05
  )
}

# Cohen's h: effect size for a difference between two proportions
# (0.2 small, 0.5 medium, 0.8 large).
cohens_h <- function(p1, p2) 2 * asin(sqrt(p1)) - 2 * asin(sqrt(p2))

# Two-proportion test (A vs B) that records a result row and returns the htest.
two_prop <- function(test_id, question, x_a, n_a, x_b, n_b, label_a, label_b, metric) {
  t <- prop.test(c(x_a, x_b), c(n_a, n_b), correct = FALSE)
  pa <- x_a / n_a; pb <- x_b / n_b
  add_result(test_id, question, "Two-proportion z-test", label_a, label_b, metric,
             pa, pb, n_a, n_b, pa - pb, t$conf.int[1], t$conf.int[2], t$p.value,
             cohens_h(pa, pb), "Cohen's h")
  t
}

theme_set(theme_minimal(base_size = 12) +
            theme(plot.title = element_text(face = "bold"),
                  plot.title.position = "plot",
                  panel.grid.minor = element_blank()))
save_plot <- function(p, file, w = 8, h = 5) ggsave(file.path("figures", file), p, width = w, height = h, dpi = 150, bg = "white")

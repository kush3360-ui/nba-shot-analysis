# A/B-style test: is field-goal accuracy lower late in games?
#   Group A: last 5 minutes of the 4th quarter + overtime (is_late_game = 1)
#   Group B: everything else
# Starter script for the next phase (not run yet: R isn't installed on this Mac).
# Install R from https://cran.r-project.org, then:  Rscript analysis_r/01_ab_test_late_game.R

library(readr)
library(dplyr)

shots <- read_csv("exports/r/shots_for_testing.csv", show_col_types = FALSE)

# 1. Overall two-proportion z-test (A vs B)
tab <- shots %>%
  group_by(is_late_game) %>%
  summarise(fgm = sum(shot_made), fga = n())
print(tab)
print(prop.test(x = rev(tab$fgm), n = rev(tab$fga)))   # A first, then B

# 2. Same test inside each zone, so shot mix doesn't confound accuracy
by_zone <- shots %>%
  group_by(zone_group) %>%
  group_modify(~ {
    t <- prop.test(
      x = c(sum(.x$shot_made[.x$is_late_game == 1]), sum(.x$shot_made[.x$is_late_game == 0])),
      n = c(sum(.x$is_late_game == 1),               sum(.x$is_late_game == 0))
    )
    tibble(fg_late = t$estimate[1], fg_rest = t$estimate[2], p_value = t$p.value)
  }) %>%
  ungroup() %>%
  mutate(p_adj_holm = p.adjust(p_value, method = "holm"))
print(by_zone)

# 3. Logistic regression controlling for zone, distance and home court
model <- glm(shot_made ~ is_late_game + zone_group + shot_distance_ft + is_home,
             data = shots, family = binomial())
summary(model)
exp(cbind(odds_ratio = coef(model), confint.default(model)))

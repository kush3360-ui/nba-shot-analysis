# Draws a to-scale NBA half court in the shot data's own coordinates
# (tenths of a foot, basket at 0,0) for use as a Tableau background image.
# Image extent: x -250..250, y -47.5..422.5  ->  1000 x 940 px (2 px per unit).
.libPaths(c("~/Library/R/library", .libPaths()))
library(ggplot2)

arc <- function(r, from, to, cx = 0, cy = 0, n = 200) {
  t <- seq(from, to, length.out = n)
  data.frame(x = cx + r * cos(t), y = cy + r * sin(t))
}
three_angle <- acos(220 / 237.5)                 # where the arc meets the corner lines
lines <- list(
  data.frame(x = c(-250, 250, 250, -250, -250), y = c(-47.5, -47.5, 422.5, 422.5, -47.5)),  # outline + half-court line
  data.frame(x = c(-80, -80, 80, 80), y = c(-47.5, 142.5, 142.5, -47.5)),                    # paint (16 ft wide)
  data.frame(x = c(-60, -60, 60, 60), y = c(-47.5, 142.5, 142.5, -47.5)),                    # inner lane (12 ft)
  data.frame(x = c(-30, 30), y = c(-7.5, -7.5)),                                              # backboard
  arc(7.5, 0, 2 * pi),                                                                        # hoop
  arc(40, 0, pi),                                                                             # restricted area
  arc(60, 0, pi, cy = 142.5),                                                                 # free-throw circle (top)
  data.frame(x = c(-220, -220), y = c(-47.5, 237.5 * sin(three_angle))),                     # corner 3 lines
  data.frame(x = c(220, 220), y = c(-47.5, 237.5 * sin(three_angle))),
  arc(237.5, three_angle, pi - three_angle),                                                  # 3PT arc (23.75 ft)
  arc(60, pi, 2 * pi, cy = 422.5)                                                             # centre circle
)
court <- function(line, fill, file) {
  p <- ggplot() +
    lapply(lines, function(d) geom_path(data = d, aes(x, y), colour = line, linewidth = 0.9)) +
    scale_x_continuous(limits = c(-250, 250), expand = c(0, 0)) +
    scale_y_continuous(limits = c(-47.5, 422.5), expand = c(0, 0)) +
    coord_fixed(clip = "off") +
    theme_void() +
    theme(plot.margin = margin(0, 0, 0, 0), plot.background = element_rect(fill = fill, colour = NA))
  ggsave(file, p, width = 1000 / 200, height = 940 / 200, dpi = 200)
}
court("#9AA5B1", "#FAFAF7", "tableau/court_halfcourt.png")        # light theme
court("#5A6778", "#171D25", "tableau/court_halfcourt_dark.png")   # dark theme used by the workbook

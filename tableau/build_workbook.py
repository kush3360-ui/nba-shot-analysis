"""Generate the Tableau workbook (tableau/NBA_Shot_Efficiency.twb).

Writes Tableau's XML format directly: two text-file data sources, ~25
calculated fields, 17 worksheets and 5 dashboards. Open the .twb in
Tableau Desktop Public Edition, then publish with File > Save to Tableau Public.

    python tableau/build_workbook.py
"""
from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tableau" / "NBA_Shot_Efficiency.twb"
SHOTS_DIR = ROOT / "exports" / "tableau"
STATS_DIR = ROOT / "exports" / "stats"

DS = "federated.nbashots0001"
DS_CAPTION = "NBA Shots"
DS2 = "federated.stattests001"
DS2_CAPTION = "Stat Tests"

# --------------------------------------------------------------------------- raw columns
# name -> (datatype, role, type)
SHOT_COLS = {
    "shot_id": ("string", "dimension", "nominal"),
    "season": ("string", "dimension", "nominal"),
    "game_id": ("string", "dimension", "nominal"),
    "game_date": ("date", "dimension", "ordinal"),
    "player_id": ("string", "dimension", "nominal"),
    "player_name": ("string", "dimension", "nominal"),
    "team_abbr": ("string", "dimension", "nominal"),
    "team_name": ("string", "dimension", "nominal"),
    "opponent_abbr": ("string", "dimension", "nominal"),
    "venue": ("string", "dimension", "nominal"),
    "game_phase": ("string", "dimension", "nominal"),
    "period": ("integer", "dimension", "ordinal"),
    "seconds_left_in_period": ("integer", "measure", "quantitative"),
    "minutes_left_in_period": ("integer", "dimension", "ordinal"),
    "zone_group": ("string", "dimension", "nominal"),
    "zone_sort": ("integer", "dimension", "ordinal"),
    "zone_area": ("string", "dimension", "nominal"),
    "distance_bucket": ("string", "dimension", "nominal"),
    "shot_distance_ft": ("integer", "measure", "quantitative"),
    "shot_family": ("string", "dimension", "nominal"),
    "action_type": ("string", "dimension", "nominal"),
    "loc_x": ("integer", "measure", "quantitative"),
    "loc_y": ("integer", "measure", "quantitative"),
    "shot_value": ("integer", "dimension", "ordinal"),
    "is_three": ("integer", "dimension", "ordinal"),
    "shot_made": ("integer", "measure", "quantitative"),
    "points": ("integer", "measure", "quantitative"),
    "expected_points": ("real", "measure", "quantitative"),
}
STAT_COLS = {
    "test_id": ("string", "dimension", "nominal"),
    "question": ("string", "dimension", "nominal"),
    "method": ("string", "dimension", "nominal"),
    "group_a": ("string", "dimension", "nominal"),
    "group_b": ("string", "dimension", "nominal"),
    "metric": ("string", "dimension", "nominal"),
    "value_a": ("real", "measure", "quantitative"),
    "value_b": ("real", "measure", "quantitative"),
    "n_a": ("integer", "measure", "quantitative"),
    "n_b": ("integer", "measure", "quantitative"),
    "diff": ("real", "measure", "quantitative"),
    "ci_low": ("real", "measure", "quantitative"),
    "ci_high": ("real", "measure", "quantitative"),
    "p_value": ("real", "measure", "quantitative"),
    "effect_size": ("real", "measure", "quantitative"),
    "effect_size_name": ("string", "dimension", "nominal"),
    "significant_at_05": ("boolean", "dimension", "nominal"),
}

PCT, PPS3, INT = "p0.0%", "n#,##0.000", "n#,##0"

# --------------------------------------------------------------------------- calculated fields
# key -> (caption, formula, datatype, role, type, default_format)
C = {}


def calc(key, caption, formula, datatype="real", role="measure", typ="quantitative", fmt=None):
    C[key] = (caption, formula, datatype, role, typ, fmt)
    return key


def ref(key):
    return f"[Calculation_{key}]"


calc("FGA", "FGA", "COUNT([shot_id])", "integer", fmt=INT)
calc("FGM", "FGM", "SUM([shot_made])", "integer", fmt=INT)
calc("TPA", "3PA", "SUM([is_three])", "integer", fmt=INT)
calc("TPM", "3PM", "SUM([shot_made] * [is_three])", "integer", fmt=INT)
calc("FGP", "FG%", f"{ref('FGM')} / {ref('FGA')}", fmt=PCT)
calc("TPP", "3P%", f"{ref('TPM')} / {ref('TPA')}", fmt=PCT)
calc("EFG", "eFG%", f"({ref('FGM')} + 0.5 * {ref('TPM')}) / {ref('FGA')}", fmt=PCT)
calc("PPS", "Points per Shot", f"SUM([points]) / {ref('FGA')}", fmt=PPS3)
calc("TPR", "3PA Rate", f"{ref('TPA')} / {ref('FGA')}", fmt=PCT)
calc("RIM3", "Rim + 3 Rate",
     f'SUM(IF [zone_group] = "Rim (Restricted Area)" OR [is_three] = 1 THEN 1 ELSE 0 END) / {ref("FGA")}', fmt=PCT)
calc("SHARE", "Share of FGA", f"{ref('FGA')} / MIN({{ EXCLUDE [zone_group] : COUNT([shot_id]) }})", fmt=PCT)
calc("POE", "Points Over Expected", "SUM([points]) - SUM([expected_points])", fmt="n#,##0.0")
calc("POE100", "POE per 100 Shots", f"{ref('POE')} / {ref('FGA')} * 100", fmt="n#,##0.00")
calc("LGPPS", "League PPS (Season)", "{ FIXED [season] : SUM([points]) / COUNT([shot_id]) }", fmt=PPS3)
calc("PPSVL", "PPS vs League", f"{ref('PPS')} - MIN({ref('LGPPS')})", fmt="n+#,##0.000;-#,##0.000")
calc("PSFGA", "Player Season FGA", "{ FIXED [season], [player_id] : COUNT([shot_id]) }", "integer", fmt=INT)
calc("QUAL", "Qualified 500+ FGA", f"{ref('PSFGA')} >= 500", "boolean", "dimension", "nominal")
calc("CAREER", "Player Career FGA", "{ FIXED [player_id] : COUNT([shot_id]) }", "integer", "dimension", "quantitative", INT)
calc("LATE", "Late-Game 3P%",
     'SUM(IF [game_phase] = "Last 5 min Q4/OT" AND [is_three] = 1 THEN [shot_made] END)\n'
     '/ SUM(IF [game_phase] = "Last 5 min Q4/OT" AND [is_three] = 1 THEN 1 END)', fmt=PCT)
calc("REST", "Rest-of-Game 3P%",
     'SUM(IF [game_phase] = "Rest of game" AND [is_three] = 1 THEN [shot_made] END)\n'
     '/ SUM(IF [game_phase] = "Rest of game" AND [is_three] = 1 THEN 1 END)', fmt=PCT)
calc("CHG", "Late-Game 3P% Change", f"{ref('LATE')} - {ref('REST')}", fmt="p+0.0%;-0.0%")
calc("RESULT", "Result", 'IF [shot_made] = 1 THEN "Made" ELSE "Missed" END', "string", "dimension", "nominal")
calc("HEXX", "Hex X", "HEXBINX([loc_x] / 15, [loc_y] / 15) * 15", "real", "dimension", "quantitative")
calc("HEXY", "Hex Y", "HEXBINY([loc_x] / 15, [loc_y] / 15) * 15", "real", "dimension", "quantitative")


# --------------------------------------------------------------------------- field references
def q(ds, inst):
    return f"[{ds}].[{inst}]"


def dim(field, ordinal=False):       # discrete dimension
    return f"none:{field}:{'ok' if ordinal else 'nk'}"


def cdim(field):                     # continuous dimension
    return f"none:{field}:qk"


def usr(key):                        # aggregate calculated field
    return f"usr:Calculation_{key}:qk"


def sm(field):                       # SUM of a raw measure
    return f"sum:{field}:qk"


def inst_column(inst):
    """Column name an instance refers to."""
    return inst.split(":")[1]


# --------------------------------------------------------------------------- XML helpers
def sub(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("__", ":"): str(v) for k, v in attrs.items() if v is not None})


def column_el(parent, name, datatype, role, typ, caption=None, formula=None, fmt=None):
    el = sub(parent, "column", caption=caption, datatype=datatype, **{"default-format": fmt},
             name=f"[{name}]", role=role, type=typ)
    if formula is not None:
        sub(el, "calculation", **{"class": "tableau"}, formula=formula)
    return el


def add_calc_columns(parent):
    for key, (caption, formula, dt, role, typ, fmt) in C.items():
        column_el(parent, f"Calculation_{key}", dt, role, typ, caption, formula, fmt)


def datasource(parent, name, caption, directory, filename, cols, with_calcs):
    ds = sub(parent, "datasource", caption=caption, inline="true", name=name, version="18.1")
    conn = sub(ds, "connection", **{"class": "federated"})
    ncs = sub(conn, "named-connections")
    tsname = f"textscan.{name.split('.')[1]}"
    nc = sub(ncs, "named-connection", caption=filename.split(".")[0], name=tsname)
    sub(nc, "connection", **{"class": "textscan"}, directory=str(directory), filename=filename,
        password="", server="")
    rel = sub(conn, "relation", connection=tsname, name=filename,
              table=f"[{filename.replace('.', '#')}]", type="table")
    rc = sub(rel, "columns", **{"character-set": "UTF-8"}, header="yes", locale="en_US", separator=",")
    for i, (c, (dt, _, _)) in enumerate(cols.items()):
        sub(rc, "column", datatype=dt, name=c, ordinal=i)
    sub(ds, "aliases", enabled="yes")
    for c, (dt, role, typ) in cols.items():
        column_el(ds, c, dt, role, typ)
    if with_calcs:
        add_calc_columns(ds)
    return ds


# --------------------------------------------------------------------------- worksheets
WORKSHEETS: list[dict] = []


def sheet(name, rows=None, cols=None, mark="Automatic", ds=DS, color=None, size=None, text=None,
          label=None, detail=(), tooltip=(), filters=(), sort=None, measure_names=None,
          show_labels=False):
    WORKSHEETS.append(dict(name=name, rows=rows or [], cols=cols or [], mark=mark, ds=ds, color=color,
                           size=size, text=text, label=label, detail=list(detail), tooltip=list(tooltip),
                           filters=list(filters), sort=sort, measure_names=measure_names,
                           show_labels=show_labels))


def f_members(inst, members):
    return ("members", inst, members)


def f_all(inst):
    return ("all", inst, None)


def f_min(inst, value):
    return ("min", inst, value)


ZONE_ORDER = ["Rim (Restricted Area)", "Paint (Non-RA)", "Mid-Range", "Corner 3", "Above the Break 3"]
ALL_SEASONS = f_all(dim("season"))

# Page 1: League Overview
sheet("KPI Tiles", cols=[":Measure Names"], mark="Text", text="Multiple Values",
      measure_names=[usr(k) for k in ["FGA", "FGP", "EFG", "PPS", "TPR"]], filters=[ALL_SEASONS])
sheet("PPS by Zone", rows=[dim("zone_group")], cols=[usr("PPS")], mark="Bar", color=dim("zone_group"),
      label=usr("PPS"), tooltip=[usr("FGA"), usr("FGP")], sort=("manual", dim("zone_group"), ZONE_ORDER),
      filters=[ALL_SEASONS], show_labels=True)
sheet("Shot Mix Trend", cols=[dim("season")], rows=[usr("SHARE")], mark="Line", color=dim("zone_group"),
      tooltip=[usr("FGA")], sort=("manual", dim("zone_group"), ZONE_ORDER))
sheet("Three-Point Rate by Month", cols=["tmn:game_date:qk"], rows=[usr("TPR")], mark="Line",
      tooltip=[usr("FGA")])

# Page 2: Shot Charts
sheet("League Shot Chart", cols=[cdim("Calculation_HEXX")], rows=[cdim("Calculation_HEXY")], mark="Circle",
      size=usr("FGA"), color=usr("PPS"), tooltip=[usr("FGP")], filters=[ALL_SEASONS])
sheet("Player Shot Chart", cols=[sm("loc_x")], rows=[sm("loc_y")], mark="Circle",
      color=dim("Calculation_RESULT"), detail=[dim("shot_id")],
      tooltip=[dim("action_type"), sm("shot_distance_ft")],
      filters=[f_members(dim("player_name"), ["Stephen Curry"]),
               f_min(cdim("Calculation_CAREER"), 2000), ALL_SEASONS])

# Page 3: Player Efficiency
QUAL = f_members(dim("Calculation_QUAL"), [True])
sheet("Player Leaderboard", rows=[dim("player_name")], cols=[":Measure Names"], mark="Text",
      text="Multiple Values", measure_names=[usr(k) for k in ["FGA", "EFG", "PPS", "POE", "POE100"]],
      filters=[QUAL, f_members(dim("season"), ["2025-26"])],
      sort=("computed", dim("player_name"), usr("POE")))
sheet("Top Shot-Makers", rows=[dim("player_name")], cols=[usr("POE")], mark="Bar", color=usr("POE"),
      label=usr("POE"), tooltip=[usr("FGA"), usr("EFG")], filters=[QUAL, ALL_SEASONS],
      sort=("computed", dim("player_name"), usr("POE")), show_labels=True)
sheet("Volume vs Efficiency", cols=[usr("TPR")], rows=[usr("EFG")], mark="Circle", size=usr("FGA"),
      detail=[dim("player_name")], tooltip=[usr("PPS"), usr("POE")], filters=[QUAL, ALL_SEASONS])

# Page 4: Team Shot Diet
sheet("Team Diet vs Efficiency", cols=[usr("RIM3")], rows=[usr("PPS")], mark="Circle",
      detail=[dim("team_abbr")], label=dim("team_abbr"), tooltip=[usr("PPSVL")], filters=[ALL_SEASONS],
      show_labels=True)
sheet("Team Shot Mix", rows=[dim("team_abbr")], cols=[usr("SHARE")], mark="Bar", color=dim("zone_group"),
      tooltip=[usr("FGA")], sort=("manual", dim("zone_group"), ZONE_ORDER), filters=[ALL_SEASONS])

# Page 5: Hypothesis Tests
sheet("Late-Game KPI", cols=[":Measure Names"], mark="Text", text="Multiple Values",
      measure_names=[usr(k) for k in ["LATE", "REST", "CHG"]])
sheet("3P% by Minute", cols=[dim("minutes_left_in_period", ordinal=True)], rows=[usr("FGP")], mark="Line",
      tooltip=[usr("FGA")], label=usr("FGP"), show_labels=True,
      filters=[f_members(dim("period", True), [4]), f_members(dim("is_three", True), [1])],
      sort=("natural", dim("minutes_left_in_period", True), "DESC"))
sheet("Corner 3 vs Mid-Range FG%", cols=[dim("zone_group")], rows=[usr("FGP")], mark="Bar",
      color=dim("zone_group"), label=usr("FGP"), show_labels=True,
      filters=[f_members(dim("zone_group"), ["Mid-Range", "Corner 3"])])
sheet("Corner 3 vs Mid-Range PPS", cols=[dim("zone_group")], rows=[usr("PPS")], mark="Bar",
      color=dim("zone_group"), label=usr("PPS"), show_labels=True,
      filters=[f_members(dim("zone_group"), ["Mid-Range", "Corner 3"])])
sheet("Test Results", ds=DS2, rows=[dim("test_id"), dim("question"), dim("method")], cols=[":Measure Names"],
      mark="Text", text="Multiple Values",
      measure_names=[sm(c) for c in ["value_a", "value_b", "diff", "ci_low", "ci_high", "p_value", "effect_size"]])


def literal(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return f'"{v}"'


def instance_el(parent, inst, ds_cols):
    deriv, col, suffix = inst.split(":")
    derivation = {"none": "None", "usr": "User", "sum": "Sum", "tmn": "Month-Trunc"}[deriv]
    typ = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[suffix]
    sub(parent, "column-instance", column=f"[{col}]", derivation=derivation, name=f"[{inst}]",
        pivot="key", type=typ)


def build_worksheet(parent, ws):
    ds = ws["ds"]
    w = sub(parent, "worksheet", name=ws["name"])
    table = sub(w, "table")
    view = sub(table, "view")
    dss = sub(view, "datasources")
    sub(dss, "datasource", caption=DS_CAPTION if ds == DS else DS2_CAPTION, name=ds)

    # every instance used anywhere on the sheet
    used = [*ws["rows"], *ws["cols"], *ws["detail"], *ws["tooltip"],
            *[x for x in (ws["color"], ws["size"], ws["label"]) if x],
            *[f[1] for f in ws["filters"]], *(ws["measure_names"] or [])]
    if ws["text"] and ws["text"] != "Multiple Values":
        used.append(ws["text"])
    if ws["sort"] and ws["sort"][0] == "computed":
        used.append(ws["sort"][2])
    used = [u for u in dict.fromkeys(used) if not u.startswith(":")]

    deps = sub(view, "datasource-dependencies", datasource=ds)
    cols = SHOT_COLS if ds == DS else STAT_COLS
    for c, (dt, role, typ) in cols.items():
        column_el(deps, c, dt, role, typ)
    if ds == DS:
        add_calc_columns(deps)
    for inst in used:
        instance_el(deps, inst, cols)

    for kind, inst, val in ws["filters"]:
        if kind == "members":
            f = sub(view, "filter", **{"class": "categorical"}, column=q(ds, inst))
            g = sub(f, "groupfilter", function="union")
            g.set("user:ui-domain", "database")
            g.set("user:ui-enumeration", "inclusive")
            g.set("user:ui-marker", "enumerate")
            for m in val:
                sub(g, "groupfilter", function="member", level=f"[{inst}]", member=literal(m))
        elif kind == "all":
            f = sub(view, "filter", **{"class": "categorical"}, column=q(ds, inst))
            g = sub(f, "groupfilter", function="level-members", level=f"[{inst}]")
            g.set("user:ui-enumeration", "all")
            g.set("user:ui-marker", "enumerate")
        elif kind == "min":
            f = sub(view, "filter", **{"class": "quantitative"}, column=q(ds, inst), **{"included-values": "in-range"})
            sub(f, "min").text = str(val)
    if ws["measure_names"]:
        f = sub(view, "filter", **{"class": "categorical"}, column=f"[{ds}].[:Measure Names]")
        g = sub(f, "groupfilter", function="union")
        g.set("user:op", "manual")
        for m in ws["measure_names"]:
            sub(g, "groupfilter", function="member", level="[:Measure Names]", member=f'"{q(ds, m)}"')

    if ws["sort"]:
        kind, inst, arg = ws["sort"]
        if kind == "manual":
            ms = sub(view, "manual-sort", column=q(ds, inst), direction="ASC")
            d = sub(ms, "dictionary")
            for b in arg:
                sub(d, "bucket").text = f'"{b}"'
        elif kind == "computed":
            sub(view, "computed-sort", column=q(ds, inst), direction="DESC", using=q(ds, arg))
        elif kind == "natural":
            sub(view, "natural-sort", column=q(ds, inst), direction=arg)

    slices = [f[1] for f in ws["filters"]]
    if slices or ws["measure_names"]:
        s = sub(view, "slices")
        for inst in slices:
            sub(s, "column").text = q(ds, inst)
        if ws["measure_names"]:
            sub(s, "column").text = f"[{ds}].[:Measure Names]"
    sub(view, "aggregation", value="true")

    sub(table, "style")
    panes = sub(table, "panes")
    pane = sub(panes, "pane", **{"selection-relaxation-option": "selection-relaxation-allow"})
    pv = sub(pane, "view")
    sub(pv, "breakdown", value="auto")
    sub(pane, "mark", **{"class": ws["mark"]})
    enc = sub(pane, "encodings")
    if ws["color"]:
        sub(enc, "color", column=q(ds, ws["color"]))
    if ws["size"]:
        sub(enc, "size", column=q(ds, ws["size"]))
    if ws["text"] == "Multiple Values":
        sub(enc, "text", column="[Multiple Values]")
    if ws["label"]:
        sub(enc, "text", column=q(ds, ws["label"]))
    for d in ws["detail"]:
        sub(enc, "lod", column=q(ds, d))
    for t in ws["tooltip"]:
        sub(enc, "tooltip", column=q(ds, t))
    if ws["show_labels"]:
        st = sub(pane, "style")
        r = sub(st, "style-rule", element="mark")
        sub(r, "format", attr="mark-labels-show", value="true")

    def shelf(items):
        parts = [f"[{ds}].[:Measure Names]" if i == ":Measure Names" else q(ds, i) for i in items]
        return parts[0] if len(parts) == 1 else "(" + " / ".join(parts) + ")"

    sub(table, "rows").text = shelf(ws["rows"]) if ws["rows"] else None
    sub(table, "cols").text = shelf(ws["cols"]) if ws["cols"] else None
    sub(w, "simple-id", uuid="{" + str(uuid.uuid4()).upper() + "}")


# --------------------------------------------------------------------------- dashboards
DASHBOARDS = [
    ("League Overview", "Where the points come from",
     "Rim shots and corner 3s return 1.16 to 1.34 points per shot; mid-range jumpers return 0.83. 1.09M shots, 2021-22 to 2025-26.",
     [("KPI Tiles", 0, 12, 100, 14), ("PPS by Zone", 0, 26, 50, 37), ("Shot Mix Trend", 50, 26, 50, 37),
      ("Three-Point Rate by Month", 0, 63, 100, 37)],
     [("PPS by Zone", dim("season"))]),
    ("Shot Charts", "Shot charts: where efficiency lives",
     "Bigger = more attempts, color = points per shot. Pick a player on the right (made = one color, missed = the other).",
     [("League Shot Chart", 0, 12, 50, 88), ("Player Shot Chart", 50, 12, 50, 88)],
     [("League Shot Chart", dim("season")), ("Player Shot Chart", dim("player_name"))]),
    ("Player Efficiency", "Who makes shots better than expected?",
     "Points over expected = points scored minus what a league-average shooter would score on the same shots. Players with 500+ attempts in a season.",
     [("Top Shot-Makers", 0, 12, 50, 88), ("Player Leaderboard", 50, 12, 50, 44), ("Volume vs Efficiency", 50, 56, 50, 44)],
     [("Top Shot-Makers", dim("season"))]),
    ("Team Shot Diet", "Does a modern shot diet make a team efficient?",
     "Only weakly: across teams, the rim + 3 share of shots correlates with points per shot at r = 0.10 in 2025-26. Shot-making matters as much as selection.",
     [("Team Diet vs Efficiency", 0, 12, 55, 88), ("Team Shot Mix", 55, 12, 45, 88)],
     [("Team Diet vs Efficiency", dim("season"))]),
    ("Hypothesis Tests", "A/B tests in R: late-game threes and corner 3 vs mid-range",
     "Late-game 3P% drops 3.7 points (95% CI -4.2 to -3.3), confirmed with a game-clustered bootstrap, a within-player paired test and logistic regression. A corner 3 is worth 0.33 more points per shot than a mid-range jumper.",
     [("Late-Game KPI", 0, 13, 35, 14), ("3P% by Minute", 0, 27, 60, 38), ("Corner 3 vs Mid-Range FG%", 60, 13, 20, 52),
      ("Corner 3 vs Mid-Range PPS", 80, 13, 20, 52), ("Test Results", 0, 65, 100, 35)],
     []),
]


def build_dashboard(parent, name, title, subtitle, tiles, filter_cards):
    d = sub(parent, "dashboard", name=name)
    sub(d, "style")
    sub(d, "size", maxheight="800", maxwidth="1200", minheight="800", minwidth="1200", **{"sizing-mode": "fixed"})
    zones = sub(d, "zones")
    zid = iter(range(1, 100))
    root = sub(zones, "zone", h="100000", id=next(zid), **{"type-v2": "layout-basic"}, w="100000", x="0", y="0")
    t = sub(root, "zone", h="5000", id=next(zid), **{"type-v2": "text"}, w="80000", x="1000", y="1000")
    ft = sub(t, "formatted-text")
    sub(ft, "run", bold="true", fontsize="20").text = title
    s = sub(root, "zone", h="5000", id=next(zid), **{"type-v2": "text"}, w="98000", x="1000", y="6000")
    ft = sub(s, "formatted-text")
    sub(ft, "run", fontcolor="#555555", fontsize="11").text = subtitle
    for i, (sheet_name, inst) in enumerate(filter_cards):
        ds = DS
        sub(root, "zone", h="4500", id=next(zid), mode="dropdown", name=sheet_name,
            param=q(ds, inst), **{"type-v2": "filter"}, w="18000", x=str(81000 - i * 19000), y="1000")
    for sheet_name, x, y, w, h in tiles:
        yy = max(y, 11)
        hh = h - (yy - y)
        sub(root, "zone", h=str(int(hh * 1000) - 500), id=next(zid), name=sheet_name,
            w=str(int(w * 1000) - 1000), x=str(int(x * 1000) + 500), y=str(int(yy * 1000)))


# --------------------------------------------------------------------------- windows
def build_windows(parent):
    wins = sub(parent, "windows", **{"source-height": "30"})
    for ws in WORKSHEETS:
        w = sub(wins, "window", **{"class": "worksheet"}, name=ws["name"])
        cards = sub(w, "cards")
        e = sub(cards, "edge", name="left")
        st = sub(e, "strip", size="160")
        for c in ("pages", "filters", "marks"):
            sub(st, "card", type=c)
        e = sub(cards, "edge", name="top")
        for c, size in (("columns", "2147483647"), ("rows", "2147483647"), ("title", "31")):
            sub(sub(e, "strip", size=size), "card", type=c)
        sub(w, "simple-id", uuid="{" + str(uuid.uuid4()).upper() + "}")
    for name, *_ in DASHBOARDS:
        w = sub(wins, "window", **{"class": "dashboard"}, maximized="true", name=name)
        vps = sub(w, "viewpoints")
        for sheet_name, *_ in next(d for d in DASHBOARDS if d[0] == name)[3]:
            sub(vps, "viewpoint", name=sheet_name)
        sub(w, "active", id="-1")
        sub(w, "simple-id", uuid="{" + str(uuid.uuid4()).upper() + "}")


def main() -> None:
    wb = ET.Element("workbook", {
        "original-version": "18.1", "source-build": "2024.2.0 (20242.24.0613.0130)",
        "source-platform": "mac", "version": "18.1",
        "xmlns:user": "http://www.tableausoftware.com/xml/user",
    })
    sub(wb, "preferences")
    dss = sub(wb, "datasources")
    datasource(dss, DS, DS_CAPTION, SHOTS_DIR, "nba_shots.csv", SHOT_COLS, with_calcs=True)
    datasource(dss, DS2, DS2_CAPTION, STATS_DIR, "hypothesis_test_results.csv", STAT_COLS, with_calcs=False)
    wss = sub(wb, "worksheets")
    for ws in WORKSHEETS:
        build_worksheet(wss, ws)
    dbs = sub(wb, "dashboards")
    for d in DASHBOARDS:
        build_dashboard(dbs, *d)
    build_windows(wb)

    ET.indent(wb, space="  ")
    xml = ET.tostring(wb, encoding="unicode")
    OUT.write_text("<?xml version='1.0' encoding='utf-8' ?>\n\n" + xml + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(C)} calculated fields, {len(WORKSHEETS)} worksheets, "
          f"{len(DASHBOARDS)} dashboards")


if __name__ == "__main__":
    main()

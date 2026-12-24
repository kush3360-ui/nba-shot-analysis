"""Generate the Tableau workbook (tableau/NBA_Shot_Efficiency.twb).

Writes Tableau's XML format directly: two text-file data sources, ~25
calculated fields, 17 worksheets and 5 dashboards. Open the .twb in
Tableau Desktop Public Edition, then publish with File > Save to Tableau Public.

    python tableau/build_workbook.py
"""
from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("NBA_TWB_OUT", ROOT / "tableau" / "NBA_Shot_Efficiency.twb"))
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

CAPTIONS = {
    "season": "Season", "player_name": "Player", "team_abbr": "Team", "zone_group": "Shot zone",
    "minutes_left_in_period": "Minutes left in the 4th quarter", "game_date": "Game date",
    "action_type": "Shot type", "shot_distance_ft": "Distance (ft)", "shot_id": "Shot ID",
    "test_id": "Test", "question": "Question", "method": "Method", "value_a": "Group A", "value_b": "Group B",
    "diff": "Effect", "ci_low": "95% CI low", "ci_high": "95% CI high", "effect_size": "Effect size",
}
# p-values as text, because 0.000 is misleading
P_TEXT = ("Calculation_PTEXT", "p-value", 'IF [p_value] < 0.001 THEN "< 0.001" ELSE STR(ROUND([p_value], 3)) END')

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
calc("LATE", "Last 5 Min 3P%",
     'SUM(IF [game_phase] = "Last 5 min Q4/OT" AND [is_three] = 1 THEN [shot_made] END)\n'
     '/ SUM(IF [game_phase] = "Last 5 min Q4/OT" AND [is_three] = 1 THEN 1 END)', fmt=PCT)
calc("REST", "Rest of Game 3P%",
     'SUM(IF [game_phase] = "Rest of game" AND [is_three] = 1 THEN [shot_made] END)\n'
     '/ SUM(IF [game_phase] = "Rest of game" AND [is_three] = 1 THEN 1 END)', fmt=PCT)
calc("CHG", "Change", f"{ref('LATE')} - {ref('REST')}", fmt="p+0.0%;-0.0%")
calc("RESULT", "Result", 'IF [shot_made] = 1 THEN "Made" ELSE "Missed" END', "string", "dimension", "nominal")
calc("HEXX", "Hex X", "HEXBINX([loc_x] / 8, [loc_y] / 8) * 8", "real", "dimension", "quantitative")
calc("HEXY", "Hex Y", "HEXBINY([loc_x] / 8, [loc_y] / 8) * 8", "real", "dimension", "quantitative")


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


# Short display names, so colour keys and headers fit
VALUE_ALIASES = {"zone_group": {"Rim (Restricted Area)": "Rim", "Paint (Non-RA)": "Paint",
                                "Above the Break 3": "Above-Break 3"}}
MEASURE_ALIASES = {"PPS": "Pts/Shot", "POE": "POE", "POE100": "POE/100"}


def column_el(parent, name, datatype, role, typ, caption=None, formula=None, fmt=None):
    el = sub(parent, "column", caption=caption, datatype=datatype, **{"default-format": fmt},
             name=f"[{name}]", role=role, type=typ)
    if formula is not None:
        sub(el, "calculation", **{"class": "tableau"}, formula=formula)
    if name in VALUE_ALIASES:
        al = sub(el, "aliases")
        for k, v in VALUE_ALIASES[name].items():
            sub(al, "alias", key=f'"{k}"', value=v)
    return el


def add_calc_columns(parent):
    for key, (caption, formula, dt, role, typ, fmt) in C.items():
        column_el(parent, f"Calculation_{key}", dt, role, typ, caption, formula, fmt)


# Tableau Public only opens and publishes workbooks whose data sources are extracts.
# The extract blocks come from a workbook Tableau itself saved; the .hyper files are
# git-ignored, so rebuild them (Data > <source> > Extract Data in Tableau) if the CSVs change.
EXTRACTS = {"NBA Shots": ROOT / "tableau" / "extracts" / "nba_shots.hyper",
            "Stat Tests": ROOT / "tableau" / "extracts" / "stat_tests.hyper"}


def add_extract(ds, caption):
    template = ET.parse(ROOT / "tableau" / "extract_template.xml").getroot()
    for ext in template.findall("extract"):
        if ext.find("connection/refresh/refresh-event").get("add-from-file-path") == caption:
            ext.find("connection").set("dbname", str(EXTRACTS[caption]))
            ext.attrib.pop("user-specific", None)      # needs a format flag this file doesn't declare
            ds.append(ext)
            return
    raise KeyError(caption)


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
        column_el(ds, c, dt, role, typ, CAPTIONS.get(c))
    if with_calcs:
        al = sub(sub(ds, "column", datatype="string", name="[:Measure Names]", role="dimension", type="nominal"), "aliases")
        for k, v in MEASURE_ALIASES.items():
            sub(al, "alias", key=f'"{q(name, usr(k))}"', value=v)
    if not with_calcs:
        column_el(ds, P_TEXT[0], "string", "dimension", "nominal", P_TEXT[1], P_TEXT[2])
    if with_calcs:
        add_calc_columns(ds)
        for inst in (dim("zone_group"), dim("Calculation_RESULT")):   # palettes below refer to these
            instance_el(ds, inst, cols)
    add_extract(ds, caption)
    if with_calcs:
        rule = sub(sub(ds, "style"), "style-rule", element="mark")
        for field, colors in (("[none:zone_group:nk]", ZONE_COLORS),
                              ("[none:Calculation_RESULT:nk]", {"Made": ACCENT, "Missed": "#4a5563"})):
            e = sub(rule, "encoding", attr="color", field=field, type="palette")
            for value, color in colors.items():
                sub(sub(e, "map", to=color), "bucket").text = f'"{value}"'
    return ds


# --------------------------------------------------------------------------- worksheets
WORKSHEETS: list[dict] = []


def sheet(name, rows=None, cols=None, mark="Automatic", ds=DS, color=None, size=None, text=None,
          label=None, detail=(), tooltip=(), filters=(), sort=None, measure_names=None,
          show_labels=False, axes=None, ramp=None, mark_size=None, widths=None):
    WORKSHEETS.append(dict(name=name, rows=rows or [], cols=cols or [], mark=mark, ds=ds, color=color,
                           size=size, text=text, label=label, detail=list(detail), tooltip=list(tooltip),
                           filters=list(filters), sort=sort, measure_names=measure_names,
                           show_labels=show_labels, axes=axes or {}, ramp=ramp, mark_size=mark_size, widths=widths or {}))


# A filter is (kind, instance, value, group). Sheets that share a group number
# share one linked filter, so a dashboard's Season menu drives all its charts.
def f_members(inst, members, group=None):
    return ("members", inst, members, group)


def f_all(inst, group=None):
    return ("all", inst, None, group)


def f_min(inst, value, group=None):
    return ("min", inst, value, group)


def season(group, only=None):
    return f_members(dim("season"), [only], group) if only else f_all(dim("season"), group)


ZONE_ORDER = ["Rim (Restricted Area)", "Paint (Non-RA)", "Mid-Range", "Corner 3", "Above the Break 3"]
OVERVIEW, CHARTS, PLAYERS, TEAMS = season(2), season(3), season(4, "2025-26"), season(5, "2025-26")
# Dark "arena" theme, modelled on Tableau Public NBA vizzes such as Zak Geis's NBA Shots
BG, PANEL, TEXT, MUTED, ACCENT = "#0f1419", "#171d25", "#e6eaf0", "#8b96a5", "#f28c28"
ZONE_COLORS = dict(zip(ZONE_ORDER, ["#f28c28", "#f6c46b", "#6b7685", "#4fb3e8", "#2f78c4"]))
RAMP = ["#2f78c4", "#5f8fb8", "#4a5563", "#e8833a", "#f25c2d"]   # cold blue (poor) -> dark grey -> hot orange (good)
COURT_X, COURT_Y = (-250, 250), (-47.5, 422.5)                    # extent of court_halfcourt.png

# Page 1: League Overview
sheet("KPI Tiles", cols=[":Measure Names"], mark="Text", text="Multiple Values",
      measure_names=[usr(k) for k in ["FGA", "FGP", "EFG", "PPS", "TPR"]], filters=[OVERVIEW])
sheet("PPS by Zone", rows=[dim("zone_group")], cols=[usr("PPS")], mark="Bar", color=dim("zone_group"),
      label=usr("PPS"), tooltip=[usr("FGA"), usr("FGP")], sort=("manual", dim("zone_group"), ZONE_ORDER),
      filters=[OVERVIEW], show_labels=True)
sheet("Shot Mix Trend", cols=[dim("season")], rows=[usr("SHARE")], mark="Line", color=dim("zone_group"),
      tooltip=[usr("FGA")], sort=("manual", dim("zone_group"), ZONE_ORDER))
sheet("Three-Point Rate by Month", cols=["tmn:game_date:qk"], rows=[usr("TPR")], mark="Line",
      tooltip=[usr("FGA")], filters=[OVERVIEW], axes={usr("TPR"): ("rows", 0.34, 0.46)})

# Page 2: Shot Charts (cells with under 50 attempts are too noisy to colour)
sheet("League Shot Chart", cols=[cdim("Calculation_HEXX")], rows=[cdim("Calculation_HEXY")], mark="Circle",
      size=usr("FGA"), color=usr("PPS"), tooltip=[usr("FGP")], filters=[CHARTS, f_min(usr("FGA"), 50)],
      axes={cdim("Calculation_HEXX"): ("cols", *COURT_X), cdim("Calculation_HEXY"): ("rows", *COURT_Y)},
      ramp=(usr("PPS"), 0.6, 1.0, 1.4), mark_size=2.5)
sheet("Player Shot Chart", cols=[sm("loc_x")], rows=[sm("loc_y")], mark="Circle",
      color=dim("Calculation_RESULT"), detail=[dim("shot_id"), dim("action_type")],
      tooltip=[sm("shot_distance_ft")],
      filters=[CHARTS, f_members(dim("player_name"), ["Stephen Curry"])],
      axes={sm("loc_x"): ("cols", *COURT_X), sm("loc_y"): ("rows", *COURT_Y)}, mark_size=0.5)

# Page 3: Player Efficiency
QUAL = f_members(dim("Calculation_QUAL"), [True])
sheet("Player Leaderboard", rows=[dim("player_name")], cols=[":Measure Names"], mark="Text",
      text="Multiple Values", measure_names=[usr(k) for k in ["FGA", "EFG", "PPS", "POE", "POE100"]],
      filters=[QUAL, PLAYERS], sort=("computed", dim("player_name"), usr("POE")),
      widths={dim("player_name"): 140, ":Measure Names": 58})
sheet("Shot-Making Ranking", rows=[dim("player_name")], cols=[usr("POE")], mark="Bar", color=usr("POE"),
      label=usr("POE"), tooltip=[usr("FGA"), usr("EFG")], filters=[QUAL, PLAYERS],
      sort=("computed", dim("player_name"), usr("POE")), show_labels=True, ramp=(usr("POE"), -150, 0, 150))
sheet("Volume vs Efficiency", cols=[usr("TPR")], rows=[usr("EFG")], mark="Circle", size=usr("FGA"),
      detail=[dim("player_name")], tooltip=[usr("PPS"), usr("POE")], filters=[QUAL, PLAYERS],
      axes={usr("EFG"): ("rows", 0.40, 0.75)})

# Page 4: Team Shot Diet
sheet("Team Diet vs Efficiency", cols=[usr("RIM3")], rows=[usr("PPS")], mark="Circle",
      label=dim("team_abbr"), tooltip=[usr("PPSVL")], filters=[TEAMS], show_labels=True,
      axes={usr("RIM3"): ("cols", 0.55, 0.85), usr("PPS"): ("rows", 0.98, 1.20)})
sheet("Team Shot Mix", rows=[dim("team_abbr")], cols=[usr("SHARE")], mark="Bar", color=dim("zone_group"),
      tooltip=[usr("FGA")], sort=("manual", dim("zone_group"), ZONE_ORDER), filters=[TEAMS],
      axes={usr("SHARE"): ("cols", 0, 1)})

# Page 5: Hypothesis Tests
PERIOD4 = f_members(dim("period", True), [4])
ONLY_THREES = f_members(dim("is_three", True), [1])
TWO_ZONES = f_members(dim("zone_group"), ["Corner 3", "Mid-Range"])
sheet("Late-Game KPI", cols=[":Measure Names"], mark="Text", text="Multiple Values",
      measure_names=[usr(k) for k in ["LATE", "REST", "CHG"]])
sheet("3P% by Minute", cols=[dim("minutes_left_in_period", True)], rows=[usr("TPP")], mark="Line",
      tooltip=[usr("TPA")], label=usr("TPP"), show_labels=True, filters=[PERIOD4, ONLY_THREES],
      sort=("manual", dim("minutes_left_in_period", True), list(range(11, -1, -1))),
      axes={usr("TPP"): ("rows", 0.26, 0.39)})
sheet("Corner 3 vs Mid-Range FG%", cols=[dim("zone_group")], rows=[usr("FGP")], mark="Bar",
      color=dim("zone_group"), label=usr("FGP"), show_labels=True, filters=[TWO_ZONES])
sheet("Corner 3 vs Mid-Range PPS", cols=[dim("zone_group")], rows=[usr("PPS")], mark="Bar",
      color=dim("zone_group"), label=usr("PPS"), show_labels=True, filters=[TWO_ZONES])
sheet("Test Results", ds=DS2, rows=[dim("test_id"), dim("question"), dim("method"), dim(P_TEXT[0])], cols=[":Measure Names"],
      mark="Text", text="Multiple Values",
      measure_names=[sm(c) for c in ["value_a", "value_b", "diff", "ci_low", "ci_high", "effect_size"]],
      widths={dim("test_id"): 45, dim("question"): 400, dim("method"): 270, dim(P_TEXT[0]): 60})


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


def simple_id(parent):
    sub(parent, "simple-id", uuid="{" + str(uuid.uuid4()).upper() + "}")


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
        column_el(deps, c, dt, role, typ, CAPTIONS.get(c))
    if ds == DS:
        add_calc_columns(deps)
    else:
        column_el(deps, P_TEXT[0], "string", "dimension", "nominal", P_TEXT[1], P_TEXT[2])
    for inst in used:
        instance_el(deps, inst, cols)

    if ws["sort"]:
        kind, inst, arg = ws["sort"]
        if kind == "manual":
            ms = sub(view, "manual-sort", column=q(ds, inst), direction="ASC")
            d = sub(ms, "dictionary")
            for b in arg:
                sub(d, "bucket").text = literal(b)
        else:
            sub(view, "computed-sort", column=q(ds, inst), direction="DESC", using=q(ds, arg))

    for kind, inst, val, group in ws["filters"]:
        link = {"filter-group": group}
        if kind == "members":
            f = sub(view, "filter", **{"class": "categorical"}, column=q(ds, inst), **link)
            if len(val) > 1:
                parent_g = sub(f, "groupfilter", function="union")
            else:
                parent_g = f
            for m in val:
                g = sub(parent_g, "groupfilter", function="member", level=f"[{inst}]", member=literal(m))
            top = g if len(val) == 1 else parent_g
            top.set("user:ui-domain", "database")
            top.set("user:ui-enumeration", "inclusive")
            top.set("user:ui-marker", "enumerate")
        elif kind == "all":
            f = sub(view, "filter", **{"class": "categorical"}, column=q(ds, inst), **link)
            g = sub(f, "groupfilter", function="level-members", level=f"[{inst}]")
            g.set("user:ui-enumeration", "all")
            g.set("user:ui-marker", "enumerate")
        elif kind == "min":
            f = sub(view, "filter", **{"class": "quantitative"}, column=q(ds, inst),
                    **{"included-values": "in-range"}, **link)
            sub(f, "min").text = str(val)
    if ws["measure_names"]:
        f = sub(view, "filter", **{"class": "categorical"}, column=f"[{ds}].[:Measure Names]")
        g = sub(f, "groupfilter", function="union")
        g.set("user:op", "manual")
        for m in ws["measure_names"]:
            sub(g, "groupfilter", function="member", level="[:Measure Names]", member=f'"{q(ds, m)}"')
        ms = sub(view, "manual-sort", column=f"[{ds}].[:Measure Names]", direction="ASC")
        d = sub(ms, "dictionary")
        for m in ws["measure_names"]:
            sub(d, "bucket").text = f'"{q(ds, m)}"'

    slices = [f[1] for f in ws["filters"]]
    if slices or ws["measure_names"]:
        s = sub(view, "slices")
        for inst in slices:
            sub(s, "column").text = q(ds, inst)
        if ws["measure_names"]:
            sub(s, "column").text = f"[{ds}].[:Measure Names]"
    sub(view, "aggregation", value="true")

    style = sub(table, "style")
    if ws["axes"]:
        rule = sub(style, "style-rule", element="axis")
        for inst, (scope, lo, hi) in ws["axes"].items():
            sub(rule, "encoding", attr="space", **{"class": "0"}, field=q(ds, inst),
                **{"field-type": "quantitative", "range-type": "fixed"}, max=hi, min=lo, scope=scope, type="space")
            if "Shot Chart" in ws["name"]:              # the court image replaces the axes
                sub(rule, "format", attr="display", **{"class": "0"}, field=q(ds, inst), scope=scope, value="false")
    if ws["widths"]:
        rule = sub(style, "style-rule", element="header")
        for inst, px in ws["widths"].items():
            if inst != ":Measure Names":
                sub(rule, "format", attr="width", field=q(ds, inst), value=px)
        if ":Measure Names" in ws["widths"]:
            sub(sub(style, "style-rule", element="cell"), "format", attr="width",
                field=q(ds, ":Measure Names"), value=ws["widths"][":Measure Names"])
    if ws["measure_names"] and not ws["rows"]:          # KPI tiles: big centred numbers
        rule = sub(style, "style-rule", element="cell")
        sub(rule, "format", attr="font-size", value="22")
        sub(rule, "format", attr="text-align", value="center")
    if "Shot Chart" in ws["name"]:
        for element in ("gridline", "zeroline"):
            rule = sub(style, "style-rule", element=element)
            sub(rule, "format", attr="line-visibility", scope="cols", value="off")
            sub(rule, "format", attr="line-visibility", scope="rows", value="off")
        rule = sub(style, "style-rule", element="table")   # see-through, so the court shows underneath
        sub(rule, "format", attr="background-color", value="#00000000")
    if ws["ramp"]:
        inst, lo, mid, hi = ws["ramp"]
        rule = sub(style, "style-rule", element="mark")
        e = sub(rule, "encoding", attr="color", center=mid, field=q(ds, inst), max=hi, min=lo,
                type="custom-interpolated")
        pal = sub(e, "color-palette", custom="true", name="", type="ordered-diverging")
        for c in RAMP:
            sub(pal, "color").text = c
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
        sub(enc, "text", column=f"[{ds}].[Multiple Values]")
    if ws["label"]:
        sub(enc, "text", column=q(ds, ws["label"]))
    for d in ws["detail"]:
        sub(enc, "lod", column=q(ds, d))
    for t in ws["tooltip"]:
        sub(enc, "tooltip", column=q(ds, t))
    if ws["show_labels"] or ws["mark_size"]:
        st = sub(pane, "style")
        r = sub(st, "style-rule", element="mark")
        if ws["show_labels"]:
            sub(r, "format", attr="mark-labels-show", value="true")
        if ws["mark_size"]:
            sub(r, "format", attr="size", value=ws["mark_size"])

    def shelf(items):
        parts = [f"[{ds}].[:Measure Names]" if i == ":Measure Names" else q(ds, i) for i in items]
        return parts[0] if len(parts) == 1 else "(" + " / ".join(parts) + ")"

    sub(table, "rows").text = shelf(ws["rows"]) if ws["rows"] else None
    sub(table, "cols").text = shelf(ws["cols"]) if ws["cols"] else None
    simple_id(w)


# --------------------------------------------------------------------------- dashboards
DASHBOARDS = [
    ("League Overview", "Where the points come from",
     "Rim shots and corner 3s return 1.16 to 1.34 points per shot; mid-range jumpers return 0.83. 1.09M shots, 2021-22 to 2025-26.",
     [("KPI Tiles", 0, 12, 100, 14), ("PPS by Zone", 0, 30, 50, 33), ("Shot Mix Trend", 50, 30, 50, 33),
      ("Three-Point Rate by Month", 0, 63, 100, 37)],
     [("PPS by Zone", dim("season"))]),
    ("Shot Charts", "Shot charts: where efficiency lives",
     "Left: every shot in the league; bigger dots = more attempts, orange = more points per shot, blue = fewer. Right: one player's shots.",
     [("League Shot Chart", 0, 0, 0, 0), ("Player Shot Chart", 0, 0, 0, 0)], []),
    ("Player Efficiency", "Who makes shots better than expected?",
     "Points over expected (POE) = points scored minus what a league-average shooter would score on the same shots. Players with 500+ attempts in a season.",
     [("Shot-Making Ranking", 0, 12, 50, 88), ("Player Leaderboard", 50, 12, 50, 44), ("Volume vs Efficiency", 50, 56, 50, 44)],
     [("Shot-Making Ranking", dim("season"))]),
    ("Team Shot Diet", "Does a modern shot diet make a team efficient?",
     "Only weakly: across teams, the rim + 3 share of shots correlates with points per shot at r = 0.10 in 2025-26. Shot-making matters as much as selection.",
     [("Team Diet vs Efficiency", 0, 16, 55, 84), ("Team Shot Mix", 55, 16, 45, 84)],
     [("Team Diet vs Efficiency", dim("season"))]),
    ("Hypothesis Tests", "A/B tests: clutch threes and corner 3s",
     "Late-game 3P% drops 3.7 points (95% CI -4.2 to -3.3), confirmed with a game-clustered bootstrap, a within-player paired test and logistic regression. A corner 3 is worth 0.33 more points per shot than a mid-range jumper.",
     [("Late-Game KPI", 0, 13, 60, 14), ("3P% by Minute", 0, 27, 60, 38), ("Corner 3 vs Mid-Range FG%", 60, 13, 20, 52),
      ("Corner 3 vs Mid-Range PPS", 80, 13, 20, 52), ("Test Results", 0, 65, 100, 35)],
     []),
]


LEGENDS = {
    "League Overview": [("Shot Mix Trend", dim("zone_group"), 0, 26, 100, 4)],
    "Team Shot Diet": [("Team Shot Mix", dim("zone_group"), 0, 12, 100, 4)],
}


def px_zone(root, zid, x, y, w, h, **attrs):
    """Zone placed in pixels on the 1200 x 800 canvas (Tableau stores 1/100000ths)."""
    return sub(root, "zone", h=round(h / 800 * 1e5), id=next(zid), w=round(w / 1200 * 1e5),
               x=round(x / 1200 * 1e5), y=round(y / 800 * 1e5), **attrs)


def shot_chart_zones(root, zid):
    w, h, top = 570, 536, 170                       # 570:536 keeps the court's 500:470 proportions
    court = str(ROOT / "tableau" / "court_halfcourt_dark.png")
    for x, chart, label, inst, legend in (
            (15, "League Shot Chart", "League, by court location", dim("season"), usr("PPS")),
            (615, "Player Shot Chart", "One player, shot by shot", dim("player_name"), dim("Calculation_RESULT"))):
        t = px_zone(root, zid, x, 112, 340, 50, **{"type-v2": "text"})
        sub(sub(t, "formatted-text"), "run", bold="true", fontcolor=TEXT, fontsize="13").text = label
        px_zone(root, zid, x + 350, 108, 220, 56, mode="dropdown", name=chart, param=q(DS, inst),
                **{"type-v2": "filter"})
        px_zone(root, zid, x, top, w, h, param=court, **{"is-scaled": "1", "type-v2": "bitmap"})
        px_zone(root, zid, x, top, w, h, name=chart, **{"show-title": "false"})
        px_zone(root, zid, x, top + h + 8, 300, 60, name=chart, param=q(DS, legend),
                **{"leg-item-layout": "horz", "pane-specification-id": "0", "type-v2": "color"})


def build_dashboard(parent, name, title, subtitle, tiles, filter_cards):
    d = sub(parent, "dashboard", name=name)
    sub(d, "style")
    sub(d, "size", maxheight="800", maxwidth="1200", minheight="800", minwidth="1200", **{"sizing-mode": "fixed"})
    zones = sub(d, "zones")
    zid = iter(range(1, 100))
    root = sub(zones, "zone", h="100000", id=next(zid), **{"type-v2": "layout-basic"}, w="100000", x="0", y="0")
    t = sub(root, "zone", h="5000", id=next(zid), **{"type-v2": "text"}, w="80000", x="1000", y="1000")
    ft = sub(t, "formatted-text")
    sub(ft, "run", bold="true", fontcolor=TEXT, fontname="Tableau Bold", fontsize="24").text = title.upper()
    s = sub(root, "zone", h="5000", id=next(zid), **{"type-v2": "text"}, w="98000", x="1000", y="6000")
    ft = sub(s, "formatted-text")
    sub(ft, "run", fontcolor=MUTED, fontsize="11").text = subtitle
    for i, (sheet_name, inst) in enumerate(filter_cards):
        ds = DS
        sub(root, "zone", h="4500", id=next(zid), mode="dropdown", name=sheet_name,
            param=q(ds, inst), **{"type-v2": "filter"}, w="18000", x=str(81000 - i * 19000), y="1000")
    if name == "Shot Charts":
        shot_chart_zones(root, zid)
        tiles = []
    for sheet_name, inst, x, y, w, h in LEGENDS.get(name, []):
        k = sub(root, "zone", h=str(h * 1000), id=next(zid), **{"type-v2": "text"},
                w=str(w * 1000 - 1000), x=str(x * 1000 + 500), y=str(y * 1000))
        ft = sub(k, "formatted-text")
        for zone, color in ZONE_COLORS.items():
            sub(ft, "run", bold="true", fontcolor=color, fontsize="11").text = f"\u25cf {VALUE_ALIASES['zone_group'].get(zone, zone)}     "
    for sheet_name, x, y, w, h in tiles:
        yy = max(y, 11)
        hh = h - (yy - y)
        sub(root, "zone", h=str(int(hh * 1000) - 500), id=next(zid), name=sheet_name,
            w=str(int(w * 1000) - 1000), x=str(int(x * 1000) + 500), y=str(int(yy * 1000)))
    simple_id(d)


# --------------------------------------------------------------------------- windows
def build_windows(parent):
    wins = sub(parent, "windows", **{"source-height": "30"})
    for ws in WORKSHEETS:
        w = sub(wins, "window", **{"class": "worksheet"}, hidden="true", name=ws["name"])   # only dashboards show as tabs
        cards = sub(w, "cards")
        e = sub(cards, "edge", name="left")
        st = sub(e, "strip", size="160")
        for c in ("pages", "filters", "marks"):
            sub(st, "card", type=c)
        e = sub(cards, "edge", name="top")
        for c, size in (("columns", "2147483647"), ("rows", "2147483647"), ("title", "31")):
            sub(sub(e, "strip", size=size), "card", type=c)
        simple_id(w)
    for name, *_ in DASHBOARDS:
        w = sub(wins, "window", **{"class": "dashboard"}, maximized="true", name=name)
        vps = sub(w, "viewpoints")
        for sheet_name, *_ in next(d for d in DASHBOARDS if d[0] == name)[3]:
            vp = sub(vps, "viewpoint", name=sheet_name)
            if sheet_name not in ("Shot-Making Ranking", "Player Leaderboard"):   # long lists scroll
                sub(vp, "zoom", type="entire-view")
        sub(w, "active", id="-1")
        simple_id(w)


def rule(style, element):
    for r_ in style.findall("style-rule"):
        if r_.get("element") == element:
            return r_
    return sub(style, "style-rule", element=element)


def fmt(rule_, attr, value, **kw):
    if not any(f.get("attr") == attr and all(f.get(k) == v for k, v in kw.items()) for f in rule_.findall("format")):
        sub(rule_, "format", attr=attr, **kw, value=value)


def zone_style(zone, **formats):
    zs = zone.find("zone-style")
    if zs is None:
        zs = sub(zone, "zone-style")
    for attr, value in formats.items():
        sub(zs, "format", attr=attr.replace("_", "-"), value=value)


def apply_theme(wb):
    """Dark arena theme: dark canvas, slightly lighter panels, light text, no grid lines."""
    style = ET.Element("style")
    wb.insert(list(wb).index(wb.find("preferences")) + 1, style)
    r_ = sub(style, "style-rule", element="all")
    sub(r_, "format", attr="font-family", value="Tableau Book")
    sub(r_, "format", attr="color", value=TEXT)
    for ws in wb.find("worksheets"):
        lo = ET.Element("layout-options")
        sub(sub(sub(lo, "title"), "formatted-text"), "run", fontcolor=TEXT, fontname="Tableau Semibold",
            fontsize="13").text = ws.get("name")
        ws.insert(0, lo)
        st = ws.find("table/style")
        fmt(rule(st, "worksheet"), "color", TEXT)
        fmt(rule(st, "table"), "background-color", "#00000000")
        fmt(rule(st, "title"), "background-color", "#00000000")
        for element in ("gridline", "zeroline"):
            for scope in ("rows", "cols"):
                fmt(rule(st, element), "line-visibility", "off", scope=scope)
        if ws.find("table/panes/pane/encodings/color") is None:
            fmt(rule(st, "mark"), "mark-color", ACCENT)
        fmt(rule(st, "quick-filter"), "background-color", PANEL)
        for element in ("pane", "header"):                      # table row banding: dark, not white
            fmt(rule(st, element), "band-color", "#1e2630")
    for d in wb.find("dashboards"):
        root = d.find("zones/zone")
        zone_style(root, background_color=BG)
        for z in root.findall("zone"):
            kind = z.get("type-v2")
            if kind is None and z.get("name"):                      # a worksheet tile
                zone_style(z, background_color=PANEL, border_style="none", margin="4", padding="8")
            elif kind == "filter":
                zone_style(z, background_color=PANEL, margin="4", padding="4")


def main() -> None:
    wb = ET.Element("workbook", {
        "original-version": "18.1", "source-build": "2024.2.0 (20242.24.0613.0130)",
        "source-platform": "mac", "version": "18.1",
        "xmlns:user": "http://www.tableausoftware.com/xml/user",
    })
    manifest = sub(wb, "document-format-change-manifest")   # tells Tableau which tag names this file uses
    for flag in ("ObjectModelEncapsulateLegacy", "ObjectModelExtractV2", "SheetIdentifierTracking", "SortTagCleanup",
                 "WindowsPersistSimpleIdentifiers", "WorksheetBackgroundTransparency"):
        sub(manifest, flag)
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
    apply_theme(wb)

    ET.indent(wb, space="  ")
    xml = ET.tostring(wb, encoding="unicode")
    OUT.write_text("<?xml version='1.0' encoding='utf-8' ?>\n\n" + xml + "\n", encoding="utf-8")
    print(f"wrote {OUT}: {len(C)} calculated fields, {len(WORKSHEETS)} worksheets, "
          f"{len(DASHBOARDS)} dashboards")


if __name__ == "__main__":
    main()

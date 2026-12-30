"""
Forest fires in Catalonia (1998-2024) - final visualization.
Authors: Marc Pascual Ribera and Arnau Vila Bartoló

Run:  streamlit run app.py

It only needs Incendis_final.csv and the comarques file in data_raw/. The charts are saved in charts/ the first
time, so the next times they load faster.
"""
import json
import os
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from shapely import contains_xy, make_valid, union_all
from shapely.affinity import scale
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.geometry.polygon import orient

os.chdir(Path(__file__).parent)         # the data files are found from any folder

# Same code as the notebook so app.py doesn't depend on the charts/ folder
# --------------------------------------------------------------------------- #
# Shared setup
# --------------------------------------------------------------------------- #
# One colour per cause, used in Q2/Q3/Q4 so "same colour = same meaning".
# Dark red + light green: also different for colour-blind people, thanks to the brightness.
CAUSE_COLORS = {
    "Intencionado":                          "#A50F15",
    "Quemas agrícolas y ganaderas":          "#8FD175",
    "Desconocida":                           "#7F7F7F",
    "Rayo":                                  "#0072B2",
    "Otras causas no intencionales":         "#F28E2B",
    "Causas por líneas eléctricas":          "#F2D600",
    "Fumadores":                             "#7B3FA0",
    "Incendios por maquinarias o vehículos": "#8C510A",
    "Quemas por hogueras y barbacoas":       "#E377C2",
    "Otras quemas accidentales":             "#17BECF",
    "Quemas de limpieza":                    "#808000",
    "Quema de basuras":                      "#1F2A6E",
    "Reproducido":                           "#D2B48C",
    "Herramientas":                          "#00695C",
    "Escape de vertedero":                   "#000000",
    "Causas en actividades militares":       "#CDB4F0",
    "No Data":                               "#AEBFD6",   # 2023-2024: the source gives no cause
}
COMARQUES_FILE = "data_raw/divisions-administratives-v2r2-comarques-500000-20260120.json"
MAP_SIZE = 420              # px, square map
# Mercator so Catalonia is not stretched
PROJECTION = dict(type="mercator", center=[1.75, 41.7], scale=9000 * MAP_SIZE / 520,
                  translate=[MAP_SIZE / 2, MAP_SIZE / 2])


def cause_scale(causes):
    """Colour scale for the given causes (in the given order)."""
    return alt.Scale(domain=list(causes), range=[CAUSE_COLORS.get(c, "#999999") for c in causes])


def read_comarques(path):
    """GeoJSON features with valid geometry and clockwise exterior rings.

    d3/Vega fills a polygon as 'the whole sphere minus the polygon' when the ring
    winding is the other way round (RFC 7946 is counter-clockwise), so we reorient.
    """
    with open(path, encoding="utf-8") as f:
        features = json.load(f)["features"]
    out = []
    for ft in features:
        geom = make_valid(shape(ft["geometry"]).buffer(0))
        polys = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
        polys = [orient(p, sign=-1.0) for p in polys if isinstance(p, Polygon)]
        out.append({"type": "Feature",
                    "properties": {"comarca": ft["properties"].get("NOMCOMAR", "")},
                    "geometry": mapping(MultiPolygon(polys))})
    return out


def save_chart(chart, name):
    """Saves charts/<name>.json: Vega-Lite with its data and interactions. Reading it is faster than creating the chart."""
    os.makedirs("charts", exist_ok=True)
    with alt.data_transformers.enable("default", max_rows=None):   # all the rows, inside the file
        chart.save(f"charts/{name}.json")


# --------------------------------------------------------------------------- #
# Q2
# --------------------------------------------------------------------------- #
Q2_WIDTH, ROW_HEIGHT = 400, 64
SEASONS_WIDTH = 110
N_CAUSES = 10                               # the other causes are added up in one row
OTHER = "Other causes"
LAST_YEAR = 2022                            # 2023 and 2024 have no causes in the source
SEASONS = {"Winter": [12, 1, 2], "Spring": [3, 4, 5], "Summer": [6, 7, 8], "Autumn": [9, 10, 11]}
EMOJIS = {"Winter": "❄️", "Spring": "🌸", "Summer": "☀️", "Autumn": "🍂"}
NO_AXIS = alt.Axis(labels=False, ticks=False, domain=False, grid=False, title=None)
Q2_COLORS = {**CAUSE_COLORS, OTHER: "#4D4D4D"}
Y_SCALE = alt.Scale(domain=[N_CAUSES + 1, 0], nice=False)       # one row per cause, and one for the other causes


def prepare_q2_data(csv_path):
    """One row per fire with its year, week, season and cause (only years with known causes)."""
    df = pd.read_csv(csv_path, parse_dates=["Date"])
    df = df[df["Year"] <= LAST_YEAR]
    main = df["Cause"].value_counts().index[:N_CAUSES]
    dates = df["Date"].dt
    month_season = {month: season for season, months in SEASONS.items() for month in months}
    return pd.DataFrame({"Year": df["Year"].astype(str),
                         "Week": ((dates.day_of_year - 1) // 7 + 1).clip(upper=52),    # week 52 has 8-9 days
                         "Season": dates.month.map(month_season),
                         "Cause": df["Cause"].where(df["Cause"].isin(main), OTHER)})


def calendar_frame(order):
    """Season bands with their names, months, names of the causes and zero lines."""
    x_scale = alt.Scale(domain=[0.5, 52.5], nice=False)
    parts = {"Winter": [(0.5, 9), (48.5, 52.5)], "Spring": [(9, 22)], "Summer": [(22, 35.2)], "Autumn": [(35.2, 48.5)]}
    bands = (alt.Chart(pd.DataFrame([dict(Season=s, a=a, b=b) for s, ab in parts.items() for a, b in ab]))
             .transform_filter("datum.Season === season_a || datum.Season === season_b")
             .mark_rect(color="#F1F1EE").encode(x=alt.X("a:Q", axis=NO_AXIS, scale=x_scale), x2="b:Q"))
    icons = (alt.Chart(pd.DataFrame([dict(Season=s, x=sum(max(ab, key=lambda p: p[1] - p[0])) / 2, Name=f"{EMOJIS[s]} {s}") for s, ab in parts.items()]))
             .transform_filter("datum.Season === season_a || datum.Season === season_b")
             .mark_text(fontSize=12, color="#333").encode(x=alt.X("x:Q", axis=NO_AXIS, scale=x_scale), y=alt.value(-10), text="Name:N"))
    months = pd.DataFrame({"Week": [2.7 + 4.35 * m for m in range(12)],
                           "Month": list("JFMAMJJASOND")})
    month_names = alt.Chart(months).mark_text(fontSize=11, color="#555").encode(
        x=alt.X("Week:Q", axis=NO_AXIS, scale=x_scale), y=alt.value(ROW_HEIGHT * len(order) + 10), text="Month:N")
    rows = alt.Chart(pd.DataFrame({"Cause": order, "Row": range(len(order))})).transform_calculate(Zero="datum.Row + 1")
    y_zero = alt.Y("Zero:Q", axis=NO_AXIS, scale=Y_SCALE)
    zeros = rows.mark_rule(color="#BBB", strokeWidth=0.8).encode(y=y_zero)
    names = rows.mark_text(align="left", baseline="top", fontSize=11, fontWeight=600, dy=4).encode(
        x=alt.value(0), y=alt.Y("Row:Q", axis=NO_AXIS, scale=Y_SCALE), text="Cause:N")
    return bands + icons, month_names, zeros, names


def weekly_fires(data, order):
    """Fires per year, cause and week (0 in the weeks without fires)."""
    counts = data.groupby(["Year", "Cause", "Week"]).size()
    every_week = pd.MultiIndex.from_product([sorted(data["Year"].unique()), order, range(1, 53)], names=counts.index.names)
    weekly = counts.reindex(every_week, fill_value=0).rename("Fires").reset_index()
    weekly["Row"] = weekly["Cause"].map(order.index)
    weekly["Date"] = (pd.Timestamp("2022-01-01") + pd.to_timedelta(7 * (weekly["Week"] - 1), unit="D")).dt.strftime("%d %b")
    return weekly


def year_totals(shown):
    """Fires of the whole year, next to the name of the cause: dark square = year 1, light = year 2."""
    out = []
    for order, left, shade in [(1, Q2_WIDTH - 62, 1), (2, Q2_WIDTH - 28, 0.4)]:
        total = (shown.transform_filter(f"datum.Order === {order}")
                 .transform_aggregate(Total="sum(Fires)", groupby=["Cause", "Row"]))
        x, y = alt.value(left), alt.Y("Row:Q", axis=NO_AXIS, scale=Y_SCALE)
        out += [total.mark_square(size=55, opacity=1, yOffset=9, fillOpacity=shade).encode(x=x, y=y, color=CAUSE_COLOR),
                total.mark_text(align="left", fontSize=10, dx=6, dy=10, color="#333").encode(x=x, y=y, text="Total:Q")]
    return out


CAUSE_COLOR = alt.Color("Cause:N", scale=alt.Scale(domain=list(Q2_COLORS), range=list(Q2_COLORS.values())), legend=None)
FIRES_TOOLTIP = [alt.Tooltip("Cause:N", title="Cause"), alt.Tooltip("Year:N", title="Year"),
                 alt.Tooltip("Date:N", title="Week of"), alt.Tooltip("Fires:Q", title="Fires")]


def calendar_panel(data, order):
    """One row per cause: fires per week of the two selected years, stacked."""
    bands, month_names, zeros, names = calendar_frame(order)
    weekly = weekly_fires(data, order)
    shown = (alt.Chart(weekly[weekly["Fires"] > 0])
             .transform_filter("datum.Year === year_a || datum.Year === year_b")
             .transform_calculate(Order="datum.Year === year_a ? 1 : 2"))
    # Year 1 at the bottom (solid) and year 2 on top of it (light). Each row has its own scale.
    bars = (
        shown
        .transform_stack(stack="Fires", groupby=["Cause", "Week"], sort=[alt.SortField("Order")], as_=["from", "to"])
        .transform_joinaggregate(Max="max(to)", groupby=["Cause"])
        .transform_calculate(Bottom="datum.Row + 1 - 0.72 * datum.from / datum.Max", Top="datum.Row + 1 - 0.72 * datum.to / datum.Max")
        .mark_bar(size=Q2_WIDTH / 52 - 0.8)
        .encode(x=alt.X("Week:Q", axis=NO_AXIS, scale=alt.Scale(domain=[0.5, 52.5], nice=False)),
                y=alt.Y("Bottom:Q", axis=NO_AXIS, scale=Y_SCALE), y2="Top:Q", color=CAUSE_COLOR,
                fillOpacity=alt.condition("datum.Order === 1", alt.value(1), alt.value(0.4)), tooltip=FIRES_TOOLTIP))
    totals = year_totals(shown)
    title = alt.TitleParams(alt.ExprRef("'Fires per week: ' + year_a + ' (dark), ' + year_b + ' (light)'"), anchor="start",
                            subtitle=["Each cause has its own scale.", "Next to its name, the fires in the whole year"], subtitleColor="#555")
    return alt.layer(bands, zeros, bars, month_names, names, *totals).properties(
        width=Q2_WIDTH, height=ROW_HEIGHT * len(order), title=title)


def seasons_panel(data, order):
    """Share of the fires of the season due to each cause, in the two selected seasons (one emoji each).

    One line per selected year in each cause: year 1 dark, year 2 light."""
    index = pd.MultiIndex.from_product([sorted(data["Year"].unique()), SEASONS, order], names=["Year", "Season", "Cause"])
    counts = data.groupby(["Year", "Season", "Cause"]).size().reindex(index, fill_value=0).rename("Fires").reset_index()
    counts["Share"] = counts["Fires"] / counts.groupby(["Year", "Season"])["Fires"].transform("sum")
    counts["Row"] = counts["Cause"].map(order.index)
    counts["Emoji"] = counts["Season"].map(EMOJIS)
    base = (alt.Chart(counts)
            .transform_filter("datum.Year === year_a || datum.Year === year_b")
            .transform_filter("datum.Season === season_a || datum.Season === season_b")
            .transform_calculate(Order="datum.Year === year_a ? 1 : 2")
            .transform_calculate(Middle="datum.Row + (datum.Order === 1 ? 0.36 : 0.78)"))      # height of the line inside the row
    both = (base.transform_calculate(A="datum.Season === season_a ? datum.Share : 0", B="datum.Season === season_b ? datum.Share : 0")
            .transform_aggregate(A="max(A)", B="max(B)", groupby=["Cause", "Year", "Order", "Middle"])
            .transform_calculate(label="datum.Year + ': ' + format(datum.A, '.0%') + ' -> ' + format(datum.B, '.0%')"))
    y = alt.Y("Middle:Q", axis=NO_AXIS, scale=Y_SCALE)
    x_scale = alt.Scale(domain=[0, counts["Share"].max() * 1.12], nice=False)          # the same for all the years
    x_axis = alt.Axis(tickCount=3, format=".0%", gridColor="#EEE")
    lines = both.mark_rule(strokeWidth=3).encode(
        x=alt.X("A:Q", title=None, scale=x_scale, axis=x_axis), x2="B:Q", y=y,
        color=alt.condition("datum.Order === 1", alt.value("#222"), alt.value("#B5B5B5")))
    labels = both.mark_text(fontSize=10, dy=-13, color="#333").encode(x=alt.value(SEASONS_WIDTH / 2), y=y, text="label:N")
    emojis = base.mark_text(fontSize=13).encode(
        x=alt.X("Share:Q", title=None, scale=x_scale, axis=x_axis), y=y, text="Emoji:N",
        tooltip=[alt.Tooltip("Cause:N", title="Cause"), alt.Tooltip("Year:N"), alt.Tooltip("Season:N"),
                 alt.Tooltip("Share:Q", title="Share of the season", format=".1%"),
                 alt.Tooltip("Fires:Q", title="Fires")])
    # same lines between causes as in the bars
    zeros = (alt.Chart(pd.DataFrame({"Zero": range(1, len(order) + 1)})).mark_rule(color="#BBB", strokeWidth=0.8)
             .encode(y=alt.Y("Zero:Q", axis=NO_AXIS, scale=Y_SCALE)))
    title = alt.TitleParams(alt.ExprRef("season_a + ' -> ' + season_b"), anchor="start",
                            subtitle=["% of the season's", "fires in each year"], subtitleColor="#555")
    return alt.layer(zeros, lines, labels, emojis).properties(
        width=SEASONS_WIDTH, height=ROW_HEIGHT * len(order), title=title)


def q2_chart(data):
    """data: output of prepare_q2_data."""
    # causes ordered by the time of the year when they happen; the group of other causes goes last
    order = data[data["Cause"] != OTHER].groupby("Cause")["Week"].median().sort_values().index.tolist() + [OTHER]
    years = sorted(data["Year"].unique(), reverse=True)

    def menu(name, value, options, label):
        labels = [f"{EMOJIS.get(o, '')} {o}".strip() for o in options]
        return alt.param(name=name, value=value, bind=alt.binding_select(options=options, labels=labels, name=label))

    return (alt.hconcat(calendar_panel(data, order), seasons_panel(data, order), spacing=12)
            .add_params(menu("year_a", "2012", years, "Year 1 (dark): "), menu("year_b", "2022", years, "Year 2 (light): "),
                        menu("season_a", "Winter", list(SEASONS), "Season 1: "),
                        menu("season_b", "Summer", list(SEASONS), "Season 2: "))
            .configure_view(stroke=None).configure_title(fontSize=13, anchor="start"))


# --------------------------------------------------------------------------- #
# Q3
# --------------------------------------------------------------------------- #
# Opacity: share of fires of the predominant cause. In the data it goes from ~16% to ~56%,
# so the scale only covers that range (a 0-100% scale would make all comarques look alike).
SHARE_MIN, SHARE_MAX = 0.15, 0.60
SHARE_SCALE = alt.Scale(domain=[SHARE_MIN, SHARE_MAX], range=[0.55, 1], clamp=True)
BAR_WIDTH = 330
BAR_HEIGHT = MAP_SIZE - 90
# Row filters (Vega-Lite): comarca 1 = map click, comarca 2 = dropdown ("" = none)
# With none of them selected, the total of all the comarques is shown (overview)
ALL_COMARQUES = "Catalonia"
SEL1 = ("datum['Comarca'] === (isArray(comarca_sel['Comarca']) ? comarca_sel['Comarca'][0]"
        f" : comarca2 === '' ? '{ALL_COMARQUES}' : '')")
SEL2 = "datum['Comarca'] === comarca2"
EITHER = {"or": [SEL1, SEL2]}
HAS_COMARCA2 = "comarca2 !== ''"


def prepare_q3_data(csv_path):
    """Per-fire table with only what Q3 needs (keeps 'Year' so a year filter can be applied)."""
    df = pd.read_csv(csv_path).dropna(subset=["Comarca", "Cause"])
    return df[["Year", "Cause", "Comarca", "TotalArea"]].reset_index(drop=True)


def aggregate(data, comarca_names):
    """Returns (summary per comarca, counts per comarca x cause incl. zeros, cause order)."""
    order = data["Cause"].value_counts().index.tolist()          # most to least frequent overall

    # The overview is one more "comarca" that contains all the fires
    data = pd.concat([data, data.assign(**{"Comarca": ALL_COMARQUES})])
    comarca_names = comarca_names + [ALL_COMARQUES]

    counts = data.groupby(["Comarca", "Cause"]).size().rename("Fires")
    grid = pd.MultiIndex.from_product([comarca_names, order], names=["Comarca", "Cause"])
    counts = counts.reindex(grid, fill_value=0).reset_index()

    totals = data.groupby("Comarca").agg(Total=("Cause", "size"),
                                             TotalArea=("TotalArea", "sum"))
    top = counts.loc[counts.groupby("Comarca")["Fires"].idxmax()].set_index("Comarca")

    summary = (pd.DataFrame(index=pd.Index(comarca_names, name="Comarca"))
               .join(totals).fillna({"Total": 0, "TotalArea": 0}))
    has_fires = summary["Total"] > 0
    summary["Cause"] = top["Cause"].where(has_fires)
    summary["Share"] = (top["Fires"] / summary["Total"]).where(has_fires)
    summary["Total"] = summary["Total"].astype(int)
    summary["TotalArea"] = summary["TotalArea"].round(1)

    # Texts for headers and tooltips are built here as strings, so comarques without
    # fires never show null/undefined.
    summary["Stats"] = summary.apply(
        lambda r: (f"{r.Total:,} fire{'s' if r.Total != 1 else ''} · {r.TotalArea:,.0f} ha"
                   if r.Total else "no fires"), axis=1)
    summary["CauseTxt"] = summary["Cause"].fillna("No fires")
    summary["ShareOp"] = summary["Share"].fillna(SHARE_MAX)       # no fires -> full opacity of grey
    summary["ShareTxt"] = summary["Share"].map(lambda v: "-" if pd.isna(v) else f"{v:.0%}")
    # For the tooltip of the bars: burned area of each cause, and its % of the fires and of the area of the comarca
    area = data.groupby(["Comarca", "Cause"])["TotalArea"].sum()
    counts["Area"] = area.reindex(grid, fill_value=0).to_numpy()
    for share, column in [("Share", "Fires"), ("AreaShare", "Area")]:
        comarca_total = counts.groupby("Comarca")[column].transform("sum")
        counts[share] = (counts[column] / comarca_total).fillna(0)       # 0 if the comarca has no fires
    return summary.reset_index(), counts, order


COMARCA_TOOLTIP = [alt.Tooltip("Comarca:N", title="Comarca"),
                   alt.Tooltip("CauseTxt:N", title="Predominant cause"),
                   alt.Tooltip("ShareTxt:N", title="Share of its fires"),
                   alt.Tooltip("Total:Q", title="Total fires", format=","),
                   alt.Tooltip("TotalArea:Q", title="Burned area (ha)", format=",.0f")]


def comarques_with_data(summary, features):
    """Map of the comarques joined with their summary."""
    return alt.Chart(alt.Data(values=features)).transform_lookup(
        lookup="properties.comarca",
        from_=alt.LookupData(summary, key="Comarca",
                             fields=["Comarca", "CauseTxt", "ShareOp", "ShareTxt", "Total", "TotalArea"]))


def strength_legend():
    """Colour strength of the map: continuous strip from faint to strong."""
    gradient = alt.Gradient(
        gradient="linear", x1=0, x2=1, y1=0, y2=0,
        stops=[alt.GradientStop(color="rgba(68,68,68,0.55)", offset=0),
               alt.GradientStop(color="rgba(68,68,68,1)", offset=1)],
    )
    return (
        alt.Chart(pd.DataFrame({"lo": [SHARE_MIN], "hi": [SHARE_MAX]}))
        .mark_rect(color=gradient)
        .encode(
            x=alt.X("lo:Q", title=["Share of fires due to the predominant cause"],
                    scale=alt.Scale(domain=[SHARE_MIN, SHARE_MAX], nice=False),
                    axis=alt.Axis(values=[0.2, 0.3, 0.4, 0.5, 0.6], format=".0%", grid=False,
                                  labelFontSize=10, titleFontSize=11, titleFontWeight="normal")),
            x2="hi:Q",
        )
    )


def bar_panel(counts, order):
    """Fires per cause: comarca 1 to the right (+), comarca 2 to the left (-), same axis."""
    base = alt.Chart(counts.assign(Neg=-counts["Fires"]))
    y = alt.Y("Cause:N", sort=order, title=None,
              axis=alt.Axis(labelLimit=230, labelFontSize=11, orient="left", ticks=False,
                            domain=False, labelPadding=6))
    color = alt.Color("Cause:N", scale=cause_scale(CAUSE_COLORS), legend=None)
    x_axis = alt.Axis(title="Number of fires", grid=True, tickCount=6, labelFontSize=10,
                      labelExpr="datum.value % 1 === 0 ? format(abs(datum.value), ',d') : ''")
    tooltip = [alt.Tooltip("Comarca:N", title="Comarca"),
               alt.Tooltip("Cause:N", title="Cause"),
               alt.Tooltip("Fires:Q", title="Fires", format=","),
               alt.Tooltip("Share:Q", title="Share of its fires", format=".1%"),
               alt.Tooltip("Area:Q", title="Burned area (ha)", format=",.1f"),
               alt.Tooltip("AreaShare:Q", title="Share of its burned area", format=".1%")]

    # Invisible points that fix the x domain. With a comarca 2 the domain is made symmetric
    # (+max and -max of both comarques), so the two sides are directly comparable.
    def domain(field, *filters):
        chart = base
        for f in filters:
            chart = chart.transform_filter(f)
        return (chart.transform_calculate(Edge=f"datum.{field} * 1.12")      # room for the numbers
                .mark_point(opacity=0).encode(y=y, x="Edge:Q"))

    domains = [domain("Fires", SEL1), domain("Neg", SEL2),
               domain("Fires", HAS_COMARCA2, EITHER), domain("Neg", HAS_COMARCA2, EITHER)]
    # line at 0 that separates the two comarques, drawn on top of the bars
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#111", strokeWidth=2).encode(x="x:Q")

    sides = [(SEL1, "Fires", "left", 3), (SEL2, "Neg", "right", -3)]   # (filter, x field, label align, dx)
    bars = [base.transform_filter(flt).mark_bar()
            .encode(y=y, x=alt.X(f"{field}:Q", axis=x_axis), color=color, tooltip=tooltip)
            for flt, field, _, _ in sides]
    labels = [base.transform_filter(flt).mark_text(align=align, dx=dx, fontSize=10)
              .encode(y=y, x=f"{field}:Q", text=alt.Text("Fires:Q", format=","))
              for flt, field, align, dx in sides]

    return alt.layer(*domains, *bars, zero, *labels).properties(width=BAR_WIDTH, height=BAR_HEIGHT)


def header_panel(summary):
    """Name + totals of the selected comarques (1 right-aligned, 2 left-aligned)."""
    head = alt.Chart(summary)

    def texts(flt, align, x):
        kw = dict(align=align, baseline="top", x=x)
        return [head.transform_filter(flt).mark_text(fontSize=14, fontWeight="bold", y=0, **kw)
                .encode(text="Comarca:N"),
                head.transform_filter(flt).mark_text(fontSize=11, color="#555", y=20, **kw)
                .encode(text="Stats:N")]

    return alt.layer(*texts(SEL1, "right", BAR_WIDTH), *texts(SEL2, "left", 0)
                     ).properties(width=BAR_WIDTH, height=40)


# --------------------------------------------------------------------------- #
# Q4
# --------------------------------------------------------------------------- #
LON_RANGE = (0.10, 3.40)    # Catalonia bounding box (used to drop wrong coordinates)
LAT_RANGE = (40.45, 42.95)


def to_lonlat(df):
    """Longitude/latitude columns: 'Lon'/'Lat' if present, else CoordX/CoordY converted"""
    if {"Lon", "Lat"}.issubset(df.columns):
        return pd.to_numeric(df["Lon"], errors="coerce"), pd.to_numeric(df["Lat"], errors="coerce")

    from pyproj import Transformer

    x = pd.to_numeric(df["CoordX"], errors="coerce")
    y = pd.to_numeric(df["CoordY"], errors="coerce")
    ok = x.notna() & y.notna()
    lon = pd.Series(np.nan, index=df.index)
    lat = pd.Series(np.nan, index=df.index)
    lon[ok], lat[ok] = Transformer.from_crs(25831, 4326, always_xy=True).transform(x[ok].values, y[ok].values)
    return lon, lat


def in_catalonia(lon, lat, km=0.5):
    """False for the points in the sea or in the neighbouring regions: their coordinates are wrong in the source.

    `km` of margin, because the borders are simplified and there are real fires right on the coast."""
    to_km = dict(xfact=83, yfact=111, origin=(0, 0))        # km per degree of longitude/latitude here
    catalonia = union_all([shape(f["geometry"]) for f in read_comarques(COMARQUES_FILE)])
    catalonia = scale(catalonia, **to_km).buffer(km)
    return contains_xy(catalonia, lon * 83, lat * 111)


def prepare_q4_data(csv_path):
    """Read the fires file and return only what Q4 needs, with clean lon/lat."""
    df = pd.read_csv(csv_path)
    df["lon"], df["lat"] = to_lonlat(df)

    df = df.dropna(subset=["lon", "lat", "Cause"])
    df = df[df["lon"].between(*LON_RANGE) & df["lat"].between(*LAT_RANGE)]
    df = df[in_catalonia(df["lon"], df["lat"])]

    out = df[["Year", "lon", "lat", "Cause", "Municipality", "Comarca", "TotalArea"]].copy()
    out[["lon", "lat"]] = out[["lon", "lat"]].round(4)
    return out.reset_index(drop=True)


YEARS_PER_BAR = 3
FIRES_PER_DOT = 10          # for all Catalonia; for a single comarca, 1 dot = 1 fire
CAUSE_PICKED = "isArray(causa_sel['Cause'])"
IS_PICKED = f"({CAUSE_PICKED} && datum['Cause'] === causa_sel['Cause'][0])"


def cause_selection():
    """Click = select a cause, double-click = back to all of them."""
    return alt.selection_point(name="causa_sel", fields=["Cause"], on="click", clear="dblclick", toggle=False)


def coords_note(width):
    """Message on the map when 'No Data' is selected, because those fires cannot be drawn."""
    text = pd.DataFrame({"text": ["The 2023-2024 fires have no cause or coordinates in the source data"]})
    return (alt.Chart(text).transform_filter(f"{CAUSE_PICKED} && causa_sel['Cause'][0] === 'No Data'")
            .mark_text(fontSize=12, fontWeight="bold")
            .encode(text="text:N", x=alt.value(width / 2), y=alt.value(8)))


def dots_data(fires):
    """Number of fires per comarca, 3-year period and cause (plus the total of Catalonia)."""
    start = fires["Year"] - (fires["Year"] - 1998) % YEARS_PER_BAR
    data = fires.assign(Period=start.astype(str) + "-" + (start + YEARS_PER_BAR - 1).astype(str))
    data = pd.concat([data, data.assign(**{"Comarca": ALL_COMARQUES})])
    counts = data.groupby(["Comarca", "Period", "Cause"]).size().rename("Fires").reset_index()
    order = fires["Cause"].value_counts().index.tolist()
    return counts.assign(Rank=counts["Cause"].map(order.index))       # most frequent cause at the bottom


def dots_panel(counts, causa_sel, width, dots_per_row, comarca=f"'{ALL_COMARQUES}'"):
    """One bar per 3 years made of aligned dots, stacked by cause. Clicking a dot selects its cause.

    comarca: Vega expression with the comarca to show. 1 dot = FIRES_PER_DOT fires in Catalonia, 1 in a comarca."""
    periods = sorted(counts["Period"].unique())
    fires_per_dot = f"({comarca} === '{ALL_COMARQUES}' ? {FIRES_PER_DOT} : 1)"
    dot_size = width / len(periods) * 0.9 / dots_per_row
    rows = counts[counts["Comarca"] == ALL_COMARQUES].groupby("Period")["Fires"].sum().max() / FIRES_PER_DOT / dots_per_row

    x = alt.X("Period:N", title=None, scale=alt.Scale(domain=periods, paddingInner=0.1, paddingOuter=0.05),
              axis=alt.Axis(labelAngle=0, ticks=False,
                            labelExpr="datum.label + (datum.label === '2022-2024' ? ' **' : '')"))
    y = alt.Y("row:Q", axis=None, scale=alt.Scale(domain=[-0.6, rows + 3], nice=False))
    shown = alt.Chart(counts).transform_filter(f"datum['Comarca'] === {comarca}")

    dots = (
        shown
        # the selected cause goes to the bottom, so its bars can be compared
        .transform_calculate(Place=f"{IS_PICKED} ? -1 : datum.Rank")
        .transform_stack(stack="Fires", groupby=["Period"], sort=[alt.SortField("Place")], as_=["from", "to"])
        # one row per dot: its number, then its column and row in the grid
        .transform_calculate(dot=f"sequence(round(datum.from / {fires_per_dot}), round(datum.to / {fires_per_dot}))")
        .transform_flatten(["dot"])
        .transform_calculate(col=f"datum.dot % {dots_per_row}", row=f"floor(datum.dot / {dots_per_row})")
        .mark_circle(size=(dot_size * 0.88) ** 2, stroke="transparent", strokeWidth=2, cursor="pointer")
        .encode(
            x=x, y=y,
            xOffset=alt.XOffset("col:O", scale=alt.Scale(domain=list(range(dots_per_row)))),
            color=alt.Color("Cause:N", scale=cause_scale(list(CAUSE_COLORS)), legend=None),
            # the causes that are not selected keep a bit of their colour
            opacity=alt.condition(f"!{CAUSE_PICKED} || {IS_PICKED}", alt.value(1), alt.value(0.25)),
            tooltip=[alt.Tooltip("Period:N", title="Years"), alt.Tooltip("Cause:N", title="Cause"),
                     alt.Tooltip("Fires:Q", title="Fires", format=",")])
        .add_params(causa_sel)
    )
    totals = (
        shown
        .transform_calculate(FiresPicked=f"{IS_PICKED} ? datum.Fires : 0")
        .transform_aggregate(Total="sum(Fires)", Picked="sum(FiresPicked)", groupby=["Period"])
        .transform_calculate(row=f"ceil(datum.Total / {fires_per_dot} / {dots_per_row})",
                             label=f"({CAUSE_PICKED} ? format(datum.Picked, ',') + ' of ' : '') + format(datum.Total, ',')"
                                   f" + ({CAUSE_PICKED} ? '' : ' fires')")
        .mark_text(fontSize=11, fontWeight="bold", baseline="bottom")
        .encode(x=x, y=y, text="label:N")
    )
    title = alt.TitleParams(
        alt.ExprRef(f"'Fires every {YEARS_PER_BAR} years in ' + {comarca} + "
                    f"({CAUSE_PICKED} ? ': ' + causa_sel['Cause'][0] : '') + "
                    f"' (1 dot = ' + ({fires_per_dot} === 1 ? '1 fire)' : '{FIRES_PER_DOT} fires)')"),
        subtitle="Click a dot to select its cause, double-click to see all of them", subtitleColor="#555")
    return (dots + totals).properties(width=width, height=(rows + 3.6) * dot_size, title=title)


def notes(data, fires):
    """Notes below the chart, with the numbers calculated from the data."""
    no_coords = fires["CoordX"].isna()
    recent = (no_coords & (fires["Year"] >= 2023)).sum()
    hidden = len(fires) - len(data)
    no_cause = (fires["Cause"] == "No Data").sum()
    return [f"* {no_coords.sum():,} Of the selected fires are not on the map since we don't have coordinate data: {recent:,} of them are from 2023-2024",
            f"   and {hidden - no_coords.sum():,} were removed because their coordinates are wrong (in the sea or outside Catalonia).",
            f"** The source gives no cause data for the {no_cause:,} fires of 2023 and 2024 (\"No Data\")"]


def fire_points(data):
    """One point per fire, in the colour of its cause. Larger when a cause is selected."""
    return alt.Chart(data).mark_circle().encode(
        longitude="lon:Q", latitude="lat:Q",
        color=alt.Color("Cause:N", scale=cause_scale(list(CAUSE_COLORS)), legend=None),
        size=alt.condition(CAUSE_PICKED, alt.value(22), alt.value(7)),
        tooltip=[alt.Tooltip("Municipality:N", title="Municipality"),
                 alt.Tooltip("Comarca:N", title="Comarca"),
                 alt.Tooltip("Year:O", title="Year"),
                 alt.Tooltip("Cause:N", title="Cause"),
                 alt.Tooltip("TotalArea:Q", title="Burned area (ha)", format=",.2f")])


# --------------------------------------------------------------------------- #
# Q3 + Q4 together
# --------------------------------------------------------------------------- #
BIG_MAP = 520               # px, larger map than in the separate charts
BIG_PROJECTION = {**PROJECTION, "scale": 9000 * BIG_MAP / 520, "translate": [BIG_MAP / 2] * 2}
# Comarca shown in the dots and in the points of the map: the clicked one, else all Catalonia.
# The one in the dropdown is only for the bars (and its dashed outline on the map).
SHOWN = ("(isArray(comarca_sel['Comarca']) ? comarca_sel['Comarca'][0]"
         f" : '{ALL_COMARQUES}')")


def joined_map(summary, data, comarca_sel): #together for cross interaction
    """Q3 map. When a cause is selected it turns grey and shows the fires of that cause (Q4)."""
    areas = comarques_with_data(summary, read_comarques(COMARQUES_FILE))
    choropleth = areas.mark_geoshape(stroke="white", strokeWidth=0.8).encode(
        color=alt.condition(CAUSE_PICKED, alt.value("#E6E6E3"),
                            alt.Color("CauseTxt:N", scale=cause_scale(list(CAUSE_COLORS)), legend=None)),
        fillOpacity=alt.condition(CAUSE_PICKED, alt.value(1),
                                  alt.FillOpacity("ShareOp:Q", scale=SHARE_SCALE, legend=None)),
        tooltip=COMARCA_TOOLTIP).add_params(comarca_sel)

    
    # the fires outside the clicked comarca are faded
    points = (fire_points(data).transform_filter({"param": "causa_sel", "empty": False})
              .encode(opacity=alt.condition(
                  f"{SHOWN} === '{ALL_COMARQUES}' || datum['Comarca'] === {SHOWN}",
                  alt.value(0.75), alt.value(0.12)))) #magic numbers
    
    outline_1 = areas.transform_filter(SEL1).mark_geoshape(fill=None, stroke="#111", strokeWidth=2.6)
    outline_2 = areas.transform_filter(SEL2).mark_geoshape(fill=None, stroke="#111", strokeWidth=2.6, strokeDash=[6, 3])

    title = alt.TitleParams(alt.ExprRef(f"{CAUSE_PICKED} ? 'Where did the fires start? ' + causa_sel['Cause'][0] + ' *'"
                                        " : 'Predominant cause of fires per comarca'"))
    big_map = ((choropleth + points + outline_1 + outline_2).project(**BIG_PROJECTION) + coords_note(BIG_MAP))


    return alt.vconcat(big_map.properties(width=BIG_MAP, height=BIG_MAP, title=title), strength_legend(),
                       spacing=6, center=False)


def joined_bars(counts, order, causa_sel):
    """Q3 bars over clickable rows: a click anywhere in a row selects that cause."""
    rows = alt.Chart(pd.DataFrame({"Cause": order})).mark_bar(color="#DDDDDD", cursor="pointer", tooltip=None).encode(
        y=alt.Y("Cause:N", sort=order), x=alt.value(0), x2=alt.value(BAR_WIDTH),
        opacity=alt.condition(causa_sel, alt.value(1), alt.value(0), empty=False)).add_params(causa_sel)

    
    return (rows + bar_panel(counts, order)).properties(width=BAR_WIDTH, height=BIG_MAP - 60)


def q3_q4_chart(data, points, fires):
    """data: output of prepare_q3_data, points: output of prepare_q4_data, fires: the full clean table."""
    names = sorted(f["properties"]["comarca"] for f in read_comarques(COMARQUES_FILE))
    summary, counts, order = aggregate(data, names)

    causa_sel = cause_selection()
    comarca_sel = alt.selection_point(name="comarca_sel", fields=["Comarca"], on="click", clear="dblclick",
                                      toggle=False, empty=False)
    comarca2 = alt.param(name="comarca2", value="", bind=alt.binding_select(
        options=[""] + names, labels=["(none)"] + names, name="Select comarca to compare:  "))
    

    bars = alt.vconcat(header_panel(summary), joined_bars(counts, order, causa_sel), spacing=4).properties(
        title=alt.TitleParams("Fires per cause", anchor="start", subtitleColor="#555",
                              subtitle=["Click a comarca on the map, and use the dropdown to compare it with another",
                                        "Click a cause to see its fires on the map",
                                        "Double-click on the map or on the bars to go back"]))
    top = alt.hconcat(joined_map(summary, points, comarca_sel), bars, spacing=20)
    dots = dots_panel(dots_data(fires), causa_sel, width=BIG_MAP + 520, dots_per_row=14, comarca=SHOWN)


    return (alt.vconcat(top, dots, spacing=15)
            .add_params(comarca2)
            .properties(title=alt.TitleParams(notes(points, fires), orient="bottom", anchor="start", offset=12,
                                              fontSize=11, fontWeight="normal", color="#555"))
            .configure_view(stroke=None)
            .configure_title(fontSize=14, anchor="start"))


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
CLEAN_CSV = "Incendis_final.csv"


# How to create each chart. If not it's a grey placeholder
CHARTS = {
    "q2": lambda: q2_chart(prepare_q2_data(CLEAN_CSV)),
    "q3_q4": lambda: q3_q4_chart(prepare_q3_data(CLEAN_CSV), prepare_q4_data(CLEAN_CSV),
                                 pd.read_csv(CLEAN_CSV, dtype={"MunicipalityCode": str, "ReportNumber": str})),
}


def load_chart(name):
    """Reads charts/<name>.json, which is much faster than creating the chart.

    If the file does not exist, or app.py or the data have changed after it, the chart is created and saved."""
    path = Path(f"charts/{name}.json")
    last_change = max(Path(file).stat().st_mtime for file in (__file__, CLEAN_CSV))
    if not path.exists() or path.stat().st_mtime < last_change:
        with st.spinner("Creating the chart, only the first time..."):
            save_chart(CHARTS[name](), name)
    return json.loads(path.read_text(encoding="utf-8"))


def show_chart(name, title, height):
    """Shows a chart, or a grey placeholder of that height if it is still pending."""
    st.markdown(f"**{title}**")
    if name in CHARTS:
        st.vega_lite_chart(load_chart(name), width="content", theme=None, key=name)
    else: #gray rectangle
        st.html(f"""<div style="height:{height}px; display:flex; align-items:center;
                    justify-content:center; background:#F4F4F2; border:1px dashed #BDBDBD;
                    border-radius:6px; color:#777;">{name.upper()} - pending</div>""")


st.set_page_config(page_title="Forest fires in Catalonia", layout="wide")
st.html("""<style>
    .block-container {padding: 1.2rem 1.5rem 0;}                
    [data-testid="stHeader"] {background: transparent;}         
    /* Q3-Q4: the menu to compare comarques goes above the map, not below the chart */
    :has(> .vega-bindings select[name="comarca2"]) {position: relative;}
    .vega-bindings:has(select[name="comarca2"]) {position: absolute; top: 0; left: 0; margin: 0;}
    /* Q2: its menus go above the chart */
    :has(> .vega-bindings select[name="year_a"]) {display: flex; flex-direction: column;}
    .vega-bindings:has(select[name="year_a"]) {order: -1; display: grid; grid-template-columns: auto auto;
        justify-content: start; gap: 0 16px; margin: 0 0 10px;}
</style>""")

st.markdown("### Forest fires in Catalonia, 1998-2024")
st.caption("Marc Pascual Ribera and Arnau Vila Bartoló")

# Top: when the fires happen (periods and weather)
left, right = st.columns(2)
with left:
    show_chart("q1", "Q1. Fires and burned area in three periods", height=260)
with right:
    show_chart("q5", "Q5. Fires, temperature and precipitation", height=260)

# Below: why and where. Q3 and Q4 are one connected chart, and Q2 uses the full height next to it
left, right = st.columns([1062, 540])
with left:
    show_chart("q3_q4", "Q3 and Q4. Causes of fires in each comarca, and where they start", height=930)
with right:
    show_chart("q2", "Q2. Causes throughout the year", height=960)

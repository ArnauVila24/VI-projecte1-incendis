"""
Forest Fires & Climate in Catalonia (1998–2024) — Unified Project 2 Exploratory Application
Information Visualization (UPC)
Authors: Marc Pascual Ribera and Arnau Vila Bartoló

Run from any directory:
    streamlit run MarcPascual_ArnauVila_app.py
"""
import datetime as dt
import json
import math
import os
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

st.set_page_config(
    page_title="Forest Fires & Climate in Catalonia (1998–2024)",
    layout="wide",
    initial_sidebar_state="collapsed",
)

alt.data_transformers.disable_max_rows()

# --------------------------------------------------------------------------- #
# PALETTES & SHARED CONSTANTS (Consistent across Q1, Q2, Q3, Q4, Q5)
# --------------------------------------------------------------------------- #
TEXT_PRIMARY = "#1C1917"
TEXT_SECONDARY = "#57534E"
TEXT_MUTED = "#78716C"

# Q1 & Q5: 5-Class Fire Magnitude Palette (Colorblind-safe Luminance Ramp)
SIZE_DOMAIN = ["<1 ha", "1–10 ha", "10–100 ha", "100–500 ha", ">500 ha"]
SIZE_RANGE = ["#EFC794", "#E58E49", "#D14D28", "#8C1D3A", "#28112B"]
SIZE_SCALE = alt.Scale(domain=SIZE_DOMAIN, range=SIZE_RANGE)

# Q1 Forest vs Non-Forest (Colorblind-safe Teal vs Okabe-Ito Amber)
COVER_SCALE = alt.Scale(domain=["Forest", "Non-Forest", "No data"], range=["#1B6B63", "#E69F00", "#E2E8F0"])
FIRES_WHEEL_RANGE = ["#FEFCE8", "#FDE68A", "#F59E0B", "#B45309", "#78350F"]
AREA_WHEEL_RANGE = ["#FAF5EE", "#F6C68E", "#E58E49", "#D14D28", "#8C1D3A", "#28112B"]
WARM_HEAT_RANGE = ["#F8F7F4", "#FDE68A", "#F59E0B", "#EA580C", "#9A1C1C"]

# Q2, Q3, Q4: Shared 17-cause palette (English labels). Dark red + light green: also different for
# colour-blind people, thanks to the brightness.
CAUSE_COLORS = {
    "Intentional":                    "#A50F15",
    "Agricultural & livestock burns": "#8FD175",
    "Unknown":                        "#7F7F7F",
    "Lightning":                      "#0072B2",
    "Other unintentional causes":     "#F28E2B",
    "Power lines":                    "#F2D600",
    "Smokers":                        "#7B3FA0",
    "Machinery & vehicles":           "#8C510A",
    "Campfires & barbecues":          "#E377C2",
    "Other accidental burns":         "#17BECF",
    "Cleaning burns":                 "#808000",
    "Garbage burning":                "#1F2A6E",
    "Rekindled":                      "#D2B48C",
    "Tools":                          "#00695C",
    "Landfill escape":                "#000000",
    "Military activities":            "#CDB4F0",
    "No Data":                        "#AEBFD6",
}

MONTHS_ORDER = list(range(1, 13))
MONTH_SHORT = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
               7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
MONTH_LONG = {1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
              7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"}
SEASONS_METEO = ["Winter", "Spring", "Summer", "Autumn"]
SEASON_MONTHS = {"Winter": [12, 1, 2], "Spring": [3, 4, 5], "Summer": [6, 7, 8], "Autumn": [9, 10, 11]}
EMOJIS = {"Winter": "❄️", "Spring": "🌸", "Summer": "☀️", "Autumn": "🍂"}

TRIENNIA_DEFS = [
    ("1998–2000", 1998, 2000), ("2001–2003", 2001, 2003), ("2004–2006", 2004, 2006),
    ("2007–2009", 2007, 2009), ("2010–2012", 2010, 2012), ("2013–2015", 2013, 2015),
    ("2016–2018", 2016, 2018), ("2019–2021", 2019, 2021), ("2022–2024", 2022, 2024),
]
TRIENNIA_LABELS = [t[0] for t in TRIENNIA_DEFS]

CAUSE_SHORT_MAP = {
    "Intentional (Arson)": "Arson",
    "Negligence & Leisure": "Negligence",
    "Agricultural & Clearing Burns": "Agri. Burns",
    "Infrastructure & Machinery": "Machinery",
    "Natural (Lightning)": "Lightning",
    "Rekindled": "Rekindled",
    "Unknown": "Unknown",
    "Not reported (2023–24)": "No Data 23–24",
}
CAUSE_ORDER_BASE = ["Arson", "Negligence", "Agri. Burns", "Machinery", "Lightning", "Rekindled", "Unknown"]

TEMP_BINS = [-30, 14, 18, 22, 26, 30, 60]
TEMP_LABELS = ["<14°C", "14–18°C", "18–22°C", "22–26°C", "26–30°C", ">30°C"]
RAIN60_BINS = [-1, 35, 65, 100, 150, 9999]
RAIN60_LABELS = ["0–35", "35–65", "65–100", "100–150", ">150"]

COMARQUES_FILE = "data_raw/divisions-administratives-v2r2-comarques-500000-20260120.json"
CLEAN_CSV = "Incendis_final.csv"
DAILY_CSV = "climate_fires_daily.csv"

# --------------------------------------------------------------------------- #
# HIGH-CONTRAST LIGHT CSS (Borderless Shared Canvas + Compact Controls & KPIs)
# --------------------------------------------------------------------------- #
st.markdown(
    f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            background-color: #FFFFFF !important;
            color: {TEXT_PRIMARY} !important;
        }}
        .block-container {{ padding: 0.55rem 1.25rem 0.8rem 1.25rem !important; max-width: 1680px; }}
        header[data-testid="stHeader"], [data-testid="stToolbar"] {{ display: none !important; }}
        div[data-testid="stVerticalBlock"] {{ gap: 0.22rem !important; }}

        /* High-contrast text even if OS/browser is in Dark Mode */
        .stApp p, .stApp span, .stApp label, .stApp li,
        [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
        [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
        div[role="radiogroup"] label p, div[role="radiogroup"] label span,
        [data-testid="stCheckbox"] label p, [data-testid="stToggle"] label p,
        [data-testid="stTickBarMin"], [data-testid="stTickBarMax"],
        [data-testid="stSlider"] div {{
            color: {TEXT_PRIMARY} !important;
        }}
        [data-testid="stWidgetLabel"] {{ min-height: 0 !important; margin-bottom: 0.05rem !important; }}
        [data-testid="stWidgetLabel"] p {{ font-size: 0.68rem !important; font-weight: 600 !important; color: {TEXT_SECONDARY} !important; }}
        div[role="radiogroup"] {{ gap: 0.35rem !important; }}
        div[role="radiogroup"] label p {{ font-size: 0.76rem !important; }}

        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        div[data-baseweb="input"] input {{
            background-color: #FFFFFF !important;
            color: {TEXT_PRIMARY} !important;
            border-color: #D6D3D1 !important;
            min-height: 30px !important;
            font-size: 0.78rem !important;
        }}
        div[data-baseweb="select"] span, div[data-baseweb="select"] svg {{
            color: {TEXT_PRIMARY} !important;
            fill: {TEXT_PRIMARY} !important;
        }}
        div[data-baseweb="popover"], ul[role="listbox"], ul[role="listbox"] li,
        [data-testid="stPopoverBody"] {{
            background-color: #FFFFFF !important;
            color: {TEXT_PRIMARY} !important;
        }}
        ul[role="listbox"] li:hover {{ background-color: #F5F5F4 !important; }}
        .stButton > button, [data-testid="stPopover"] > button {{
            background-color: #FFFFFF !important;
            color: {TEXT_PRIMARY} !important;
            border: 1px solid #E5E5E0 !important;
            font-weight: 600 !important;
            font-size: 0.76rem !important;
            padding: 0.15rem 0.55rem !important;
            min-height: 28px !important;
        }}
        .stButton > button:hover, [data-testid="stPopover"] > button:hover {{
            background-color: #F5F5F4 !important;
            border-color: #A8A29E !important;
        }}

        /* Compact typographic header & borderless inline KPI strip */
        .page-title {{ font-size: 1.22rem; font-weight: 800; color: {TEXT_PRIMARY}; line-height: 1.15; margin: 0; }}
        .page-authors {{ font-size: 0.76rem; color: {TEXT_MUTED}; margin-top: 0.05rem; }}
        .kpi-strip {{
            display: flex; align-items: center; justify-content: flex-end; gap: 0.85rem;
            padding: 0.12rem 0;
        }}
        .kpi-item {{
            padding-left: 0.85rem; border-left: 1px solid #E7E5E4; line-height: 1.15;
        }}
        .kpi-item:first-child {{ border-left: none; padding-left: 0; }}
        .kpi-lbl {{ font-size: 0.56rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: {TEXT_MUTED}; }}
        .kpi-num {{ font-size: 0.86rem; font-weight: 800; color: {TEXT_PRIMARY}; font-variant-numeric: tabular-nums; }}

        .sec-hdr {{ font-size: 0.90rem; font-weight: 700; color: {TEXT_PRIMARY}; margin: 0.1rem 0 0.08rem 0; }}
        /* Streamlit's default -1rem bottom margin would pull the next element over these titles */
        [data-testid="stMarkdownContainer"]:has(> .sec-hdr), [data-testid="stMarkdownContainer"]:has(> .page-title) {{ margin-bottom: 0 !important; }}
        .blk-tag {{ font-size: 0.66rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: {TEXT_MUTED}; white-space: nowrap; }}
        .row-sep {{ border: none; border-top: 1px solid #ECEAE4; margin: 0.35rem 0 0.35rem 0; }}

        /* Position Vega-Lite native bindings above Q3+Q4 and Q2 charts */
        :has(> .vega-bindings select[name="comarca2"]) {{ position: relative; padding-top: 2.4rem !important; }}
        .vega-bindings:has(select[name="comarca2"]) {{ position: absolute; top: 0; left: 0; margin: 0; font-size: 0.78rem; }}
        :has(> .vega-bindings select[name="year_a"]) {{ display: flex; flex-direction: column; }}
        .vega-bindings:has(select[name="year_a"]) {{
            order: -1; display: grid; grid-template-columns: auto auto;
            justify-content: start; gap: 2px 14px; margin: 0 0 8px; font-size: 0.78rem;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------- #
# DATA LOADING & PURE-PYTHON GEOMETRY HELPERS (Zero shapely/pyproj needed!)
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def load_all_data():
    fires = pd.read_csv(CLEAN_CSV, dtype={"MunicipalityCode": str, "ReportNumber": str, "CauseCode": str})
    fires["date_dt"] = pd.to_datetime(fires["date"])
    fires["cause_short"] = fires["cause_group"].map(lambda c: CAUSE_SHORT_MAP.get(c, str(c)))

    daily = pd.read_csv(DAILY_CSV)
    daily["date_dt"] = pd.to_datetime(daily["date"])

    climate_quartiles = {
        "tmax_p75": round(float(daily["tmax_c"].quantile(0.75)), 1),
        "ppt60_p25": round(float(daily["ppt_60d_mm"].quantile(0.25)), 1),
    }
    loocv = json.load(open("interpolation_loocv.json", encoding="utf-8")) if os.path.exists("interpolation_loocv.json") else None
    return fires, daily, climate_quartiles, loocv


@st.cache_data(show_spinner=False)
def read_comarques(path=COMARQUES_FILE):
    """Load 43-comarques GeoJSON with sub-pixel quantization & clockwise exterior rings for D3/Vega."""
    with open(path, encoding="utf-8") as f:
        features = json.load(f)["features"]

    def _simp_ring(ring, nd=3):
        out_pts = []
        for x, y in ring:
            pt = [round(float(x), nd), round(float(y), nd)]
            if not out_pts or pt != out_pts[-1]:
                out_pts.append(pt)
        if len(out_pts) >= 2 and out_pts[0] != out_pts[-1]:
            out_pts.append(out_pts[0])
        return out_pts

    def _signed_area(ring):
        pts = np.asarray(ring, dtype=float)
        return 0.5 * float(np.sum(pts[:-1, 0] * pts[1:, 1] - pts[1:, 0] * pts[:-1, 1]))

    def _orient_poly(rings):
        out_rings = []
        for idx, r in enumerate(rings):
            sr = _simp_ring(r, 3)
            if len(sr) < 4:
                if idx == 0:
                    sr = _simp_ring(r, 4)
                else:
                    continue
            if len(sr) < 4:
                continue
            sa = _signed_area(sr)
            # D3/Vega requires clockwise exterior (sa < 0) and counter-clockwise holes (sa > 0)
            if (idx == 0 and sa > 0) or (idx > 0 and sa < 0):
                sr = sr[::-1]
            out_rings.append(sr)
        return out_rings

    out = []
    for ft in features:
        geom = ft["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        mp_coords = [orings for poly in polys if (orings := _orient_poly(poly))]
        out.append({
            "type": "Feature",
            "properties": {"comarca": ft["properties"].get("NOMCOMAR", "")},
            "geometry": {"type": "MultiPolygon", "coordinates": mp_coords},
        })
    return out


def render_altair(chart, key=None):
    st.vega_lite_chart(chart.to_dict(validate=False), width="content", theme=None, key=key)


# --------------------------------------------------------------------------- #
# Q1 — COMPACT SIDE-BY-SIDE MULTI-PERIOD BARS/DONUTS/DOTS + SUBPERIOD RINGS
# --------------------------------------------------------------------------- #
def _nice_grid_ticks(max_val, target_n=3):
    if max_val <= 0:
        return [0, 10]
    raw_step = max_val / target_n
    mag = 10 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    step = (1 if norm <= 1.2 else (2 if norm <= 2.5 else (5 if norm <= 6.0 else 10))) * mag
    ticks, v = [], 0
    while v <= max_val * 1.15 + 1e-9:
        ticks.append(int(round(v)) if step >= 1 else round(v, 2))
        v += step
    return ticks


def _pick_dot_scale(max_non_gif):
    for s in (5, 10, 20, 25, 50, 100, 150):
        if max_non_gif / s <= 95:
            return s
    return 150


def allowed_wheel_grans(mode, sub_mode, specs):
    if mode in ("Overview (9 Triennia)", "Triennia", "Years"):
        return ["Months", "Seasons"]
    if mode == "Seasons":
        return ["Months"]
    if mode == "Months":
        return ["Triennia"] if sub_mode == "3 different months" else ["Vegueries"]
    all_single_m = all(sp.get("meta", {}).get("single_month", False) for sp in specs)
    if all_single_m:
        return ["Vegueries"]
    max_d = max((sp.get("days", 365) for sp in specs), default=365)
    return ["Months"] if max_d <= 120 else ["Months", "Seasons"]


def build_q1_chart(
    fires_df, top_specs, ring_specs,
    sub_gran="Months", season_months_only=None,
    normalize_per_year=False, width_total=755,
):
    df = fires_df
    veg_short_map = {
        "Alt Pirineu i Aran": "Alt Pirineu", "Àmbit Metropolità": "Metropolità", "Metropolità": "Metropolità",
        "Camp de Tarragona": "Tarragona", "Catalunya Central": "Cat. Central", "Comarques Centrals": "Cat. Central",
        "Comarques Gironines": "Girona", "Penedès": "Penedès", "Ponent": "Ponent", "Terres de l'Ebre": "Terres Ebre",
    }
    veg_series = df["vegueria"].map(lambda v: veg_short_map.get(v, str(v))).fillna("Other")
    veg_labels = sorted(veg_series.unique().tolist())
    tri_short_labels = [f"'{t[1]%100:02d}–{t[2]%100:02d}" for t in TRIENNIA_DEFS]

    n_p = len(top_specs)
    is_overview = n_p >= 6
    show_nums = (2 <= n_p <= 3)
    unit_suf = "/yr" if normalize_per_year else ""

    max_non_gif = 0.0
    for p in top_specs:
        sub = df[p["mask"]]
        div = max(float(p["n_years"]), 1.0 / 365.25) if normalize_per_year else 1.0
        max_non_gif = max(max_non_gif, float((sub["burned_area_ha"] < 500).sum()) / div)
    group_size = _pick_dot_scale(max_non_gif)

    w_bar = int(width_total * 0.365)
    w_lbl = 114
    w_don = 48
    w_bol = max(210, width_total - w_bar - w_lbl - w_don - 18)
    actual_top_w = w_bar + w_lbl + w_don + w_bol + 18

    row_h = 26 if is_overview else 46
    bar_h = 18 if is_overview else 32
    total_h = n_p * row_h

    n_files, cols_gif_res = 5, 2
    start_rest = cols_gif_res + 0.85
    x_div = ((cols_gif_res - 1) + start_rest) / 2.0

    raw_totals, raw_mida, donut_rows, dot_rows = [], [], [], []
    for idx_p, p in enumerate(top_specs):
        sub = df[p["mask"]]
        div = max(float(p["n_years"]), 1.0 / 365.25) if normalize_per_year else 1.0
        pid, short_lbl = p["label"], p["short_label"]
        raw_ha, raw_f = float(sub["burned_area_ha"].sum()), int(len(sub))
        mean_ha = (raw_ha / raw_f) if raw_f > 0 else 0.0

        tot_ha, tot_f = raw_ha / div, raw_f / div
        tot_for = float(sub["forest_area_ha"].sum()) / div
        tot_nofor = float(sub["non_forest_area_ha"].sum()) / div
        n_gif = int((sub["burned_area_ha"] >= 500).sum())

        grp = sub.groupby("size_class", observed=True).agg(
            ha=("burned_area_ha", "sum"), nf=("burned_area_ha", "size")
        ).reindex(SIZE_DOMAIN, fill_value=0)

        cum = 0.0
        for cls in reversed(SIZE_DOMAIN):
            s_ha = float(grp.at[cls, "ha"]) / div
            n_f = float(grp.at[cls, "nf"]) / div
            pct = (s_ha / tot_ha) if tot_ha > 0 else 0.0
            raw_mida.append({
                "Period": pid, "short": short_lbl, "y_idx": idx_p, "SizeClass": cls,
                "ha": round(s_ha, 1), "nf": round(n_f, 1), "pct_ha": round(pct, 4),
                "x0": round(cum, 2), "x1": round(cum + s_ha, 2), "xm": round(cum + s_ha / 2.0, 2),
                "seg_ha": s_ha, "is_light": cls in ("<1 ha", "1–10 ha"),
            })
            cum += s_ha

        cov_tot = tot_for + tot_nofor
        if cov_tot <= 0:
            donut_rows.append({"Period": pid, "short": short_lbl, "Cover": "No data", "ha": 0.0, "frac": 1.0, "t0": 0.0, "t1": round(2.0 * math.pi, 5), "lbl_for": "—"})
        else:
            f_frac = tot_for / cov_tot
            t_split = f_frac * 2.0 * math.pi
            donut_rows.append({"Period": pid, "short": short_lbl, "Cover": "Forest", "ha": round(tot_for, 1), "frac": round(f_frac, 4), "t0": 0.0, "t1": round(t_split, 5), "lbl_for": f"{round(f_frac * 100)}%"})
            donut_rows.append({"Period": pid, "short": short_lbl, "Cover": "Non-Forest", "ha": round(tot_nofor, 1), "frac": round(1.0 - f_frac, 4), "t0": round(t_split, 5), "t1": round(2.0 * math.pi, 5), "lbl_for": ""})

        grans = sub[sub["burned_area_ha"] >= 500].sort_values("burned_area_ha", ascending=False)
        n_gif_total = len(grans)
        gif_scale_txt = "1 dot = 1 megafire (>500 ha)" if n_gif_total <= 10 else f"Top 10 of {n_gif_total} megafires (>500 ha)"
        for ig, (_, r) in enumerate(grans.head(10).iterrows()):
            dot_rows.append({
                "Period": pid, "SizeClass": ">500 ha",
                "col": float(ig // n_files), "y_ball": round(idx_p + ((ig % n_files) - 2.0) * 0.165, 4),
                "Detail": f"{r['municipality']} ({r['comarca']}) · {r['date']}",
                "Impact": f"{r['burned_area_ha']:,.0f} ha ({r['cause_group']})",
                "Scale": gif_scale_txt,
            })

        ir = 0
        for cls in ("100–500 ha", "10–100 ha", "1–10 ha", "<1 ha"):
            n_cls_val = float(grp.at[cls, "nf"]) / div
            if n_cls_val <= 0:
                continue
            n_dots = max(1, int(round(n_cls_val / group_size))) if cls in ("100–500 ha", "10–100 ha") else int(round(n_cls_val / group_size))
            if n_cls_val >= 0.5 and n_dots == 0:
                n_dots = 1
            ha_cls = float(grp.at[cls, "ha"]) / div
            det = f"{n_cls_val:,.1f} fires{unit_suf} ({cls})" if unit_suf else f"{int(round(n_cls_val)):,} fires ({cls})"
            imp = f"{ha_cls:,.0f} ha{unit_suf} ({float(grp.at[cls, 'nf'])/max(raw_f,1)*100:.1f}% of fires)"
            for _ in range(n_dots):
                dot_rows.append({
                    "Period": pid, "SizeClass": cls,
                    "col": float(start_rest + (ir // n_files)), "y_ball": round(idx_p + ((ir % n_files) - 2.0) * 0.165, 4),
                    "Detail": det, "Impact": imp, "Scale": f"1 dot = {group_size} fires{unit_suf}",
                })
                ir += 1

        row_cols = [d["col"] for d in dot_rows if d["Period"] == pid]
        ha_lbl = f"{tot_ha:,.0f} ha{unit_suf}" if tot_ha >= 10 else f"{tot_ha:,.1f} ha{unit_suf}"
        f_lbl = f"{tot_f:,.1f}{unit_suf}" if (unit_suf and tot_f < 100) else f"{int(round(tot_f)):,}{unit_suf}"
        raw_totals.append({
            "Period": pid, "short": short_lbl, "num": str(idx_p + 1), "y_idx": idx_p,
            "tot_ha": round(tot_ha, 1), "tot_f": round(tot_f, 1), "mean_ha": round(mean_ha, 1), "gifs": n_gif,
            "lbl_ha": ha_lbl, "lbl_f": f_lbl, "lbl_m": f"{mean_ha:,.1f} ha/f",
            "max_col": max(row_cols, default=start_rest + 0.5),
            "x0_lbl": 0.0, "x1_lbl": float(w_lbl),
            "y0_hit": idx_p - 0.48, "y1_hit": idx_p + 0.48,
        })

    lbl_tw = max((max(len(r["short"]) * 5.6, len(r["lbl_m"]) * 4.8) for r in raw_totals), default=48.0)
    blk_w = min(float(w_lbl - 8), 22.0 + lbl_tw)
    bx_c = round((w_lbl - blk_w) / 2.0 + 8.0, 2)
    tx_c = round(bx_c + 13.0, 2)
    for r in raw_totals:
        r["bx"], r["tx"] = bx_c, tx_c

    max_ha = max(max(r["tot_ha"] for r in raw_totals), 10.0)
    x_bar_max = max_ha * 1.35
    grid_ticks = _nice_grid_ticks(max_ha, target_n=3)
    for r in raw_mida:
        seg_px = (r["seg_ha"] / x_bar_max) * w_bar
        r["lbl_pct"] = f"{round(r['pct_ha'] * 100)}%" if (seg_px >= 26.0 and r["pct_ha"] >= 0.08) else ""

    max_col = max(max(r["max_col"] for r in raw_totals), start_rest + 4.0)
    x_bol_max = max_col + max(6.5, max_col * 0.28)
    for r in raw_totals:
        r["x0_bol"], r["x1_bol"] = -0.6, x_bol_max

    mida_df, tot_df, don_df = pd.DataFrame(raw_mida), pd.DataFrame(raw_totals), pd.DataFrame(donut_rows)
    dot_df = pd.DataFrame(dot_rows) if dot_rows else pd.DataFrame(columns=["Period", "SizeClass", "col", "y_ball", "Detail", "Impact", "Scale"])

    # Universal Cross-Hover (strictly 1 hover param per layer)
    sel_bar = alt.selection_point(name="q1_bar", fields=["Period"], on="pointerover", clear="pointerout", empty=True)
    sel_lbl = alt.selection_point(name="q1_lbl", fields=["Period"], on="pointerover", clear="pointerout", empty=True)
    sel_bol = alt.selection_point(name="q1_bol", fields=["Period"], on="pointerover", clear="pointerout", empty=True)
    sel_mid = alt.selection_point(name="q1_mid", fields=["Period"], on="pointerover", clear="pointerout", empty=True)
    sel_dons = [alt.selection_point(name=f"q1_don_{i}", fields=["Period"], on="pointerover", clear="pointerout", empty=True) for i in range(n_p)]

    hover_period = sel_bar & sel_lbl & sel_bol
    if not is_overview:
        hover_period = hover_period & sel_mid
    for sd in sel_dons:
        hover_period = hover_period & sd

    sel_sub_l = alt.selection_point(name="q1_sub_l", fields=["SubLabel"], on="pointerover", clear="pointerout", empty=True)
    sel_sub_r = alt.selection_point(name="q1_sub_r", fields=["SubLabel"], on="pointerover", clear="pointerout", empty=True)

    op_p = alt.condition(hover_period, alt.value(1.0), alt.value(0.24))
    op_p_bar = alt.condition(hover_period, alt.value(0.96), alt.value(0.24))
    y_sc = alt.Scale(domain=[-0.5, max(n_p, 1) - 0.5], reverse=True, nice=False)

    leg_b = alt.Chart(pd.DataFrame([{"SizeClass": c, "x": i} for i, c in enumerate(SIZE_DOMAIN)])).encode(
        x=alt.X("x:Q", axis=None, scale=alt.Scale(domain=[-0.35, 4.95], nice=False)), y=alt.value(7)
    )
    leg_mida = (
        leg_b.mark_circle(size=82, stroke="white", strokeWidth=0.6).encode(color=alt.Color("SizeClass:N", scale=SIZE_SCALE, legend=None))
        + leg_b.mark_text(align="left", dx=7, fontSize=8.9, fontWeight="bold", color=TEXT_PRIMARY).encode(text="SizeClass:N")
    ).properties(width=actual_top_w, height=15)

    hdr_s = dict(fontSize=9.1, fontWeight="bold", align="center", color=TEXT_PRIMARY)
    hdr_row = alt.hconcat(
        alt.Chart(pd.DataFrame([{"t": "Burned Area by Magnitude"}])).mark_text(**hdr_s).encode(text="t:N").properties(width=w_bar, height=12),
        alt.Chart(pd.DataFrame([{"t": "Period · ha/fire"}])).mark_text(**hdr_s).encode(text="t:N").properties(width=w_lbl, height=12),
        alt.Chart(pd.DataFrame([{"t": "% For."}])).mark_text(**hdr_s).encode(text="t:N").properties(width=w_don, height=12),
        alt.Chart(pd.DataFrame([{"t": f"Fires (>500 1:1 | <500 1:{group_size})"}])).mark_text(**hdr_s).encode(text="t:N").properties(width=w_bol, height=12),
        spacing=6,
    )

    x_bar_sc = alt.Scale(domain=[x_bar_max, 0], nice=False)
    pos_ticks = [t for t in grid_ticks if 0 < t < x_bar_max]
    c_bar_layers = [
        alt.Chart(mida_df).mark_bar(height=bar_h).encode(
            x=alt.X("x0:Q", scale=x_bar_sc, axis=alt.Axis(title=f"Burned area (ha{unit_suf})", format="~s", values=grid_ticks, grid=False)),
            x2="x1:Q", y=alt.Y("y_idx:Q", scale=y_sc, axis=None),
            color=alt.Color("SizeClass:N", scale=SIZE_SCALE, legend=None), opacity=op_p_bar,
            tooltip=[
                alt.Tooltip("short:N", title="Period"), alt.Tooltip("SizeClass:N", title="Magnitude"),
                alt.Tooltip("ha:Q", title=f"Burned ha{unit_suf}", format=",.1f"),
                alt.Tooltip("pct_ha:Q", title="% of area", format=".1%"),
                alt.Tooltip("nf:Q", title=f"Fires{unit_suf}", format=",.1f" if unit_suf else ",.0f"),
            ],
        ).add_params(sel_bar),
    ]
    if pos_ticks:
        c_bar_layers.append(alt.Chart(pd.DataFrame({"gx": pos_ticks})).mark_rule(color="#FFFFFF", opacity=0.68, strokeWidth=1.0).encode(x=alt.X("gx:Q", scale=x_bar_sc)))
    for sub_m, txt_c in [(mida_df[(mida_df["lbl_pct"] != "") & (~mida_df["is_light"])], "#FFFFFF"), (mida_df[(mida_df["lbl_pct"] != "") & (mida_df["is_light"])], "#1C1917")]:
        if len(sub_m) > 0:
            c_bar_layers.append(alt.Chart(sub_m).mark_text(color=txt_c, fontSize=8.2, fontWeight="bold", baseline="middle").encode(x=alt.X("xm:Q", scale=x_bar_sc), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="lbl_pct:N", opacity=op_p))
    c_bar_layers.append(alt.Chart(tot_df).mark_text(align="right", dx=-4, fontSize=8.4, fontWeight="bold", color=TEXT_PRIMARY, baseline="middle", clip=False).encode(x=alt.X("tot_ha:Q", scale=x_bar_sc), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="lbl_ha:N", opacity=op_p))
    c_bar = alt.layer(*c_bar_layers).properties(width=w_bar, height=total_h)

    x_lbl_sc = alt.Scale(domain=[0, w_lbl], nice=False)
    lbl_layers = []
    if show_nums:
        lbl_layers.extend([
            alt.Chart(tot_df).mark_circle(size=220, color="#1C1917").encode(x=alt.X("bx:Q", scale=x_lbl_sc, axis=None), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), opacity=op_p),
            alt.Chart(tot_df).mark_text(fontSize=9.6, fontWeight=800, color="#FFFFFF", align="center", baseline="middle", dy=0.5).encode(x=alt.X("bx:Q", scale=x_lbl_sc, axis=None), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="num:N", opacity=op_p),
            alt.Chart(tot_df).mark_text(align="left", dy=-5, fontSize=9.0, fontWeight="bold", color=TEXT_PRIMARY).encode(x=alt.X("tx:Q", scale=x_lbl_sc, axis=None), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="short:N", opacity=op_p),
            alt.Chart(tot_df).mark_text(align="left", dy=6, fontSize=7.9, fontWeight=600, color="#8C1D3A").encode(x=alt.X("tx:Q", scale=x_lbl_sc, axis=None), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="lbl_m:N", opacity=op_p),
        ])
    else:
        lbl_layers.extend([
            alt.Chart(tot_df).mark_text(align="center", dy=-4, fontSize=8.4, fontWeight="bold", color=TEXT_PRIMARY).encode(x=alt.value(w_lbl / 2.0), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="short:N", opacity=op_p),
            alt.Chart(tot_df).mark_text(align="center", dy=5, fontSize=7.5, fontWeight=600, color="#8C1D3A").encode(x=alt.value(w_lbl / 2.0), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="lbl_m:N", opacity=op_p),
        ])
    lbl_layers.append(
        alt.Chart(tot_df).mark_rect(opacity=0).encode(
            x=alt.X("x0_lbl:Q", scale=x_lbl_sc, axis=None), x2="x1_lbl:Q", y=alt.Y("y0_hit:Q", scale=y_sc, axis=None), y2="y1_hit:Q",
            tooltip=[alt.Tooltip("short:N", title="Period"), alt.Tooltip("lbl_ha:N", title="Burned area"), alt.Tooltip("lbl_f:N", title="Fires"), alt.Tooltip("lbl_m:N", title="Mean severity"), alt.Tooltip("gifs:Q", title="Megafires (>500 ha)", format="d")],
        ).add_params(sel_lbl)
    )
    c_lbl = alt.layer(*lbl_layers).properties(width=w_lbl, height=total_h)

    theta_don_sc = alt.Scale(domain=[0.0, 2.0 * math.pi], range=[0.0, 2.0 * math.pi])
    donuts = []
    outer_r, inner_r = (12.0, 7.0) if is_overview else (16.5, 9.2)
    for i_p, p in enumerate(top_specs):
        d_sub = don_df[don_df["Period"] == p["label"]]
        d_arc = alt.Chart(d_sub).mark_arc(innerRadius=inner_r, outerRadius=outer_r, stroke="white", strokeWidth=0.8).encode(
            theta=alt.Theta("t0:Q", scale=theta_don_sc), theta2="t1:Q", color=alt.Color("Cover:N", scale=COVER_SCALE, legend=None), opacity=op_p,
            tooltip=[alt.Tooltip("short:N", title="Period"), alt.Tooltip("Cover:N", title="Land cover"), alt.Tooltip("ha:Q", title=f"Burned ha{unit_suf}", format=",.1f"), alt.Tooltip("frac:Q", title="Share", format=".1%")],
        ).add_params(sel_dons[i_p])
        d_txt = alt.Chart(d_sub[d_sub["lbl_for"] != ""]).mark_text(fontSize=6.5 if is_overview else 7.6, fontWeight="bold", color="#1B6B63").encode(text="lbl_for:N", opacity=op_p)
        donuts.append((d_arc + d_txt).properties(width=w_don, height=row_h))
    c_don = donuts[0] if len(donuts) == 1 else alt.vconcat(*donuts, spacing=0)

    x_bol_sc = alt.Scale(domain=[-0.6, x_bol_max], nice=False)
    bol_bg = alt.Chart(tot_df).mark_rect(opacity=0).encode(
        x=alt.X("x0_bol:Q", scale=x_bol_sc, axis=None), x2="x1_bol:Q", y=alt.Y("y0_hit:Q", scale=y_sc, axis=None), y2="y1_hit:Q",
        tooltip=[alt.Tooltip("short:N", title="Period"), alt.Tooltip("lbl_f:N", title="Fires"), alt.Tooltip("gifs:Q", title="Megafires (>500 ha)", format="d")],
    )
    if len(dot_df) == 0:
        bol_bg = bol_bg.add_params(sel_bol)
    bol_layers = [
        bol_bg,
        alt.Chart(pd.DataFrame([{"x": x_div}])).mark_rule(color="#D6D3D1", strokeDash=[3, 3], strokeWidth=1.0).encode(x=alt.X("x:Q", scale=x_bol_sc, axis=None)),
    ]
    if len(dot_df) > 0:
        bol_layers.append(
            alt.Chart(dot_df).mark_circle(size=15 if is_overview else 24, stroke="white", strokeWidth=0.35).encode(
                x=alt.X("col:Q", scale=x_bol_sc, axis=None), y=alt.Y("y_ball:Q", scale=y_sc, axis=None),
                color=alt.Color("SizeClass:N", scale=SIZE_SCALE, legend=None), opacity=op_p,
                tooltip=[alt.Tooltip("SizeClass:N", title="Magnitude"), alt.Tooltip("Detail:N", title="Detail"), alt.Tooltip("Impact:N", title="Impact"), alt.Tooltip("Scale:N", title="Scale")],
            ).add_params(sel_bol)
        )
    bol_layers.append(alt.Chart(tot_df).mark_text(align="left", dx=5, fontSize=8.2 if is_overview else 8.7, fontWeight="bold", color=TEXT_PRIMARY, baseline="middle", clip=False).encode(x=alt.X("max_col:Q", scale=x_bol_sc, axis=None), y=alt.Y("y_idx:Q", scale=y_sc, axis=None), text="lbl_f:N", opacity=op_p))
    c_bol = alt.layer(*bol_layers).properties(width=w_bol, height=total_h)

    top_body = alt.hconcat(c_bar, c_lbl, c_don, c_bol, spacing=6).resolve_scale(color="independent")

    h_ft = 20
    y_lsc = alt.Scale(domain=[-0.5, 1.5], reverse=True, nice=False)
    sp_b = alt.Chart(pd.DataFrame([{"t": ""}])).mark_text().encode(text="t:N").properties(width=w_bar, height=h_ft)
    sp_l = alt.Chart(pd.DataFrame([{"t": ""}])).mark_text().encode(text="t:N").properties(width=w_lbl, height=h_ft)
    ld_df = pd.DataFrame([{"y": 0, "Cover": "Forest", "t": "Forest"}, {"y": 1, "Cover": "Non-Forest", "t": "Non-For."}])
    leg_don = (
        alt.Chart(ld_df).mark_circle(size=45, stroke="white", strokeWidth=0.4).encode(x=alt.value(2), y=alt.Y("y:Q", axis=None, scale=y_lsc), color=alt.Color("Cover:N", scale=COVER_SCALE, legend=None))
        + alt.Chart(ld_df).mark_text(align="left", fontSize=7.4, fontWeight="bold", color=TEXT_PRIMARY, clip=False).encode(x=alt.value(10), y=alt.Y("y:Q", axis=None, scale=y_lsc), text="t:N")
    ).properties(width=w_don, height=h_ft)
    leg_bol = alt.Chart(pd.DataFrame([{"t": f"Left (>500 ha): 1:1 (max 10) · Right (<500 ha): 1:{group_size}{unit_suf}"}])).mark_text(
        align="left", fontSize=7.7, color=TEXT_SECONDARY, clip=False
    ).encode(x=alt.value(10), y=alt.value(10), text="t:N").properties(width=w_bol, height=h_ft)
    top_foot = alt.hconcat(sp_b, sp_l, leg_don, leg_bol, spacing=6).resolve_scale(color="independent")

    top_panel = alt.vconcat(leg_mida, hdr_row, top_body, top_foot, spacing=2).resolve_scale(color="independent")

    # Lower Panel: Burned Area Wheel (Left) | Summary Table (Center) | Total Fires Wheel (Right)
    show_season_arcs = False
    if sub_gran == "Seasons":
        sub_labels, key_series, key_vals, sub_t = list(SEASONS_METEO), df["season"], list(SEASONS_METEO), "Season"
    elif sub_gran == "Triennia":
        sub_labels, key_series, key_vals, sub_t = tri_short_labels, df["triennium"], list(TRIENNIA_LABELS), "Triennium"
    elif sub_gran == "Vegueries":
        sub_labels, key_series, key_vals, sub_t = veg_labels, veg_series, veg_labels, "Vegueria"
    else:
        if season_months_only:
            sub_labels, key_series, key_vals, sub_t = [MONTH_SHORT[m] for m in season_months_only], df["month"], list(season_months_only), "Month"
        else:
            sub_labels, key_series, key_vals, sub_t = [MONTH_SHORT[m] for m in MONTHS_ORDER], df["month"], list(MONTHS_ORDER), "Month"
            show_season_arcs = True

    n_rings = len(ring_specs)
    r_bounds = [(28.0, 74.0)] if n_rings == 1 else ([(26.0, 50.0), (53.0, 77.0)] if n_rings == 2 else [(24.0, 42.0), (45.0, 63.0), (66.0, 84.0)])
    r_lbl = 94.0 if n_rings == 3 else 88.0
    r_season_in, r_season_out, r_season_txt = r_lbl + 9.0, r_lbl + 11.8, r_lbl + 19.0
    r_canvas = (r_season_txt + 13.0) if show_season_arcs else (r_lbl + 19.0)

    w_mid = 204
    x_ha_col, x_f_col = 48.0, float(w_mid - 8)
    mid_cx = 104.0

    n_sub = len(sub_labels)
    pad = 0.018 if n_sub >= 9 else 0.026
    wheel_rows, wheel_tots = [], []
    for ri, p in enumerate(ring_specs):
        sub = df[p["mask"]]
        sub_keys = key_series[p["mask"]]
        div = max(float(p["n_years"]), 1.0 / 365.25) if normalize_per_year else 1.0
        div_sub = 3.0 if (sub_gran == "Triennia" and normalize_per_year and float(p["n_years"]) > 3.0) else div
        rf, rha = len(sub), float(sub["burned_area_ha"].sum())
        wheel_tots.append({
            "ri": ri, "Period": p["label"], "short": p["short_label"], "num": str(ri + 1),
            "tbl_f": f"{rf/div:,.1f}" if (unit_suf and rf/div < 100) else f"{int(round(rf/div)):,}",
            "tbl_ha": f"{rha/div:,.0f}",
            "mean_ha": round((rha / rf) if rf > 0 else 0.0, 1),
            "x0_mid": 0.0, "x1_mid": float(w_mid),
            "y0_hit": ri - 0.45, "y1_hit": ri + 0.45,
        })
        rb = r_bounds[ri]
        agg = sub.groupby(sub_keys, observed=True).agg(
            nf=("burned_area_ha", "size"), ha=("burned_area_ha", "sum"),
            gifs=("burned_area_ha", lambda s: int((s >= 500).sum())),
        )
        for idx_s, (s_lbl, kv) in enumerate(zip(sub_labels, key_vals)):
            if kv in agg.index:
                ra = agg.loc[kv]
                nf_s, ha_s, g_s = float(ra["nf"]) / div_sub, float(ra["ha"]) / div_sub, int(ra["gifs"])
            else:
                nf_s, ha_s, g_s = 0.0, 0.0, 0
            t0, t1 = (idx_s / n_sub) * 2.0 * math.pi, ((idx_s + 1) / n_sub) * 2.0 * math.pi
            wheel_rows.append({
                "ri": ri, "Period": p["label"], "short": p["short_label"], "RingNum": str(ri + 1),
                "SubLabel": s_lbl, "val_f": round(nf_s, 1), "val_ha": round(ha_s, 1),
                "mean_ha": round(ha_s / nf_s, 1) if nf_s > 0 else 0.0, "gifs": g_s, "star": "★" if g_s > 0 else "",
                "r0": rb[0], "r1": rb[1], "r_mid": (rb[0] + rb[1]) / 2.0,
                "t0": round(t0 + pad / 2.0, 4), "t1": round(t1 - pad / 2.0, 4), "t_mid": round((t0 + t1) / 2.0, 4),
            })

    mid_tw = max((len(r["short"]) * 5.3 for r in wheel_tots), default=34.0)
    mid_blk = min(92.0, 20.0 + mid_tw)
    bx_mid = round(mid_cx - mid_blk / 2.0 + 7.5, 2)
    px_mid = round(bx_mid + 13.0, 2)
    for r in wheel_tots:
        r["bx"], r["px"] = bx_mid, px_mid

    wh_df, wt_df = pd.DataFrame(wheel_rows), pd.DataFrame(wheel_tots)
    theta_sc = alt.Scale(domain=[0.0, 2.0 * math.pi], range=[0.0, 2.0 * math.pi])
    radius_sc = alt.Scale(domain=[0.0, r_canvas], range=[0.0, r_canvas])
    disk_w = max(235, int((actual_top_w - w_mid - 14) / 2))
    disk_h = int(r_canvas * 1.94)
    grad_len = 135

    badge_df = pd.DataFrame([{"Period": wheel_tots[i]["Period"], "num": str(i + 1), "t": 0.0, "r_mid": (r_bounds[i][0] + r_bounds[i][1]) / 2.0} for i in range(n_rings)])
    sub_lbl_df = pd.DataFrame([{"SubLabel": r["SubLabel"], "t_mid": r["t_mid"], "r_lbl": r_lbl + (3.0 if sub_gran == "Vegueries" else 0.0)} for r in wheel_rows if r["ri"] == 0])
    season_arcs_spec = [
        ("WIN", -math.pi / 6 + 0.04,     math.pi / 3 - 0.04,      math.pi / 12,      "#64748B", "center", r_season_txt + 1.0),
        ("SPR",  math.pi / 3 + 0.04,     5 * math.pi / 6 - 0.04,  7 * math.pi / 12,  "#1B6B63", "left",   r_season_out + 4.5),
        ("SUM",  5 * math.pi / 6 + 0.04, 4 * math.pi / 3 - 0.04,  13 * math.pi / 12, "#C84B31", "center", r_season_txt + 1.0),
        ("AUT",  4 * math.pi / 3 + 0.04, 11 * math.pi / 6 - 0.04, 19 * math.pi / 12, "#B45309", "right",  r_season_out + 4.5),
    ]
    max_wf, max_wh = max(float(wh_df["val_f"].max()), 1.0), max(float(wh_df["val_ha"].max()), 1.0)

    def _wheel(val_field, color_range, is_symlog, title_txt, leg_title, add_stars=False, hover_param=None):
        c_sc = alt.Scale(type="symlog", constant=max(20.0, max_wh * 0.012), domain=[0, max_wh], range=color_range, clamp=True) if is_symlog else alt.Scale(type="sqrt", domain=[0, max_wf], range=color_range, clamp=True)
        joint_hover = (sel_sub_l & sel_sub_r) if is_overview else (hover_period & sel_sub_l & sel_sub_r)
        arcs = alt.Chart(wh_df).mark_arc(stroke="white").encode(
            theta=alt.Theta("t0:Q", scale=theta_sc), theta2="t1:Q", radius=alt.Radius("r0:Q", scale=radius_sc), radius2="r1:Q",
            color=alt.Color(f"{val_field}:Q", scale=c_sc, legend=alt.Legend(orient="none", legendX=max(0, (disk_w - grad_len) / 2), legendY=disk_h + 2, direction="horizontal", gradientLength=grad_len, title=leg_title, titleAnchor="middle", titleFontSize=8.4, labelFontSize=7.8)),
            opacity=alt.condition(joint_hover, alt.value(0.98), alt.value(0.24)),
            strokeWidth=alt.condition(joint_hover, alt.value(1.4), alt.value(0.65)),
            tooltip=[
                alt.Tooltip("RingNum:N", title="Ring"), alt.Tooltip("short:N", title="Period"), alt.Tooltip("SubLabel:N", title=sub_t),
                alt.Tooltip("val_f:Q", title=f"Fires{unit_suf}", format=",.1f" if unit_suf else ",.0f"),
                alt.Tooltip("val_ha:Q", title=f"Burned ha{unit_suf}", format=",.1f"),
                alt.Tooltip("mean_ha:Q", title="Mean ha/fire", format=",.1f"), alt.Tooltip("gifs:Q", title="Megafires (>500 ha)", format="d"),
            ],
        )
        if hover_param is not None:
            arcs = arcs.add_params(hover_param)
        layers = [arcs]
        if add_stars:
            st_df = wh_df[wh_df["star"] != ""]
            if len(st_df) > 0:
                layers.append(alt.Chart(st_df).mark_text(fontSize=7.2, fontWeight="bold", color="#FFFFFF").encode(theta=alt.Theta("t_mid:Q", scale=theta_sc), radius=alt.Radius("r_mid:Q", scale=radius_sc), text="star:N", opacity=alt.condition(joint_hover, alt.value(1.0), alt.value(0.24))))
        if 2 <= n_rings <= 3:
            layers.append(alt.Chart(badge_df).mark_text(fontSize=24, color="#1C1917", stroke="#FFFFFF", strokeWidth=1.3, align="center", baseline="middle", dy=-0.5).encode(theta=alt.Theta("t:Q", scale=theta_sc), radius=alt.Radius("r_mid:Q", scale=radius_sc), text=alt.value("●"), opacity=op_p))
            layers.append(alt.Chart(badge_df).mark_text(fontSize=10.2, fontWeight=800, color="#FFFFFF", align="center", baseline="middle", dy=0.5).encode(theta=alt.Theta("t:Q", scale=theta_sc), radius=alt.Radius("r_mid:Q", scale=radius_sc), text="num:N", opacity=op_p))
        layers.append(alt.Chart(sub_lbl_df).mark_text(fontSize=7.6, fontWeight="bold", color=TEXT_PRIMARY, clip=False).encode(theta=alt.Theta("t_mid:Q", scale=theta_sc), radius=alt.Radius("r_lbl:Q", scale=radius_sc), text="SubLabel:N"))
        if show_season_arcs:
            for s_name, st0, st1, st_mid, s_col, s_al, s_rt in season_arcs_spec:
                sdf = pd.DataFrame([{"Season": s_name, "t0": st0, "t1": st1, "t_mid": st_mid, "r0": r_season_in, "r1": r_season_out, "rt": s_rt}])
                layers.append(alt.Chart(sdf).mark_arc(color=s_col, opacity=0.72).encode(theta=alt.Theta("t0:Q", scale=theta_sc), theta2="t1:Q", radius=alt.Radius("r0:Q", scale=radius_sc), radius2="r1:Q"))
                layers.append(alt.Chart(sdf).mark_text(fontSize=7.0, fontWeight=800, color=s_col, align=s_al, baseline="middle", clip=False).encode(theta=alt.Theta("t_mid:Q", scale=theta_sc), radius=alt.Radius("rt:Q", scale=radius_sc), text="Season:N"))
        return alt.layer(*layers).properties(width=disk_w, height=disk_h, title=alt.TitleParams(title_txt, fontSize=9.6, fontWeight="bold", color=TEXT_PRIMARY, anchor="middle"))

    w_ha = _wheel("val_ha", AREA_WHEEL_RANGE, True, f"Burned Area by {sub_t}", f"ha{unit_suf} · ★ = >500 ha", add_stars=True, hover_param=sel_sub_l)
    w_focs = _wheel("val_f", FIRES_WHEEL_RANGE, False, f"Total Fires by {sub_t}", f"Fires{unit_suf}", add_stars=False, hover_param=sel_sub_r)

    y_mid_sc = alt.Scale(domain=[-1.05, max(n_rings, 2) + 0.35], reverse=True, nice=False)
    x_mid_sc = alt.Scale(domain=[0, w_mid], nice=False)
    op_mid = alt.value(1.0) if is_overview else op_p
    mid_layers = [
        alt.Chart(pd.DataFrame([{"y": -0.44, "x0": 4, "x1": w_mid - 4}])).mark_rule(color="#D6D3D1").encode(x=alt.X("x0:Q", scale=x_mid_sc, axis=None), x2="x1:Q", y=alt.Y("y:Q", scale=y_mid_sc, axis=None)),
        alt.Chart(pd.DataFrame([{"x": x_ha_col, "y": -0.72, "t": "Burned ha"}, {"x": x_f_col, "y": -0.72, "t": "Fires"}])).mark_text(align="right", fontSize=8.2, fontWeight="bold", color=TEXT_MUTED).encode(x=alt.X("x:Q", scale=x_mid_sc, axis=None), y=alt.Y("y:Q", scale=y_mid_sc, axis=None), text="t:N"),
        alt.Chart(pd.DataFrame([{"x": mid_cx, "y": -0.72, "t": "Ring · Period"}])).mark_text(align="center", fontSize=8.2, fontWeight="bold", color=TEXT_MUTED).encode(x=alt.X("x:Q", scale=x_mid_sc, axis=None), y=alt.Y("y:Q", scale=y_mid_sc, axis=None), text="t:N"),
        alt.Chart(wt_df).mark_text(align="right", fontSize=9.0, fontWeight="bold", color="#8C1D3A", baseline="middle").encode(x=alt.value(x_ha_col), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), text="tbl_ha:N", opacity=op_mid),
        alt.Chart(wt_df).mark_text(align="right", fontSize=9.0, fontWeight="bold", color="#B45309", baseline="middle").encode(x=alt.value(x_f_col), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), text="tbl_f:N", opacity=op_mid),
    ]
    if 2 <= n_rings <= 3:
        mid_layers.extend([
            alt.Chart(wt_df).mark_circle(size=220, color="#1C1917").encode(x=alt.X("bx:Q", scale=x_mid_sc, axis=None), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), opacity=op_mid),
            alt.Chart(wt_df).mark_text(fontSize=9.4, fontWeight=800, color="#FFFFFF", align="center", baseline="middle", dy=0.5).encode(x=alt.X("bx:Q", scale=x_mid_sc, axis=None), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), text="num:N", opacity=op_mid),
            alt.Chart(wt_df).mark_text(align="left", fontSize=8.8, fontWeight="bold", color=TEXT_PRIMARY, baseline="middle").encode(x=alt.X("px:Q", scale=x_mid_sc, axis=None), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), text="short:N", opacity=op_mid),
        ])
    else:
        mid_layers.append(alt.Chart(wt_df).mark_text(align="center", fontSize=8.8, fontWeight="bold", color=TEXT_PRIMARY, baseline="middle").encode(x=alt.value(mid_cx), y=alt.Y("ri:Q", scale=y_mid_sc, axis=None), text="short:N", opacity=op_mid))
    if not is_overview:
        mid_layers.append(
            alt.Chart(wt_df).mark_rect(opacity=0).encode(
                x=alt.X("x0_mid:Q", scale=x_mid_sc, axis=None), x2="x1_mid:Q", y=alt.Y("y0_hit:Q", scale=y_mid_sc, axis=None), y2="y1_hit:Q",
                tooltip=[alt.Tooltip("num:N", title="Ring"), alt.Tooltip("short:N", title="Period"), alt.Tooltip("tbl_ha:N", title=f"Burned ha{unit_suf}"), alt.Tooltip("tbl_f:N", title=f"Fires{unit_suf}"), alt.Tooltip("mean_ha:Q", title="Mean ha/fire", format=",.1f")],
            ).add_params(sel_mid)
        )
    mid_panel = alt.layer(*mid_layers).properties(width=w_mid, height=disk_h)
    bot_panel = alt.hconcat(w_ha, mid_panel, w_focs, spacing=6).resolve_scale(color="independent")

    return alt.vconcat(top_panel, bot_panel, spacing=8).resolve_scale(color="independent").properties(
        padding={"top": 2, "left": 8, "right": 6, "bottom": 34}
    ).configure_view(stroke=None)


# --------------------------------------------------------------------------- #
# Q5 — COMPACT SIDE-BY-SIDE LINEAR RISK MATRIX (A) & LOCAL IDW EVENTS (B)
# --------------------------------------------------------------------------- #
def build_q5_chart(
    fires_df, daily_df, climate_quartiles,
    fire_mask=None, daily_mask=None, scope_label="1998–2024",
    risk_metric="Fires / day", min_ha=50.0,
):
    r_col = "ppt_60d_mm"
    t_p75 = climate_quartiles["tmax_p75"]
    p_p25 = climate_quartiles["ppt60_p25"]

    f_sub = fires_df[fire_mask].copy() if fire_mask is not None else fires_df.copy()
    d_sub = daily_df[daily_mask][["date", "year", "tmax_c", r_col]].copy() if daily_mask is not None else daily_df[["date", "year", "tmax_c", r_col]].copy()

    f_day = f_sub.groupby("date", as_index=False).agg(
        f_cnt=("burned_area_ha", "size"), f_ha=("burned_area_ha", "sum"), f_mega=("is_megafire", "sum")
    )
    d_sub = d_sub.merge(f_day, on="date", how="left").fillna({"f_cnt": 0, "f_ha": 0.0, "f_mega": 0})
    d_sub["temp_bin"] = pd.cut(d_sub["tmax_c"], bins=TEMP_BINS, labels=TEMP_LABELS, right=False).astype(str)
    d_sub["rain_bin"] = pd.cut(d_sub[r_col], bins=RAIN60_BINS, labels=RAIN60_LABELS, right=False).astype(str)

    hm_grid = pd.MultiIndex.from_product([TEMP_LABELS, RAIN60_LABELS], names=["temp_bin", "rain_bin"]).to_frame(index=False)
    hm_agg = d_sub.groupby(["temp_bin", "rain_bin"], as_index=False).agg(
        n_days=("date", "size"), num_fires=("f_cnt", "sum"), burned_area_ha=("f_ha", "sum"), megafires=("f_mega", "sum")
    )
    hm_df = hm_grid.merge(hm_agg, on=["temp_bin", "rain_bin"], how="left").fillna(0)
    hm_df["n_days"], hm_df["num_fires"], hm_df["megafires"] = hm_df["n_days"].astype(int), hm_df["num_fires"].astype(int), hm_df["megafires"].astype(int)
    hm_df["fires_per_day"] = np.where(hm_df["n_days"] > 0, hm_df["num_fires"] / hm_df["n_days"], 0.0)
    hm_df["ha_per_100d"] = np.where(hm_df["n_days"] > 0, (hm_df["burned_area_ha"] / hm_df["n_days"]) * 100.0, 0.0)

    is_ha = risk_metric.startswith("Burned ha")
    m_col = "ha_per_100d" if is_ha else "fires_per_day"
    vmax = max(float(hm_df[m_col].max()), 0.1)
    hm_df["val_lbl"] = hm_df.apply(
        lambda r: "—" if r["n_days"] == 0 else (
            (f"{r['ha_per_100d']/1000:.1f}k" if r["ha_per_100d"] >= 1000 else f"{r['ha_per_100d']:.0f}")
            if is_ha else f"{r['fires_per_day']:.1f}"
        ),
        axis=1,
    )
    hm_df["is_dark"] = (hm_df["n_days"] > 0) & (hm_df[m_col] >= (vmax * 0.52))

    sel_cell = alt.selection_point(fields=["temp_bin", "rain_bin"], name="st_q5_cell", empty=True)
    hm_w, hm_h, sc_w, sc_h = 335, 305, 375, 305

    hm_has = hm_df[hm_df["n_days"] > 0]
    hm_empty = hm_df[hm_df["n_days"] == 0]
    x_a = alt.X("temp_bin:N", sort=TEMP_LABELS, title="Catalonia daily mean Tmax (°C)", axis=alt.Axis(grid=False, labelAngle=0, labelFontSize=9.2, titleFontSize=10))
    y_a = alt.Y("rain_bin:N", sort=list(reversed(RAIN60_LABELS)), title="Regional prior 60-day rain (mm)", axis=alt.Axis(grid=False, labelFontSize=9.2, titleFontSize=10, domain=False, ticks=False))

    layers_a = []
    if len(hm_empty) > 0:
        layers_a.append(
            alt.Chart(hm_empty).mark_rect(fill="#F5F5F4", stroke="#FFFFFF", strokeWidth=1.8, cornerRadius=3).encode(
                x=x_a, y=y_a,
                tooltip=[alt.Tooltip("temp_bin:N", title="Regional Tmax"), alt.Tooltip("rain_bin:N", title="Prior 60d rain"), alt.Tooltip("n_days:Q", title="Calendar days")],
            )
        )
    layers_a.append(
        alt.Chart(hm_has).mark_rect(stroke="#FFFFFF", strokeWidth=1.8, cornerRadius=3).encode(
            x=x_a, y=y_a,
            color=alt.Color(f"{m_col}:Q", scale=alt.Scale(type="linear", domain=[0, vmax], range=WARM_HEAT_RANGE), legend=alt.Legend(title=risk_metric, titleLimit=200, orient="bottom", gradientLength=185, labelFontSize=9, titleFontSize=9.5)),
            opacity=alt.condition(sel_cell, alt.value(1.0), alt.value(0.28)),
            tooltip=[
                alt.Tooltip("temp_bin:N", title="Regional daily Tmax"),
                alt.Tooltip("rain_bin:N", title="Regional prior 60d rain (mm)"),
                alt.Tooltip("fires_per_day:Q", title="Fires / day", format=".2f"),
                alt.Tooltip("ha_per_100d:Q", title="Burned ha / 100d", format=",.0f"),
                alt.Tooltip("n_days:Q", title="Calendar days (incl. 0-fire)", format=","),
                alt.Tooltip("num_fires:Q", title="Total fires", format=","),
                alt.Tooltip("burned_area_ha:Q", title="Total burned ha", format=",.0f"),
            ],
        ).add_params(sel_cell)
    )
    for sub_t, t_col in [
        (hm_df[(hm_df["n_days"] > 0) & (~hm_df["is_dark"])], TEXT_PRIMARY),
        (hm_df[(hm_df["n_days"] > 0) & (hm_df["is_dark"])], "#FFFFFF"),
        (hm_df[hm_df["n_days"] == 0], "#A8A29E"),
    ]:
        if len(sub_t) > 0:
            layers_a.append(
                alt.Chart(sub_t).mark_text(fontSize=10.0, fontWeight=700, color=t_col).encode(
                    x=alt.X("temp_bin:N", sort=TEMP_LABELS), y=alt.Y("rain_bin:N", sort=list(reversed(RAIN60_LABELS))),
                    text="val_lbl:N", opacity=alt.condition(sel_cell, alt.value(1.0), alt.value(0.28)),
                )
            )

    panel_a = alt.layer(*layers_a).properties(
        width=hm_w, height=hm_h,
        title=alt.TitleParams(
            f"A. Daily Wildfire Risk ({scope_label})",
            subtitle=f"{len(d_sub):,} Catalonia days · click cell to filter B",
            fontSize=11.5, subtitleFontSize=9.6, subtitleColor=TEXT_SECONDARY, anchor="start",
        ),
    )

    f_maj = f_sub[f_sub["burned_area_ha"] >= float(min_ha)].copy()
    tot_scope_ha = max(float(f_sub["burned_area_ha"].sum()), 1.0)
    thr_lbl = f">{int(min_ha)} ha" if min_ha >= 500 else f"≥{int(min_ha)} ha"

    if len(f_maj) == 0:
        panel_b = alt.Chart(pd.DataFrame([{"t": f"No fires {thr_lbl} in {scope_label}"}])).mark_text(
            fontSize=10.0, color=TEXT_SECONDARY, fontWeight=600
        ).encode(text="t:N").properties(
            width=sc_w, height=sc_h,
            title=alt.TitleParams(f"B. Fires {thr_lbl} by Local IDW Climate", subtitle="0 events above threshold in current selection", fontSize=11.5, subtitleFontSize=9.6, anchor="start"),
        )
    else:
        f_maj["temp_bin"] = pd.cut(f_maj["tmax_c"], bins=TEMP_BINS, labels=TEMP_LABELS, right=False).astype(str)
        f_maj["rain_bin"] = pd.cut(f_maj[r_col], bins=RAIN60_BINS, labels=RAIN60_LABELS, right=False).astype(str)
        f_maj["mag_band"] = pd.cut(f_maj["burned_area_ha"], bins=[-1, 100, 500, 1e9], labels=["10–100 ha", "100–500 ha", ">500 ha"]).astype(str)

        y_max = max(150.0, math.ceil((float(f_maj[r_col].max()) * 1.08) / 25.0) * 25.0)
        n_hd = int(((f_maj["tmax_c"] >= t_p75) & (f_maj[r_col] < p_p25)).sum())
        pct_hd = n_hd / len(f_maj) * 100.0
        pct_area = float(f_maj["burned_area_ha"].sum()) / tot_scope_ha * 100.0

        d_box = alt.Chart(pd.DataFrame({"x1": [t_p75], "x2": [43.5], "y1": [0.0], "y2": [p_p25]})).mark_rect(
            color="#FEE2E2", opacity=0.45, stroke="#DC2626", strokeDash=[3, 2], strokeWidth=1.0
        ).encode(x="x1:Q", x2="x2:Q", y="y1:Q", y2="y2:Q")
        d_lbl = alt.Chart(pd.DataFrame({"x": [43.0], "y": [y_max * 0.97], "t": [f"Hot-Dry P75×P25 (≥{t_p75}°C, <{p_p25:.0f} mm)"]})).mark_text(
            align="right", baseline="top", fontSize=7.8, fontWeight=700, color="#991B1B"
        ).encode(x="x:Q", y="y:Q", text="t:N")

        mag_dom = ["10–100 ha", "100–500 ha", ">500 ha"] if min_ha < 100 else (["100–500 ha", ">500 ha"] if min_ha < 500 else [">500 ha"])
        mag_rng = ["#D14D28", "#8C1D3A", "#28112B"] if min_ha < 100 else (["#8C1D3A", "#28112B"] if min_ha < 500 else ["#28112B"])

        pts = alt.Chart(f_maj).mark_circle(stroke="#FFFFFF", strokeWidth=0.65).encode(
            x=alt.X("tmax_c:Q", title="Ignition-day local IDW Tmax (°C)", scale=alt.Scale(domain=[3, 43.5], zero=False), axis=alt.Axis(labelFontSize=9.2, titleFontSize=10, grid=False)),
            y=alt.Y(f"{r_col}:Q", title="Local prior 60-day IDW rain (mm)", scale=alt.Scale(type="linear", domain=[0, y_max]), axis=alt.Axis(labelFontSize=9.2, titleFontSize=10, domain=False, ticks=False, gridColor="#E7E5E4", gridDash=[2, 2])),
            size=alt.Size("burned_area_ha:Q", scale=alt.Scale(type="sqrt", domain=[max(10.0, min_ha), 14000], range=[22, 340]), legend=None),
            color=alt.Color("mag_band:N", scale=alt.Scale(domain=mag_dom, range=mag_rng), legend=alt.Legend(title="Q1 class · Area = ha", orient="bottom", direction="horizontal", titleLimit=240, labelFontSize=9, titleFontSize=9.5)),
            opacity=alt.condition(sel_cell, alt.value(0.86), alt.value(0.08)),
            tooltip=[
                alt.Tooltip("date:N", title="Date"), alt.Tooltip("municipality:N", title="Municipality"),
                alt.Tooltip("comarca:N", title="Comarca"), alt.Tooltip("cause_group:N", title="Cause"),
                alt.Tooltip("burned_area_ha:Q", title="Burned ha", format=",.1f"),
                alt.Tooltip("tmax_c:Q", title="Local IDW Tmax (°C)", format=".1f"),
                alt.Tooltip(f"{r_col}:Q", title="Local prior 60d rain (mm)", format=".1f"),
            ],
        )
        panel_b = (d_box + d_lbl + pts).properties(
            width=sc_w, height=sc_h,
            title=alt.TitleParams(
                f"B. Fires {thr_lbl} by Local IDW Climate ({len(f_maj):,})",
                subtitle=f"{pct_hd:.0f}% ({n_hd}/{len(f_maj)}) in P75×P25 box (6.5% of days) · {pct_area:.0f}% of area",
                fontSize=11.5, subtitleFontSize=9.6, subtitleColor=TEXT_SECONDARY, anchor="start",
            ),
        )

    return alt.hconcat(panel_a, panel_b, spacing=20).resolve_scale(color="independent", size="independent").configure_view(stroke=None)


# --------------------------------------------------------------------------- #
# Q2 — CAUSES THROUGHOUT THE YEAR (Arnau's Weekly + Two-Season Comparison)
# --------------------------------------------------------------------------- #
Q2_WIDTH, Q2_ROW_HEIGHT, SEASONS_WIDTH = 400, 64, 110
N_CAUSES = 10
OTHER_CAUSE = "Other causes"
LAST_CAUSE_YEAR = 2022
NO_AXIS = alt.Axis(labels=False, ticks=False, domain=False, grid=False, title=None)
Q2_COLORS = {**CAUSE_COLORS, OTHER_CAUSE: "#4D4D4D"}
Q2_Y_SCALE = alt.Scale(domain=[N_CAUSES + 1, 0], nice=False)
Q2_CAUSE_COLOR = alt.Color("Cause:N", scale=alt.Scale(domain=list(Q2_COLORS), range=list(Q2_COLORS.values())), legend=None)


def cause_scale(causes):
    return alt.Scale(domain=list(causes), range=[CAUSE_COLORS.get(c, "#999999") for c in causes])


@st.cache_data(show_spinner=False)
def build_q2_spec(default_y1="2012", default_y2="2022"):
    fires, _, _, _ = load_all_data()
    df = fires[fires["Year"] <= LAST_CAUSE_YEAR].copy()
    main = df["Cause"].value_counts().index[:N_CAUSES]
    d_dt = pd.to_datetime(df["date"])
    q2_df = pd.DataFrame({
        "Year": df["Year"].astype(str),
        "Week": ((d_dt.dt.dayofyear - 1) // 7 + 1).clip(upper=52),
        "Season": df["season"],
        "Cause": df["Cause"].where(df["Cause"].isin(main), OTHER_CAUSE),
    })

    order = main.tolist() + [OTHER_CAUSE]  # by total number of fires, like the Q3+Q4 bars
    years = sorted(q2_df["Year"].unique(), reverse=True)
    if default_y1 not in years:
        default_y1 = "2012"
    if default_y2 not in years:
        default_y2 = "2022"

    x_scale = alt.Scale(domain=[0.5, 52.5], nice=False)
    parts = {"Winter": [(0.5, 9), (48.5, 52.5)], "Spring": [(9, 22)], "Summer": [(22, 35.2)], "Autumn": [(35.2, 48.5)]}
    bands = (
        alt.Chart(pd.DataFrame([dict(Season=s, a=a, b=b) for s, ab in parts.items() for a, b in ab]))
        .transform_filter("datum.Season === season_a || datum.Season === season_b")
        .mark_rect(color="#F1F1EE").encode(x=alt.X("a:Q", axis=NO_AXIS, scale=x_scale), x2="b:Q")
    )
    icons = (
        alt.Chart(pd.DataFrame([dict(Season=s, x=sum(max(ab, key=lambda p: p[1] - p[0])) / 2, Name=f"{EMOJIS[s]} {s}") for s, ab in parts.items()]))
        .transform_filter("datum.Season === season_a || datum.Season === season_b")
        .mark_text(fontSize=12, color="#333").encode(x=alt.X("x:Q", axis=NO_AXIS, scale=x_scale), y=alt.value(-10), text="Name:N")
    )
    months = pd.DataFrame({"Week": [2.7 + 4.35 * m for m in range(12)], "Month": list("JFMAMJJASOND")})
    month_names = alt.Chart(months).mark_text(fontSize=11, color="#555").encode(
        x=alt.X("Week:Q", axis=NO_AXIS, scale=x_scale), y=alt.value(Q2_ROW_HEIGHT * len(order) + 10), text="Month:N"
    )
    rows = alt.Chart(pd.DataFrame({"Cause": order, "Row": range(len(order))})).transform_calculate(Zero="datum.Row + 1")
    zeros = rows.mark_rule(color="#BBB", strokeWidth=0.8).encode(y=alt.Y("Zero:Q", axis=NO_AXIS, scale=Q2_Y_SCALE))
    names = rows.mark_text(align="left", baseline="top", fontSize=11, fontWeight=600, dy=4).encode(
        x=alt.value(0), y=alt.Y("Row:Q", axis=NO_AXIS, scale=Q2_Y_SCALE), text="Cause:N"
    )

    counts = q2_df.groupby(["Year", "Cause", "Week"]).size()
    every_week = pd.MultiIndex.from_product([sorted(q2_df["Year"].unique()), order, range(1, 53)], names=counts.index.names)
    weekly = counts.reindex(every_week, fill_value=0).rename("Fires").reset_index()
    weekly["Row"] = weekly["Cause"].map(order.index)
    weekly["Date"] = (pd.Timestamp("2022-01-01") + pd.to_timedelta(7 * (weekly["Week"] - 1), unit="D")).dt.strftime("%d %b")

    shown = (
        alt.Chart(weekly[weekly["Fires"] > 0])
        .transform_filter("datum.Year === year_a || datum.Year === year_b")
        .transform_calculate(Order="datum.Year === year_a ? 1 : 2")
    )
    bars = (
        shown
        .transform_stack(stack="Fires", groupby=["Cause", "Week"], sort=[alt.SortField("Order")], as_=["from", "to"])
        .transform_joinaggregate(Max="max(to)", groupby=["Cause"])
        .transform_calculate(Bottom="datum.Row + 1 - 0.72 * datum.from / datum.Max", Top="datum.Row + 1 - 0.72 * datum.to / datum.Max")
        .mark_bar(size=Q2_WIDTH / 52 - 0.8)
        .encode(
            x=alt.X("Week:Q", axis=NO_AXIS, scale=x_scale),
            y=alt.Y("Bottom:Q", axis=NO_AXIS, scale=Q2_Y_SCALE), y2="Top:Q", color=Q2_CAUSE_COLOR,
            fillOpacity=alt.condition("datum.Order === 1", alt.value(1), alt.value(0.4)),
            tooltip=[alt.Tooltip("Cause:N", title="Cause"), alt.Tooltip("Year:N", title="Year"), alt.Tooltip("Date:N", title="Week of"), alt.Tooltip("Fires:Q", title="Fires")],
        )
    )
    totals = []
    for ord_i, left_x, shade in [(1, Q2_WIDTH - 62, 1), (2, Q2_WIDTH - 28, 0.4)]:
        tot = shown.transform_filter(f"datum.Order === {ord_i}").transform_aggregate(Total="sum(Fires)", groupby=["Cause", "Row"])
        x_v, y_v = alt.value(left_x), alt.Y("Row:Q", axis=NO_AXIS, scale=Q2_Y_SCALE)
        totals += [
            tot.mark_square(size=55, opacity=1, yOffset=9, fillOpacity=shade).encode(x=x_v, y=y_v, color=Q2_CAUSE_COLOR),
            tot.mark_text(align="left", fontSize=10, dx=6, dy=10, color="#333").encode(x=x_v, y=y_v, text="Total:Q"),
        ]
    cal_panel = alt.layer(bands + icons, zeros, bars, month_names, names, *totals).properties(
        width=Q2_WIDTH, height=Q2_ROW_HEIGHT * len(order),
        title=alt.TitleParams(alt.ExprRef("'Fires per week: ' + year_a + ' (dark), ' + year_b + ' (light)'"), anchor="start", subtitle=["Each cause has its own scale.", "Next to its name, the fires in the whole year"], subtitleColor="#555"),
    )

    s_idx = pd.MultiIndex.from_product([sorted(q2_df["Year"].unique()), SEASONS_METEO, order], names=["Year", "Season", "Cause"])
    scounts = q2_df.groupby(["Year", "Season", "Cause"]).size().reindex(s_idx, fill_value=0).rename("Fires").reset_index()
    scounts["Share"] = (scounts["Fires"] / scounts.groupby(["Year", "Season"])["Fires"].transform("sum")).fillna(0.0)
    scounts["Row"] = scounts["Cause"].map(order.index)
    scounts["Emoji"] = scounts["Season"].map(EMOJIS)

    sbase = (
        alt.Chart(scounts)
        .transform_filter("datum.Year === year_a || datum.Year === year_b")
        .transform_filter("datum.Season === season_a || datum.Season === season_b")
        .transform_calculate(Order="datum.Year === year_a ? 1 : 2")
        .transform_calculate(Middle="datum.Row + (datum.Order === 1 ? 0.36 : 0.78)")
    )
    sboth = (
        sbase.transform_calculate(A="datum.Season === season_a ? datum.Share : 0", B="datum.Season === season_b ? datum.Share : 0")
        .transform_aggregate(A="max(A)", B="max(B)", groupby=["Cause", "Year", "Order", "Middle"])
        .transform_calculate(label="datum.Year + ': ' + format(datum.A, '.0%') + ' -> ' + format(datum.B, '.0%')")
    )
    sy = alt.Y("Middle:Q", axis=NO_AXIS, scale=Q2_Y_SCALE)
    sx_sc = alt.Scale(domain=[0, max(float(scounts["Share"].max()) * 1.12, 0.1)], nice=False)
    sx_ax = alt.Axis(tickCount=3, format=".0%", gridColor="#EEE")
    slines = sboth.mark_rule(strokeWidth=3).encode(x=alt.X("A:Q", title=None, scale=sx_sc, axis=sx_ax), x2="B:Q", y=sy, color=alt.condition("datum.Order === 1", alt.value("#222"), alt.value("#B5B5B5")))
    slabels = sboth.mark_text(fontSize=10, dy=-13, color="#333").encode(x=alt.value(SEASONS_WIDTH / 2), y=sy, text="label:N")
    semojis = sbase.mark_text(fontSize=13).encode(
        x=alt.X("Share:Q", title=None, scale=sx_sc, axis=sx_ax), y=sy, text="Emoji:N",
        tooltip=[alt.Tooltip("Cause:N", title="Cause"), alt.Tooltip("Year:N"), alt.Tooltip("Season:N"), alt.Tooltip("Share:Q", title="Share of the season", format=".1%"), alt.Tooltip("Fires:Q", title="Fires")],
    )
    szeros = alt.Chart(pd.DataFrame({"Zero": range(1, len(order) + 1)})).mark_rule(color="#BBB", strokeWidth=0.8).encode(y=alt.Y("Zero:Q", axis=NO_AXIS, scale=Q2_Y_SCALE))
    sea_panel = alt.layer(szeros, slines, slabels, semojis).properties(
        width=SEASONS_WIDTH, height=Q2_ROW_HEIGHT * len(order),
        title=alt.TitleParams(alt.ExprRef("season_a + ' -> ' + season_b"), anchor="start", subtitle=["% of the season's", "fires in each year"], subtitleColor="#555"),
    )

    def _menu(name, val, opts, lbl):
        lbls = [f"{EMOJIS.get(o, '')} {o}".strip() for o in opts]
        return alt.param(name=name, value=val, bind=alt.binding_select(options=opts, labels=lbls, name=lbl))

    ch = (
        alt.hconcat(cal_panel, sea_panel, spacing=12)
        .add_params(
            _menu("year_a", default_y1, years, "Year 1 (dark): "),
            _menu("year_b", default_y2, years, "Year 2 (light): "),
            _menu("season_a", "Winter", SEASONS_METEO, "Season 1: "),
            _menu("season_b", "Summer", SEASONS_METEO, "Season 2: "),
        )
        .configure_view(stroke=None)
        .configure_title(fontSize=12.5, anchor="start")
    )
    return ch.to_dict(validate=False)


# --------------------------------------------------------------------------- #
# Q3 + Q4 JOINED — CHOROPLETH, SYMMETRIC COMARCA BARS, FIRE DOTS & TRIENNIUM DOTS
# --------------------------------------------------------------------------- #
SHARE_MIN, SHARE_MAX = 0.15, 0.60
SHARE_SCALE = alt.Scale(domain=[SHARE_MIN, SHARE_MAX], range=[0.55, 1], clamp=True)
BIG_MAP = 500
BAR_WIDTH = 325
BIG_PROJECTION = dict(type="mercator", center=[1.75, 41.7], scale=9000 * BIG_MAP / 520, translate=[BIG_MAP / 2, BIG_MAP / 2])
ALL_COMARQUES = "Catalonia"
SEL1 = f"datum['Comarca'] === (isArray(comarca_sel['Comarca']) ? comarca_sel['Comarca'][0] : comarca2 === '' ? '{ALL_COMARQUES}' : '')"
SEL2 = "datum['Comarca'] === comarca2"
EITHER = {"or": [SEL1, SEL2]}
HAS_COMARCA2 = "comarca2 !== ''"
SHOWN = f"(isArray(comarca_sel['Comarca']) ? comarca_sel['Comarca'][0] : '{ALL_COMARQUES}')"
YEARS_PER_BAR = 3
FIRES_PER_DOT = 10
CAUSE_PICKED = "isArray(causa_sel['Cause'])"
IS_PICKED = f"({CAUSE_PICKED} && datum['Cause'] === causa_sel['Cause'][0])"


def _aggregate_q3(data, comarca_names):
    order = data["Cause"].value_counts().index.tolist() if len(data) else list(CAUSE_COLORS.keys())
    for c in CAUSE_COLORS:
        if c not in order:
            order.append(c)
    data_all = pd.concat([data, data.assign(Comarca=ALL_COMARQUES)], ignore_index=True)
    all_names = comarca_names + [ALL_COMARQUES]

    counts = data_all.groupby(["Comarca", "Cause"]).size().rename("Fires")
    grid = pd.MultiIndex.from_product([all_names, order], names=["Comarca", "Cause"])
    counts = counts.reindex(grid, fill_value=0).reset_index()

    totals = data_all.groupby("Comarca").agg(Total=("Cause", "size"), TotalArea=("TotalArea", "sum"))
    top = counts.loc[counts.groupby("Comarca")["Fires"].idxmax()].set_index("Comarca")

    summary = pd.DataFrame(index=pd.Index(all_names, name="Comarca")).join(totals).fillna({"Total": 0, "TotalArea": 0})
    has_fires = summary["Total"] > 0
    summary["Cause"] = top["Cause"].where(has_fires)
    summary["Share"] = (top["Fires"] / summary["Total"]).where(has_fires)
    summary["Total"] = summary["Total"].astype(int)
    summary["TotalArea"] = summary["TotalArea"].round(1)
    summary["Stats"] = summary.apply(lambda r: (f"{r.Total:,} fire{'s' if r.Total != 1 else ''} · {r.TotalArea:,.0f} ha" if r.Total else "no fires"), axis=1)
    summary["CauseTxt"] = summary["Cause"].fillna("No fires")
    summary["ShareOp"] = summary["Share"].fillna(SHARE_MAX)
    summary["ShareTxt"] = summary["Share"].map(lambda v: "-" if pd.isna(v) else f"{v:.0%}")

    area = data_all.groupby(["Comarca", "Cause"])["TotalArea"].sum()
    counts["Area"] = area.reindex(grid, fill_value=0).to_numpy()
    for share_col, col in [("Share", "Fires"), ("AreaShare", "Area")]:
        c_tot = counts.groupby("Comarca")[col].transform("sum")
        counts[share_col] = (counts[col] / c_tot).fillna(0)
    return summary.reset_index(), counts, order


def build_q3_q4_chart(fires_sub):
    features = read_comarques(COMARQUES_FILE)
    names = sorted(f["properties"]["comarca"] for f in features)

    q3_data = fires_sub[["Year", "Cause", "Comarca", "TotalArea"]].dropna(subset=["Comarca", "Cause"]).reset_index(drop=True)
    pts_df = fires_sub.dropna(subset=["Lon", "Lat", "Cause"]).copy()
    points = pts_df[["Year", "Lon", "Lat", "Cause", "Municipality", "Comarca", "TotalArea", "CoordSource"]].rename(columns={"Lon": "lon", "Lat": "lat"}).copy()
    points[["lon", "lat"]] = points[["lon", "lat"]].round(4)

    summary, counts, order = _aggregate_q3(q3_data, names)
    causa_sel = alt.selection_point(name="causa_sel", fields=["Cause"], on="click", clear="dblclick", toggle=False)
    comarca_sel = alt.selection_point(name="comarca_sel", fields=["Comarca"], on="click", clear="dblclick", toggle=False, empty=False)
    comarca2 = alt.param(name="comarca2", value="", bind=alt.binding_select(options=[""] + names, labels=["(none)"] + names, name="Select comarca to compare:  "))

    comarca_tooltip = [
        alt.Tooltip("Comarca:N", title="Comarca"),
        alt.Tooltip("CauseTxt:N", title="Predominant cause"),
        alt.Tooltip("ShareTxt:N", title="Share of its fires"),
        alt.Tooltip("Total:Q", title="Total fires", format=","),
        alt.Tooltip("TotalArea:Q", title="Burned area (ha)", format=",.0f"),
    ]
    areas = alt.Chart(alt.NamedData("comarques_geo")).transform_lookup(
        lookup="properties.comarca",
        from_=alt.LookupData(summary, key="Comarca", fields=["Comarca", "CauseTxt", "ShareOp", "ShareTxt", "Total", "TotalArea"]),
    )
    map_domain = list(CAUSE_COLORS.keys()) + ["No fires"]
    map_range = list(CAUSE_COLORS.values()) + ["#E2E2E2"]
    choropleth = areas.mark_geoshape(stroke="white", strokeWidth=0.8).encode(
        color=alt.condition(CAUSE_PICKED, alt.value("#E6E6E3"), alt.Color("CauseTxt:N", scale=alt.Scale(domain=map_domain, range=map_range), legend=None)),
        fillOpacity=alt.condition(CAUSE_PICKED, alt.value(1), alt.FillOpacity("ShareOp:Q", scale=SHARE_SCALE, legend=None)),
        tooltip=comarca_tooltip,
    ).add_params(comarca_sel)

    f_pts = (
        alt.Chart(points).mark_circle().encode(
            longitude="lon:Q", latitude="lat:Q",
            color=alt.Color("Cause:N", scale=cause_scale(list(CAUSE_COLORS)), legend=None),
            size=alt.condition(CAUSE_PICKED, alt.value(22), alt.value(7)),
            tooltip=[
                alt.Tooltip("Municipality:N", title="Municipality"),
                alt.Tooltip("Comarca:N", title="Comarca"),
                alt.Tooltip("Year:O", title="Year"),
                alt.Tooltip("Cause:N", title="Cause"),
                alt.Tooltip("TotalArea:Q", title="Burned area (ha)", format=",.2f"),
            ],
        )
        .transform_filter({"param": "causa_sel", "empty": False})
        .encode(opacity=alt.condition(f"{SHOWN} === '{ALL_COMARQUES}' || datum['Comarca'] === {SHOWN}", alt.value(0.75), alt.value(0.12)))
    )

    outline_1 = areas.transform_filter(SEL1).mark_geoshape(fill=None, stroke="#111", strokeWidth=2.5)
    outline_2 = areas.transform_filter(SEL2).mark_geoshape(fill=None, stroke="#111", strokeWidth=2.5, strokeDash=[6, 3])

    note_overlay = (
        alt.Chart(pd.DataFrame({"text": ["2023–2024 fires (Generalitat) are plotted at their municipality centroid"]}))
        .transform_filter(f"{CAUSE_PICKED} && causa_sel['Cause'][0] === 'No Data'")
        .mark_text(fontSize=11, fontWeight="bold", color="#333")
        .encode(text="text:N", x=alt.value(BIG_MAP / 2), y=alt.value(10))
    )

    map_title = alt.TitleParams(alt.ExprRef(f"{CAUSE_PICKED} ? 'Where did the fires start? ' + causa_sel['Cause'][0] + ' *' : 'Predominant cause of fires per comarca'"))
    big_map = ((choropleth + f_pts + outline_1 + outline_2).project(**BIG_PROJECTION) + note_overlay).properties(width=BIG_MAP, height=BIG_MAP, title=map_title)

    grad = alt.Gradient(gradient="linear", x1=0, x2=1, y1=0, y2=0, stops=[alt.GradientStop(color="rgba(68,68,68,0.55)", offset=0), alt.GradientStop(color="rgba(68,68,68,1)", offset=1)])
    strength_leg = alt.Chart(pd.DataFrame({"lo": [SHARE_MIN], "hi": [SHARE_MAX]})).mark_rect(color=grad).encode(
        x=alt.X("lo:Q", title=["Share of fires due to the predominant cause"], scale=alt.Scale(domain=[SHARE_MIN, SHARE_MAX], nice=False), axis=alt.Axis(values=[0.2, 0.3, 0.4, 0.5, 0.6], format=".0%", grid=False, labelFontSize=10, titleFontSize=11, titleFontWeight="normal")),
        x2="hi:Q",
    )
    left_map = alt.vconcat(big_map, strength_leg, spacing=6, center=False)

    # Header + Symmetric clickable bars
    head = alt.Chart(summary)
    def _htexts(flt, align, xv):
        kw = dict(align=align, baseline="top", x=xv)
        return [
            head.transform_filter(flt).mark_text(fontSize=13.5, fontWeight="bold", y=0, **kw).encode(text="Comarca:N"),
            head.transform_filter(flt).mark_text(fontSize=11, color="#555", y=19, **kw).encode(text="Stats:N"),
        ]
    hdr_p = alt.layer(*_htexts(SEL1, "right", BAR_WIDTH), *_htexts(SEL2, "left", 0)).properties(width=BAR_WIDTH, height=38)

    base_b = alt.Chart(counts.assign(Neg=-counts["Fires"]))
    yb = alt.Y("Cause:N", sort=order, title=None, axis=alt.Axis(labelLimit=225, labelFontSize=10.8, orient="left", ticks=False, domain=False, labelPadding=6))
    cb = alt.Color("Cause:N", scale=cause_scale(CAUSE_COLORS), legend=None)
    xb_ax = alt.Axis(title="Number of fires", grid=True, tickCount=6, labelFontSize=10, labelExpr="datum.value % 1 === 0 ? format(abs(datum.value), ',d') : ''")
    b_tip = [
        alt.Tooltip("Comarca:N", title="Comarca"), alt.Tooltip("Cause:N", title="Cause"),
        alt.Tooltip("Fires:Q", title="Fires", format=","), alt.Tooltip("Share:Q", title="Share of its fires", format=".1%"),
        alt.Tooltip("Area:Q", title="Burned area (ha)", format=",.1f"), alt.Tooltip("AreaShare:Q", title="Share of its burned area", format=".1%"),
    ]
    def _dom(fld, *flts):
        ch_d = base_b
        for f in flts:
            ch_d = ch_d.transform_filter(f)
        return ch_d.transform_calculate(Edge=f"datum.{fld} * 1.12").mark_point(opacity=0).encode(y=yb, x="Edge:Q")

    doms = [_dom("Fires", SEL1), _dom("Neg", SEL2), _dom("Fires", HAS_COMARCA2, EITHER), _dom("Neg", HAS_COMARCA2, EITHER)]
    zero_r = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#111", strokeWidth=2).encode(x="x:Q")
    sides = [(SEL1, "Fires", "left", 3), (SEL2, "Neg", "right", -3)]
    b_marks = [base_b.transform_filter(flt).mark_bar().encode(y=yb, x=alt.X(f"{fld}:Q", axis=xb_ax), color=cb, tooltip=b_tip) for flt, fld, _, _ in sides]
    b_lbls = [base_b.transform_filter(flt).mark_text(align=al, dx=dx, fontSize=9.8).encode(y=yb, x=f"{fld}:Q", text=alt.Text("Fires:Q", format=",")) for flt, fld, al, dx in sides]
    click_rows = alt.Chart(pd.DataFrame({"Cause": order})).mark_bar(color="#DDDDDD", cursor="pointer", tooltip=None).encode(
        y=alt.Y("Cause:N", sort=order), x=alt.value(0), x2=alt.value(BAR_WIDTH),
        opacity=alt.condition(causa_sel, alt.value(1), alt.value(0), empty=False),
    ).add_params(causa_sel)

    joined_b = (click_rows + alt.layer(*doms, *b_marks, zero_r, *b_lbls).properties(width=BAR_WIDTH, height=BIG_MAP - 60)).properties(width=BAR_WIDTH, height=BIG_MAP - 60)
    bars_col = alt.vconcat(hdr_p, joined_b, spacing=4).properties(
        title=alt.TitleParams(
            "Fires per cause", anchor="start", subtitleColor="#555",
            subtitle=[
                "Click a comarca on the map, and use the dropdown to compare it with another",
                "Click a cause to see its fires on the map · double-click to reset",
            ],
        )
    )
    top_q34 = alt.hconcat(left_map, bars_col, spacing=18)

    # Bottom 3-year cause dot-bars
    all_periods = [f"{y}-{y + YEARS_PER_BAR - 1}" for y in range(1998, 2025, YEARS_PER_BAR)]
    if len(fires_sub) > 0:
        st_yr = fires_sub["Year"] - (fires_sub["Year"] - 1998) % YEARS_PER_BAR
        d_data = fires_sub.assign(Period=st_yr.astype(str) + "-" + (st_yr + YEARS_PER_BAR - 1).astype(str))
        d_data = pd.concat([d_data, d_data.assign(Comarca=ALL_COMARQUES)], ignore_index=True)
        d_counts = d_data.groupby(["Comarca", "Period", "Cause"]).size().rename("Fires").reset_index()
        c_ord = fires_sub["Cause"].value_counts().index.tolist()
        d_counts["Rank"] = d_counts["Cause"].map(c_ord.index)
        max_p_fires = max(int(d_counts[d_counts["Comarca"] == ALL_COMARQUES].groupby("Period")["Fires"].sum().max()), 100)
    else:
        d_counts = pd.DataFrame(columns=["Comarca", "Period", "Cause", "Fires", "Rank"])
        max_p_fires = 100

    dots_w, dots_per_row = BIG_MAP + 505, 14
    fires_per_dot = f"({SHOWN} === '{ALL_COMARQUES}' ? {FIRES_PER_DOT} : 1)"
    dot_size = dots_w / len(all_periods) * 0.9 / dots_per_row
    n_dot_rows = max(max_p_fires / FIRES_PER_DOT / dots_per_row, 6.0)

    xd = alt.X("Period:N", title=None, scale=alt.Scale(domain=all_periods, paddingInner=0.1, paddingOuter=0.05), axis=alt.Axis(labelAngle=0, ticks=False, labelExpr="datum.label + (datum.label === '2022-2024' ? ' **' : '')"))
    yd = alt.Y("row:Q", axis=None, scale=alt.Scale(domain=[-0.6, n_dot_rows + 3], nice=False))
    shown_d = alt.Chart(d_counts).transform_filter(f"datum['Comarca'] === {SHOWN}")

    dots_m = (
        shown_d
        .transform_calculate(Place=f"{IS_PICKED} ? -1 : datum.Rank")
        .transform_stack(stack="Fires", groupby=["Period"], sort=[alt.SortField("Place")], as_=["from", "to"])
        .transform_calculate(dot=f"sequence(round(datum.from / {fires_per_dot}), round(datum.to / {fires_per_dot}))")
        .transform_flatten(["dot"])
        .transform_calculate(col=f"datum.dot % {dots_per_row}", row=f"floor(datum.dot / {dots_per_row})")
        .mark_circle(size=(dot_size * 0.88) ** 2, stroke="transparent", strokeWidth=2, cursor="pointer")
        .encode(
            x=xd, y=yd,
            xOffset=alt.XOffset("col:O", scale=alt.Scale(domain=list(range(dots_per_row)))),
            color=alt.Color("Cause:N", scale=cause_scale(list(CAUSE_COLORS)), legend=None),
            opacity=alt.condition(f"!{CAUSE_PICKED} || {IS_PICKED}", alt.value(1), alt.value(0.25)),
            tooltip=[alt.Tooltip("Period:N", title="Years"), alt.Tooltip("Cause:N", title="Cause"), alt.Tooltip("Fires:Q", title="Fires", format=",")],
        )
        .add_params(causa_sel)
    )
    tots_m = (
        shown_d
        .transform_calculate(FiresPicked=f"{IS_PICKED} ? datum.Fires : 0")
        .transform_aggregate(Total="sum(Fires)", Picked="sum(FiresPicked)", groupby=["Period"])
        .transform_calculate(
            row=f"ceil(datum.Total / {fires_per_dot} / {dots_per_row})",
            label=f"({CAUSE_PICKED} ? format(datum.Picked, ',') + ' of ' : '') + format(datum.Total, ',') + ({CAUSE_PICKED} ? '' : ' fires')",
        )
        .mark_text(fontSize=10.5, fontWeight="bold", baseline="bottom")
        .encode(x=xd, y=yd, text="label:N")
    )
    dots_p = (dots_m + tots_m).properties(
        width=dots_w, height=max(145, (n_dot_rows + 3.6) * dot_size),
        title=alt.TitleParams(
            alt.ExprRef(f"'Fires every {YEARS_PER_BAR} years in ' + {SHOWN} + ({CAUSE_PICKED} ? ': ' + causa_sel['Cause'][0] : '') + ' (1 dot = ' + ({fires_per_dot} === 1 ? '1 fire)' : '{FIRES_PER_DOT} fires)')"),
            subtitle="Click a dot to select its cause, double-click to see all of them", subtitleColor="#555",
        ),
    )

    n_cent = int((fires_sub["CoordSource"] == "municipality_centroid").sum())
    no_cause = int((fires_sub["Cause"] == "No Data").sum())
    foot_notes = [
        f"* {n_cent:,} fires without their own coordinates (all 2023–2024 Generalitat fires and a few older records) are mapped at their municipality centroid.",
        f"** The Generalitat source gives no cause data for the {no_cause:,} fires of 2023–2024 (\"No Data\").",
    ]

    return (
        alt.vconcat(top_q34, dots_p, spacing=14)
        .add_params(comarca2)
        .properties(
            datasets={"comarques_geo": features},
            title=alt.TitleParams(foot_notes, orient="bottom", anchor="start", offset=10, fontSize=10.5, fontWeight="normal", color="#555"),
        )
        .configure_view(stroke=None)
        .configure_title(fontSize=13, anchor="start")
    )


@st.cache_data(show_spinner=False)
def get_cached_q3_q4_spec(mask_bytes):
    fires, _, _, _ = load_all_data()
    mask = np.frombuffer(mask_bytes, dtype=bool)
    return build_q3_q4_chart(fires[mask]).to_dict(validate=False)


# --------------------------------------------------------------------------- #
# PAGE LAYOUT (SINGLE BORDERLESS SHARED CANVAS: Q1 | Q5 ON TOP, Q3+Q4 | Q2 BELOW)
# --------------------------------------------------------------------------- #
fires_all, daily_all, climate_q, loocv = load_all_data()
ALL_YEARS = sorted(fires_all["year"].unique().tolist())
NONE_OPT = "— None (2 periods) —"

DEFAULTS = {
    "yr_win": (1998, 2024),
    "scope_mode": "GLOBAL",
    "q1_mode": "Years",
    "q1_sea_sub": "3 different seasons",
    "q1_mon_sub": "3 different months",
    "q1_norm": False,
    "q5_metric": "Fires / day",
    "q5_min_ha": 50,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


def reset_all():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    for k in [k for k in st.session_state.keys() if str(k).startswith(("pick_", "sg_"))]:
        del st.session_state[k]


# Header Row: Title & Authors | Compact Inline KPIs | About / Texts / Reset
hdr_l, hdr_kpi, hdr_btn = st.columns([2.1, 3.6, 1.3], vertical_alignment="center")
with hdr_l:
    st.markdown(
        '<div class="page-title">Forest fires in Catalonia, 1998–2024</div>'
        '<div class="page-authors">Marc Pascual Ribera and Arnau Vila Bartoló</div>',
        unsafe_allow_html=True,
    )
kpi_slot = hdr_kpi.empty()
with hdr_btn:
    b1, b2, b3 = st.columns([1.0, 1.35, 0.95])
    with b1:
        with st.popover("About", use_container_width=True):
            loocv_txt = ""
            if loocv:
                tx, p30 = loocv["tmax_daily_c"], loocv["ppt_30d_mm"]
                loocv_txt = f"\n- **LOOCV (NN → IDW):** Tmax RMSE `{tx['nn_rmse']} → {tx['idw_rmse']}°C` · 30d Rain RMSE `{p30['nn_rmse']} → {p30['idw_rmse']} mm`."
            st.markdown(
                f"""
**Authors:** Marc Pascual Ribera and Arnau Vila Bartoló  
**Course:** Information Visualization (UPC) — Project 2  
- **Unified Dataset:** 16,418 wildfires (Ministry 1998–2022 + Generalitat 2023–2024 mapped to official ICGC municipality centroids) + 75 Meteo.cat daily stations (`9,862` calendar days, `3,993` zero-fire days).{loocv_txt}
- **2023–2024 Causes & Coordinates:** Explicitly isolated as `No Data` / `Not reported (2023–24)` so `Unknown` is never artificially inflated, and geocoded to municipality centroids so recent fires remain visible on the Q4 map and Q5 climate scatter.
- **Q5 Climate Basis:** Antecedent 60-day rainfall up to day `t−1` (Spearman `r = −0.35`) and empirical 27-year Catalonia hot-dry quartiles (`Tmax ≥ P75 = {climate_q['tmax_p75']}°C` & `Prior 60d rain < P25 = {climate_q['ppt60_p25']:.1f} mm`).
                """
            )
    with b2:
        with st.popover("Texts (≤200w)", use_container_width=True):
            st.markdown(
                """
**Q1 (189w):** This multiview visualization answers Q1 by comparing burned area and wildfire counts across up to three selectable periods (triennia, years, meteorological seasons, months, or custom date ranges) alongside a nine triennia overview. Meteorological seasons are used instead of astronomical ones to avoid splitting months. After rejecting dual Y axes for creating deceptive intersections, we extended our Project 1 Q4 design using five colorblind safe fire magnitude classes (<1 ha to >500 ha). Mirrored stacked burned area bars (left) and an adaptive frequency dot matrix (right; 1:1 for >500 ha megafires, classified as GIF by MITECO and the Generalitat, and dynamic scaling for smaller fires) are bridged by centered mean severity (ha/fire) and forest cover donuts. Below, two concentric ring charts preserve the same left to right order, showing burned area via symlog luminance and total fires via square root luminance to break periods into subperiods (primarily months or seasons). Radial distortion is not problematic because values are encoded through color luminance rather than arc size, and a wide hollow inner circle minimizes relative radius differences. Users select periods, toggle annual (/yr) normalization for fair comparisons across different time durations, and use universal cross hover to link totals with subperiod patterns.

---
**Q2 (193w):** For this visualization, one of the main tasks we wanted to accomplish is to show how different causes have the majority of their fires at distinct seasons of the year (for example, accidental causes peak in winter while lightning peaks in summer). To allow this comparison, we plotted aligned weekly bar charts per cause on top of one another with independent vertical scales so seasonal trends remain legible across rare and frequent causes, while hovering reveals exact weekly counts. Users select two years to compare (darker vs. lighter tone) and two seasons on the right-hand connected emoji dot plot, showing each cause's share of seasonal fires across both years.

---
**Q3 & Q4 (185w):** Q3 and Q4 share the same Catalonia comarques map and 17-cause colorblind-safe palette in a single cross-interactive view. Without a selected cause, the choropleth colors each comarca by its predominant cause and encodes its share via fill opacity (15%–60%), paired with a symmetric horizontal bar chart comparing Catalonia or up to two selected comarques (map click = solid outline/right bars; dropdown = dashed outline/left bars). Clicking any cause on the bars or on the triennial dot chart below turns the map neutral grey and plots individual fires (with 2023–2024 Generalitat records placed at municipality centroids), fading fires outside a clicked comarca.

---
**Q5 (190w):** This coordinated two panel visualization answers Q5 by linking regional wildfire risk with local climatic conditions for individual high impact fires across any selectable time period. After rejecting an unnormalized raw fire count heatmap that suffered from base rate bias (making rare extreme hot dry days appear deceptively calm), we designed Panel A as a base rate normalized risk matrix. It classifies all 9,862 Catalonia calendar days from 1998 to 2024 (including 3,993 zero fire days) by regional mean daily maximum temperature and strictly antecedent 60 day rainfall (empirically the strongest drought window), displaying fires per day or burned hectares per 100 days on linear scales. Panel B provides details on demand by plotting individual fires above a selectable size threshold at each fire's exact local IDW climate (k=4, p=2, validated via LOOCV) on a linear rainfall axis. Circle area encodes burned hectares and color reuses Q1 magnitude classes for consistency, while a dashed box marks Catalonia's empirical hot dry quartile (Tmax ≥ 26.5°C and prior 60 day rain < 58 mm). Users filter years, switch metrics or thresholds, and click any Panel A cell to cross filter Panel B.

---
**Final Visualization (182w):** The final layout organizes all five questions by analytical dimension on a single borderless canvas: the top row pairs temporal regimes (Q1) side-by-side with daily and local IDW climatic drivers (Q5), while the bottom row pairs territorial and event-level cause patterns (Q3+Q4) with weekly and seasonal cause dynamics (Q2). Visual consistency is enforced through two non-overlapping colorblind-safe systems—a five-class luminance ramp linking Q1 fire magnitudes to Q5B events, and a 17-cause brightness-varied palette shared identically across Q2, Q3, and Q4—with menus placed directly above the views they control and titles updating dynamically. A shared temporal scope bar links the top and bottom rows: filtering the global year window or syncing to Q1's selected periods updates KPIs, Q5's base-rate matrix and local IDW events, and Q3+Q4's comarca predominance and fire map simultaneously.
                """
            )
    with b3:
        st.button("Reset", on_click=reset_all, use_container_width=True)

# Reserved slot for single compact top time/scope bar (no titles, no boxes)
ctrl_slot = st.container()
yr_range = st.session_state.get("yr_win", DEFAULTS["yr_win"])

st.markdown('<hr class="row-sep">', unsafe_allow_html=True)

# =========================================================================== #
# TOP ROW: Q1 (Left) & Q5 (Right) — SIDE BY SIDE, BORDERLESS
# =========================================================================== #
top_left, top_right = st.columns([1.03, 0.97], gap="medium")

with top_left:
    st.markdown('<div class="sec-hdr">Q1. Fires and burned area across selected periods and subperiods</div>', unsafe_allow_html=True)

    # Block 1 inline: Tag + Period Type radio + /yr toggle
    b1_tag, b1_rad, b1_tog = st.columns([0.55, 4.35, 1.1], vertical_alignment="center")
    b1_tag.markdown('<span class="blk-tag">Block 1</span>', unsafe_allow_html=True)
    q1_mode = b1_rad.radio(
        "Period Type",
        ["Overview (9 Triennia)", "Triennia", "Years", "Seasons", "Months", "Date Ranges"],
        horizontal=True,
        label_visibility="collapsed",
        key="q1_mode",
    )
    q1_norm = b1_tog.toggle("Per Year (/yr)", key="q1_norm")

    sub_mode = None
    season_months_only = None

    if q1_mode == "Overview (9 Triennia)":
        f_ov_mask = (fires_all["year"] >= yr_range[0]) & (fires_all["year"] <= yr_range[1])
        d_ov_mask = (daily_all["year"] >= yr_range[0]) & (daily_all["year"] <= yr_range[1])
        top_specs = [
            {
                "label": lbl, "short_label": lbl,
                "mask": f_ov_mask & (fires_all["year"] >= y0) & (fires_all["year"] <= y1),
                "daily_mask": d_ov_mask & (daily_all["year"] >= y0) & (daily_all["year"] <= y1),
                "n_years": float(max(min(y1, yr_range[1]) - max(y0, yr_range[0]) + 1, 1)),
                "days": 365.25 * float(max(min(y1, yr_range[1]) - max(y0, yr_range[0]) + 1, 1)),
                "meta": {},
            }
            for lbl, y0, y1 in TRIENNIA_DEFS if y1 >= yr_range[0] and y0 <= yr_range[1]
        ]
        ring_specs = [{
            "label": f"Total {yr_range[0]}–{yr_range[1]}", "short_label": f"{yr_range[0]}–{yr_range[1]}",
            "mask": f_ov_mask, "daily_mask": d_ov_mask,
            "n_years": float(max(yr_range[1] - yr_range[0] + 1, 1)),
            "days": 365.25 * float(max(yr_range[1] - yr_range[0] + 1, 1)),
            "meta": {},
        }]
    elif q1_mode == "Triennia":
        t_map = {lbl: (y0, y1) for lbl, y0, y1 in TRIENNIA_DEFS}
        c1, c2, c3 = st.columns(3)
        r1 = c1.selectbox("Ring 1", TRIENNIA_LABELS, index=0, key="pick_tri_1")
        r2 = c2.selectbox("Ring 2", TRIENNIA_LABELS, index=4, key="pick_tri_2")
        r3 = c3.selectbox("Ring 3", TRIENNIA_LABELS + [NONE_OPT], index=8, key="pick_tri_3")
        ts = list(dict.fromkeys([x for x in (r1, r2, r3) if x != NONE_OPT]))
        top_specs = ring_specs = [
            {
                "label": lbl, "short_label": lbl,
                "mask": (fires_all["year"] >= t_map[lbl][0]) & (fires_all["year"] <= t_map[lbl][1]),
                "daily_mask": (daily_all["year"] >= t_map[lbl][0]) & (daily_all["year"] <= t_map[lbl][1]),
                "n_years": 3.0, "days": 1095.75, "meta": {},
            }
            for lbl in ts
        ]
    elif q1_mode == "Years":
        c1, c2, c3 = st.columns(3)
        r1 = c1.selectbox("Ring 1", ALL_YEARS, index=ALL_YEARS.index(1998), key="pick_yr_1")
        r2 = c2.selectbox("Ring 2", ALL_YEARS, index=ALL_YEARS.index(2012), key="pick_yr_2")
        r3 = c3.selectbox("Ring 3", ALL_YEARS + [NONE_OPT], index=ALL_YEARS.index(2022), key="pick_yr_3")
        ys = [int(x) for x in dict.fromkeys([x for x in (r1, r2, r3) if x != NONE_OPT])]
        top_specs = ring_specs = [
            {"label": str(y), "short_label": str(y), "mask": fires_all["year"] == y, "daily_mask": daily_all["year"] == y, "n_years": 1.0, "days": 365.25, "meta": {"year": y}}
            for y in ys
        ]
    elif q1_mode == "Seasons":
        sub_mode = st.radio("Season Mode", ["3 different seasons", "Same season across 3 years"], horizontal=True, label_visibility="collapsed", key="q1_sea_sub")
        if sub_mode == "3 different seasons":
            c1, c2, c3, c4 = st.columns([1, 1, 1, 1.4])
            s1 = c1.selectbox("Ring 1", SEASONS_METEO, index=1, key="pick_sea_1")
            s2 = c2.selectbox("Ring 2", SEASONS_METEO, index=2, key="pick_sea_2")
            s3 = c3.selectbox("Ring 3", SEASONS_METEO + [NONE_OPT], index=3, key="pick_sea_3")
            w0, w1 = c4.slider("Years", 1998, 2024, (1998, 2024), key="pick_sea_win")
            seas = list(dict.fromkeys([x for x in (s1, s2, s3) if x != NONE_OPT]))
            ny, yl = float(w1 - w0 + 1), f"{str(w0)[2:]}–{str(w1)[2:]}"
            top_specs = ring_specs = [
                {
                    "label": f"{s} ({yl})", "short_label": f"{s} ({yl})",
                    "mask": fires_all["month"].isin(SEASON_MONTHS[s]) & (fires_all["year"] >= w0) & (fires_all["year"] <= w1),
                    "daily_mask": daily_all["month"].isin(SEASON_MONTHS[s]) & (daily_all["year"] >= w0) & (daily_all["year"] <= w1),
                    "n_years": ny, "days": 91.0 * ny, "meta": {"season": s},
                }
                for s in seas
            ]
        else:
            cs, cy1, cy2, cy3 = st.columns([1.1, 1, 1, 1])
            chosen_sea = cs.selectbox("Season", SEASONS_METEO, index=2, key="pick_sea_one")
            season_months_only = SEASON_MONTHS[chosen_sea]
            y1 = cy1.selectbox("Ring 1", ALL_YEARS, index=ALL_YEARS.index(1998), key="pick_seayr_1")
            y2 = cy2.selectbox("Ring 2", ALL_YEARS, index=ALL_YEARS.index(2012), key="pick_seayr_2")
            y3 = cy3.selectbox("Ring 3", ALL_YEARS + [NONE_OPT], index=ALL_YEARS.index(2022), key="pick_seayr_3")
            ys = [int(x) for x in dict.fromkeys([x for x in (y1, y2, y3) if x != NONE_OPT])]
            top_specs = ring_specs = [
                {
                    "label": f"{chosen_sea} {y}", "short_label": f"{chosen_sea[:3]} {y}",
                    "mask": (fires_all["year"] == y) & fires_all["month"].isin(SEASON_MONTHS[chosen_sea]),
                    "daily_mask": (daily_all["year"] == y) & daily_all["month"].isin(SEASON_MONTHS[chosen_sea]),
                    "n_years": 1.0, "days": 91.0, "meta": {"season": chosen_sea, "year": y},
                }
                for y in ys
            ]
    elif q1_mode == "Months":
        sub_mode = st.radio("Month Mode", ["3 different months", "Same month across 3 years"], horizontal=True, label_visibility="collapsed", key="q1_mon_sub")
        if sub_mode == "3 different months":
            c1, c2, c3, c4 = st.columns([1, 1, 1, 1.4])
            m1 = c1.selectbox("Ring 1", MONTHS_ORDER, index=1, format_func=lambda m: MONTH_LONG[m], key="pick_mon_1")
            m2 = c2.selectbox("Ring 2", MONTHS_ORDER, index=6, format_func=lambda m: MONTH_LONG[m], key="pick_mon_2")
            m3 = c3.selectbox("Ring 3", MONTHS_ORDER + [NONE_OPT], index=7, format_func=lambda m: m if m == NONE_OPT else MONTH_LONG[m], key="pick_mon_3")
            w0, w1 = c4.slider("Years", 1998, 2024, (1998, 2024), key="pick_mon_win")
            ms = [int(x) for x in dict.fromkeys([x for x in (m1, m2, m3) if x != NONE_OPT])]
            ny, yl = float(w1 - w0 + 1), f"{str(w0)[2:]}–{str(w1)[2:]}"
            top_specs = ring_specs = [
                {
                    "label": f"{MONTH_SHORT[m]} ({yl})", "short_label": f"{MONTH_SHORT[m]} ({yl})",
                    "mask": (fires_all["month"] == m) & (fires_all["year"] >= w0) & (fires_all["year"] <= w1),
                    "daily_mask": (daily_all["month"] == m) & (daily_all["year"] >= w0) & (daily_all["year"] <= w1),
                    "n_years": ny, "days": 30.44 * ny, "meta": {"month": m},
                }
                for m in ms
            ]
        else:
            cm, cy1, cy2, cy3 = st.columns([1.1, 1, 1, 1])
            chosen_m = cm.selectbox("Month", MONTHS_ORDER, index=6, format_func=lambda m: MONTH_LONG[m], key="pick_mon_one")
            y1 = cy1.selectbox("Ring 1", ALL_YEARS, index=ALL_YEARS.index(1998), key="pick_monyr_1")
            y2 = cy2.selectbox("Ring 2", ALL_YEARS, index=ALL_YEARS.index(2012), key="pick_monyr_2")
            y3 = cy3.selectbox("Ring 3", ALL_YEARS + [NONE_OPT], index=ALL_YEARS.index(2022), key="pick_monyr_3")
            ys = [int(x) for x in dict.fromkeys([x for x in (y1, y2, y3) if x != NONE_OPT])]
            top_specs = ring_specs = [
                {
                    "label": f"{MONTH_SHORT[chosen_m]} {y}", "short_label": f"{MONTH_SHORT[chosen_m]} {y}",
                    "mask": (fires_all["year"] == y) & (fires_all["month"] == chosen_m),
                    "daily_mask": (daily_all["year"] == y) & (daily_all["month"] == chosen_m),
                    "n_years": 1.0, "days": 30.44, "meta": {"month": chosen_m, "year": y},
                }
                for y in ys
            ]
    else:
        min_d, max_d = dt.date(1998, 1, 1), dt.date(2024, 12, 31)
        c1, c2, c3 = st.columns(3)
        r1 = c1.date_input("Ring 1", value=(dt.date(1998, 1, 1), dt.date(2006, 12, 31)), min_value=min_d, max_value=max_d, key="pick_dr_1")
        r2 = c2.date_input("Ring 2", value=(dt.date(2007, 1, 1), dt.date(2015, 12, 31)), min_value=min_d, max_value=max_d, key="pick_dr_2")
        r3 = c3.date_input("Ring 3", value=(dt.date(2016, 1, 1), dt.date(2024, 12, 31)), min_value=min_d, max_value=max_d, key="pick_dr_3")

        def _norm_dr(r, fb0, fb1):
            def _cl(d):
                return min(max(d, min_d), max_d)
            if isinstance(r, (tuple, list)):
                if len(r) == 2 and r[0] is not None and r[1] is not None:
                    a, b = _cl(r[0]), _cl(r[1])
                    return (min(a, b), max(a, b))
                if len(r) == 1 and r[0] is not None:
                    a = _cl(r[0])
                    return (a, a)
                return (fb0, fb1)
            if isinstance(r, dt.date):
                a = _cl(r)
                return (a, a)
            return (fb0, fb1)

        chosen = list(dict.fromkeys([
            _norm_dr(r1, dt.date(1998, 1, 1), dt.date(2006, 12, 31)),
            _norm_dr(r2, dt.date(2007, 1, 1), dt.date(2015, 12, 31)),
            _norm_dr(r3, dt.date(2016, 1, 1), dt.date(2024, 12, 31)),
        ]))
        used_shorts, top_specs = {}, []
        for d0, d1 in chosen:
            base_s = d0.strftime("%d %b %y") if d0 == d1 else (
                f"{d0.strftime('%d %b %y')}–{d1.strftime('%d %b %y')}" if ((d1 - d0).days <= 90 or (d0.year == d1.year and d0.month == d1.month))
                else f"{d0.strftime('%b %y')}–{d1.strftime('%b %y')}"
            )
            cnt = used_shorts.get(base_s, 0) + 1
            used_shorts[base_s] = cnt
            s_lbl = base_s if cnt == 1 else f"{base_s} ({cnt})"
            top_specs.append({
                "label": f"{d0.strftime('%Y-%m-%d')} → {d1.strftime('%Y-%m-%d')}",
                "short_label": s_lbl,
                "mask": (fires_all["date_dt"] >= pd.Timestamp(d0)) & (fires_all["date_dt"] <= pd.Timestamp(d1)),
                "daily_mask": (daily_all["date_dt"] >= pd.Timestamp(d0)) & (daily_all["date_dt"] <= pd.Timestamp(d1)),
                "n_years": max((d1 - d0).days + 1, 1) / 365.25,
                "days": float(max((d1 - d0).days + 1, 1)),
                "meta": {"single_month": (d0.year == d1.year and d0.month == d1.month)},
            })
        ring_specs = top_specs

    # Block 2 inline: "Block 2" tag + buttons right beside it on the same line
    allowed_g = allowed_wheel_grans(q1_mode, sub_mode, ring_specs)
    def _gran_fmt(g):
        if g == "Months":
            return f"Months ({len(season_months_only)})" if season_months_only else "Months (12 + seasons)"
        if g == "Seasons":
            return "Seasons (4 meteo)"
        return g

    b2_tag, b2_rad = st.columns([0.55, 5.45], vertical_alignment="center")
    b2_tag.markdown('<span class="blk-tag">Block 2</span>', unsafe_allow_html=True)
    sub_gran = b2_rad.radio(
        "Ring Breakdown",
        allowed_g,
        index=0,
        horizontal=True,
        format_func=_gran_fmt,
        label_visibility="collapsed",
        key=f"sg_{q1_mode}_{sub_mode}_{'_'.join(allowed_g)}",
    )

    render_altair(
        build_q1_chart(
            fires_all, top_specs, ring_specs,
            sub_gran=sub_gran, season_months_only=season_months_only,
            normalize_per_year=q1_norm, width_total=755,
        ),
        key="q1_vega",
    )

# Populate top borderless slider + scope bar (no verbose titles)
is_ov = (q1_mode == "Overview (9 Triennia)")
scope_opts = ["GLOBAL", "Q1_ALL"] if is_ov else ["GLOBAL", "Q1_ALL"] + [f"Q1_{i + 1}" for i in range(len(top_specs))]
if st.session_state.get("scope_mode") not in scope_opts:
    st.session_state["scope_mode"] = "Q1_ALL"

_num_badges = ["①", "②", "③"]
def _scope_fmt(opt):
    if opt == "GLOBAL":
        return f"Slider ({yr_range[0]}–{yr_range[1]})"
    if opt == "Q1_ALL":
        return "Q1 Window" if is_ov else "All Q1 Periods"
    idx = int(opt.split("_")[1]) - 1
    return f"{_num_badges[idx]} {top_specs[idx]['short_label']}"

with ctrl_slot:
    gc1, gc2 = st.columns([2.2, 3.4], vertical_alignment="center")
    yr_range = gc1.slider(
        "Time Window",
        1998, 2024,
        label_visibility="collapsed",
        key="yr_win",
    )
    scope_mode = gc2.radio(
        "Active Scope",
        scope_opts,
        horizontal=True,
        format_func=_scope_fmt,
        label_visibility="collapsed",
        key="scope_mode",
    )

# Compute Active Temporal Scope (filters KPIs, Q5, and Q3+Q4!)
if scope_mode == "Q1_ALL":
    active_f_mask = pd.Series(False, index=fires_all.index)
    active_d_mask = pd.Series(False, index=daily_all.index)
    for sp in top_specs:
        active_f_mask = active_f_mask | sp["mask"]
        active_d_mask = active_d_mask | sp["daily_mask"]
    scope_label = f"{yr_range[0]}–{yr_range[1]}" if is_ov else (" + ".join(sp["short_label"] for sp in top_specs))
elif scope_mode.startswith("Q1_"):
    idx = int(scope_mode.split("_")[1]) - 1
    sp = top_specs[idx]
    active_f_mask = sp["mask"]
    active_d_mask = sp["daily_mask"]
    scope_label = sp["short_label"]
else:
    active_f_mask = (fires_all["year"] >= yr_range[0]) & (fires_all["year"] <= yr_range[1])
    active_d_mask = (daily_all["year"] >= yr_range[0]) & (daily_all["year"] <= yr_range[1])
    scope_label = f"{yr_range[0]}–{yr_range[1]}"

f_scope = fires_all[active_f_mask]
d_scope = daily_all[active_d_mask]

kpi_n = len(f_scope)
kpi_ha = float(f_scope["burned_area_ha"].sum())
kpi_avg = (kpi_ha / kpi_n) if kpi_n else 0.0
kpi_mega = int(f_scope["is_megafire"].sum())
kpi_tmax = float(d_scope["tmax_c"].mean()) if len(d_scope) else 0.0

kpi_slot.markdown(
    f"""
    <div class="kpi-strip">
        <div class="kpi-item"><div class="kpi-lbl">Wildfires</div><div class="kpi-num">{kpi_n:,}</div></div>
        <div class="kpi-item"><div class="kpi-lbl">Burned Area</div><div class="kpi-num">{kpi_ha:,.0f} ha</div></div>
        <div class="kpi-item"><div class="kpi-lbl">Mean Severity</div><div class="kpi-num">{kpi_avg:,.1f} ha/f</div></div>
        <div class="kpi-item"><div class="kpi-lbl">Megafires (&gt;500 ha)</div><div class="kpi-num">{kpi_mega:,}</div></div>
        <div class="kpi-item"><div class="kpi-lbl">Mean Daily Tmax</div><div class="kpi-num">{kpi_tmax:.1f} °C</div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

with top_right:
    st.markdown('<div class="sec-hdr">Q5. Fires, temperature and antecedent 60-day precipitation</div>', unsafe_allow_html=True)
    # No "Panel A Risk Metric" or "Panel B Min Fire Size" titles (collapsed labels directly above each panel)
    q5c1, q5c2 = st.columns([1.15, 1.45], vertical_alignment="center")
    q5_met = q5c1.radio("Risk Metric", ["Fires / day", "Burned ha / 100d"], horizontal=True, label_visibility="collapsed", key="q5_metric")
    q5_min = q5c2.radio(
        "Min Fire Size",
        [10, 50, 100, 500],
        horizontal=True,
        format_func=lambda v: ">500 ha" if v == 500 else f"≥{v} ha",
        label_visibility="collapsed",
        key="q5_min_ha",
    )
    render_altair(
        build_q5_chart(
            fires_all, daily_all, climate_q,
            fire_mask=active_f_mask, daily_mask=active_d_mask,
            scope_label=scope_label, risk_metric=q5_met, min_ha=float(q5_min),
        ),
        key="q5_vega",
    )

st.markdown('<hr class="row-sep">', unsafe_allow_html=True)

# =========================================================================== #
# BOTTOM ROW: Q3 + Q4 (Left) & Q2 (Right) — SIDE BY SIDE, BORDERLESS
# =========================================================================== #
bot_left, bot_right = st.columns([1062, 540], gap="medium")

with bot_left:
    st.markdown(f'<div class="sec-hdr">Q3 and Q4. Causes of fires in each comarca, and where they start ({scope_label})</div>', unsafe_allow_html=True)
    st.vega_lite_chart(
        get_cached_q3_q4_spec(active_f_mask.to_numpy(dtype=bool).tobytes()),
        width="content",
        theme=None,
        key="q3_q4_vega",
    )

with bot_right:
    st.markdown('<div class="sec-hdr">Q2. Causes throughout the year</div>', unsafe_allow_html=True)
    # If user picked Years in Q1 (<= 2022), default Q2's two years to the first two selected Q1 years
    q2_y1, q2_y2 = "2012", "2022"
    if q1_mode == "Years":
        valid_q2_yrs = [str(sp["meta"]["year"]) for sp in top_specs if sp.get("meta", {}).get("year", 9999) <= LAST_CAUSE_YEAR]
        if len(valid_q2_yrs) >= 2:
            q2_y1, q2_y2 = valid_q2_yrs[0], valid_q2_yrs[1]
        elif len(valid_q2_yrs) == 1:
            q2_y1 = valid_q2_yrs[0]
    st.vega_lite_chart(build_q2_spec(q2_y1, q2_y2), width="content", theme=None, key=f"q2_vega_{q2_y1}_{q2_y2}")

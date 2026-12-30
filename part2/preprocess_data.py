"""
Unified Data Cleaning & Spatial Climate Integration Pipeline — Project 2
Forest Fires in Catalonia (1998–2024) + Meteo.cat 75 Daily Weather Stations
Authors: Marc Pascual Ribera and Arnau Vila Bartoló

Single reproducible script serving ALL 5 questions (Q1, Q2, Q3, Q4, Q5):
1. Joins Spanish Ministry records (1998–2022, MinisteriDades.csv) and Generalitat records
   (2023–2024, IncendisGene.csv) using clean municipality & comarca names (noms_municipis.csv,
   including Lluçanès and Moianès; drops the 2 non-Catalan records).
2. Assigns official ICGC municipality centroid UTM31N coordinates (municipis_catalunya.csv) to
   Generalitat 2023–2024 fires (which lack exact ignition UTM in the source), so 2023–2024 fires
   can be mapped in Q4 and climate-interpolated in Q5 instead of being discarded.
3. Converts UTM31N -> WGS84 (Lon, Lat) and validates coordinates against the 43-comarques
   Catalonia boundary (+0.5 km coastal buffer) in pure NumPy/Matplotlib (no pyproj/shapely needed).
4. Parses all 75 Meteo.cat daily BAIC weather stations (1997–2024), computes strictly antecedent
   60-day rainfall up to day t-1 (avoiding same-day/post-fire storm bias), validates Inverse
   Distance Weighting (IDW, k=4, p=2) via Leave-One-Station-Out CV (LOOCV), and interpolates
   local ignition-day Tmax and prior 60-day rainfall to all 16,418 fires.

Inputs (data_raw/):
  - MinisteriDades.csv
  - IncendisGene.csv
  - noms_municipis.csv
  - municipis_catalunya.csv
  - divisions-administratives-v2r2-comarques-500000-20260120.json
  - estacions_baic.xlsx
  - series-climatiques-baic-diaries-des-de-1950.zip

Outputs (current folder):
  - Incendis_final.csv          (16,418 fires — unified table for Q1, Q2, Q3, Q4, Q5)
  - climate_fires_daily.csv     (9,862 Catalonia calendar days, 1998–2024 — Q5 Panel A & KPIs)
  - interpolation_loocv.json    (LOOCV validation metrics: Nearest Neighbor vs IDW k=4, p=2)
"""
import io
import json
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.path import Path as MplPath

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data_raw"
COMARQUES_GEOJSON = RAW_DIR / "divisions-administratives-v2r2-comarques-500000-20260120.json"

CLEAN_FIRES_CSV = BASE_DIR / "Incendis_final.csv"
CLEAN_DAILY_CSV = BASE_DIR / "climate_fires_daily.csv"
LOOCV_JSON = BASE_DIR / "interpolation_loocv.json"

AREA_COLUMNS = [
    "HAARBRADES", "HANOARBRAD", "SuperficieTotalForestal",
    "SuperficieAgricola", "OtrasSuperficiesNoforestales", "SuperficieTotalNoForestal",
]

CAUSE_GROUPS_DETAILED = [
    ("210", "Quemas agrícolas y ganaderas", ["210", "211", "212", "213", "214", "215", "216", "220"]),
    ("221", "Otras quemas accidentales", ["221", "222", "230", "231", "370"]),
    ("240", "Quemas por hogueras y barbacoas", ["240", "241", "242", "243", "244"]),
    ("260", "Quema de basuras", ["260", "261", "262"]),
    ("280", "Quemas de limpieza", ["280", "281", "283", "284", "285", "286"]),
    ("290", "Otras causas no intencionales", ["290", "291", "292", "293", "294", "295", "297", "299", "300", "301", "303", "399"]),
    ("320", "Causas por líneas eléctricas", ["320", "321", "322", "323", "324", "325", "326", "327", "337"]),
    ("330", "Incendios por maquinarias o vehículos", ["310", "311", "312", "330", "331", "332", "334", "335", "336"]),
    ("340", "Causas en actividades militares", ["340", "341"]),
    ("350", "Herramientas", ["350", "351", "353", "354", "360", "361", "362", "363", "364"]),
]

CAUSE_GROUP_7_MAP = {
    "100": "Natural (Lightning)",
    "210": "Agricultural & Clearing Burns",
    "221": "Agricultural & Clearing Burns",
    "280": "Agricultural & Clearing Burns",
    "240": "Negligence & Leisure",
    "250": "Negligence & Leisure",
    "260": "Negligence & Leisure",
    "270": "Negligence & Leisure",
    "290": "Negligence & Leisure",
    "320": "Infrastructure & Machinery",
    "330": "Infrastructure & Machinery",
    "340": "Infrastructure & Machinery",
    "350": "Infrastructure & Machinery",
    "400": "Intentional (Arson)",
    "500": "Unknown",
    "600": "Rekindled",
    "999": "Not reported (2023–24)",
}

COMARCA_TO_VEGUERIA = {
    "Alt Pirineu": "Alt Pirineu i Aran", "Alta Ribagorça": "Alt Pirineu i Aran", "Alt Urgell": "Alt Pirineu i Aran",
    "Cerdanya": "Alt Pirineu i Aran", "Pallars Jussà": "Alt Pirineu i Aran", "Pallars Sobirà": "Alt Pirineu i Aran",
    "Val d'Aran": "Alt Pirineu i Aran", "Aran": "Alt Pirineu i Aran",
    "Barcelonès": "Metropolità", "Baix Llobregat": "Metropolità", "Maresme": "Metropolità",
    "Vallès Occidental": "Metropolità", "Vallès Oriental": "Metropolità",
    "Alt Camp": "Camp de Tarragona", "Baix Camp": "Camp de Tarragona", "Conca de Barberà": "Camp de Tarragona",
    "Priorat": "Camp de Tarragona", "Tarragonès": "Camp de Tarragona",
    "Anoia": "Penedès", "Alt Penedès": "Penedès", "Baix Penedès": "Penedès", "Garraf": "Penedès",
    "Bages": "Catalunya Central", "Berguedà": "Catalunya Central", "Lluçanès": "Catalunya Central",
    "Moianès": "Catalunya Central", "Osona": "Catalunya Central", "Solsonès": "Catalunya Central",
    "Alt Empordà": "Comarques Gironines", "Baix Empordà": "Comarques Gironines", "Garrotxa": "Comarques Gironines",
    "Gironès": "Comarques Gironines", "Pla de l'Estany": "Comarques Gironines", "Ripollès": "Comarques Gironines",
    "Selva": "Comarques Gironines",
    "Garrigues": "Ponent", "Noguera": "Ponent", "Pla d'Urgell": "Ponent",
    "Segarra": "Ponent", "Segrià": "Ponent", "Urgell": "Ponent",
    "Baix Ebre": "Terres de l'Ebre", "Montsià": "Terres de l'Ebre", "Ribera d'Ebre": "Terres de l'Ebre",
    "Terra Alta": "Terres de l'Ebre",
}

# Causes exactly as in Arnau's Incendis_final.csv (Spanish ministry wording), translated to English
CAUSE_EN = {
    "Intencionado": "Intentional",
    "Quemas agrícolas y ganaderas": "Agricultural & livestock burns",
    "Desconocida": "Unknown",
    "Rayo": "Lightning",
    "Otras causas no intencionales": "Other unintentional causes",
    "Causas por líneas eléctricas": "Power lines",
    "Fumadores": "Smokers",
    "Incendios por maquinarias o vehículos": "Machinery & vehicles",
    "Quemas por hogueras y barbacoas": "Campfires & barbecues",
    "Otras quemas accidentales": "Other accidental burns",
    "Quemas de limpieza": "Cleaning burns",
    "Quema de basuras": "Garbage burning",
    "Reproducido": "Rekindled",
    "Herramientas": "Tools",
    "Escape de vertedero": "Landfill escape",
    "Causas en actividades militares": "Military activities",
    "No Data": "No Data",
}

TRIENNIA_LABELS = [
    "1998–2000", "2001–2003", "2004–2006", "2007–2009",
    "2010–2012", "2013–2015", "2016–2018", "2019–2021", "2022–2024",
]


def read_raw_text(name):
    return pd.read_csv(RAW_DIR / name, dtype=str, keep_default_na=False)


def to_iso(dates, fmt):
    return pd.to_datetime(dates, format=fmt).dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def to_number(col):
    return pd.to_numeric(col.astype(str).str.replace(",", ".", regex=False), errors="coerce")


def get_season(m):
    if m in (12, 1, 2):
        return "Winter"
    if m in (3, 4, 5):
        return "Spring"
    if m in (6, 7, 8):
        return "Summer"
    return "Autumn"


def utm31_to_lonlat_vec(easting, northing):
    """Vectorized ETRS89 / WGS84 UTM Zone 31N -> (lon, lat) in degrees (<1 cm accuracy)."""
    a, f, k0 = 6378137.0, 1.0 / 298.257223563, 0.9996
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    x = np.asarray(easting, dtype=float) - 500000.0
    y = np.asarray(northing, dtype=float)
    M = y / k0
    mu = M / (a * (1.0 - e2 / 4.0 - 3.0 * e2**2 / 64.0 - 5.0 * e2**3 / 256.0))
    e1 = (1.0 - np.sqrt(1.0 - e2)) / (1.0 + np.sqrt(1.0 - e2))
    p1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * e1**3 / 32.0) * np.sin(2.0 * mu)
        + (21.0 * e1**2 / 16.0 - 55.0 * e1**4 / 32.0) * np.sin(4.0 * mu)
        + (151.0 * e1**3 / 96.0) * np.sin(6.0 * mu)
        + (1097.0 * e1**4 / 512.0) * np.sin(8.0 * mu)
    )
    sp, cp, tp = np.sin(p1), np.cos(p1), np.tan(p1)
    N1 = a / np.sqrt(1.0 - e2 * sp**2)
    T1 = tp**2
    C1 = ep2 * cp**2
    R1 = a * (1.0 - e2) / (1.0 - e2 * sp**2) ** 1.5
    D = x / (N1 * k0)
    lat = p1 - (N1 * tp / R1) * (
        D**2 / 2.0
        - (5.0 + 3.0 * T1 + 10.0 * C1 - 4.0 * C1**2 - 9.0 * ep2) * D**4 / 24.0
        + (61.0 + 90.0 * T1 + 298.0 * C1 + 45.0 * T1**2 - 252.0 * ep2 - 3.0 * C1**2) * D**6 / 720.0
    )
    lon = np.radians(3.0) + (
        D
        - (1.0 + 2.0 * T1 + C1) * D**3 / 6.0
        + (5.0 - 2.0 * C1 + 28.0 * T1 - 3.0 * C1**2 + 8.0 * ep2 + 24.0 * T1**2) * D**5 / 120.0
    ) / cp
    return np.degrees(lon), np.degrees(lat)


def in_catalonia_mask(lon_arr, lat_arr, km_buffer=0.5):
    """Pure NumPy/Matplotlib point-in-Catalonia check (+0.5 km coastal margin)."""
    with open(COMARQUES_GEOJSON, encoding="utf-8") as f:
        features = json.load(f)["features"]
    paths = []
    for ft in features:
        geom = ft["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            ring = np.asarray(poly[0], dtype=float)
            # Counter-clockwise exterior ring so positive radius expands outward by km_buffer
            sa = 0.5 * float(np.sum(ring[:-1, 0] * ring[1:, 1] - ring[1:, 0] * ring[:-1, 1]))
            if sa < 0:
                ring = ring[::-1]
            paths.append(MplPath(np.column_stack([ring[:, 0] * 83.0, ring[:, 1] * 111.0])))

    lon_v = np.asarray(lon_arr, dtype=float)
    lat_v = np.asarray(lat_arr, dtype=float)
    valid = (
        np.isfinite(lon_v) & np.isfinite(lat_v)
        & (lon_v >= 0.10) & (lon_v <= 3.40)
        & (lat_v >= 40.45) & (lat_v <= 42.95)
    )
    out = np.zeros(len(lon_v), dtype=bool)
    if valid.any():
        pts_km = np.column_stack([lon_v[valid] * 83.0, lat_v[valid] * 111.0])
        inside = np.zeros(len(pts_km), dtype=bool)
        for mp in paths:
            inside |= mp.contains_points(pts_km, radius=km_buffer)
        out[valid] = inside
    return out


def idw_interpolate_series(dist_km_matrix, fire_didx, value_arrays, k=4, power=2.0, eps_km=0.5):
    """Inverse Distance Weighting (k=4 nearest valid stations on day di, weight 1/(d+eps)^p)."""
    n_fires = len(fire_didx)
    out_vals = [np.full(n_fires, np.nan) for _ in range(len(value_arrays))]
    order_mat = np.argsort(dist_km_matrix, axis=1)
    primary = value_arrays[0]

    for i in range(n_fires):
        di = fire_didx[i]
        chosen = []
        for j in order_mat[i]:
            if not np.isnan(primary[di, j]):
                chosen.append(j)
                if len(chosen) == k:
                    break
        if not chosen:
            continue
        chosen_arr = np.array(chosen, dtype=int)
        d_sel = dist_km_matrix[i, chosen_arr]
        w = 1.0 / np.power(d_sel + eps_km, power)
        for v_idx, arr in enumerate(value_arrays):
            vals = arr[di, chosen_arr]
            valid_m = ~np.isnan(vals)
            if valid_m.any():
                wv = w[valid_m]
                out_vals[v_idx][i] = float(np.dot(wv / wv.sum(), vals[valid_m]))
    return out_vals


def run_loocv_benchmark(mat_df, xy_arr, sample_days=1200, k=4, power=2.0, eps_km=0.5):
    """Leave-One-Station-Out Cross-Validation: Nearest Neighbor (k=1) vs IDW (k=4, p=2)."""
    rng = np.random.default_rng(42)
    arr = mat_df.values
    n_days, n_st = arr.shape
    sub = arr[rng.choice(n_days, size=min(sample_days, n_days), replace=False)]
    d_st = np.sqrt(((xy_arr[:, None, :] - xy_arr[None, :, :]) ** 2).sum(axis=2)) / 1000.0
    np.fill_diagonal(d_st, np.inf)

    err_nn, err_idw = [], []
    for s in range(n_st):
        valid_days = ~np.isnan(sub[:, s])
        if valid_days.sum() < 20:
            continue
        y_true = sub[valid_days, s]
        ord_s = np.argsort(d_st[s])
        other_vals, other_dists = sub[valid_days][:, ord_s], d_st[s, ord_s]
        for row_i in range(len(y_true)):
            row_v = other_vals[row_i]
            ok = np.where(~np.isnan(row_v))[0]
            if len(ok) == 0:
                continue
            err_nn.append(row_v[ok[0]] - y_true[row_i])
            top_ok = ok[:k]
            w = 1.0 / np.power(other_dists[top_ok] + eps_km, power)
            err_idw.append(float(np.dot(w / w.sum(), row_v[top_ok])) - y_true[row_i])

    err_nn, err_idw = np.asarray(err_nn), np.asarray(err_idw)
    return {
        "n_obs": int(len(err_nn)),
        "nn_mae": round(float(np.mean(np.abs(err_nn))), 3),
        "nn_rmse": round(float(np.sqrt(np.mean(err_nn**2))), 3),
        "idw_mae": round(float(np.mean(np.abs(err_idw))), 3),
        "idw_rmse": round(float(np.sqrt(np.mean(err_idw**2))), 3),
    }


def load_ministeri(noms):
    df = read_raw_text("MinisteriDades.csv").rename(columns={
        "Campania": "Any",
        "Detectado": "Data Incendi",
        "Motivacion": "Motivació",
        "CoordenadaX": "CoordX",
        "CoordenadaY": "CoordY",
        "SuperficieArbolada": "HAARBRADES",
        "SuperficieNoArbolada": "HANOARBRAD",
    })
    df["Origen"] = "Ministeri"
    n_raw = len(df)
    df = df.merge(noms, on=["Municipio", "ComarcaIsla"], validate="many_to_one")
    assert n_raw - len(df) == 2, f"{n_raw - len(df)} fires dropped, expected 2"

    for col in ("Data Incendi", "Extinguido"):
        df[col] = to_iso(df[col], "%d/%m/%Y %H:%M:%S")
    for col in ("CoordX", "CoordY", "Motivació"):
        df[col] = df[col].str.strip()

    df[["CausaCode", "Causa"]] = df["Causa"].str.extract(r"^\[(\d+)\]\s*(.*?)\s*$")
    for code, name, members in CAUSE_GROUPS_DETAILED:
        df.loc[df["CausaCode"].isin(members), ["CausaCode", "Causa"]] = [code, name]
    return df


def load_generalitat(noms, mun_lookup):
    df = read_raw_text("IncendisGene.csv").rename(columns={
        "DATA INCENDI": "Data Incendi",
        "COMARCA": "Nom comarca",
        "CODI MUNICIPI": "Codi municipi",
        "TERMEMUNIC": "Nom municipi",
        "HAFORESTAL": "SuperficieTotalForestal",
        "HANOFOREST": "SuperficieTotalNoForestal",
    })
    df["Any"] = df["Data Incendi"].str[-4:]
    df = df[df["Any"].astype(int) >= 2023].copy()
    df["Origen"] = "Generalitat"
    df["NumeroParte"] = ""

    df["Data Incendi"] = to_iso(df["Data Incendi"], "%d/%m/%Y")
    df["Extinguido"] = df["Data Incendi"]
    df["Causa"], df["CausaCode"], df["Motivació"] = "No Data", "999", "No Data"

    # Match comarca naming with Ministry table (Lluçanès, Moianès, etc.)
    comarca_map = (
        noms.drop_duplicates(["Codi municipi", "Nom comarca"])
        .drop_duplicates("Codi municipi", keep=False)
        .set_index("Codi municipi")["Nom comarca"]
    )
    df["Codi municipi"] = df["Codi municipi"].str.zfill(6)
    df["Nom comarca"] = df["Codi municipi"].map(comarca_map).fillna(df["Nom comarca"])

    # Assign official municipality centroid UTM31N coordinates to Generalitat fires!
    df["CoordX"] = df["Codi municipi"].map(lambda c: f"{mun_lookup[c]['utm_x']:.1f}")
    df["CoordY"] = df["Codi municipi"].map(lambda c: f"{mun_lookup[c]['utm_y']:.1f}")
    for col in ("HAARBRADES", "HANOARBRAD", "SuperficieAgricola", "OtrasSuperficiesNoforestales"):
        df[col] = "0"
    return df


def build_all():
    print("1. Cleaning & merging Ministry (1998–2022) and Generalitat (2023–2024) wildfires...")
    noms = read_raw_text("noms_municipis.csv")
    noms["Codi municipi"] = noms["Codi municipi"].str.zfill(6)

    mun = pd.read_csv(RAW_DIR / "municipis_catalunya.csv")
    mun["codi_str"] = mun["codi"].astype(str).str.zfill(6)
    mun_lookup = mun.set_index("codi_str")[["utm_x", "utm_y", "latitud", "longitud"]].to_dict("index")

    df = pd.concat([load_generalitat(noms, mun_lookup), load_ministeri(noms)], ignore_index=True)
    df["Codi municipi"] = df["Codi municipi"].astype(str).str.zfill(6)

    for col in AREA_COLUMNS:
        df[col] = to_number(df[col]).fillna(0.0).clip(lower=0.0)
    df["SuperficieTotalNoForestal"] = np.where(
        df["Origen"] == "Generalitat",
        df["SuperficieTotalNoForestal"],
        df["SuperficieAgricola"] + df["OtrasSuperficiesNoforestales"],
    )
    df["SuperficieTotal"] = (df["SuperficieTotalForestal"] + df["SuperficieTotalNoForestal"]).round(4)

    forest = df["SuperficieTotalForestal"]
    df["FireSize"] = "Medium (1-500 ha)"
    df.loc[forest > 500, "FireSize"] = "Large (>500 ha)"
    df.loc[forest < 1, "FireSize"] = "Small (<1 ha)"

    # Validate UTM31N coordinates -> WGS84 (Lon, Lat) inside Catalonia (+0.5 km coastal buffer)
    cx = pd.to_numeric(df["CoordX"], errors="coerce")
    cy = pd.to_numeric(df["CoordY"], errors="coerce")
    ok_num = cx.notna() & cy.notna() & cx.between(150000, 650000) & cy.between(4400000, 4850000)

    lon_s = pd.Series(np.nan, index=df.index)
    lat_s = pd.Series(np.nan, index=df.index)
    lon_s.loc[ok_num], lat_s.loc[ok_num] = utm31_to_lonlat_vec(cx[ok_num].to_numpy(), cy[ok_num].to_numpy())

    inside_cat = in_catalonia_mask(lon_s.to_numpy(), lat_s.to_numpy(), km_buffer=0.5)
    lon_s = lon_s.where(inside_cat, np.nan)
    lat_s = lat_s.where(inside_cat, np.nan)

    # Fires without their own valid coordinates (all Generalitat 2023–2024 fires, plus the few Ministry
    # records with missing / out-of-Catalonia coordinates) get the official municipality centroid.
    mun_lon = df["Codi municipi"].map(lambda c: mun_lookup[c]["longitud"]).astype(float)
    mun_lat = df["Codi municipi"].map(lambda c: mun_lookup[c]["latitud"]).astype(float)
    use_mun = (df["Origen"] == "Generalitat") | ~inside_cat
    lon_s = pd.Series(np.where(use_mun, mun_lon, lon_s), index=df.index).round(5)
    lat_s = pd.Series(np.where(use_mun, mun_lat, lat_s), index=df.index).round(5)
    assert lon_s.between(0.10, 3.40).all() and lat_s.between(40.45, 42.95).all(), "Centroids outside Catalonia box"
    coord_src = np.where(use_mun, "municipality_centroid", "exact")

    # Rename core columns to unified English schema (100% compatible with Q1, Q2, Q3, Q4, Q5)
    out = pd.DataFrame({
        "Year": df["Any"].astype(int),
        "ReportNumber": df["NumeroParte"].astype(str),
        "Date": df["Data Incendi"],
        "CoordY": cx.where(cx.notna(), np.nan),
        "CoordX": cx.where(cx.notna(), np.nan),  # fixed below to cy/cx
        "Lon": lon_s,
        "Lat": lat_s,
        "CoordSource": coord_src,
        "Source": df["Origen"],
        "MunicipalityCode": df["Codi municipi"],
        "Municipality": df["Nom municipi"].astype(str).str.strip(),
        "Comarca": df["Nom comarca"].astype(str).str.strip(),
        "Vegueria": df["Nom comarca"].astype(str).str.strip().map(lambda c: COMARCA_TO_VEGUERIA.get(c, "Other")),
        "ExtinguishedDate": df["Extinguido"],
        "Cause": df["Causa"].map(lambda c: CAUSE_EN.get(c, c)),
        "CauseCode": df["CausaCode"].astype(str),
        "WoodedArea": df["HAARBRADES"].round(4),
        "NonWoodedArea": df["HANOARBRAD"].round(4),
        "TotalForestArea": df["SuperficieTotalForestal"].round(4),
        "FireSize": df["FireSize"],
        "TotalArea": df["SuperficieTotal"].round(4),
        "AgriculturalArea": df["SuperficieAgricola"].round(4),
        "OtherNonForestArea": df["OtrasSuperficiesNoforestales"].round(4),
        "TotalNonForestArea": df["SuperficieTotalNoForestal"].round(4),
        "Motivation": df["Motivació"],
    })
    out["CoordY"] = cy
    out["CoordX"] = cx

    # Temporal & Q1/Q5 analytical columns on the exact same table
    dt_norm = pd.to_datetime(out["Date"], format="ISO8601", utc=True).dt.tz_localize(None).dt.normalize()
    out["date"] = dt_norm.dt.strftime("%Y-%m-%d")
    out["year"] = out["Year"]
    out["month"] = dt_norm.dt.month.astype(int)
    out["season"] = out["month"].map(get_season)
    out["triennium"] = out["year"].map(lambda y: TRIENNIA_LABELS[min(max((int(y) - 1998) // 3, 0), 8)])
    out["municipality"] = out["Municipality"]
    out["comarca"] = out["Comarca"]
    out["vegueria"] = out["Vegueria"]
    out["cause_group"] = out["CauseCode"].map(lambda c: CAUSE_GROUP_7_MAP.get(str(c), "Unknown"))
    out["burned_area_ha"] = out["TotalArea"]
    out["forest_area_ha"] = out["TotalForestArea"]
    out["non_forest_area_ha"] = out["TotalNonForestArea"].clip(lower=0.0)
    out["size_class"] = pd.cut(
        out["burned_area_ha"],
        bins=[-1, 1, 10, 100, 500, 1e9],
        labels=["<1 ha", "1–10 ha", "10–100 ha", "100–500 ha", ">500 ha"],
        right=False,
    ).astype(str)
    out["is_megafire"] = (out["burned_area_ha"] >= 500.0).astype(int)

    # 2. Parse Meteo.cat 75 daily weather stations (1997-08-01 .. 2024-12-31)
    print("2. Parsing 75 Meteo.cat daily BAIC weather stations (1998–2024)...")
    est = pd.read_excel(RAW_DIR / "estacions_baic.xlsx")
    est["CODI"] = est["CODI"].astype(str).str.strip().str.lower()
    est_xy = {r["CODI"]: (float(r["X UTM31 (m)"]), float(r["Y UTM31 (m)"])) for _, r in est.iterrows()}

    all_dates = pd.date_range("1997-08-01", "2024-12-31", freq="D")
    ppt_dict, tx_dict = {}, {}
    with zipfile.ZipFile(RAW_DIR / "series-climatiques-baic-diaries-des-de-1950.zip") as z:
        for fn in sorted(z.namelist()):
            if not fn.endswith(".txt"):
                continue
            code = os.path.basename(fn).replace("d.txt", "").lower()
            if code not in est_xy:
                continue
            raw_lines = z.read(fn).decode("utf-8", errors="replace").splitlines()
            hdr_idx = next((i for i, ln in enumerate(raw_lines) if ln.startswith("ANY")), None)
            if hdr_idx is None:
                continue
            sdf = pd.read_csv(
                io.StringIO("\n".join(raw_lines[hdr_idx:])),
                sep="\t",
                na_values=["-999", "-999.0", "-999.9", "NA", ""],
            )
            sdf = sdf[(sdf["ANY"] >= 1997) & (sdf["ANY"] <= 2024)].copy()
            sdf["date"] = pd.to_datetime(dict(year=sdf["ANY"], month=sdf["MES"], day=sdf["DIA"]), errors="coerce")
            sdf = sdf.dropna(subset=["date"]).drop_duplicates(subset=["date"]).set_index("date").reindex(all_dates)

            if "PPT" in sdf.columns:
                s = pd.to_numeric(sdf["PPT"], errors="coerce").where(lambda v: (v >= 0) & (v <= 500))
                if s.notna().sum() > 365:
                    ppt_dict[code] = s
            if "TX" in sdf.columns:
                s = pd.to_numeric(sdf["TX"], errors="coerce").where(lambda v: (v >= -30) & (v <= 50))
                if s.notna().sum() > 365:
                    tx_dict[code] = s

    ppt_mat = pd.DataFrame(ppt_dict, index=all_dates)
    tx_mat = pd.DataFrame(tx_dict, index=all_dates)
    ppt30_mat = ppt_mat.shift(1).rolling(30, min_periods=20).sum()
    ppt60_mat = ppt_mat.shift(1).rolling(60, min_periods=40).sum()

    ppt_xy = np.array([est_xy[c] for c in ppt_mat.columns])
    tx_xy = np.array([est_xy[c] for c in tx_mat.columns])
    print(f"   Active stations: PPT={len(ppt_xy)}, Tmax={len(tx_xy)}")

    # 3. LOOCV validation
    print("3. Running Leave-One-Station-Out Cross-Validation (NN vs IDW k=4, p=2)...")
    mask_98_24 = (all_dates >= "1998-01-01") & (all_dates <= "2024-12-31")
    cv_report = {
        "method": "IDW (k=4 nearest valid stations, p=2, eps=0.5 km)",
        "tmax_daily_c": run_loocv_benchmark(tx_mat.loc[mask_98_24], tx_xy, sample_days=1200),
        "ppt_daily_mm": run_loocv_benchmark(ppt_mat.loc[mask_98_24], ppt_xy, sample_days=800),
        "ppt_30d_mm": run_loocv_benchmark(ppt30_mat.loc[mask_98_24], ppt_xy, sample_days=800),
    }
    with open(LOOCV_JSON, "w", encoding="utf-8") as f:
        json.dump(cv_report, f, indent=2)

    # 4. IDW interpolation per fire (exact UTM when valid inside Catalonia, else municipality UTM centroid)
    print("4. Interpolating local IDW Tmax & prior 60-day rain to all 16,418 fires...")
    mun_utm = np.array([[mun_lookup[c]["utm_x"], mun_lookup[c]["utm_y"]] for c in out["MunicipalityCode"]], dtype=float)
    fire_utm = np.where(inside_cat[:, None], np.column_stack([cx.fillna(0).to_numpy(), cy.fillna(0).to_numpy()]), mun_utm)

    date_to_idx = {d: i for i, d in enumerate(all_dates)}
    fire_didx = dt_norm.map(date_to_idx).to_numpy()
    d_ppt = np.sqrt(((fire_utm[:, None, :] - ppt_xy[None, :, :]) ** 2).sum(axis=2)) / 1000.0
    d_tx = np.sqrt(((fire_utm[:, None, :] - tx_xy[None, :, :]) ** 2).sum(axis=2)) / 1000.0

    [ppt_60d_idw] = idw_interpolate_series(d_ppt, fire_didx, [ppt60_mat.values], k=4, power=2.0)
    [tx_idw] = idw_interpolate_series(d_tx, fire_didx, [tx_mat.values], k=4, power=2.0)
    out["ppt_60d_mm"] = np.round(ppt_60d_idw, 2)
    out["tmax_c"] = np.round(tx_idw, 1)

    # 5. Daily Catalonia climate-fire series (9,862 calendar days, 1998–2024)
    print("5. Building 9,862-day Catalonia calendar series (climate_fires_daily.csv)...")
    d_idx = all_dates[mask_98_24]
    clim_daily = pd.DataFrame({
        "date": d_idx.strftime("%Y-%m-%d"),
        "year": d_idx.year.astype(int),
        "month": d_idx.month.astype(int),
        "season": pd.Series(d_idx.month).map(get_season).values,
        "tmax_c": tx_mat.loc[mask_98_24].mean(axis=1).round(2).values,
        "ppt_60d_mm": ppt60_mat.loc[mask_98_24].mean(axis=1).round(1).values,
    })
    fire_daily = out.groupby("date", as_index=False).agg(
        num_fires=("burned_area_ha", "size"),
        burned_area_ha=("burned_area_ha", "sum"),
    )
    clim_daily = clim_daily.merge(fire_daily, on="date", how="left")
    clim_daily["num_fires"] = clim_daily["num_fires"].fillna(0).astype(int)
    clim_daily["burned_area_ha"] = clim_daily["burned_area_ha"].fillna(0.0).round(2)

    unmapped = sorted(set(out["Cause"]) - set(CAUSE_EN.values()))
    assert not unmapped, f"Untranslated causes: {unmapped}"
    assert out[["Lon", "Lat"]].isna().sum().sum() == 0, "Every fire must have Lon/Lat (own or municipality centroid)"
    assert out[["date", "year", "Comarca", "Cause", "TotalArea", "tmax_c", "ppt_60d_mm"]].isna().sum().sum() == 0
    assert clim_daily.isna().sum().sum() == 0

    out.to_csv(CLEAN_FIRES_CSV, index=False, float_format="%.12g")
    clim_daily.to_csv(CLEAN_DAILY_CSV, index=False)

    n_mapped = int(out["Lon"].notna().sum())
    n_gene = int((out["Source"] == "Generalitat").sum())
    print(f"\nSaved unified clean datasets:")
    print(f"  - {CLEAN_FIRES_CSV.name:28s}: {len(out):,} fires ({n_mapped:,} mapped incl. {n_gene:,} Generalitat municipality centroids)")
    print(f"  - {CLEAN_DAILY_CSV.name:28s}: {len(clim_daily):,} calendar days ({int((clim_daily['num_fires']==0).sum()):,} zero-fire days)")
    print(f"  - {LOOCV_JSON.name:28s}: {os.path.getsize(LOOCV_JSON):,} bytes")


if __name__ == "__main__":
    build_all()

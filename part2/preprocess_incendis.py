"""
Joins the two raw sources of forest fires into one clean table (1998-2024).
Python version of the cleaning first done in OpenRefine.

Inputs (data_raw/):
  MinisteriDades.csv   Spanish ministry, 1998-2022 (same content as the downloaded .xlsx)
  IncendisGene.csv     Generalitat de Catalunya; only 2023-2024 are used
  noms_municipis.csv   clean code/name/comarca for each municipality + comarca of the ministry
Output:
  Incendis_final.csv   only written if it does not exist (delete it to rebuild it)
"""
import os
import pandas as pd

RAW_DIR = "data_raw"
CLEAN_CSV = "Incendis_final.csv"

AREA_COLUMNS = ["HAARBRADES", "HANOARBRAD", "SuperficieTotalForestal", "SuperficieAgricola",
                "OtrasSuperficiesNoforestales", "SuperficieTotalNoForestal"]
# Columns of the clean table: name in the sources -> name in English
FINAL_COLUMNS = {
    "Any": "Year",
    "NumeroParte": "ReportNumber",
    "Data Incendi": "Date",
    "CoordY": "CoordY",
    "CoordX": "CoordX",
    "Origen": "Source",
    "Codi municipi": "MunicipalityCode",
    "Nom municipi": "Municipality",
    "Nom comarca": "Comarca",
    "Extinguido": "ExtinguishedDate",
    "Causa": "Cause",
    "CausaCode": "CauseCode",
    "HAARBRADES": "WoodedArea",
    "HANOARBRAD": "NonWoodedArea",
    "SuperficieTotalForestal": "TotalForestArea",
    "FireSize": "FireSize",
    "SuperficieTotal": "TotalArea",
    "SuperficieAgricola": "AgriculturalArea",
    "OtrasSuperficiesNoforestales": "OtherNonForestArea",
    "SuperficieTotalNoForestal": "TotalNonForestArea",
    "Motivació": "Motivation",
}

# Group code, group name in English, ministry codes in the group.
CAUSE_GROUPS = [
    ("210", "Agricultural and livestock burning", ["210", "211", "212", "213", "214", "215", "216", "220"]),
    ("221", "Other accidental burning", ["221", "222", "230", "231", "370"]),
    ("240", "Campfires and barbecues", ["240", "241", "242", "243", "244"]),
    ("260", "Waste burning", ["260", "261", "262"]),
    ("280", "Clearing burns", ["280", "281", "283", "284", "285", "286"]),
    ("290", "Other unintentional causes", ["290", "291", "292", "293", "294", "295", "297", "299",
                                           "300", "301", "303", "399"]),
    ("320", "Power lines", ["320", "321", "322", "323", "324", "325", "326", "327", "337"]),
    ("330", "Machinery or vehicles", ["310", "311", "312", "330", "331", "332", "334",
                                      "335", "336"]),
    ("340", "Military activities", ["340", "341"]),
    ("350", "Tools", ["350", "351", "353", "354", "360", "361", "362", "363", "364"]),
    # not grouped, only translated
    ("100", "Lightning", ["100"]),
    ("250", "Smokers", ["250"]),
    ("270", "Landfill escape", ["270"]),
    ("400", "Intentional", ["400"]),
    ("500", "Unknown", ["500"]),
    ("600", "Rekindled fire", ["600"]),
]


def read_raw(name):
    """Everything as text, so codes keep their leading zeros."""
    return pd.read_csv(os.path.join(RAW_DIR, name), dtype=str, keep_default_na=False)


def to_iso(dates, fmt):
    """Both sources are day first. The format is explicit, so a wrong date gives an error."""
    return pd.to_datetime(dates, format=fmt).dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def to_number(col):
    return pd.to_numeric(col.str.replace(",", ".", regex=False))


def load_ministeri(noms):
    df = read_raw("MinisteriDades.csv").rename(columns={
        "Campania": "Any",
        "Detectado": "Data Incendi",
        "Motivacion": "Motivació",
        "CoordenadaX": "CoordX",
        "CoordenadaY": "CoordY",
        "SuperficieArbolada": "HAARBRADES",
        "SuperficieNoArbolada": "HANOARBRAD",
    })
    df["Origen"] = "Ministeri"

    # Clean names. The 2 fires without a Catalan municipality (FRANCIA, and an OTRA PROVINCIA
    # that repeats fire 2012430142) are not in noms_municipis.csv, so they are dropped here.
    n_raw = len(df)
    df = df.merge(noms, on=["Municipio", "ComarcaIsla"], validate="many_to_one")
    assert n_raw - len(df) == 2, f"{n_raw - len(df)} fires dropped, expected 2"

    for col in ("Data Incendi", "Extinguido"):
        df[col] = to_iso(df[col], "%d/%m/%Y %H:%M:%S")
    for col in ("CoordX", "CoordY", "Motivació"):
        df[col] = df[col].str.strip()          # missing coordinates are a non-breaking space

    # Split "[250]  Fumadores" into code "250" and name "Fumadores"
    df[["CausaCode", "Causa"]] = df["Causa"].str.extract(r"^\[(\d+)\]\s*(.*?)\s*$")
    # Join similar causes under one code and name, translated to English
    for code, name, members in CAUSE_GROUPS:
        df.loc[df["CausaCode"].isin(members), ["CausaCode", "Causa"]] = [code, name]
    unknown = set(df["CausaCode"].dropna()) - {code for code, _, _ in CAUSE_GROUPS}
    assert not unknown, f"cause codes without a translation: {unknown}"
    return df


def load_generalitat(noms):
    df = read_raw("IncendisGene.csv").rename(columns={
        "DATA INCENDI": "Data Incendi",
        "COMARCA": "Nom comarca",
        "CODI MUNICIPI": "Codi municipi",
        "TERMEMUNIC": "Nom municipi",
        "HAFORESTAL": "SuperficieTotalForestal",
        "HANOFOREST": "SuperficieTotalNoForestal",
    })
    df["Any"] = df["Data Incendi"].str[-4:]
    df = df[df["Any"].astype(int) >= 2023].copy()      # until 2022 the ministry data is used
    df["Origen"] = "Generalitat"                       # no NumeroParte: it stays empty

    df["Data Incendi"] = to_iso(df["Data Incendi"], "%d/%m/%Y")
    df["Extinguido"] = df["Data Incendi"]              # only one date per fire
    df["Causa"], df["CausaCode"], df["Motivació"] = "No Data", "999", "No Data"

    # Same comarca as in the ministry data (Lluçanès towns were in Osona, Biosca in Segarra)
    comarca = noms.drop_duplicates(["Codi municipi", "Nom comarca"]) \
        .drop_duplicates("Codi municipi", keep=False).set_index("Codi municipi")["Nom comarca"]
    df["Nom comarca"] = df["Codi municipi"].map(comarca).fillna(df["Nom comarca"])
    return df


def build_final():
    noms = read_raw("noms_municipis.csv")
    df = pd.concat([load_generalitat(noms), load_ministeri(noms)], ignore_index=True)

    for col in AREA_COLUMNS:
        df[col] = to_number(df[col])
    # The Generalitat gives the non-forest total directly; the ministry gives its two parts
    df["SuperficieTotalNoForestal"] = df["SuperficieTotalNoForestal"].fillna(
        df["SuperficieAgricola"] + df["OtrasSuperficiesNoforestales"])
    df["SuperficieTotal"] = df["SuperficieTotalForestal"] + df["SuperficieTotalNoForestal"]

    forest = df["SuperficieTotalForestal"]
    df["FireSize"] = "Medium (1-500 ha)"
    df.loc[forest > 500, "FireSize"] = "Large (>500 ha)"
    df.loc[forest < 1, "FireSize"] = "Small (<1 ha)"
    return df[list(FINAL_COLUMNS)].rename(columns=FINAL_COLUMNS)


if not os.path.exists(CLEAN_CSV):
    build_final().to_csv(CLEAN_CSV, index=False, float_format="%.12g")
fires = pd.read_csv(CLEAN_CSV, dtype={"MunicipalityCode": str, "ReportNumber": str})
print(f"{CLEAN_CSV}: {fires.shape[0]:,} fires, {fires.shape[1]} columns")

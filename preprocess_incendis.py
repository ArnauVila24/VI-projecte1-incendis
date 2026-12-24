"""
Pre-processat fet abans per openrefine ara tot en python per més claredat

paths:
  GENE_RAW_CSV      Incendis_forestals_a_Catalunya._Anys_2011-2024_....csv   (Generalitat)
  MINISTERI_CSV     MinisteriDades.csv                                        (Spanish ministry)
  CORRESPONDENCIA   OpenRefine project "Correspondencia" exported as CSV
                    (columns: "Codi municipi", "Nom àmbit")
"""
import re
import pandas as pd

GENE_RAW_CSV = "Incendis_forestals_a_Catalunya._Anys_2011-2024_20261016 (1).csv"
MINISTERI_CSV = "MinisteriDades.csv"
CORRESPONDENCIA_CSV = "Correspondencia.csv"
OUT_CSV = "Incendis_final.csv"

# The IncendisGene.csv that was fed to the combined project only has the years the
# ministry data does not cover (1054 rows, 2023-2024; the ministry data ends in 2022).
GENE_FIRST_YEAR = 2023

MONTHS = {"enero": "01", "febrero": "02", "marzo": "03", "abril": "04", "mayo": "05",
          "junio": "06", "julio": "07", "agosto": "08", "septiembre": "09",
          "setiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12"}

FINAL_COLUMNS = [
    "File", "Any", "NumeroParte", "Data Incendi", "CoordY", "CoordX", "Origen",
    "Codi municipi", "Nom municipi", "Nom comarca", "Nom vegueria", "Extinguido",
    "Causa", "CausaCode", "HAARBRADES", "HANOARBRAD", "SuperficieTotalForestal",
    "FireSize", "SuperficieTotal", "HANOFOREST", "SuperficieAgricola",
    "OtrasSuperficiesNoforestales", "SuperficieTotalNoForestal", "Motivació",
]


def read_text_csv(path):
    # guessCellValueTypes=false, storeBlankCellsAsNulls=true
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def to_number(s):
    """GREL value.replace(",", ".").toNumber() with onError=keep-original."""
    num = pd.to_numeric(s.astype("string").str.replace(",", ".", regex=False), errors="coerce")
    return num.astype("object").where(num.notna(), s)


def normalize_date(s):
    """'20/Enero/1998 17:12:0' | '01/01/2022' (day first) -> '1998-01-20T17:12:00Z'.
    Anything that cannot be parsed is kept as it was."""
    t = s.astype("string").str.strip().str.lower().replace(MONTHS, regex=True)
    d = pd.to_datetime(t, format="mixed", dayfirst=True, errors="coerce")
    return d.dt.strftime("%Y-%m-%dT%H:%M:%SZ").where(d.notna(), s)


# --------------------------------------------------------------------------
# 1) Project "IncendisGene"
# --------------------------------------------------------------------------
def build_gene():
    g = read_text_csv(GENE_RAW_CSV)
    g = g.drop(columns=["CODI COMARCA"])
    g = g.rename(columns={"DATA INCENDI": "Data incendi", "COMARCA": "Nom comarca",
                          "CODI MUNICIPI": "Codi municipi", "TERMEMUNIC": "Nom municipi",
                          "HAFORESTAL": "SuperficieTotalForestal"})
    g["SuperficieAgricola"] = 0
    g["OtrasSuperficiesNoforestales"] = 0
    g["Campania"] = g["Data incendi"]
    g["NumeroParte"] = "0"
    # cell.cross("Correspondencia", "Codi municipi") -> first match, else SENSE_MATCH
    corr = read_text_csv(CORRESPONDENCIA_CSV).drop_duplicates("Codi municipi")
    g["Nom vegueria"] = g["Codi municipi"].map(corr.set_index("Codi municipi")["Nom àmbit"]).fillna("SENSE_MATCH")
    g["Extinguido"] = g["Data incendi"]
    g["Causa"] = pd.NA            # grel:ND / grel:Generalitat are evaluated as variables -> error -> blank
    g["Moticació"] = pd.NA
    g["Origen"] = "Generalitat"   # blank cells mass-edited to "Generalitat"
    return g


# --------------------------------------------------------------------------
# 2) Project "Dades_incendis" (IncendisGene.csv + MinisteriDades.csv)
# --------------------------------------------------------------------------
CAUSA_GROUPS = [  # applied in this order, value.contains(code) on the current value
    (["210", "211", "212", "213", "214", "215", "216", "220"], "[210] Quemas agrícolas y ganaderas"),
    (["221", "222", "230", "231", "370"], "[221] Otras quemas accidentales"),
    (["260", "261", "262"], "[260]  Quema de basuras"),
    (["240", "241", "242", "243", "244"], "[240] Quemas por hogueras y barbacoas"),
    (["280", "281", "283", "284", "285", "286"], "[280] Quemas de limpieza"),
    (["399", "291", "292", "293", "294", "295", "297", "299", "300", "301", "303"], "[290] Causas no intencionales"),
    (["320", "321", "322", "323", "324", "325", "326", "327", "337"], "[320] Causas por líneas eléctricas"),
    (["310", "311", "312", "330", "331", "332", "334", "335", "336"], "[330] Incendios por maquinarias o vehículos"),
    (["340", "341"], "[340] Causas en actividades militares"),
    (["350", "351", "353", "354", "360", "361", "362", "363", "364"], "[350] Herramientas"),
]

# Manual single-cell edits (made by row number in OpenRefine; expressed here by NumeroParte).
MANUAL_FIX = {  # NumeroParte: (Nom municipi, Codi municipi)
    "1998251111": ("Cardona", "080478"), "1998252222": ("Cardona", "080478"),
    "2001080344": ("Calaf", "080312"), "2001430006": ("Amposta", "430141"),
    "2002250087": ("Borges Blanques, les", None), "2002250143": ("Borges Blanques, les", "250582"),
    "2003080334": ("Cervera", "250729"), "2003170169": ("Tordera", "082845"),
    "2003254444": ("Montblanc", "430862"), "2005250073": ("Lleida", "251207"),
    "2005250126": ("Tàrrega", "252173"), "2005250130": ("Tàrrega", "252173"),
    "2007250013": ("Solsona", "252075"), "2009250137": ("Solsona", "252075"),
}


def build_final():
    gene = build_gene()
    gene["File"] = "IncendisGene.csv"
    gene["Any"] = gene["Campania"].str.extract(r"(\d{4})\s*$")[0].astype(float)
    gene = gene[gene["Any"] >= GENE_FIRST_YEAR].drop(columns="Any")   # rows that went into IncendisGene.csv

    mini_raw = read_text_csv(MINISTERI_CSV)
    mini = mini_raw.copy()
    mini["File"] = "MinisteriDades.csv"

    df = pd.concat([gene, mini], ignore_index=True, sort=False)     # gene rows first, then ministry

    # Causa regrouping (sequential text transforms)
    for codes, label in CAUSA_GROUPS:
        hit = df["Causa"].apply(lambda v: isinstance(v, str) and any(c in v for c in codes))
        df.loc[hit, "Causa"] = label

    # Types: Campania/ numbers
    df["Campania"] = to_number(df["Campania"])
    for c in ["HAARBRADES", "HANOARBRAD", "SuperficieTotalForestal", "SuperficieAgricola",
              "OtrasSuperficiesNoforestales"]:
        df[c] = to_number(df[c])

    # Dates (Extinguido): Generalitat = DD/MM/YYYY, ministry = D/Mes/YYYY H:m:s (day always first);
    # toDate() / toDate("d/MM/yyyy H:m:s") -> ISO, keep original on failure
    df["Extinguido"] = normalize_date(df["Extinguido"])

    df["SuperficieTotalNoForestal"] = df["SuperficieAgricola"] + df["OtrasSuperficiesNoforestales"]
    df = df.drop(columns=["Moticació"])

    # Nom vegueria = join(coalesce('Nom vegueria',''), coalesce('Nom Vegueria',''))
    vegs = [c for c in ("Nom vegueria", "Nom Vegueria") if c in df.columns]
    df["Nom vegueria"] = df[vegs].fillna("").agg("".join, axis=1)
    df = df.drop(columns=[c for c in vegs if c != "Nom vegueria"])

    # Single-cell edits + removal of the 2 rows that stayed without municipality
    key = df["NumeroParte"].astype(str)
    for np_, (name, code) in MANUAL_FIX.items():
        m = (key == np_) & (df["File"] == "MinisteriDades.csv")
        df.loc[m, "Nom municipi"] = name
        if code:
            df.loc[m, "Codi municipi"] = code
    blank = df["Nom municipi"].isna() | (df["Nom municipi"].astype(str).str.strip() == "")
    print(f"rows removed (blank Nom municipi): {int(blank.sum())}  (OpenRefine removed 2)")
    df = df[~blank].reset_index(drop=True)

    # Nom comarca fixes
    df["Nom comarca"] = df["Nom comarca"].replace({"Garrigies": "Garrigues", "Aran": "Val d'Aran",
                                                  "Montisà": "Montsià"})

    # Any (campaign year = last 4 digits of Campania)
    df["Any"] = df["Campania"].astype(str).str.extract(r"(\d{4})\s*$")[0].astype(float).astype("Int64")

    # Causa -> CausaCode + description
    df["Causa"] = df["Causa"].apply(lambda v: v if not isinstance(v, str) else (
        "[290] Otras causas no intencionales" if "[290]" in v else re.sub(r"\s+", " ", v.strip())))
    parts = df["Causa"].astype("string").str.extract(r"^\[(\d+)\]\s*(.*)$")   # GREL match(): whole string
    matched = parts[0].notna()
    df["CausaCode"] = parts[0]
    df.loc[matched, "Causa"] = parts.loc[matched, 1].str.strip()
    blank_causa = df["Causa"].isna() | (df["Causa"].astype(str).str.strip() == "")
    df.loc[blank_causa, "Causa"] = "Desconocida"
    df["CausaCode"] = df["CausaCode"].fillna("500")

    # SuperficieTotal and FireSize
    num = lambda c: pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["SuperficieTotal"] = num("SuperficieTotalForestal") + num("SuperficieTotalNoForestal")
    sf = pd.to_numeric(df["SuperficieTotalForestal"], errors="coerce")
    df["FireSize"] = pd.Series("Medium (1-500 ha)", index=df.index) \
        .mask(sf > 500, "Large (>500 ha)").mask(sf < 1, "Small (<1 ha)")
    df["HANOFOREST"] = to_number(df["HANOFOREST"])

    # CoordX / CoordY: just the ministry columns renamed (Generalitat rows stay blank)
    df = df.rename(columns={"CoordenadaX": "CoordX", "CoordenadaY": "CoordY"})

    # Data Incendi: the ministry column, normalised to ISO.
    # Generalitat rows have no start date -> for now the same as Extinguido
    is_gene = df["File"] == "IncendisGene.csv"
    df["Data Incendi"] = normalize_date(df["Data Incendi"])
    df.loc[is_gene, "Data Incendi"] = df.loc[is_gene, "Extinguido"]

    return df[FINAL_COLUMNS]


if __name__ == "__main__":
    out = build_final()
    print(out.shape)
    out.to_csv(OUT_CSV, index=False, float_format="%.12g")

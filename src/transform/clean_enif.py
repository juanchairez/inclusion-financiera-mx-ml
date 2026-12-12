from pathlib import Path
import numpy as np
import pandas as pd

REGION_MAP = {
    1: "Noroeste",
    2: "Noreste",
    3: "Occidente y Bajío",
    4: "Ciudad de México",
    5: "Centro Sur y Oriente",
    6: "Sur",
}


def _weighted_pct(df: pd.DataFrame, col: str, weight: str = "FAC_PER") -> float:
    valid = df[[col, weight]].dropna()
    if valid.empty or valid[weight].sum() == 0:
        return np.nan
    return float((valid[col] * valid[weight]).sum() / valid[weight].sum() * 100.0)


def build_enif_interm(
    raw_path: str = "data/raw/enif/TMODULO.csv",
    estrato_out: str = "data/interm/enif_estrato.parquet",
    indiv_out: str = "data/interm/enif_individuos.parquet",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(raw_path, encoding="latin-1", low_memory=False)

    # 1. Base limpia a nivel individuo (13,502 adultos encuestados)
    cols_p5_1 = [f"P5_1_{i}" for i in range(1, 7) if f"P5_1_{i}" in df.columns]
    indiv = pd.DataFrame(
        {
            "LLAVEMOD": df["LLAVEMOD"].astype(str),
            "REGION": pd.to_numeric(df["REGION"], errors="coerce").astype("Int64"),
            "region_cnbv": pd.to_numeric(df["REGION"], errors="coerce").map(REGION_MAP),
            "tloc_enif": pd.to_numeric(df["TLOC"], errors="coerce").astype("Int64"),
            "SEXO": pd.to_numeric(df["SEXO"], errors="coerce").astype("Int64"),
            "EDAD": pd.to_numeric(df["EDAD_V"], errors="coerce"),
            "NIV_ESCOLARIDAD": pd.to_numeric(df["NIV"], errors="coerce").astype("Int64"),
            "FAC_PER": pd.to_numeric(df["FAC_PER"], errors="coerce"),
            # Indicadores binarios de tenencia y uso (1 = Sí, 0 = No)
            "tiene_cuenta_formal": (df[cols_p5_1] == 1).any(axis=1).astype(int),
            "tiene_tarjeta_debito": (pd.to_numeric(df["P7_2_1"], errors="coerce") == 1).astype(int),
            "tiene_tarjeta_credito": (pd.to_numeric(df["P7_2_2"], errors="coerce") == 1).astype(int),
            "pref_efectivo_menor500": (pd.to_numeric(df["P7_1_1"], errors="coerce") == 3).astype(int),
            "pref_efectivo_mayor500": (pd.to_numeric(df["P7_1_2"], errors="coerce") == 3).astype(int),
            "usa_atm": (pd.to_numeric(df["P10_1"], errors="coerce") == 1).astype(int),
            "usa_corresponsal": (pd.to_numeric(df["P10_4"], errors="coerce") == 1).astype(int),
        }
    )

    out_ind = Path(indiv_out)
    out_ind.parent.mkdir(parents=True, exist_ok=True)
    indiv.to_parquet(out_ind, index=False)
    print(f"ENIF individuos guardado: {len(indiv):,} registros en {out_ind}")

    # 2. Tasas ponderadas por estrato (region_cnbv x tloc_enif)
    metricas = {
        "enif_pct_cuenta_formal": "tiene_cuenta_formal",
        "enif_pct_debito": "tiene_tarjeta_debito",
        "enif_pct_credito": "tiene_tarjeta_credito",
        "enif_pct_efectivo_menor500": "pref_efectivo_menor500",
        "enif_pct_efectivo_mayor500": "pref_efectivo_mayor500",
        "enif_pct_usa_atm": "usa_atm",
        "enif_pct_usa_corresponsal": "usa_corresponsal",
    }

    filas_estrato = []
    for (reg, tloc), grupo in indiv.groupby(["region_cnbv", "tloc_enif"], dropna=True):
        fila = {
            "region_cnbv": reg,
            "tloc_enif": int(tloc),
            "enif_muestra_n": len(grupo),
        }
        for col_dest, col_orig in metricas.items():
            fila[col_dest] = _weighted_pct(grupo, col_orig)
        filas_estrato.append(fila)
    df_obs = pd.DataFrame(filas_estrato)

    # Promedio regional de respaldo para estratos sin muestra (ej. CDMX rural)
    filas_region = []
    for reg, grupo in indiv.groupby("region_cnbv", dropna=True):
        fila = {"region_cnbv": reg}
        for col_dest, col_orig in metricas.items():
            fila[f"{col_dest}_reg"] = _weighted_pct(grupo, col_orig)
        filas_region.append(fila)
    df_reg = pd.DataFrame(filas_region)

    # Rejilla completa de 24 estratos (6 regiones x 4 tamaños de localidad) sin nulos
    grid = pd.MultiIndex.from_product(
        [list(REGION_MAP.values()), [1, 2, 3, 4]],
        names=["region_cnbv", "tloc_enif"],
    ).to_frame(index=False)

    df_estrato = grid.merge(df_obs, on=["region_cnbv", "tloc_enif"], how="left").merge(
        df_reg, on="region_cnbv", how="left"
    )
    df_estrato["enif_muestra_n"] = df_estrato["enif_muestra_n"].fillna(0).astype(int)

    for col_dest in metricas.keys():
        df_estrato[col_dest] = df_estrato[col_dest].fillna(df_estrato[f"{col_dest}_reg"])
        df_estrato = df_estrato.drop(columns=[f"{col_dest}_reg"])

    out_est = Path(estrato_out)
    df_estrato.to_parquet(out_est, index=False)
    print(f"ENIF por estrato guardado: {len(df_estrato)} estratos en {out_est}")

    return df_estrato, indiv


if __name__ == "__main__":
    build_enif_interm()
from pathlib import Path
import pandas as pd


def build_iter_municipal(
    input_path: str = "data/raw/iter/conjunto_de_datos_iter_00CSV20.csv",
    output_path: str = "data/interm/iter_municipal.parquet",
) -> pd.DataFrame:
    cols_uso = [
        "ENTIDAD",
        "NOM_ENT",
        "MUN",
        "NOM_MUN",
        "LOC",
        "POBTOT",
        "P_18YMAS",
        "GRAPROES",
        "PEA",
        "POCUPADA",
        "TVIVPARHAB",
        "VPH_INTER",
        "VPH_CEL",
    ]

    df = pd.read_csv(
        input_path,
        usecols=cols_uso,
        na_values=["*", "N/D"],
        encoding="utf-8-sig",
    )

    # Filtrar únicamente totales municipales (excluye resumen nacional y estatal)
    df_mun = df[(df["ENTIDAD"] != 0) & (df["MUN"] != 0) & (df["LOC"] == 0)].copy()

    # Construir llave CVEGEO a 5 dígitos
    df_mun["CVEGEO"] = (
        df_mun["ENTIDAD"].astype(int).astype(str).str.zfill(2)
        + df_mun["MUN"].astype(int).astype(str).str.zfill(3)
    )

    # Asegurar tipos numéricos
    num_cols = [
        "POBTOT",
        "P_18YMAS",
        "GRAPROES",
        "PEA",
        "POCUPADA",
        "TVIVPARHAB",
        "VPH_INTER",
        "VPH_CEL",
    ]
    for col in num_cols:
        df_mun[col] = pd.to_numeric(df_mun[col], errors="coerce")

    # Tasas porcentuales de conectividad y actividad económica
    df_mun["pct_internet"] = (df_mun["VPH_INTER"] / df_mun["TVIVPARHAB"]) * 100
    df_mun["pct_celular"] = (df_mun["VPH_CEL"] / df_mun["TVIVPARHAB"]) * 100
    df_mun["tasa_ocupacion"] = (df_mun["POCUPADA"] / df_mun["PEA"]) * 100

    cols_finales = [
        "CVEGEO",
        "NOM_ENT",
        "NOM_MUN",
        "POBTOT",
        "P_18YMAS",
        "GRAPROES",
        "PEA",
        "POCUPADA",
        "tasa_ocupacion",
        "TVIVPARHAB",
        "pct_internet",
        "pct_celular",
    ]

    df_final = df_mun[cols_finales].sort_values("CVEGEO").reset_index(drop=True)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df_final.to_parquet(out, index=False)
    print(f"ITER municipal listo: {len(df_final)} municipios guardados en {out}")
    return df_final


if __name__ == "__main__":
    build_iter_municipal()
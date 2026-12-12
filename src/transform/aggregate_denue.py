from pathlib import Path
import pandas as pd


def aggregate_denue_municipal(
    denue_dir: str = "data/raw/denue",
    output_path: str = "data/interm/denue_municipal.parquet",
) -> pd.DataFrame:
    csv_files = sorted(Path(denue_dir).glob("denue_inegi_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No se encontraron archivos denue_inegi_*.csv en {denue_dir}")

    acumulado = []

    for file_path in csv_files:
        print(f"Procesando {file_path.name}...")
        # Normalizar encabezados en la primera lectura
        sample = pd.read_csv(file_path, nrows=1, encoding="latin-1")
        col_map = {c: c.lower().strip() for c in sample.columns}
        needed = [c for c, norm in col_map.items() if norm in {"cve_ent", "cve_mun", "codigo_act", "per_ocu"}]

        for chunk in pd.read_csv(
            file_path,
            usecols=needed,
            chunksize=100_000,
            encoding="latin-1",
            dtype=str,
        ):
            chunk = chunk.rename(columns=col_map)
            chunk["CVEGEO"] = (
                chunk["cve_ent"].str.strip().str.zfill(2)
                + chunk["cve_mun"].str.strip().str.zfill(3)
            )
            sector = chunk["codigo_act"].str.strip().str[:2]
            es_micro = chunk["per_ocu"].str.strip().str.startswith("0 a 5").fillna(False)

            chunk["unidades_total"] = 1
            chunk["unidades_comercio_46"] = (sector == "46").astype(int)
            chunk["unidades_alimentos_72"] = (sector == "72").astype(int)
            chunk["unidades_finanzas_52"] = (sector == "52").astype(int)
            chunk["unidades_micro"] = es_micro.astype(int)

            grp = (
                chunk.groupby("CVEGEO", as_index=False)[
                    [
                        "unidades_total",
                        "unidades_comercio_46",
                        "unidades_alimentos_72",
                        "unidades_finanzas_52",
                        "unidades_micro",
                    ]
                ]
                .sum()
            )
            acumulado.append(grp)

    df_denue = (
        pd.concat(acumulado, ignore_index=True)
        .groupby("CVEGEO", as_index=False)
        .sum()
        .sort_values("CVEGEO")
        .reset_index(drop=True)
    )

    df_denue["pct_microempresas"] = (
        df_denue["unidades_micro"] / df_denue["unidades_total"]
    ) * 100

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df_denue.to_parquet(out, index=False)
    print(f"DENUE municipal listo: {len(df_denue)} municipios guardados en {out}")
    return df_denue


if __name__ == "__main__":
    aggregate_denue_municipal()
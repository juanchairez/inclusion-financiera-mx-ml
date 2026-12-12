from pathlib import Path
import pandas as pd


def build_quarterly_banxico(
    input_path: str = "data/raw/banxico/series_banxico.csv",
    output_path: str = "data/interm/banxico_trimestral.parquet",
) -> pd.DataFrame:
    df = pd.read_csv(input_path, parse_dates=["fecha"])
    df = df.set_index("fecha").sort_index()

    # Definir regla de agregación por tipo de variable
    cols_suma = [c for c in df.columns if c.startswith(("spei_", "tpv_"))]
    cols_promedio = [c for c in df.columns if c in ("inpc_general", "tiie_28d", "cetes_28d")]

    agg_rules = {col: "sum" for col in cols_suma}
    agg_rules.update({col: "mean" for col in cols_promedio})

    # Agrupar por inicio de trimestre (Ene 1, Abr 1, Jul 1, Oct 1)
    df_q = df.resample("QS").agg(agg_rules).reset_index()

    # Crear identificador trimestral compatible con CNBV (ej. "202603" para Q1 2026)
    quarter_end_month = (df_q["fecha"].dt.quarter * 3).astype(str).str.zfill(2)
    df_q["periodo_cnbv"] = df_q["fecha"].dt.year.astype(str) + quarter_end_month

    # Feature Engineering: proporción de operaciones SPEI de bajo monto (<= $1,000 MXN)
    ops_bajo_monto = [
        "spei_0_50_ops",
        "spei_50_100_ops",
        "spei_100_200_ops",
        "spei_200_400_ops",
        "spei_400_1000_ops",
    ]
    df_q["spei_bajo_monto_ops"] = df_q[ops_bajo_monto].sum(axis=1)
    df_q["spei_share_bajo_monto"] = (
        df_q["spei_bajo_monto_ops"] / df_q["spei_total_ops"]
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df_q.to_parquet(out, index=False)
    print(f"Tabla trimestral lista: {len(df_q)} trimestres guardados en {out}")
    return df_q


if __name__ == "__main__":
    build_quarterly_banxico()
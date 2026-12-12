from pathlib import Path
import numpy as np
import pandas as pd


def build_master_table(
    iter_path: str = "data/interm/iter_municipal.parquet",
    denue_path: str = "data/interm/denue_municipal.parquet",
    cnbv_path: str = "data/interm/cnbv_municipal.parquet",
    output_path: str = "data/processed/maestra_municipal.parquet",
) -> pd.DataFrame:
    df_iter = pd.read_parquet(iter_path)
    df_denue = pd.read_parquet(denue_path)
    df_cnbv = pd.read_parquet(cnbv_path)

    # 1. LEFT JOIN sobre el universo municipal del ITER
    df = df_iter.merge(df_denue, on="CVEGEO", how="left").merge(
        df_cnbv, on="CVEGEO", how="left"
    )

    # Identificar columnas numéricas de la CNBV (excluyendo llaves, texto e índice de rezago)
    cols_cnbv_excl = {"CVEGEO", "region_cnbv", "tipo_poblacion_cnbv", "indice_rezago_social"}
    cols_cnbv_conteo = [c for c in df_cnbv.columns if c not in cols_cnbv_excl]

    # Contar métricas financieras ocultas por secreto bancario o sin presencia
    df["cnbv_datos_reservados"] = df[cols_cnbv_conteo].isna().sum(axis=1)

    # Imputar 0 en conteos municipales sin registro comercial o financiero
    cols_denue_conteo = [c for c in df_denue.columns if c not in ("CVEGEO", "pct_microempresas")]
    df[cols_denue_conteo + cols_cnbv_conteo] = df[cols_denue_conteo + cols_cnbv_conteo].fillna(0)
    df["pct_microempresas"] = df["pct_microempresas"].fillna(0)

    # 2. Normalización por cada 10,000 adultos (P_18YMAS)
    factor_10k = df["P_18YMAS"] / 10_000.0
    vars_a_normalizar = cols_denue_conteo + cols_cnbv_conteo

    for col in vars_a_normalizar:
        df[f"{col}_10k"] = np.where(factor_10k > 0, df[col] / factor_10k, 0.0)

    # 3. Feature Engineering: ratios estructurales y transaccionales
    # Infraestructura física: terminales punto de venta por cajero automático
    df["ratio_tpv_atm"] = df["tpv"] / (df["atm"] + 1.0)

    # Uso efectivo vs. digital: transacciones en TPV por cada transacción en cajero
    df["ratio_tx_tpv_atm"] = df["tx_tpv"] / (df["tx_atm"] + 1.0)

    # Capilaridad bancaria alternativa: corresponsales por sucursal
    df["ratio_corresponsales_sucursales"] = df["corresponsales"] / (df["sucursales"] + 1.0)

    # Penetración de terminales en el tejido comercial local
    df["ratio_tpv_comercio"] = df["establecimientos_tpv"] / (df["unidades_total"] + 1.0)

    # 4. Variable objetivo para Clasificación: Alta dependencia al efectivo
    # Cuartil inferior del ratio de transacciones digitales (TPV) frente a retiros (ATM)
    umbral_q25 = df["ratio_tx_tpv_atm"].quantile(0.25)
    df["alta_dependencia_efectivo"] = (df["ratio_tx_tpv_atm"] <= umbral_q25).astype(int)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    print(f"Tabla maestra generada: {df.shape[0]} municipios x {df.shape[1]} variables en {out}")
    print(f"Umbral Q25 ratio_tx_tpv_atm: {umbral_q25:.4f} | Clase 1 (alta dependencia): {df['alta_dependencia_efectivo'].mean()*100:.1f}%")
    return df


if __name__ == "__main__":
    build_master_table()
    
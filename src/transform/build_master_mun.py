from pathlib import Path
import numpy as np
import pandas as pd

ENTIDAD_A_REGION_CNBV = {
    "02": "Noroeste", "03": "Noroeste", "08": "Noroeste",
    "10": "Noroeste", "25": "Noroeste", "26": "Noroeste",
    "05": "Noreste", "19": "Noreste", "24": "Noreste", "28": "Noreste",
    "01": "Occidente y Bajío", "06": "Occidente y Bajío", "11": "Occidente y Bajío",
    "14": "Occidente y Bajío", "16": "Occidente y Bajío", "18": "Occidente y Bajío",
    "22": "Occidente y Bajío", "32": "Occidente y Bajío",
    "09": "Ciudad de México",
    "13": "Centro Sur y Oriente", "15": "Centro Sur y Oriente", "17": "Centro Sur y Oriente",
    "21": "Centro Sur y Oriente", "29": "Centro Sur y Oriente", "30": "Centro Sur y Oriente",
    "04": "Sur", "07": "Sur", "12": "Sur", "20": "Sur",
    "23": "Sur", "27": "Sur", "31": "Sur",
}

TIPO_POB_A_TLOC = {
    "Metrópoli": 1,
    "Semi-metrópoli": 1,
    "Urbano": 2,
    "En transición": 2,
    "Semi-urbano": 3,
    "Rural": 4,
}


def build_master_table(
    iter_path: str = "data/interm/iter_municipal.parquet",
    denue_path: str = "data/interm/denue_municipal.parquet",
    cnbv_path: str = "data/interm/cnbv_municipal.parquet",
    enif_estrato_path: str = "data/interm/enif_estrato.parquet",
    output_path: str = "data/processed/maestra_municipal.parquet",
) -> pd.DataFrame:
    rutas = [iter_path, denue_path, cnbv_path, enif_estrato_path]
    faltantes = [r for r in rutas if not Path(r).exists()]
    if faltantes:
        raise FileNotFoundError(f"Faltan tablas intermedias requeridas: {faltantes}")

    df_iter = pd.read_parquet(iter_path)
    df_denue = pd.read_parquet(denue_path)
    df_cnbv = pd.read_parquet(cnbv_path)
    df_enif = pd.read_parquet(enif_estrato_path)

    # 1. LEFT JOIN municipal sobre el catálogo completo del ITER
    df = (
        df_iter.merge(df_denue, on="CVEGEO", how="left")
        .merge(df_cnbv, on="CVEGEO", how="left")
    )

    # Respaldo regional desde CVEGEO[:2] si algún municipio no vino en CNBV
    region_fallback = df["CVEGEO"].str[:2].map(ENTIDAD_A_REGION_CNBV)
    df["region_cnbv"] = df["region_cnbv"].fillna(region_fallback)
    df["tipo_poblacion_cnbv"] = df["tipo_poblacion_cnbv"].fillna("Rural")

    # 2. Auditoría de secreto bancario e imputación de conteos faltantes
    cols_cnbv_excl = {"CVEGEO", "region_cnbv", "tipo_poblacion_cnbv", "indice_rezago_social"}
    cols_cnbv_conteo = [c for c in df_cnbv.columns if c not in cols_cnbv_excl]
    cols_denue_conteo = [c for c in df_denue.columns if c not in ("CVEGEO", "pct_microempresas")]

    df["cnbv_datos_reservados"] = df[cols_cnbv_conteo].isna().sum(axis=1)
    df[cols_denue_conteo + cols_cnbv_conteo] = df[cols_denue_conteo + cols_cnbv_conteo].fillna(0)
    df["pct_microempresas"] = df["pct_microempresas"].fillna(0)

    # 3. Normalización por cada 10,000 adultos (P_18YMAS)
    factor_10k = df["P_18YMAS"] / 10_000.0
    for col in cols_denue_conteo + cols_cnbv_conteo:
        df[f"{col}_10k"] = np.where(factor_10k > 0, df[col] / factor_10k, 0.0)

    # 4. Feature Engineering: ratios estructurales y transaccionales
    df["ratio_tpv_atm"] = df["tpv"] / (df["atm"] + 1.0)
    df["ratio_tx_tpv_atm"] = df["tx_tpv"] / (df["tx_atm"] + 1.0)
    df["ratio_corresponsales_sucursales"] = df["corresponsales"] / (df["sucursales"] + 1.0)
    df["ratio_tpv_comercio"] = df["establecimientos_tpv"] / (df["unidades_total"] + 1.0)

    # 5. Enriquecimiento conductual desde ENIF por estrato (region_cnbv x tloc_enif)
    df["tloc_enif"] = df["tipo_poblacion_cnbv"].map(TIPO_POB_A_TLOC).fillna(4).astype(int)
    cols_enif_metricas = [c for c in df_enif.columns if c.startswith("enif_pct_")]
    df = df.merge(
        df_enif[["region_cnbv", "tloc_enif"] + cols_enif_metricas],
        on=["region_cnbv", "tloc_enif"],
        how="left",
    )

    # 6. Targets de clasificación: general y condicionado a infraestructura existente
    umbral_q25 = df["ratio_tx_tpv_atm"].quantile(0.25)
    df["alta_dependencia_efectivo"] = (df["ratio_tx_tpv_atm"] <= umbral_q25).astype(int)

    tiene_infra = (df["atm"] > 0) | (df["tpv"] > 0)
    df["regimen_uso_efectivo"] = np.select(
        [
            df["alta_dependencia_efectivo"] == 0,
            (df["alta_dependencia_efectivo"] == 1) & (~tiene_infra),
            (df["alta_dependencia_efectivo"] == 1) & tiene_infra,
        ],
        [
            "0_Uso_digital_moderado_alto",
            "1_Exclusion_fisica_total",
            "2_Alta_dependencia_con_infraestructura",
        ],
        default="0_Uso_digital_moderado_alto",
    )
    df["dependencia_efectivo_con_infra"] = np.where(
        tiene_infra, df["alta_dependencia_efectivo"], np.nan
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)

    print(f"Tabla maestra generada: {df.shape[0]} municipios x {df.shape[1]} variables en {out}")
    print(f"Umbral Q25 ratio_tx_tpv_atm: {umbral_q25:.4f} | Clase 1 general: {df['alta_dependencia_efectivo'].mean()*100:.1f}%")
    print("Desglose regimen_uso_efectivo:\n", df["regimen_uso_efectivo"].value_counts().to_string())
    return df


if __name__ == "__main__":
    build_master_table()
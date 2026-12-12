from pathlib import Path
import pandas as pd


def _normalizar_cvegeo(df: pd.DataFrame, col_mun: int = 1, col_edo: int = 2) -> pd.Series:
    mun_raw = df.iloc[:, col_mun].astype(str).str.extract(r"(\d+)")[0]
    edo_raw = df.iloc[:, col_edo].astype(str).str.extract(r"(\d+)")[0]

    # Si Clave Municipio trae 1 a 3 dígitos, antepone Clave Estado; si ya trae 4-5, rellena a 5
    cvegeo = mun_raw.where(
        mun_raw.str.len() > 3,
        edo_raw.str.zfill(2) + mun_raw.str.zfill(3),
    )
    return cvegeo.str.zfill(5)


def _leer_hoja_cnbv(
    xlsx_path: Path,
    sheet_name: str,
    col_map: dict[int, str],
    cols_texto: dict[int, str] | None = None,
) -> pd.DataFrame:
    # Fila 1 (índice 1) contiene el total nacional de referencia
    totales_ref = pd.read_excel(xlsx_path, sheet_name=sheet_name, header=None, nrows=2).iloc[1]

    # Los registros municipales comienzan en la fila 13 (skiprows=12)
    df = pd.read_excel(xlsx_path, sheet_name=sheet_name, header=None, skiprows=12)
    df["CVEGEO"] = _normalizar_cvegeo(df, col_mun=1, col_edo=2)

    # Filtrar solo municipios válidos (5 dígitos, excluye totales estatales '000' y filas de notas)
    edo_num = pd.to_numeric(df.iloc[:, 2], errors="coerce")
    mask_valido = (
        df["CVEGEO"].notna()
        & (df["CVEGEO"].str.len() == 5)
        & (~df["CVEGEO"].str.endswith("000"))
        & (edo_num.between(1, 32))
    )
    df = df[mask_valido].copy()

    out_df = pd.DataFrame({"CVEGEO": df["CVEGEO"].values})

    if cols_texto:
        for idx, nombre in cols_texto.items():
            out_df[nombre] = df.iloc[:, idx].astype(str).str.strip().values

    for idx, nombre in col_map.items():
        serie_num = pd.to_numeric(
            df.iloc[:, idx].astype(str).str.replace(",", "", regex=False),
            errors="coerce",
        )
        out_df[nombre] = serie_num.values

        # Validación rápida contra el total nacional de la fila 2
        ref_val = pd.to_numeric(totales_ref.iloc[idx], errors="coerce")
        suma_mun = serie_num.sum()
        if pd.notna(ref_val) and ref_val > 0:
            cobertura = (suma_mun / ref_val) * 100
            print(f"  [{sheet_name}] {nombre}: {suma_mun:,.0f} / {ref_val:,.0f} ({cobertura:.1f}%)")

    return out_df.groupby("CVEGEO", as_index=False).first()


def build_cnbv_municipal(
    input_path: str = "data/raw/cnbv/Base_de_Datos_de_Inclusion_Financiera_202603.xlsx",
    output_path: str = "data/interm/cnbv_municipal.parquet",
) -> pd.DataFrame:
    xlsx_path = Path(input_path)

    # 1. BD Infraestructura Mun (Todos los sectores + contexto regional)
    cols_infra_texto = {
        3: "region_cnbv",
        10: "tipo_poblacion_cnbv",
    }
    cols_infra_num = {
        11: "indice_rezago_social",
        12: "corresponsales",
        13: "sucursales",
        14: "atm",
        15: "tpv",
        16: "establecimientos_tpv",
        17: "contratos_banca_movil",
        18: "tx_atm",
        19: "tx_tpv",
        45: "contratos_movil_sofipo",
    }
    df_infra = _leer_hoja_cnbv(
        xlsx_path, "BD Infraestructura Mun", cols_infra_num, cols_infra_texto
    )

    # 2. BD Captación Mun (Todos los sectores)
    cols_captacion = {
        18: "tarjetas_debito_banca",
        22: "tarjetas_debito_eacp",
        23: "cuentas_captacion_total",
    }
    df_capt = _leer_hoja_cnbv(xlsx_path, "BD Captación Mun", cols_captacion)
    df_capt["tarjetas_debito_total"] = (
        df_capt["tarjetas_debito_banca"].fillna(0) + df_capt["tarjetas_debito_eacp"].fillna(0)
    )

    # 3. BD Crédito Mun (Todos los sectores)
    cols_credito = {
        12: "tarjetas_credito_banca",
        19: "tarjetas_credito_eacp",
        23: "creditos_total",
    }
    df_cred = _leer_hoja_cnbv(xlsx_path, "BD Crédito Mun", cols_credito)
    df_cred["tarjetas_credito_total"] = (
        df_cred["tarjetas_credito_banca"].fillna(0) + df_cred["tarjetas_credito_eacp"].fillna(0)
    )

    # Unir las 3 dimensiones de la CNBV
    df_cnbv = df_infra.merge(df_capt, on="CVEGEO", how="outer").merge(
        df_cred, on="CVEGEO", how="outer"
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df_cnbv.to_parquet(out, index=False)
    print(f"\nCNBV municipal listo: {len(df_cnbv)} municipios guardados en {out}")
    return df_cnbv


if __name__ == "__main__":
    build_cnbv_municipal()
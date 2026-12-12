import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.extract.banxico_api import SERIES_MACRO, fetch_banxico_series
from src.transform.aggregate_denue import aggregate_denue_municipal
from src.transform.build_master_mun import build_master_table
from src.transform.clean_banxico import build_quarterly_banxico
from src.transform.clean_cnbv import build_cnbv_municipal
from src.transform.clean_enif import build_enif_interm
from src.transform.clean_iter import build_iter_municipal
from src.transform.polig_mun import build_municipios_geojson


def validate_outputs() -> None:
    """Ejecuta validaciones de integridad sobre las tablas intermedias y la tabla maestra."""
    print("\n=== Validando integridad de tablas generadas ===")

    # 1. ITER municipal
    df_iter = pd.read_parquet(ROOT_DIR / "data/interm/iter_municipal.parquet")
    assert len(df_iter) == 2469, f"Se esperaban 2469 municipios en ITER, hay {len(df_iter)}"
    assert df_iter["CVEGEO"].is_unique, "CVEGEO duplicado en iter_municipal"
    assert (df_iter["P_18YMAS"] > 0).all(), "Existen municipios con P_18YMAS <= 0 en ITER"

    # 2. CNBV municipal
    df_cnbv = pd.read_parquet(ROOT_DIR / "data/interm/cnbv_municipal.parquet")
    assert df_cnbv["CVEGEO"].is_unique, "CVEGEO duplicado en cnbv_municipal"
    assert (~df_cnbv["CVEGEO"].str.endswith("000")).all(), "Se colaron totales estatales ('000') en CNBV"
    assert df_cnbv["indice_rezago_social"].notna().sum() > 2400, (
        "indice_rezago_social tiene demasiados nulos en cnbv_municipal"
    )

    # 3. ENIF por estrato
    df_enif = pd.read_parquet(ROOT_DIR / "data/interm/enif_estrato.parquet")
    assert len(df_enif) == 24, f"Se esperaban 24 estratos ENIF (6x4), hay {len(df_enif)}"
    enif_cols = [c for c in df_enif.columns if c.startswith("enif_pct_")]
    assert df_enif[enif_cols].notna().all().all(), "Hay nulos en métricas de enif_estrato"
    assert ((df_enif[enif_cols] >= 0) & (df_enif[enif_cols] <= 100)).all().all(), (
        "Porcentajes ENIF fuera de rango [0, 100]"
    )

    # 4. Banxico trimestral
    df_bmx = pd.read_parquet(ROOT_DIR / "data/interm/banxico_trimestral.parquet")
    assert "trimestre_completo" in df_bmx.columns, "Falta columna trimestre_completo en banxico_trimestral"
    assert set(df_bmx["trimestre_completo"].unique()).issubset({0, 1})
    completos = df_bmx[df_bmx["trimestre_completo"] == 1]
    assert len(completos) > 0, "No hay trimestres completos en banxico_trimestral"
    assert (completos["spei_total_ops"] > 0).all() and (completos["tpv_total_ops"] > 0).all()
    share_valid = df_bmx["spei_share_bajo_monto"].dropna()
    assert ((share_valid >= 0) & (share_valid <= 1)).all(), "spei_share_bajo_monto fuera de [0, 1]"

    # 5. Tabla maestra municipal
    df_m = pd.read_parquet(ROOT_DIR / "data/processed/maestra_municipal.parquet")
    assert df_m.shape == (2469, 76), f"Shape inesperado en maestra_municipal: {df_m.shape}"
    assert df_m["CVEGEO"].is_unique, "CVEGEO duplicado en maestra_municipal"
    assert (df_m["CVEGEO"].str.len() == 5).all(), "CVEGEO debe tener exactamente 5 dígitos"

    cols_sin_nulos = [
        "CVEGEO", "NOM_ENT", "NOM_MUN", "POBTOT", "P_18YMAS",
        "region_cnbv", "tipo_poblacion_cnbv", "tloc_enif",
        "cnbv_datos_reservados", "alta_dependencia_efectivo", "regimen_uso_efectivo",
    ] + enif_cols
    null_counts = df_m[cols_sin_nulos].isna().sum()
    cols_con_nulos = null_counts[null_counts > 0].to_dict()
    assert not cols_con_nulos, f"Nulos inesperados en maestra_municipal: {cols_con_nulos}"

    pct_cols = ["tasa_ocupacion", "pct_internet", "pct_celular", "pct_microempresas"] + enif_cols
    assert ((df_m[pct_cols] >= 0) & (df_m[pct_cols] <= 100)).all().all(), (
        "Porcentajes fuera de rango [0, 100] en maestra_municipal"
    )

    assert set(df_m["alta_dependencia_efectivo"].unique()) == {0, 1}
    regimenes_validos = {
        "0_Uso_digital_moderado_alto",
        "1_Exclusion_fisica_total",
        "2_Alta_dependencia_con_infraestructura",
    }
    assert set(df_m["regimen_uso_efectivo"].unique()) == regimenes_validos

    tiene_infra = (df_m["atm"] > 0) | (df_m["tpv"] > 0)
    assert df_m.loc[tiene_infra, "dependencia_efectivo_con_infra"].notna().all(), (
        "Hay nulos en dependencia_efectivo_con_infra para municipios con infraestructura"
    )
    assert df_m.loc[~tiene_infra, "dependencia_efectivo_con_infra"].isna().all(), (
        "Municipios sin ATM ni TPV deben tener NaN en dependencia_efectivo_con_infra"
    )

    print("Todas las validaciones de integridad pasaron correctamente.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Orquestador reproducible del pipeline ETL de Inclusión Financiera."
    )
    parser.add_argument(
        "--extract-banxico",
        action="store_true",
        help="Descarga nuevamente las series desde la API del SIE de Banxico antes de transformar.",
    )
    parser.add_argument(
        "--skip-denue",
        action="store_true",
        help="Omite la reagregación de DENUE (~2 GB) si denue_municipal.parquet ya existe.",
    )
    parser.add_argument(
        "--geo-zip",
        type=Path,
        default=None,
        help="Ruta opcional al ZIP del Marco Geoestadístico para regenerar municipios_mx.geojson.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Ejecuta únicamente las validaciones de integridad sin reprocesar archivos.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not args.validate_only:
        if args.extract_banxico:
            print("=== [0/6] Extrayendo series Banxico API ===")
            df_bmx_raw = fetch_banxico_series(SERIES_MACRO)
            raw_bmx_path = ROOT_DIR / "data/raw/banxico/series_banxico.csv"
            raw_bmx_path.parent.mkdir(parents=True, exist_ok=True)
            df_bmx_raw.to_csv(raw_bmx_path, index=False)

        print("=== [1/6] Transformando ITER municipal ===")
        build_iter_municipal(
            input_path=str(ROOT_DIR / "data/raw/iter/conjunto_de_datos_iter_00CSV20.csv"),
            output_path=str(ROOT_DIR / "data/interm/iter_municipal.parquet"),
        )

        denue_out = ROOT_DIR / "data/interm/denue_municipal.parquet"
        if args.skip_denue and denue_out.exists():
            print("=== [2/6] Omitiendo DENUE (--skip-denue activo y parquet existente) ===")
        else:
            print("=== [2/6] Agregando DENUE municipal ===")
            aggregate_denue_municipal(
                denue_dir=str(ROOT_DIR / "data/raw/denue"),
                output_path=str(denue_out),
            )

        print("=== [3/6] Limpiando CNBV municipal ===")
        build_cnbv_municipal(
            input_path=str(ROOT_DIR / "data/raw/cnbv/Base_de_Datos_de_Inclusion_Financiera_202603.xlsx"),
            output_path=str(ROOT_DIR / "data/interm/cnbv_municipal.parquet"),
        )

        print("=== [4/6] Procesando ENIF 2024 ===")
        build_enif_interm(
            raw_path=str(ROOT_DIR / "data/raw/enif/TMODULO.csv"),
            estrato_out=str(ROOT_DIR / "data/interm/enif_estrato.parquet"),
            indiv_out=str(ROOT_DIR / "data/interm/enif_individuos.parquet"),
        )

        print("=== [5/6] Agregando Banxico trimestral ===")
        build_quarterly_banxico(
            input_path=str(ROOT_DIR / "data/raw/banxico/series_banxico.csv"),
            output_path=str(ROOT_DIR / "data/interm/banxico_trimestral.parquet"),
        )

        if args.geo_zip is not None:
            print("=== [5b/6] Generando GeoJSON municipal ===")
            build_municipios_geojson(
                raw_archive=args.geo_zip,
                output_path=ROOT_DIR / "data/interm/municipios_mx.geojson",
            )

        print("=== [6/6] Construyendo tabla maestra municipal ===")
        build_master_table(
            iter_path=str(ROOT_DIR / "data/interm/iter_municipal.parquet"),
            denue_path=str(ROOT_DIR / "data/interm/denue_municipal.parquet"),
            cnbv_path=str(ROOT_DIR / "data/interm/cnbv_municipal.parquet"),
            enif_estrato_path=str(ROOT_DIR / "data/interm/enif_estrato.parquet"),
            output_path=str(ROOT_DIR / "data/processed/maestra_municipal.parquet"),
        )

    validate_outputs()


if __name__ == "__main__":
    main()

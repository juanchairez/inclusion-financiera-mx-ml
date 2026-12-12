import os
from pathlib import Path
import pandas as pd
import requests
from dotenv import load_dotenv

# Carga las variables del archivo .env ubicado en la raíz del proyecto
load_dotenv()

BANXICO_TOKEN = os.getenv("BANXICO_TOKEN")
BASE_URL = "https://www.banxico.org.mx/SieAPIRest/service/v1/series"

SERIES_MACRO = {
    # Indicadores macroeconómicos base
    "SP1": "inpc_general",
    "SF60648": "tiie_28d",
    "SF60633": "cetes_28d",

    # Cuadro CF620 - Transferencias SPEI por monto operado (Mensual)
    "SF273317": "spei_total_ops",
    "SF273318": "spei_total_monto",
    "SF273319": "spei_0_50_ops",
    "SF273320": "spei_0_50_monto",
    "SF273321": "spei_50_100_ops",
    "SF273322": "spei_50_100_monto",
    "SF273323": "spei_100_200_ops",
    "SF273324": "spei_100_200_monto",
    "SF273325": "spei_200_400_ops",
    "SF273326": "spei_200_400_monto",
    "SF273327": "spei_400_1000_ops",
    "SF273328": "spei_400_1000_monto",

    # Cuadro CF268 - Operaciones en TPV (Trimestral)
    "SF62272": "tpv_total_ops",
    "SF62278": "tpv_total_importe_mdp",
    "SF62273": "tpv_debito_ops",
    "SF62279": "tpv_debito_importe_mdp",
    "SF62274": "tpv_credito_ops",
    "SF62280": "tpv_credito_importe_mdp",
}


def fetch_banxico_series(
    series_map: dict[str, str],
    fecha_inicio: str = "2020-01-01",
    fecha_fin: str = "2026-12-31",
    batch_size: int = 10,
) -> pd.DataFrame:
    if not BANXICO_TOKEN:
        raise ValueError("No se encontró BANXICO_TOKEN en el archivo .env")

    headers = {
        "Bmx-Token": BANXICO_TOKEN,
        "Accept": "application/json",
    }

    all_ids = list(series_map.keys())
    dfs = []

    # Banxico permite hasta 20 series por llamada; dividimos en lotes de 10
    for i in range(0, len(all_ids), batch_size):
        batch_ids = all_ids[i : i + batch_size]
        ids_str = ",".join(batch_ids)
        url = f"{BASE_URL}/{ids_str}/datos/{fecha_inicio}/{fecha_fin}"

        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        payload = response.json()

        for serie in payload.get("bmx", {}).get("series", []):
            serie_id = serie["idSerie"]
            col_name = series_map.get(serie_id, serie_id)
            datos = serie.get("datos", [])

            df_temp = pd.DataFrame(datos)
            if df_temp.empty:
                continue

            df_temp["fecha"] = pd.to_datetime(df_temp["fecha"], format="%d/%m/%Y")
            df_temp[col_name] = pd.to_numeric(
                df_temp["dato"].astype(str).str.replace(",", "", regex=False),
                errors="coerce",
            )
            dfs.append(df_temp[["fecha", col_name]])

    if not dfs:
        return pd.DataFrame()

    df_final = dfs[0]
    for df_next in dfs[1:]:
        df_final = pd.merge(df_final, df_next, on="fecha", how="outer")

    return df_final.sort_values("fecha").reset_index(drop=True)


if __name__ == "__main__":
    df_banxico = fetch_banxico_series(SERIES_MACRO)
    output_path = Path("data/raw/banxico/series_banxico.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_banxico.to_csv(output_path, index=False)
    print(f"Descarga exitosa: {len(df_banxico)} registros guardados en {output_path}")
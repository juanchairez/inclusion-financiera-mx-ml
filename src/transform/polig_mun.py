import argparse
import re
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import geopandas as gpd
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Procesa el marco geoestadístico municipal (ZIP INEGI) a GeoJSON web."
    )
    parser.add_argument(
        "--raw-archive",
        type=Path,
        required=True,
        help="Ruta al archivo ZIP maestro del Marco Geoestadístico municipal.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR / "data" / "interm" / "municipios_mx.geojson",
        help="Ruta de salida del GeoJSON simplificado.",
    )
    parser.add_argument("--tolerance", type=float, default=0.005)
    return parser.parse_args()


def build_municipios_geojson(
    raw_archive: Path,
    output_path: Path = ROOT_DIR / "data" / "interm" / "municipios_mx.geojson",
    tolerance: float = 0.005,
) -> gpd.GeoDataFrame:
    if not raw_archive.exists():
        raise FileNotFoundError(f"No se encontró el archivo ZIP: {raw_archive}")

    gdfs = []

    with ZipFile(raw_archive) as outer_archive:
        state_archives = sorted(
            name
            for name in outer_archive.namelist()
            if re.fullmatch(r"\d{2}_.+\.zip", Path(name).name, re.IGNORECASE)
        )
        if not state_archives:
            raise FileNotFoundError(
                f"No se encontraron archivos ZIP estatales en {raw_archive}"
            )

        for archive_name in state_archives:
            ent_code = Path(archive_name).name[:2]
            with TemporaryDirectory() as temp_dir:
                zip_path = Path(temp_dir) / Path(archive_name).name
                with outer_archive.open(archive_name) as source, zip_path.open("wb") as target:
                    copyfileobj(source, target)

                shp_uri = f"zip://{zip_path}!conjunto_de_datos/{ent_code}mun.shp"
                gdfs.append(gpd.read_file(shp_uri))

    # Unir los 32 estados en un solo GeoDataFrame nacional
    gdf_nacional = pd.concat(gdfs, ignore_index=True)

    # Reproyectar a coordenadas geográficas estándar (WGS84 / EPSG:4326) para mapas web
    gdf_nacional = gdf_nacional.to_crs(epsg=4326)

    # Asegurar que CVEGEO sea texto de 5 dígitos ("01001", "19039", etc.)
    gdf_nacional["CVEGEO"] = gdf_nacional["CVEGEO"].astype(str).str.zfill(5)

    # Simplificar geometrías (reduce el peso de ~150 MB a ~5 MB para visualización web)
    gdf_nacional["geometry"] = gdf_nacional["geometry"].simplify(
        tolerance=tolerance, preserve_topology=True
    )

    # Guardar resultado limpio
    output_path.parent.mkdir(parents=True, exist_ok=True)
    gdf_nacional[["CVEGEO", "NOMGEO", "geometry"]].to_file(output_path, driver="GeoJSON")
    print(f"Listo: {len(gdf_nacional)} municipios guardados en {output_path}")
    return gdf_nacional


if __name__ == "__main__":
    args = parse_args()
    build_municipios_geojson(
        raw_archive=args.raw_archive,
        output_path=args.output,
        tolerance=args.tolerance,
    )
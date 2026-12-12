import re
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import geopandas as gpd
import pandas as pd

raw_archive = Path(input()) 
output_path = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "interm"
    / "municipios_mx.geojson"
)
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

# Simplificar geometrías (reduce el peso de ~150 MB a ~3 MB para GitHub Pages)
gdf_nacional["geometry"] = gdf_nacional["geometry"].simplify(
    tolerance=0.005, preserve_topology=True
)

# Guardar resultado limpio
output_path.parent.mkdir(parents=True, exist_ok=True)
gdf_nacional[["CVEGEO", "NOMGEO", "geometry"]].to_file(output_path, driver="GeoJSON")
print(f"Listo: {len(gdf_nacional)} municipios guardados.")
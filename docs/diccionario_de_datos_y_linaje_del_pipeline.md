# Diccionario de Datos y Linaje del Pipeline

Este documento describe las fuentes originales (`data/raw/`), el flujo de transformación, el esquema de las tablas intermedias (`data/interm/`) y el desglose completo de las **76 variables** de la tabla maestra analítica (`data/processed/maestra_municipal.parquet`) del proyecto **Inclusión Financiera en México**.

---

## 1. Fuentes Originales (`data/raw/`)

| Fuente | Institución | Archivo(s) en `data/raw/` | Cobertura y Periodicidad | Propósito en el Proyecto |
| :--- | :--- | :--- | :--- | :--- |
| **ITER Nacional** | INEGI | `iter/conjunto_de_datos_iter_00CSV20.csv` | Censo de Población y Vivienda (2,469 municipios) | Marco geoestadístico maestro; provee población adulta (`P_18YMAS`), escolaridad, ocupación y conectividad digital en viviendas. |
| **DENUE** | INEGI | `denue/denue_inegi_*.csv` (7 volúmenes) | Directorio Nacional de Unidades Económicas (~5.5M establecimientos) | Estructura comercial local por sector SCIAN (`46` comercio, `72` alimentos, `52` finanzas) y proporción de microempresas (`0–5` empleados). |
| **Base de Inclusión Financiera** | CNBV | `cnbv/Base_de_Datos_de_Inclusion_Financiera_202603.xlsx` | Corte trimestral a marzo 2026 (`202603`), nivel municipal | Oferta física y adopción financiera regulada (Banca Múltiple, Banca de Desarrollo, SOCAP y SOFIPO): sucursales, ATM, TPV, corresponsales, cuentas, tarjetas, créditos y transacciones. |
| **ENIF 2024** | INEGI / CNBV | `enif/TMODULO.csv`, `TSDEM.csv`, `THOGAR.csv`, `TVIVIENDA.csv` | Encuesta Nacional de Inclusión Financiera (`13,502` adultos encuestados) | Dimensión conductual y barreras de demanda (preferencia por efectivo en compras $<\text{\$500}$ y $>\text{\$500}$ MXN, tenencia real de tarjetas y uso de canales) ponderada con `FAC_PER`. |
| **SIE (API REST)** | Banco de México | `banxico/series_banxico.csv` | Serie histórica trimestral nacional (`Q1 2020 – Q4 2026`) | Contexto macroeconómico (`INPC`, `TIIE 28d`, `Cetes 28d`) y evolución nacional de transferencias `SPEI` de bajo monto ($\le \text{\$1,000}$ MXN) y operaciones en `TPV`. |
| **Marco Geoestadístico** | INEGI | Polígonos municipales vectoriales | División político-administrativa municipal de México | Base cartográfica para visualización espacial de clústeres, demanda latente y riesgo de dependencia al efectivo. |

---

## 2. Flujo de Transformación (Linaje de Datos)

```text
data/raw/
 ├── iter/conjunto_de_datos_iter_00CSV20.csv ──► clean_iter.py ──────► data/interm/iter_municipal.parquet
 ├── denue/denue_inegi_*.csv (7 volúmenes) ───► aggregate_denue.py ─► data/interm/denue_municipal.parquet
 ├── cnbv/Base_de_Datos_..._202603.xlsx ───────► clean_cnbv.py ──────► data/interm/cnbv_municipal.parquet
 ├── enif/TMODULO.csv ─────────────────────────► clean_enif.py ──────┬► data/interm/enif_estrato.parquet
 │                                                                   └► data/interm/enif_individuos.parquet
 ├── banxico/series_banxico.csv ───────────────► clean_banxico.py ───► data/interm/banxico_trimestral.parquet
 └── marco_geoestadistico/ (vectorial) ────────► polig_mun.py ───────► data/interm/municipios_mx.geojson

data/interm/ (ITER + DENUE + CNBV + ENIF) ─────► build_master_mun.py ► data/processed/maestra_municipal.parquet

Orquestación y validación integral: `src/run_pipeline.py` (`--skip-denue`, `--extract-banxico`, `--geo-zip`, `--validate-only`)
```

---

## 3. Tablas y Geometrías Intermedias (`data/interm/`)

### 3.1 `iter_municipal.parquet`
* **Script:** `src/transform/clean_iter.py` | **Granularidad:** Municipal (`2,469` registros; filtros `ENTIDAD != 0`, `MUN != 0`, `LOC == 0`) | **Llave:** `CVEGEO`.
* **Columnas (12):** `CVEGEO`, `NOM_ENT`, `NOM_MUN`, `POBTOT`, `P_18YMAS`, `GRAPROES`, `PEA`, `POCUPADA`, `tasa_ocupacion`, `TVIVPARHAB`, `pct_internet`, `pct_celular`.

### 3.2 `denue_municipal.parquet`
* **Script:** `src/transform/aggregate_denue.py` | **Granularidad:** Municipal (procesado en lotes de `100,000` filas) | **Llave:** `CVEGEO`.
* **Columnas (7):** `CVEGEO`, `unidades_total`, `unidades_comercio_46`, `unidades_alimentos_72`, `unidades_finanzas_52`, `unidades_micro`, `pct_microempresas`.

### 3.3 `cnbv_municipal.parquet`
* **Script:** `src/transform/clean_cnbv.py` | **Granularidad:** Municipal (Todos los sectores regulados, corte `202603`) | **Llave:** `CVEGEO`.
* **Nota sobre Secreto Bancario:** Los valores ocultos en origen (`"C"`, `"*"`, `"N/D"`) se preservan como `NaN` en esta tabla para distinguir datos reservados de ceros reales.
* **Columnas (21):** `CVEGEO`, `region_cnbv`, `tipo_poblacion_cnbv`, `indice_rezago_social`, `corresponsales`, `sucursales`, `atm`, `tpv`, `establecimientos_tpv`, `contratos_banca_movil`, `tx_atm`, `tx_tpv`, `contratos_movil_sofipo`, `tarjetas_debito_banca`, `tarjetas_debito_eacp`, `tarjetas_debito_total`, `cuentas_captacion_total`, `tarjetas_credito_banca`, `tarjetas_credito_eacp`, `tarjetas_credito_total`, `creditos_total`.

### 3.4 `enif_estrato.parquet` y `enif_individuos.parquet`
* **Script:** `src/transform/clean_enif.py` | **Granularidad:**
  * `enif_estrato.parquet`: Rejilla completa de `24` estratos (`6` regiones CNBV $\times$ `4` tamaños de localidad `tloc_enif`), con respaldo por promedio regional donde no existe muestra rural (ej. CDMX).
  * `enif_individuos.parquet`: `13,502` adultos encuestados con ponderador `FAC_PER` para modelado conductual complementario.

| Variable en `enif_estrato` | Variable origen en `enif_individuos` | Pregunta ENIF 2024 | Descripción |
| :--- | :--- | :--- | :--- |
| `region_cnbv` | `REGION` (`1`–`6`) | Diseño muestral | Región geográfica homologada con la clasificación oficial CNBV. |
| `tloc_enif` | `TLOC` (`1`–`4`) | Diseño muestral | Tamaño de localidad (`1`: $\ge 100\text{k}$, `2`: $15\text{k}\text{–}99\text{k}$, `3`: $2.5\text{k}\text{–}14.9\text{k}$, `4`: $< 2.5\text{k}$ hab). |
| `enif_muestra_n` | Conteo muestral | — | Número de personas encuestadas en el estrato (antes de ponderar). |
| `enif_pct_cuenta_formal` | `tiene_cuenta_formal` | `P5_1_1`..`P5_1_6` (`== 1`) | Porcentaje ponderado de adultos con al menos una cuenta o tarjeta en institución financiera formal. |
| `enif_pct_debito` | `tiene_tarjeta_debito` | `P7_2_1 == 1` | Porcentaje ponderado de adultos que poseen tarjeta de débito. |
| `enif_pct_credito` | `tiene_tarjeta_credito` | `P7_2_2 == 1` | Porcentaje ponderado de adultos que poseen tarjeta de crédito. |
| `enif_pct_efectivo_menor500` | `pref_efectivo_menor500` | `P7_1_1 == 3` | Porcentaje ponderado que prefiere pagar en **efectivo** en compras de $\$500$ MXN o menos. |
| `enif_pct_efectivo_mayor500` | `pref_efectivo_mayor500` | `P7_1_2 == 3` | Porcentaje ponderado que prefiere pagar en **efectivo** en compras mayores a $\$500$ MXN. |
| `enif_pct_usa_atm` | `usa_atm` | `P10_1 == 1` | Porcentaje ponderado de adultos que utilizaron cajeros automáticos en el último año. |
| `enif_pct_usa_corresponsal` | `usa_corresponsal` | `P10_4 == 1` | Porcentaje ponderado de adultos que realizaron operaciones en corresponsales bancarios. |

### 3.5 `banxico_trimestral.parquet`
* **Script:** `src/transform/clean_banxico.py` | **Granularidad:** Serie trimestral nacional (`QS`, `Q1 2020 – Q4 2026`).
* **Variables principales:** `fecha`, `periodo_cnbv`, `inpc_general` (`SP1`), `tiie_28d` (`SF60648`), `cetes_28d` (`SF60633`), `spei_total_ops`, `spei_total_monto`, rangos SPEI (`0_50`, `50_100`, `100_200`, `200_400`, `400_1000`), `spei_bajo_monto_ops`, `spei_share_bajo_monto`, `tpv_total_ops`, `tpv_total_importe_mdp`, `tpv_debito_ops`/`importe_mdp`, `tpv_credito_ops`/`importe_mdp`, `trimestre_completo` (`1` si hay 3 meses de SPEI y dato de TPV; `0` en trimestres parciales o sin publicación de TPV).

### 3.6 `municipios_mx.geojson`
* **Script:** `src/transform/polig_mun.py` | **Sistema de Coordenadas:** WGS84 (`urn:ogc:def:crs:OGC:1.3:CRS84` / `EPSG:4326`).
* **Propiedades:** `CVEGEO` (`string` de 5 dígitos), `NOMGEO` (`string` con nombre del municipio) y `geometry` simplificada para renderizado web.

---

## 4. Tabla Maestra (`data/processed/maestra_municipal.parquet`)

* **Scripts:** `src/transform/build_master_mun.py` (orquestado y validado desde `src/run_pipeline.py`)
* **Dimensiones:** `2,469` municipios $\times$ `76` variables.
* **Reglas de integración:**
  1. `LEFT JOIN` desde `iter_municipal.parquet` hacia `denue_municipal.parquet` y `cnbv_municipal.parquet` mediante `CVEGEO`, con respaldo automático de `region_cnbv` por entidad (`CVEGEO[:2]`) y `"Rural"` para `tipo_poblacion_cnbv`.
  2. Conteo de valores reservados por secreto bancario (`cnbv_datos_reservados`) previo a la imputación con `0` en conteos comerciales y financieros faltantes (preservando `NaN` en totales derivados cuando todos los componentes son reservados mediante `min_count=1`).
  3. Estandarización por cada `10,000` adultos (`P_18YMAS / 10,000`) y cálculo de ratios estructurales.
  4. Cruce contextual con `enif_estrato.parquet` mediante `(region_cnbv, tloc_enif)`.
  5. Segmentación del target en `regimen_uso_efectivo` y `dependencia_efectivo_con_infra` para distinguir exclusión física total (`atm == 0` y `tpv == 0`) de alta dependencia de efectivo con infraestructura presente.

### 4.1 Fórmulas Matemáticas de Variables Derivadas (*Feature Engineering*)

* **Normalización demográfica (`*_10k`):**
  $$X_{10\text{k}} = \frac{X}{\text{P\_18YMAS} / 10{,}000}$$
* **Ratio de infraestructura TPV vs. Cajeros (`ratio_tpv_atm`):**
  $$\text{ratio\_tpv\_atm} = \frac{\text{tpv}}{\text{atm} + 1}$$
* **Ratio transaccional digital vs. retiro de efectivo (`ratio_tx_tpv_atm`):**
  $$\text{ratio\_tx\_tpv\_atm} = \frac{\text{tx\_tpv}}{\text{tx\_atm} + 1}$$
* **Capilaridad bancaria alternativa (`ratio_corresponsales_sucursales`):**
  $$\text{ratio\_corresponsales\_sucursales} = \frac{\text{corresponsales}}{\text{sucursales} + 1}$$
* **Penetración de TPV en comercios locales (`ratio_tpv_comercio`):**
  $$\text{ratio\_tpv\_comercio} = \frac{\text{establecimientos\_tpv}}{\text{unidades\_total} + 1}$$
* **Etiqueta objetivo de Clasificación (`alta_dependencia_efectivo`):**
  $$\text{alta\_dependencia\_efectivo} = \begin{cases} 1 & \text{si } \text{ratio\_tx\_tpv\_atm} \le Q_{25} \ (0.0034) \\ 0 & \text{en otro caso} \end{cases}$$
  *(Regla anti-fuga: al entrenar clasificadores supervisados se excluyen `ratio_tx_tpv_atm`, `tx_tpv`, `tx_atm`, `tx_tpv_10k` y `tx_atm_10k` del conjunto de predictores).*

---

### 4.2 Desglose Completo de las 76 Variables de `maestra_municipal.parquet`

#### Bloque A: Identificación y Demografía — ITER (`12` variables)

| # | Nombre de Variable | Tipo | Fuente | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `CVEGEO` | `string` | ITER | Clave geoestadística municipal de 5 dígitos (2 entidad + 3 municipio). |
| 2 | `NOM_ENT` | `string` | ITER | Nombre oficial de la entidad federativa. |
| 3 | `NOM_MUN` | `string` | ITER | Nombre oficial del municipio. |
| 4 | `POBTOT` | `float64` | ITER | Población total residente en el municipio. |
| 5 | `P_18YMAS` | `float64` | ITER | Población adulta (18 años y más); denominador de las tasas `*_10k`. |
| 6 | `GRAPROES` | `float64` | ITER | Grado promedio de escolaridad (años de estudio aprobados). |
| 7 | `PEA` | `float64` | ITER | Población Económicamente Activa (12 años y más). |
| 8 | `POCUPADA` | `float64` | ITER | Población económicamente activa ocupada. |
| 9 | `tasa_ocupacion` | `float64` | Derivada (ITER) | Porcentaje de población ocupada respecto a la PEA ($\text{POCUPADA} / \text{PEA} \times 100$). |
| 10 | `TVIVPARHAB` | `float64` | ITER | Total de viviendas particulares habitadas. |
| 11 | `pct_internet` | `float64` | Derivada (ITER) | Porcentaje de viviendas particulares habitadas con acceso a internet. |
| 12 | `pct_celular` | `float64` | Derivada (ITER) | Porcentaje de viviendas particulares habitadas con teléfono celular. |

#### Bloque B: Estructura Comercial — DENUE (`6` variables)

| # | Nombre de Variable | Tipo | Fuente | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 13 | `unidades_total` | `float64` | DENUE | Total de unidades económicas activas registradas en el municipio. |
| 14 | `unidades_comercio_46` | `float64` | DENUE | Establecimientos del sector SCIAN `46` (Comercio al por menor). |
| 15 | `unidades_alimentos_72` | `float64` | DENUE | Establecimientos del sector SCIAN `72` (Alojamiento temporal y preparación de alimentos/bebidas). |
| 16 | `unidades_finanzas_52` | `float64` | DENUE | Establecimientos del sector SCIAN `52` (Servicios financieros y de seguros). |
| 17 | `unidades_micro` | `float64` | DENUE | Establecimientos micro (`0 a 5` personas ocupadas). |
| 18 | `pct_microempresas` | `float64` | Derivada (DENUE) | Porcentaje de microempresas respecto al total de unidades económicas ($\text{unidades\_micro} / \text{unidades\_total} \times 100$). |

#### Bloque C: Inclusión Financiera Absoluta y Auditoría — CNBV (`21` variables)

| # | Nombre de Variable | Tipo | Fuente | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 19 | `region_cnbv` | `string` | CNBV | Región geográfica oficial CNBV (`Noroeste`, `Noreste`, `Occidente y Bajío`, `Ciudad de México`, `Centro Sur y Oriente`, `Sur`). |
| 20 | `tipo_poblacion_cnbv` | `string` | CNBV | Tipología urbana/rural oficial (`Metrópoli`, `Semi-metrópoli`, `Urbano`, `En transición`, `Semi-urbano`, `Rural`). |
| 21 | `indice_rezago_social` | `string` | CNBV | Grado de rezago social municipal (CONEVAL: `Muy bajo`, `Bajo`, `Medio`, `Alto`, `Muy alto`, `No disponible`, `No identificado`) incluido en el corte CNBV. |
| 22 | `corresponsales` | `float64` | CNBV | Número de corresponsales bancarios únicos activos en el municipio. |
| 23 | `sucursales` | `float64` | CNBV | Número total de sucursales físicas (todos los sectores financieros). |
| 24 | `atm` | `float64` | CNBV | Número total de cajeros automáticos (ATM) instalados. |
| 25 | `tpv` | `float64` | CNBV | Número total de Terminales Punto de Venta (TPV) desplegadas. |
| 26 | `establecimientos_tpv` | `float64` | CNBV | Número de comercios/establecimientos distintos con al menos una TPV. |
| 27 | `contratos_banca_movil` | `float64` | CNBV | Cuentas que realizan transacciones por teléfono celular (todos los sectores). |
| 28 | `tx_atm` | `float64` | CNBV | Transacciones realizadas en cajeros automáticos durante el trimestre (`202603`). |
| 29 | `tx_tpv` | `float64` | CNBV | Transacciones realizadas en Terminales Punto de Venta durante el trimestre (`202603`). |
| 30 | `contratos_movil_sofipo` | `float64` | CNBV | Cuentas con transacciones móviles en SOFIPO (proxy de adopción fintech). |
| 31 | `tarjetas_debito_banca` | `float64` | CNBV | Tarjetas de débito emitidas por Banca Múltiple y Banca de Desarrollo. |
| 32 | `tarjetas_debito_eacp` | `float64` | CNBV | Tarjetas de débito emitidas por Entidades de Ahorro y Crédito Popular (SOCAP + SOFIPO). |
| 33 | `cuentas_captacion_total` | `float64` | CNBV | Total de cuentas de captación (ahorro, plazo y transaccionales) en todos los sectores. |
| 34 | `tarjetas_debito_total` | `float64` | Derivada (CNBV) | Total de tarjetas de débito (`tarjetas_debito_banca + tarjetas_debito_eacp`). |
| 35 | `tarjetas_credito_banca` | `float64` | CNBV | Tarjetas de crédito emitidas por Banca Múltiple y Banca de Desarrollo. |
| 36 | `tarjetas_credito_eacp` | `float64` | CNBV | Tarjetas de crédito emitidas por EACP (SOCAP + SOFIPO). |
| 37 | `creditos_total` | `float64` | CNBV | Total de contratos de crédito vigentes en todos los sectores. |
| 38 | `tarjetas_credito_total` | `float64` | Derivada (CNBV) | Total de tarjetas de crédito (`tarjetas_credito_banca + tarjetas_credito_eacp`). |
| 39 | `cnbv_datos_reservados` | `int64` | Auditoría ETL | Conteo de métricas financieras CNBV (`0` a `17`) ocultas por secreto bancario o sin reporte antes de imputar `0`. |

#### Bloque D: Variables Estandarizadas por cada 10,000 Adultos (`22` variables)

| # | Nombre de Variable | Tipo | Fuente | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 40 | `unidades_total_10k` | `float64` | Derivada (DENUE/ITER) | Unidades económicas totales por cada 10,000 adultos (`P_18YMAS`). |
| 41 | `unidades_comercio_46_10k` | `float64` | Derivada (DENUE/ITER) | Comercios al por menor (SCIAN 46) por cada 10,000 adultos. |
| 42 | `unidades_alimentos_72_10k` | `float64` | Derivada (DENUE/ITER) | Establecimientos de alimentos/alojamiento (SCIAN 72) por cada 10,000 adultos. |
| 43 | `unidades_finanzas_52_10k` | `float64` | Derivada (DENUE/ITER) | Unidades de servicios financieros (SCIAN 52) por cada 10,000 adultos. |
| 44 | `unidades_micro_10k` | `float64` | Derivada (DENUE/ITER) | Microempresas (`0–5` empleados) por cada 10,000 adultos. |
| 45 | `corresponsales_10k` | `float64` | Derivada (CNBV/ITER) | Corresponsales bancarios por cada 10,000 adultos. |
| 46 | `sucursales_10k` | `float64` | Derivada (CNBV/ITER) | Sucursales físicas por cada 10,000 adultos. |
| 47 | `atm_10k` | `float64` | Derivada (CNBV/ITER) | Cajeros automáticos por cada 10,000 adultos. |
| 48 | `tpv_10k` | `float64` | Derivada (CNBV/ITER) | Terminales Punto de Venta por cada 10,000 adultos. |
| 49 | `establecimientos_tpv_10k` | `float64` | Derivada (CNBV/ITER) | Comercios con TPV por cada 10,000 adultos. |
| 50 | `contratos_banca_movil_10k` | `float64` | Derivada (CNBV/ITER) | Cuentas con transacciones por celular por cada 10,000 adultos. |
| 51 | `tx_atm_10k` | `float64` | Derivada (CNBV/ITER) | Transacciones trimestrales en ATM por cada 10,000 adultos. |
| 52 | `tx_tpv_10k` | `float64` | Derivada (CNBV/ITER) | Transacciones trimestrales en TPV por cada 10,000 adultos. |
| 53 | `contratos_movil_sofipo_10k` | `float64` | Derivada (CNBV/ITER) | Cuentas móviles en SOFIPO por cada 10,000 adultos. |
| 54 | `tarjetas_debito_banca_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de débito bancarias por cada 10,000 adultos. |
| 55 | `tarjetas_debito_eacp_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de débito en EACP por cada 10,000 adultos. |
| 56 | `cuentas_captacion_total_10k` | `float64` | Derivada (CNBV/ITER) | Cuentas de captación totales por cada 10,000 adultos. |
| 57 | `tarjetas_debito_total_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de débito totales por cada 10,000 adultos. |
| 58 | `tarjetas_credito_banca_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de crédito bancarias por cada 10,000 adultos. |
| 59 | `tarjetas_credito_eacp_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de crédito en EACP por cada 10,000 adultos. |
| 60 | `creditos_total_10k` | `float64` | Derivada (CNBV/ITER) | Contratos de crédito vigentes por cada 10,000 adultos. |
| 61 | `tarjetas_credito_total_10k` | `float64` | Derivada (CNBV/ITER) | Tarjetas de crédito totales por cada 10,000 adultos. |

#### Bloque E: Ratios Estructurales, Contexto Conductual ENIF y Targets (`15` variables)

| # | Nombre de Variable | Tipo | Fuente | Descripción |
| :---: | :--- | :--- | :--- | :--- |
| 62 | `ratio_tpv_atm` | `float64` | Feature Eng. | Terminales Punto de Venta por cada cajero automático ($\text{tpv} / (\text{atm} + 1)$). |
| 63 | `ratio_tx_tpv_atm` | `float64` | Feature Eng. | Transacciones digitales en TPV por cada retiro en ATM ($\text{tx\_tpv} / (\text{tx\_atm} + 1)$). |
| 64 | `ratio_corresponsales_sucursales` | `float64` | Feature Eng. | Corresponsales bancarios por cada sucursal física ($\text{corresponsales} / (\text{sucursales} + 1)$). |
| 65 | `ratio_tpv_comercio` | `float64` | Feature Eng. | Proporción de comercios establecidos que operan con TPV ($\text{establecimientos\_tpv} / (\text{unidades\_total} + 1)$). |
| 66 | `tloc_enif` | `int64` | Homologación | Código de tamaño de localidad ENIF (`1` a `4`) mapeado desde `tipo_poblacion_cnbv`. |
| 67 | `enif_pct_cuenta_formal` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos con cuenta formal en el estrato (`region_cnbv` $\times$ `tloc_enif`). |
| 68 | `enif_pct_debito` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos con tarjeta de débito en el estrato. |
| 69 | `enif_pct_credito` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos con tarjeta de crédito en el estrato. |
| 70 | `enif_pct_efectivo_menor500` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos que prefieren pagar en efectivo compras $\le \text{\$500}$ MXN en el estrato. |
| 71 | `enif_pct_efectivo_mayor500` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos que prefieren pagar en efectivo compras $> \text{\$500}$ MXN en el estrato. |
| 72 | `enif_pct_usa_atm` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos que utilizan cajeros automáticos en el estrato. |
| 73 | `enif_pct_usa_corresponsal` | `float64` | ENIF 2024 | Porcentaje ponderado de adultos que utilizan corresponsales bancarios en el estrato. |
| 74 | `alta_dependencia_efectivo` | `int64` | Target ML | Variable objetivo binaria general (`1` si `ratio_tx_tpv_atm <= 0.0034` [Q25], `0` en otro caso). |
| 75 | `regimen_uso_efectivo` | `string` | Target ML | Segmentación en 3 regímenes: `0_Uso_digital_moderado_alto`, `1_Exclusion_fisica_total` (sin ATM ni TPV) y `2_Alta_dependencia_con_infraestructura`. |
| 76 | `dependencia_efectivo_con_infra` | `float64` | Target ML | Variable objetivo binaria (`1.0`/`0.0`) restringida a municipios con infraestructura (`atm > 0` o `tpv > 0`); `NaN` cuando no existe oferta física. |
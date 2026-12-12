# Diccionario de Datos y Linaje del Pipeline

Este documento describe la estructura, fuentes de origen, reglas de transformación y definiciones de variables de los conjuntos de datos intermedios (`data/interm/`) y de la tabla maestra analítica (`data/processed/maestra_municipal.parquet`) del proyecto **Inclusión Financiera en México**.

---

## 1. Flujo de Transformación (Linaje de Datos)

```text
data/raw/
 ├── iter/conjunto_de_datos_iter_00CSV20.csv ──► clean_iter.py ──────► data/interm/iter_municipal.parquet
 ├── denue/denue_inegi_*.csv (7 volúmenes) ───► aggregate_denue.py ─► data/interm/denue_municipal.parquet
 ├── cnbv/Base_de_Datos_..._202603.xlsx ───────► clean_cnbv.py ──────► data/interm/cnbv_municipal.parquet
 └── banxico/series_banxico.csv ───────────────► clean_banxico.py ───► data/interm/banxico_trimestral.parquet

data/interm/ (ITER + DENUE + CNBV) ────────────► build_master_mun.py ► data/processed/maestra_municipal.parquet
```

---

## 2. Tablas Intermedias (`data/interm/`)

### 2.1 `iter_municipal.parquet`
* **Origen:** INEGI — Censo de Población y Vivienda (Principales resultados por localidad - ITER Nacional).
* **Script:** `src/transform/clean_iter.py`
* **Granularidad:** Municipal (`2,469` municipios; filas filtradas con `ENTIDAD != 0`, `MUN != 0` y `LOC == 0`).
* **Llave primaria:** `CVEGEO` (`string` de 5 dígitos: 2 dígitos de entidad + 3 dígitos de municipio).

| Variable | Tipo | Descripción |
| :--- | :--- | :--- |
| `CVEGEO` | `string` | Clave geoestadística municipal de 5 dígitos (llave principal de cruce). |
| `NOM_ENT` | `string` | Nombre oficial de la entidad federativa. |
| `NOM_MUN` | `string` | Nombre oficial del municipio. |
| `POBTOT` | `float64` | Población total residente en el municipio. |
| `P_18YMAS` | `float64` | Población adulta (18 años y más). Denominador base para tasas por cada 10,000 adultos. |
| `GRAPROES` | `float64` | Grado promedio de escolaridad (años de educación formal aprobados). |
| `PEA` | `float64` | Población Económicamente Activa (12 años y más). |
| `POCUPADA` | `float64` | Población económicamente activa ocupada. |
| `tasa_ocupacion` | `float64` | Porcentaje de población ocupada respecto a la PEA ($\frac{\text{POCUPADA}}{\text{PEA}} \times 100$). |
| `TVIVPARHAB` | `float64` | Total de viviendas particulares habitadas. |
| `pct_internet` | `float64` | Porcentaje de viviendas particulares habitadas con acceso a internet ($\frac{\text{VPH\_INTER}}{\text{TVIVPARHAB}} \times 100$). |
| `pct_celular` | `float64` | Porcentaje de viviendas particulares habitadas que disponen de teléfono celular ($\frac{\text{VPH\_CEL}}{\text{TVIVPARHAB}} \times 100$). |

---

### 2.2 `denue_municipal.parquet`
* **Origen:** INEGI — Directorio Estadístico Nacional de Unidades Económicas (DENUE, 7 volúmenes CSV).
* **Script:** `src/transform/aggregate_denue.py`
* **Granularidad:** Municipal (procesado en lotes de `100,000` registros y agrupado por `CVEGEO`).
* **Llave primaria:** `CVEGEO` (`string` de 5 dígitos).

| Variable | Tipo | Descripción |
| :--- | :--- | :--- |
| `CVEGEO` | `string` | Clave geoestadística municipal de 5 dígitos. |
| `unidades_total` | `int64` | Total de unidades económicas activas registradas en el municipio. |
| `unidades_comercio_46` | `int64` | Establecimientos del sector SCIAN `46` (Comercio al por menor). |
| `unidades_alimentos_72` | `int64` | Establecimientos del sector SCIAN `72` (Servicios de alojamiento temporal y preparación de alimentos y bebidas). |
| `unidades_finanzas_52` | `int64` | Establecimientos del sector SCIAN `52` (Servicios financieros y de seguros). |
| `unidades_micro` | `int64` | Establecimientos micro (estrato de personal ocupado de `0 a 5` personas). |
| `pct_microempresas` | `float64` | Proporción de microempresas sobre el tejido económico local ($\frac{\text{unidades\_micro}}{\text{unidades\_total}} \times 100$). |

---

### 2.3 `cnbv_municipal.parquet`
* **Origen:** CNBV — Base de Datos de Inclusión Financiera (corte trimestral a marzo 2026: `202603`), pestañas `BD Infraestructura Mun`, `BD Captación Mun` y `BD Crédito Mun`.
* **Script:** `src/transform/clean_cnbv.py`
* **Granularidad:** Municipal (Todos los sectores regulados: Banca Múltiple, Banca de Desarrollo, SOCAP y SOFIPO).
* **Llave primaria:** `CVEGEO` (`string` de 5 dígitos).
* **Nota sobre Secreto Bancario:** Los valores ocultos en el origen por confidencialidad (`"C"`, `"*"`, `"N/D"`) se convierten a `NaN` en esta etapa intermedia para distinguir datos reservados de ceros reales.

| Variable | Tipo | Descripción |
| :--- | :--- | :--- |
| `CVEGEO` | `string` | Clave geoestadística municipal de 5 dígitos. |
| `region_cnbv` | `string` | Clasificación regional oficial de la CNBV (Noroeste, Noreste, Occidente, Centro, CDMX, Sur). |
| `tipo_poblacion_cnbv` | `string` | Tipología urbana/rural definida por la CNBV según tamaño de localidad. |
| `indice_rezago_social` | `float64` | Índice de rezago social municipal reportado en la base CNBV (CONEVAL). |
| `corresponsales` | `float64` | Número de corresponsales bancarios únicos activos (tiendas de conveniencia, farmacias, etc.). |
| `sucursales` | `float64` | Número de sucursales físicas de todos los sectores financieros. |
| `atm` | `float64` | Número de cajeros automáticos (ATM) instalados. |
| `tpv` | `float64` | Número total de Terminales Punto de Venta (TPV) desplegadas. |
| `establecimientos_tpv` | `float64` | Número de comercios/establecimientos distintos que cuentan con al menos una TPV. |
| `contratos_banca_movil` | `float64` | Cuentas que efectúan transacciones a través de teléfono celular (todos los sectores). |
| `tx_atm` | `float64` | Número de transacciones realizadas en cajeros automáticos durante el trimestre. |
| `tx_tpv` | `float64` | Número de transacciones realizadas en Terminales Punto de Venta durante el trimestre. |
| `contratos_movil_sofipo` | `float64` | Cuentas con transacciones móviles pertenecientes específicamente a SOFIPO (proxy fintech). |
| `tarjetas_debito_banca` | `float64` | Número de tarjetas de débito emitidas por la banca (múltiple + desarrollo). |
| `tarjetas_debito_eacp` | `float64` | Número de tarjetas de débito emitidas por Entidades de Ahorro y Crédito Popular (SOCAP + SOFIPO). |
| `tarjetas_debito_total` | `float64` | Suma total de tarjetas de débito (`tarjetas_debito_banca + tarjetas_debito_eacp`). |
| `cuentas_captacion_total` | `float64` | Total de cuentas de captación (ahorro, plazo y transaccionales) en todos los sectores. |
| `tarjetas_credito_banca` | `float64` | Número de tarjetas de crédito emitidas por la banca. |
| `tarjetas_credito_eacp` | `float64` | Número de tarjetas de crédito emitidas por EACP (SOCAP + SOFIPO). |
| `tarjetas_credito_total` | `float64` | Suma total de tarjetas de crédito (`tarjetas_credito_banca + tarjetas_credito_eacp`). |
| `creditos_total` | `float64` | Número total de contratos de crédito vigentes en todos los sectores. |

---

### 2.4 `banxico_trimestral.parquet`
* **Origen:** Banco de México — API REST del Sistema de Información Económica (SIE), cuadros `CF620` (SPEI) y `CF268` (TPV) más series macroeconómicas (`SP1`, `SF60648`, `SF60633`).
* **Script:** `src/transform/clean_banxico.py`
* **Granularidad:** Serie de tiempo trimestral nacional (`QS`, Q1 2020 – Q4 2026). Aporta contexto macroeconómico y evolución temporal del ecosistema de pagos digitales a nivel país.

| Variable | Tipo | Descripción |
| :--- | :--- | :--- |
| `fecha` | `datetime64` | Fecha de inicio del trimestre (`YYYY-01-01`, `YYYY-04-01`, `YYYY-07-01`, `YYYY-10-01`). |
| `periodo_cnbv` | `string` | Llave trimestral homologada con los cortes de CNBV (ej. `202603` para Q1 2026). |
| `inpc_general` | `float64` | Promedio trimestral del Índice Nacional de Precios al Consumidor (`SP1`). |
| `tiie_28d` | `float64` | Promedio trimestral de la Tasa de Interés Interbancaria de Equilibrio a 28 días (`SF60648`). |
| `cetes_28d` | `float64` | Promedio trimestral de la tasa de rendimiento de Cetes a 28 días (`SF60633`). |
| `spei_total_ops` | `float64` | Total trimestral de transferencias SPEI tercero a tercero (`SF273317`). |
| `spei_total_monto` | `float64` | Monto total operado vía SPEI tercero a tercero en pesos (`SF273318`). |
| `spei_0_50_ops` / `monto` | `float64` | Operaciones y monto acumulado SPEI en el rango de `$0` a `$50` MXN (`SF273319`, `SF273320`). |
| `spei_50_100_ops` / `monto` | `float64` | Operaciones y monto acumulado SPEI en el rango de `$50` a `$100` MXN (`SF273321`, `SF273322`). |
| `spei_100_200_ops` / `monto` | `float64` | Operaciones y monto acumulado SPEI en el rango de `$100` a `$200` MXN (`SF273323`, `SF273324`). |
| `spei_200_400_ops` / `monto` | `float64` | Operaciones y monto acumulado SPEI en el rango de `$200` a `$400` MXN (`SF273325`, `SF273326`). |
| `spei_400_1000_ops` / `monto` | `float64` | Operaciones y monto acumulado SPEI en el rango de `$400` a `$1,000` MXN (`SF273327`, `SF273328`). |
| `spei_bajo_monto_ops` | `float64` | Suma trimestral de operaciones SPEI menores o iguales a `$1,000` MXN. |
| `spei_share_bajo_monto` | `float64` | Proporción de microtransferencias cotidianas sobre el total SPEI ($\frac{\text{spei\_bajo\_monto\_ops}}{\text{spei\_total\_ops}}$). |
| `tpv_total_ops` | `float64` | Total trimestral de operaciones nacionales en TPV (`SF62272`). |
| `tpv_total_importe_mdp` | `float64` | Importe total operado en TPV en millones de pesos (`SF62278`). |
| `tpv_debito_ops` / `importe_mdp` | `float64` | Operaciones e importe en TPV realizados con tarjeta de débito (`SF62273`, `SF62279`). |
| `tpv_credito_ops` / `importe_mdp` | `float64` | Operaciones e importe en TPV realizados con tarjeta de crédito (`SF62274`, `SF62280`). |

---

## 3. Tabla Maestra (`data/processed/maestra_municipal.parquet`)

* **Script:** `src/transform/build_master_mun.py`
* **Dimensiones:** `2,469` municipios $\times$ `66` variables.
* **Estrategia de integración e imputación:**
  1. **Catálogo base:** Se parte del universo municipal oficial del **ITER** (`2,469` municipios) aplicando `LEFT JOIN` sobre `CVEGEO` con `denue_municipal.parquet` y `cnbv_municipal.parquet`.
  2. **Auditoría de secreto bancario:** Antes de imputar ceros, se contabiliza cuántos indicadores financieros de la CNBV venían ocultos o sin reporte en cada municipio y se guarda en `cnbv_datos_reservados`.
  3. **Imputación estructural:** Los conteos comerciales y financieros faltantes se imputan con `0` (ausencia física de infraestructura o unidades económicas registradas).

### 3.1 Estructura por bloques de columnas (66 variables)

| Bloque | Cantidad | Variables | Propósito Analítico |
| :--- | :---: | :--- | :--- |
| **Identificación y Demografía (ITER)** | 12 | `CVEGEO`, `NOM_ENT`, `NOM_MUN`, `POBTOT`, `P_18YMAS`, `GRAPROES`, `PEA`, `POCUPADA`, `tasa_ocupacion`, `TVIVPARHAB`, `pct_internet`, `pct_celular` | Caracterización sociodemográfica, educativa, laboral y de conectividad digital. |
| **Estructura Comercial (DENUE)** | 6 | `unidades_total`, `unidades_comercio_46`, `unidades_alimentos_72`, `unidades_finanzas_52`, `unidades_micro`, `pct_microempresas` | Densidad y composición del tejido empresarial y comercio minorista local. |
| **Inclusión Financiera Absoluta (CNBV)** | 20 | `region_cnbv`, `tipo_poblacion_cnbv`, `indice_rezago_social`, `corresponsales`, `sucursales`, `atm`, `tpv`, `establecimientos_tpv`, `contratos_banca_movil`, `tx_atm`, `tx_tpv`, `contratos_movil_sofipo`, `tarjetas_debito_banca`, `tarjetas_debito_eacp`, `cuentas_captacion_total`, `tarjetas_debito_total`, `tarjetas_credito_banca`, `tarjetas_credito_eacp`, `creditos_total`, `tarjetas_credito_total` | Conteos absolutos de infraestructura, cuentas, tarjetas, créditos y transacciones trimestrales. |
| **Auditoría de Secreto Bancario** | 1 | `cnbv_datos_reservados` | Número de indicadores CNBV (de `0` a `17`) originalmente reservados o sin reporte antes de imputar ceros. |
| **Variables Normalizadas (`*_10k`)** | 22 | `unidades_total_10k`, `unidades_comercio_46_10k`, `unidades_alimentos_72_10k`, `unidades_finanzas_52_10k`, `unidades_micro_10k`, `corresponsales_10k`, `sucursales_10k`, `atm_10k`, `tpv_10k`, `establecimientos_tpv_10k`, `contratos_banca_movil_10k`, `tx_atm_10k`, `tx_tpv_10k`, `contratos_movil_sofipo_10k`, `tarjetas_debito_banca_10k`, `tarjetas_debito_eacp_10k`, `cuentas_captacion_total_10k`, `tarjetas_debito_total_10k`, `tarjetas_credito_banca_10k`, `tarjetas_credito_eacp_10k`, `creditos_total_10k`, `tarjetas_credito_total_10k` | Métricas comerciales y financieras estandarizadas por cada **10,000 adultos (`P_18YMAS`)** para eliminar el sesgo de escala poblacional en los modelos de ML. |
| **Ratios Estructurales (*Feature Engineering*)** | 4 | `ratio_tpv_atm`, `ratio_tx_tpv_atm`, `ratio_corresponsales_sucursales`, `ratio_tpv_comercio` | Indicadores relativos de digitalización frente a infraestructura tradicional de efectivo. |
| **Variable Objetivo (Clasificación)** | 1 | `alta_dependencia_efectivo` | Etiqueta binaria (`1` = Alta dependencia al efectivo, `0` = Uso digital moderado o alto). |

### 3.2 Fórmulas matemáticas de variables derivadas (*Feature Engineering*)

* **Normalización demográfica (`*_10k`):**
  $$X_{10\text{k}} = \frac{X}{\text{P\_18YMAS} / 10{,}000}$$

* **Ratio de infraestructura TPV vs. Cajeros (`ratio_tpv_atm`):**
  $$\text{ratio\_tpv\_atm} = \frac{\text{tpv}}{\text{atm} + 1}$$
  Mide la disponibilidad física de terminales de pago electrónico por cada cajero automático instalado.

* **Ratio transaccional digital vs. retiro de efectivo (`ratio_tx_tpv_atm`):**
  $$\text{ratio\_tx\_tpv\_atm} = \frac{\text{tx\_tpv}}{\text{tx\_atm} + 1}$$
  Mide el uso efectivo de pagos con tarjeta en comercios por cada retiro realizado en cajero automático.

* **Capilaridad bancaria alternativa (`ratio_corresponsales_sucursales`):**
  $$\text{ratio\_corresponsales\_sucursales} = \frac{\text{corresponsales}}{\text{sucursales} + 1}$$
  Mide la expansión de puntos de acceso mediante comercios corresponsales frente a la red tradicional de sucursales.

* **Penetración de TPV en comercios locales (`ratio_tpv_comercio`):**
  $$\text{ratio\_tpv\_comercio} = \frac{\text{establecimientos\_tpv}}{\text{unidades\_total} + 1}$$
  Aproxima la tasa de adopción de cobro electrónico dentro del universo total de unidades económicas del municipio.

* **Etiqueta objetivo de Clasificación (`alta_dependencia_efectivo`):**
  $$\text{alta\_dependencia\_efectivo} = \begin{cases} 1 & \text{si } \text{ratio\_tx\_tpv\_atm} \le Q_{25} \ (0.0034) \\ 0 & \text{en otro caso} \end{cases}$$
  Identifica al **25.0 %** de los municipios (`617` municipios) con menor intensidad de pagos digitales frente a retiros en efectivo. *(Regla anti-fuga: al entrenar los clasificadores supervisados se excluyen `ratio_tx_tpv_atm`, `tx_tpv`, `tx_atm`, `tx_tpv_10k` y `tx_atm_10k` del conjunto de predictores).*
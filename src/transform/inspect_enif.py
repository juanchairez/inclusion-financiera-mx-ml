import pandas as pd

df_mod = pd.read_csv("data/raw/enif/TMODULO.csv", encoding="latin-1", low_memory=False)
print(f"TMODULO shape: {df_mod.shape}")

# 1. Variables de diseño muestral y sociodemográficas (las que no empiezan con P3..P13)
cols_diseno = [c for c in df_mod.columns if not c.startswith("P")]
print("\nColumnas de diseño y control en TMODULO:")
print(cols_diseno)

# 2. Variables de Cuentas (P5), Pagos (P7) y Canales/Banca móvil (P10)
for prefijo in ("P5_", "P7_", "P10_"):
    cols_sec = [c for c in df_mod.columns if c.startswith(prefijo)]
    print(f"\n--- Sección {prefijo} ({len(cols_sec)} cols) ---")
    print(cols_sec)
    for c in cols_sec[:8]:
        vals = df_mod[c].value_counts(dropna=False).head(6).to_dict()
        print(f"  {c}: {vals}")
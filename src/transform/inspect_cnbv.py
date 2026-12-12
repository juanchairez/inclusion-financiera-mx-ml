from pathlib import Path
import pandas as pd

xlsx_path = Path("data/raw/cnbv/Base_de_Datos_de_Inclusion_Financiera_202603.xlsx")
hojas = ["BD Infraestructura Mun", "BD Captación Mun", "BD Crédito Mun"]

for hoja in hojas:
    print("=" * 70)
    print(f"PESTAÑA: {hoja}")
    df = pd.read_excel(xlsx_path, sheet_name=hoja, header=None, nrows=12)
    for col_idx in df.columns:
        vals = [
            f"F{r}:{df.loc[r, col_idx]}"
            for r in range(12)
            if pd.notna(df.loc[r, col_idx])
        ]
        if vals:
            print(f"  Col {col_idx:02d} -> {' | '.join(vals)}")
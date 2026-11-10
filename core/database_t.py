"""
Lectura tolerante de las bases Database_T de T-MEDNet (.txt tabulado o .zip con el .txt dentro).

Las bases antiguas del servidor tienen horas mal escritas ("0:00:010", "12:00:010") y filas a "hh:00:01".
Con pd.to_datetime(format='%d/%m/%Y %H:%M:%S') esas filas no se leían y se perdían al regenerar
(decenas de miles de valores en Banyuls, Cap de Creus, Medes y Marsella). Aquí se toma la fecha
(dd/mm/aaaa) y solo horas:minutos de la hora; los segundos se ignoran y las filas que caen en el mismo
minuto se unen (primer valor no vacío de cada profundidad).
"""
import io
import zipfile

import pandas as pd


def read_database_t(source):
    """`source`: ruta a .txt/.zip o bytes del .txt. Devuelve DataFrame (índice datetime, columnas = profundidad)."""
    if isinstance(source, (bytes, bytearray)):
        raw = bytes(source)
    elif str(source).lower().endswith('.zip'):
        with zipfile.ZipFile(source) as z:
            raw = z.read([n for n in z.namelist() if n.lower().endswith('.txt')][0])
    else:
        with open(source, 'rb') as f:
            raw = f.read()
    df = pd.read_csv(io.BytesIO(raw), sep='\t', dtype=str)
    day = pd.to_datetime(df['Date'].str.strip(), format='%d/%m/%Y', errors='coerce')
    hm = df['Time'].str.extract(r'^\s*(\d{1,2}):(\d{2})')
    ts = (day + pd.to_timedelta(pd.to_numeric(hm[0], errors='coerce'), unit='h')
          + pd.to_timedelta(pd.to_numeric(hm[1], errors='coerce'), unit='m'))
    cols = [c for c in df.columns if c not in ('Date', 'Time') and c.strip().lstrip('-').replace('.', '', 1).isdigit()]
    out = df[cols].apply(pd.to_numeric, errors='coerce')
    out.columns = [str(int(float(c))) for c in cols]
    out.index = ts
    out = out[out.index.notna()]
    return out.groupby(level=0).first().sort_index()

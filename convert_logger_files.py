"""
Convierte ficheros de temperatura de distintos formatos (HOBOware .csv, HOBO MX/HOBOconnect .xlsx, .txt de
otros programas) al .txt «estilo HOBOware» que leen los generadores de T-MEDNet (DataManager), en UTC.

    python convert_logger_files.py <salida_dir> <fichero> [<fichero> ...] [--offset H] [--tz Europe/Madrid]
                                   [--depth D] [--site ID] [--dayfirst]

Cada fichero se lee, se pasa a UTC y se escribe como
    <site>_<YYYYMMDD-HH inicio>_<YYYYMMDD-HH fin>_<prof>.txt
con cabecera «GMT+00:00» (así DataManager no vuelve a desplazar la hora). Se imprime un informe por fichero
(formato detectado, zona horaria usada, primer y último dato, paso, mín./máx.) para revisarlo.

La zona horaria se toma del propio fichero cuando la trae («GMT+01:00», «CET/CEST», «UTC»); si no la trae,
se usa --offset (horas respecto a UTC) o --tz, y si no se da ninguno se avisa y se asume UTC.
"""
import os, re, sys, argparse
import pandas as pd
import numpy as np

sys.stdout.reconfigure(encoding="utf-8")


def _num(x):
    if isinstance(x, str):
        x = x.strip().replace(",", ".")
    return pd.to_numeric(x, errors="coerce")


def _parse_dt_strings(s, dayfirst=None):
    """Prueba mes/día y día/mes y se queda con la que parsea más filas y va en orden (paso positivo)."""
    if dayfirst is None:
        best = None
        for df_ in (False, True):
            r = _parse_dt_strings1(s, df_)
            ok = r.notna().sum()
            d = r.dropna().diff().dropna()
            mono = (d > pd.Timedelta(0)).mean() if len(d) else 0
            score = (ok, mono)
            if best is None or score > best[0]:
                best = (score, r)
        return best[1]
    return _parse_dt_strings1(s, dayfirst)


def _parse_dt_strings1(s, dayfirst=False):
    """Fechas en texto: «11/06/24 01.00.00 PM», «05/26/23 12:00:00 PM», «08-12-25 12:00:00»,
    «02/01/2025 0:41:10», «04/01/25 09:00:00AM», «11/08/2018 11:30:00»."""
    s = s.astype(str).str.strip()
    # hora con puntos (locale italiano): 01.00.00 -> 01:00:00
    s = s.str.replace(r"(\d{1,2})\.(\d{2})\.(\d{2})", r"\1:\2:\3", regex=True)
    s = s.str.replace(r"(\d)(AM|PM|am|pm)$", r"\1 \2", regex=True)
    s = s.str.replace("-", "/", regex=False)
    first = "%d/%m" if dayfirst else "%m/%d"
    out = pd.Series(pd.NaT, index=s.index)
    for fmt in (f"{first}/%y %I:%M:%S %p", f"{first}/%Y %I:%M:%S %p", f"{first}/%y %H:%M:%S", f"{first}/%Y %H:%M:%S",
                f"{first}/%y %H:%M", f"{first}/%Y %H:%M"):
        m = out.isna()
        if not m.any():
            break
        out[m] = pd.to_datetime(s[m], format=fmt, errors="coerce")
    return out


def _tz_from_text(txt):
    txt = str(txt)
    m = re.search(r"GMT\s*([+-])(\d{1,2}):?(\d{2})?", txt)
    if m:
        h = int(m.group(2)) + (int(m.group(3) or 0) / 60)
        return ("offset", h if m.group(1) == "+" else -h)
    if "CET" in txt or "CEST" in txt:
        return ("tz", "Europe/Madrid")
    if "UTC" in txt:
        return ("offset", 0.0)
    return None


def read_any(path, dayfirst=None):
    """Devuelve (serie de temperatura con índice de fechas locales, zona detectada o None, descripción del formato)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xls"):
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.worksheets[0]
        rows = [r for r in ws.iter_rows(values_only=True)]
        # cabecera: la primera fila que tenga algo como fecha/hora/temp
        hdr_i = next((i for i, r in enumerate(rows[:10])
                      if r and any(isinstance(c, str) and re.search(r"(?i)date|fecha|temp|heure|t°c", c) for c in r)), None)
        hdr = [str(c) if c is not None else "" for c in rows[hdr_i]] if hdr_i is not None else []
        body = rows[hdr_i + 1:] if hdr_i is not None else rows
        df = pd.DataFrame(body)
        tz = _tz_from_text(" ".join(hdr))
        low = [h.lower() for h in hdr]
        # columna de temperatura
        tcol = next((i for i, h in enumerate(low) if "temp" in h or "t°c" in h), None)
        if tcol is None:   # sin cabecera: primera columna numérica tras la fecha
            tcol = next(i for i in range(1, df.shape[1]) if pd.to_numeric(df[i], errors="coerce").notna().mean() > 0.5)
        dcol = next((i for i, h in enumerate(low) if "date" in h or "fecha" in h), None)
        hcol = next((i for i, h in enumerate(low) if h.strip() in ("time", "hora", "heure")), None)
        if dcol is None:
            dcol = next(i for i in range(df.shape[1]) if df[i].map(lambda v: hasattr(v, "year")).mean() > 0.5)
        d = df[dcol]
        if hcol is not None:
            h = df[hcol]
            ampm = df[hcol + 1] if hcol + 1 < df.shape[1] and                 df[hcol + 1].astype(str).str.upper().isin(["AM", "PM"]).mean() > 0.5 else None

            def comb(dv, hv, ap=None):
                """Fila a fila: si la hora ya es fecha+hora se usa; si es solo hora, se junta con la fecha."""
                if hasattr(hv, "year") and hasattr(hv, "hour"):
                    return pd.Timestamp(hv)
                if hasattr(dv, "year") and hasattr(hv, "hour"):
                    hh = hv.hour
                    if ap is not None and str(ap).upper() == "PM" and hh < 12: hh += 12
                    if ap is not None and str(ap).upper() == "AM" and hh == 12: hh = 0
                    return pd.Timestamp(dv.year, dv.month, dv.day, hh, hv.minute, getattr(hv, "second", 0))
                if hasattr(dv, "year"):
                    return pd.Timestamp(dv)
                return dv
            d = pd.Series([comb(x, y, ampm.iloc[i] if ampm is not None else None)
                           for i, (x, y) in enumerate(zip(d, h))])
        if d.dtype == object and d.map(lambda v: isinstance(v, str)).mean() > 0.5:
            d = _parse_dt_strings(d, dayfirst)
        idx = pd.to_datetime(d, errors="coerce")
        s = pd.Series(df[tcol].map(_num).values, index=idx)
        fmt = f"xlsx (hoja «{ws.title}», cabecera {hdr[:4]})"
    else:
        raw = open(path, "rb").read().decode("utf-8-sig", errors="replace")
        lines = raw.splitlines()
        title = lines[0] if lines and re.search(r"(?i)plot title|titre|título|title", lines[0]) else None
        start = 1 if title else 0
        sep = "\t" if lines[start].count("\t") >= 1 else ","
        hdr = lines[start]
        has_hdr = re.search(r"(?i)date|fecha|temp|heure|#", hdr) is not None
        tz = _tz_from_text(hdr)
        body = lines[start + 1:] if has_hdr else lines[start:]
        rows = [l.split(sep) for l in body if l.strip()]
        rows = [[c.strip().strip('"') for c in r] for r in rows]
        hcells = [c.strip().strip('"').lower() for c in hdr.split(sep)] if has_hdr else []
        if hcells and hcells[0] in ("#", "n.º", "nº", "n°", "no."):  # HOBOware: # , fecha(-hora) , temp
            dt_s = pd.Series([r[1] if len(r) > 1 else "" for r in rows])
            if len(hcells) > 2 and ("time" in hcells[2] or "tiempo" in hcells[2] or "heure" in hcells[2]) and "temp" not in hcells[2]:
                dt_s = pd.Series([f"{r[1]} {r[2]}" for r in rows]); tv = [r[3] if len(r) > 3 else "" for r in rows]
            else:
                tv = [r[2] if len(r) > 2 else "" for r in rows]
            fmt = "HOBOware csv/txt"
        elif hcells and ("date" in hcells[0] or "fecha" in hcells[0]) and len(hcells) > 1 and \
                ("time" in hcells[1] or "hora" in hcells[1]):   # Date, Time, Temp
            dt_s = pd.Series([f"{r[0]} {r[1]}" for r in rows]); tv = [r[2] for r in rows]
            fmt = "fecha, hora, temp"
        elif hcells and "date time" in hcells[0]:            # «Date Time[UTC],Depth,Lon,Lat,Temperature»
            dt_s = pd.Series([r[0] for r in rows])
            ti = next(i for i, h in enumerate(hcells) if "temp" in h)
            tv = [r[ti] for r in rows]
            fmt = "csv fecha-hora + temperatura"
        else:                                                 # sin cabecera: fecha-hora <tab> temp
            dt_s = pd.Series([r[0] for r in rows]); tv = [r[1] for r in rows]
            fmt = "sin cabecera (fecha-hora, temp)"
        idx = _parse_dt_strings(dt_s, dayfirst)
        s = pd.Series([_num(v) for v in tv], index=pd.to_datetime(idx.values))
        if title:
            fmt += f", {title.strip()[:40]}"
    s = s[s.index.notna()].dropna()
    s = s[~s.index.duplicated(keep="first")].sort_index()
    return s, tz, fmt


def to_utc(s, tz=None, offset=None):
    if tz is not None:
        loc = s.index.tz_localize(tz, ambiguous="NaT", nonexistent="NaT")
        s = pd.Series(s.values, index=loc).dropna()
        s = s[s.index.notna()]
        s.index = s.index.tz_convert("UTC").tz_localize(None)
        return s
    s = s.copy()
    s.index = s.index - pd.Timedelta(hours=offset or 0)
    return s


def write_txt(s, out_dir, site, depth, start=None, end=None):
    # medias horarias en horas en punto: así DataManager no interpola (rellenaría los huecos con rectas)
    s = s.resample("h").mean().dropna()
    start = start or s.index.min().floor("h")
    end = end or s.index.max().ceil("h")
    name = f"{site}_{start:%Y%m%d-%H}_{end:%Y%m%d-%H}_{int(round(float(depth))):02d}.txt"
    path = os.path.join(out_dir, name)
    with open(path, "w", encoding="latin-1", newline="") as f:
        f.write(f'"#"\t"Fecha"\t"Tiempo, GMT+00:00"\t"Temp, °C (convertido de {os.path.basename(str(s.name or ""))[:60]})"\r\n')
        for i, (t, v) in enumerate(s.items(), 1):
            f.write(f"{i}\t{t:%m/%d/%y}\t{t:%H:%M:%S}\t{v:.3f}\r\n")
    return path


def describe(s):
    st = s.index.to_series().diff().median()
    return f"{s.index.min():%Y-%m-%d %H:%M} → {s.index.max():%Y-%m-%d %H:%M}  n={len(s)}  paso={st}  " \
           f"T {s.min():.2f}–{s.max():.2f} °C"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("files", nargs="+")
    ap.add_argument("--offset", type=float); ap.add_argument("--tz"); ap.add_argument("--depth")
    ap.add_argument("--site"); ap.add_argument("--dayfirst", action="store_true", default=None)
    ap.add_argument("--dry", action="store_true", help="solo informe, no escribe")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for f in a.files:
        s, tz, fmt = read_any(f, a.dayfirst)
        s.name = os.path.basename(f)
        how = None
        if tz:
            how = tz
        elif a.tz:
            how = ("tz", a.tz)
        elif a.offset is not None:
            how = ("offset", a.offset)
        print(f"\n{os.path.basename(f)}\n  formato: {fmt}\n  zona: {how or 'SIN ZONA EN EL FICHERO → se asume UTC'}"
              f"\n  local: {describe(s)}")
        u = to_utc(s, tz=how[1] if how and how[0] == "tz" else None, offset=how[1] if how and how[0] == "offset" else 0)
        u.name = os.path.basename(f)
        print(f"  UTC:   {describe(u)}")
        if not a.dry:
            site = a.site or os.path.basename(f).split("_")[0]
            depth = a.depth or re.search(r"_(\d+)\.\w+$", os.path.basename(f)).group(1)
            print("  ->", write_txt(u, a.out, site, depth))

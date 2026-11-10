"""
Restaura las Database_T / Stat_Report de las estaciones que perdieron datos históricos al regenerarlas
(horas mal escritas "0:00:010" en las bases antiguas del servidor, que el lector estricto descartaba; y la
columna de 1 m de Ullastres 2024–2025, eliminada en la regeneración de junio de 2026).

Para cada estación: base original del servidor (lector tolerante) + última base generada (campañas nuevas y
correcciones; manda en caso de conflicto) → exclusiones QC → alarmas → Database_T + Stat_Report nuevos →
verificación (ningún valor de ninguna de las dos fuentes se pierde; el Excel cuadra con la base).

    python restore_database_t.py            # todas
    python restore_database_t.py 6 13       # solo esos códigos
"""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'core'))
import numpy as np
import pandas as pd
from database_t import read_database_t
from stat_report import write_database_t, write_stat_report
from temperature_qc import DEFAULT_EXCLUSIONS, apply_exclusions, drop_reviewed, find_alarms, load_exclusions

HOME = os.path.expanduser('~')
ROOTS = [os.path.join(HOME, 'Desktop'), os.path.join(HOME, 'Downloads')]

# código: (nombre en los ficheros, base original del servidor, última base generada, climatología MHW o None)
STATIONS = {
    5:   ('Cap de Creus-S', 'Database_T_05_Cap de Creus-S_200705-202505_2025-05-08.zip',
          '5_Database_T_Cap de Creus-S_200705-202609_2026-10-08.txt', (2008, 2022)),
    6:   ('Medes', 'Database_T_06_Medes_200207-202510_2025-11-04.zip',
          '6_Database_T_Medes_200207-202609_2026-10-01.txt', (2003, 2022)),
    7:   ('Cap de Creus-N', 'Database_T_07_Cap de Creus-N_200705-202512_2025-12-17.zip',
          '7_Database_T_Cap de Creus-N_200705-202609_2026-10-01.txt', (2008, 2022)),
    13:  ('Marseille-Riou', 'Database_T_13_Marseille-Riou_199906-202504_2025-08-14.zip',
          '13_Database_T_Marseille-Riou_199906-202601_2026-06-28.txt', None),   # hojas MHW antiguas: se copian
    35:  ('Sa Foradada', 'Database_T_35_Foradada_201301-202512_2025-12-17.zip',
          '35_Database_T_Sa Foradada_201301-202607_2026-10-02.txt', (2014, 2022)),
    150: ('Ullastres', 'Database_T_150_Ullastres_202010-202510_2025-11-06.zip',
          '150_Database_T_Ullastres_202010-202609_2026-11-02.txt', (2021, 2024)),
}


def find(name):
    for r in ROOTS:
        hits = glob.glob(os.path.join(r, '**', glob.escape(name)), recursive=True)
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def restore(code, today):
    name, orig_name, last_name, clim = STATIONS[code]
    f_orig, f_last = find(orig_name), find(last_name)
    out_dir = os.path.dirname(f_last)
    print(f"\n=== {code} {name}\n  original: {orig_name}\n  última:   {last_name}")
    excl = load_exclusions(DEFAULT_EXCLUSIONS, code)
    orig, _ = apply_exclusions(read_database_t(f_orig), excl, 'original')
    last, _ = apply_exclusions(read_database_t(f_last), excl, 'última')
    cols = sorted(set(orig.columns) | set(last.columns), key=float)
    orig, last = orig.reindex(columns=cols), last.reindex(columns=cols)
    both = orig.reindex(last.index).notna() & last.notna()
    diff = ((orig.reindex(last.index) - last).abs() > 0.0015) & both
    conflict = int(diff.sum().sum())
    # filas en conflicto (lecturas distintas en las dos bases): se conserva la fila de la última sin mezclar
    bad_rows = diff.index[diff.any(axis=1)]
    orig_fill = orig.drop(index=orig.index.intersection(bad_rows))
    full = last.combine_first(orig_fill).reindex(columns=cols).sort_index()
    full = full.dropna(how='all')
    recovered = full.notna() & last.reindex(full.index).isna()
    rec_by_year = recovered.sum(axis=1).groupby(full.index.year).sum()
    print(f"  valores recuperados: {int(recovered.sum().sum()):,}  por año {dict(rec_by_year[rec_by_year > 0])}")
    print(f"  conflictos original≠última: {conflict} valores en {len(bad_rows)} filas (se mantiene la fila de la última)"
          + (f"; fechas {sorted(set(bad_rows.strftime('%Y-%m-%d')))[:8]}" if len(bad_rows) else ''))

    alarms = drop_reviewed(find_alarms(full), excl)
    if len(alarms):
        print("  ALARMAS QC sin revisar — no se escriben ficheros:")
        print(alarms.to_string(index=False))
        return False

    txt, zp, rng = write_database_t(full, out_dir, code, name, today)
    extra = None
    if clim is None:  # conservar hojas MHW existentes (formato antiguo) del último Stat_Report
        xl_last = find(last_name.replace('_Database_T_', '_Stat_Report_').replace('.txt', '.xlsx'))
        x = pd.ExcelFile(xl_last)
        extra = {s: pd.read_excel(x, s) for s in x.sheet_names if s.startswith('MHW')}
    xl, sheets = write_stat_report(full, out_dir, code, name, rng, today, clim, extra)

    # ── verificación ──
    back = read_database_t(txt)
    ok = True
    for label, src in (('original (sin filas en conflicto)', orig_fill), ('última', last)):
        n_src = int(src.notna().sum().sum())
        present = back.reindex(index=src.index, columns=cols)
        missing = n_src - int((src.notna() & present.notna()).sum().sum())
        if missing:
            ok = False
        print(f"  {'OK   ' if not missing else 'ERROR'} todos los valores de la base {label} están ({n_src:,}; faltan {missing})")
    d = sheets['Daily']
    chk = back.groupby(back.index.normalize()).mean().stack().rename('m').reset_index()
    chk.columns = ['date', 'depth(m)', 'm']; chk['depth(m)'] = chk['depth(m)'].astype(float).astype(int)
    d2 = d.assign(date=pd.to_datetime(d['date'])).merge(chk, on=['date', 'depth(m)'])
    dm = float((d2['mean'] - d2['m']).abs().max())
    ok &= dm < 0.002
    vals = back.values[~np.isnan(back.values)]
    print(f"  {'OK   ' if dm < 0.002 else 'ERROR'} medias diarias del Excel = base ({len(d2):,} filas, dif. máx {dm:.4f})")
    print(f"  rango {back.index[0]} → {back.index[-1]} | {len(back):,} filas | T {vals.min():.2f}–{vals.max():.2f} °C | "
          f"segundos≠0: {int((back.index.second != 0).sum())} | hojas: {list(k for k, v in sheets.items() if not v.empty)}")
    print(f"  → {os.path.basename(zp)}\n  → {os.path.basename(xl)}\n  carpeta: {out_dir}")
    return ok


if __name__ == '__main__':
    today = pd.Timestamp.now().strftime('%Y-%m-%d')
    codes = [int(a) for a in sys.argv[1:]] or list(STATIONS)
    res = {c: restore(c, today) for c in codes}
    print('\nResumen:', {STATIONS[c][0]: ('OK' if r else 'REVISAR') for c, r in res.items()})

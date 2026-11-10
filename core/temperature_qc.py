"""
Control de calidad de las series de temperatura in situ (T-MEDNet)
==================================================================
- Exclusiones manuales por estación en ``qc_exclusions.csv`` (raíz del repo):
    site_code, depth, start, end, action, reason
  ``depth`` = profundidad en m o ``all``; ``action`` = ``remove`` (se borran los valores)
  o ``keep`` (revisado y válido: silencia la alarma de ese periodo).
- Alarmas automáticas:
    * valor fuera de rango (> TMAX o < TMIN), p. ej. sensor fuera del agua;
    * inversión: sensor más de INV_DELTA °C más caliente que todos los sensores menos profundos
      a la misma hora (fuera del agua o en cubierta aunque no llegue a TMAX).
"""
import os

import numpy as np
import pandas as pd

EXCLUSION_COLUMNS = ['site_code', 'depth', 'start', 'end', 'action', 'reason']


def load_exclusions(path, site_code):
    if not path or not os.path.exists(path):
        return pd.DataFrame(columns=EXCLUSION_COLUMNS)
    ex = pd.read_csv(path, dtype=str, comment='#', skipinitialspace=True).fillna('')
    ex = ex[ex['site_code'].str.strip() == str(site_code)].copy()
    ex['start'] = pd.to_datetime(ex['start'])
    ex['end'] = pd.to_datetime(ex['end'])
    ex['depth'] = ex['depth'].str.strip()
    ex['action'] = ex['action'].str.strip().str.lower().replace('', 'remove')
    return ex.reset_index(drop=True)


def _cols_for(df, depth):
    return [c for c in df.columns if c != '0'] if depth == 'all' else [c for c in df.columns if c == depth]


def apply_exclusions(df, exclusions, label=''):
    """Pone a NaN los periodos con action=remove. Devuelve (df, nº de valores borrados)."""
    if df is None or exclusions.empty:
        return df, 0
    df = df.copy()
    removed = 0
    for _, r in exclusions[exclusions['action'] == 'remove'].iterrows():
        cols = _cols_for(df, r['depth'])
        if not cols:
            continue
        mask = (df.index >= r['start']) & (df.index <= r['end'])
        removed += int(df.loc[mask, cols].notna().sum().sum())
        df.loc[mask, cols] = np.nan
    if removed:
        print(f"  [QC] {label}: {removed} valores eliminados por exclusiones manuales (qc_exclusions.csv)")
    return df, removed


def _episodes(times, gap='6h'):
    """Agrupa marcas de tiempo en episodios separados por más de `gap`."""
    if len(times) == 0:
        return []
    times = pd.DatetimeIndex(times).sort_values()
    breaks = np.where(np.diff(times.values) > pd.Timedelta(gap).to_timedelta64())[0]
    starts = np.r_[0, breaks + 1]
    ends = np.r_[breaks, len(times) - 1]
    return [(times[a], times[b], b - a + 1) for a, b in zip(starts, ends)]


def find_alarms(df, tmax=32.0, tmin=5.0, inv_delta=3.0):
    """Devuelve un DataFrame con los episodios sospechosos por profundidad."""
    rows = []
    for col in [c for c in df.columns if c != '0']:
        s = pd.to_numeric(df[col], errors='coerce').dropna()
        if s.empty:
            continue
        for kind, sel in (('> %g °C' % tmax, s > tmax), ('< %g °C' % tmin, s < tmin)):
            for t0, t1, n in _episodes(s.index[sel]):
                seg = s.loc[t0:t1]
                rows.append(dict(depth=col, type=kind, start=t0, end=t1, hours=n,
                                 tmin=round(float(seg.min()), 2), tmax=round(float(seg.max()), 2)))
    # inversión: un sensor más de `inv_delta` °C más caliente que TODOS los sensores menos profundos a la misma hora
    # (físicamente imposible en el agua → sensor fuera del agua, en cubierta o al sol)
    cols = sorted([c for c in df.columns if c != '0'], key=float)
    num = df[cols].apply(pd.to_numeric, errors='coerce')
    for i, col in enumerate(cols[1:], start=1):
        above = num[cols[:i]].max(axis=1)
        sel = (num[col] - above) > inv_delta
        for t0, t1, n in _episodes(num.index[sel.fillna(False)]):
            seg = num[col].loc[t0:t1]
            rows.append(dict(depth=col, type='inversion > %g °C' % inv_delta, start=t0, end=t1, hours=n,
                             tmin=round(float(seg.min()), 2), tmax=round(float(seg.max()), 2)))
    out = pd.DataFrame(rows, columns=['depth', 'type', 'start', 'end', 'hours', 'tmin', 'tmax'])
    return out.sort_values(['start', 'depth']).reset_index(drop=True)


def drop_reviewed(alarms, exclusions):
    """Quita las alarmas que caen en un periodo ya revisado (remove o keep) de qc_exclusions.csv."""
    if alarms.empty or exclusions.empty:
        return alarms
    keep = []
    for _, a in alarms.iterrows():
        covered = ((exclusions['depth'].isin([a['depth'], 'all'])) &
                   (exclusions['start'] <= a['start']) & (exclusions['end'] >= a['end'])).any()
        keep.append(not covered)
    return alarms[keep].reset_index(drop=True)


DEFAULT_EXCLUSIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'qc_exclusions.csv')


def run_qc(df, site_name, site_code, exclusions_path=DEFAULT_EXCLUSIONS, tmax=32.0, tmin=5.0, inv_delta=3.0,
           stop_on_alarm=True, label='serie completa'):
    """Aplica las exclusiones revisadas y lanza las alarmas; detiene el script si quedan alarmas sin revisar.
    Devuelve el DataFrame limpio (las columnas son profundidades; '0' = SST de satélite, se ignora)."""
    exclusions = load_exclusions(exclusions_path, site_code)
    df = df.apply(pd.to_numeric, errors='coerce')
    df, _ = apply_exclusions(df, exclusions, label)
    alarms = drop_reviewed(find_alarms(df, tmax, tmin, inv_delta), exclusions)
    if len(alarms):
        report(alarms, site_name, site_code, exclusions_path)
        if stop_on_alarm:
            raise SystemExit('Detenido por alarmas de control de calidad (ver qc_exclusions.csv).')
    else:
        print(f"  [QC] Sin alarmas (> {tmax:g} °C, < {tmin:g} °C, inversión > {inv_delta:g} °C)")
    return df


def report(alarms, site_name, site_code, exclusions_path):
    """Imprime la alarma y la plantilla de líneas para qc_exclusions.csv."""
    bar = '!' * 72
    print(f"\n{bar}\n  ALARMA QC — {site_name} (ID {site_code}): {len(alarms)} episodio(s) sospechoso(s)\n{bar}")
    print(alarms.assign(start=alarms['start'].dt.strftime('%Y-%m-%d %H:%M'),
                        end=alarms['end'].dt.strftime('%Y-%m-%d %H:%M')).to_string(index=False))
    print(f"\n  Revisa cada episodio (compara con las profundidades vecinas) y añádelo a:\n    {exclusions_path}")
    print("  con action=remove (borrar el periodo completo afectado) o action=keep (valor real).")
    print("  Plantilla:")
    for _, a in alarms.iterrows():
        print(f"    {site_code},{a['depth']},{a['start']:%Y-%m-%d %H:%M},{a['end']:%Y-%m-%d %H:%M},remove,<motivo>")
    print(bar + '\n')

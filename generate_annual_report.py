"""
T-MEDNet — Informe anual de temperatura del mar (costa catalana)
================================================================
Calcula, per a cada estació, els indicadors de l'any i les dades de les
gràfiques, i exporta un JSON que comparteixen la web (C:\\TMEDNET) i el PDF.

    python generate_annual_report.py                      # any per defecte: JSON + PDF + web
    python generate_annual_report.py --year 2026 --no-web # informe (provisional) sense publicar-lo a la web
    python generate_annual_report.py --no-pdf             # només JSON

Si l'any encara no té dades completes, l'informe és provisional: tots els anys es
comparen amb el mateix període (1 de gener → darrer dia amb dades de l'any).

Fonts: bases de dades acumulatives *_Database_T_*.txt de cada estació
(Desktop/temperatures t-mednet/<estació>/).
"""
import argparse
import datetime as dt
import glob
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'core'))
import marineHeatWaves as mhw  # noqa: E402

# ╔══════════════════════════════════════════════════════════════════════════╗
# ║                              CONFIGURACIÓ                                ║
# ╚══════════════════════════════════════════════════════════════════════════╝
YEAR = 2025
REGION_KEY = 'catalan-coast'
REGION_NAME = {'en': 'Catalan coast', 'ca': 'Costa catalana'}

DATA_BASE = os.path.join(os.path.expanduser('~'), 'Desktop', 'temperatures t-mednet')
WEB_STATIC_DIR = r'C:\TMEDNET\client\static\annual-reports'

# mhw_clim: període de referència Hobday (el mateix que les pestanyes MHW dels Stat_Report)
SITES = [
    dict(key='cap-de-creus-nord', code=7, name='Cap de Creus Nord', station='Portaló',
         folder='Cap de Creus-N', lat=42.317, lon=3.308, mhw_clim=(2008, 2022)),
    dict(key='cap-de-creus-sud', code=5, name='Cap de Creus Sud', station='El Gat',
         folder='Cap de Creus-S', lat=42.23698, lon=3.26141, mhw_clim=(2008, 2022)),
    dict(key='illes-medes', code=6, name='Illes Medes', station='Pota del Llop',
         folder='Medes', lat=42.0448, lon=3.2227, mhw_clim=(2003, 2022)),
    dict(key='ullastres', code=150, name='Ullastres', station=None,
         folder='Ullastres', lat=41.875, lon=3.200, mhw_clim=(2021, 2024)),
]

THRESHOLDS = [23, 24, 25, 26, 27, 28]
SUMMER = [7, 8, 9]               # JAS
MHW_SEASON = [6, 7, 8, 9, 10]    # JJASO
MIN_COVERAGE = 0.8               # fracció mínima de dies amb dades (any de referència o profunditat comparable)
MIN_DEPTH_FRACTION = 0.75        # fracció mínima de profunditats vàlides (indicador màx. d'estiu)
TCYCLE_SMOOTH_HOURS = 360        # suavitzat de l'any actual (15 dies), com a les gràfiques T-cycle
CLIM_SMOOTH_DAYS = 31            # suavitzat circular de la mitjana plurianual

# Control de qualitat (sensors fora de l'aigua en manteniments)
QC_RANGE = (8.0, 30.0)
QC_INVERSION_TOL = 1.5           # °C per sobre del màxim (±24 h) de les profunditats més someres
QC_DAY_FLAGS = 3                 # hores marcades en un dia → es descarta el dia sencer d'aquella profunditat

# Final (mes, dia) de la finestra de comparació; es fixa per a cada estació a build_site()
CUTOFF = (12, 31)


def r2(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 2)


def series_list(values):
    return [None if np.isnan(v) else round(float(v), 2) for v in values]


def year_days(year):
    return pd.date_range(f'{year}-01-01', f'{year}-12-31', freq='D')


def in_window(index):
    return index.month * 100 + index.day <= CUTOFF[0] * 100 + CUTOFF[1]


def is_partial():
    return CUTOFF != (12, 31)


def cutoff_date(year):
    return pd.Timestamp(year, CUTOFF[0], CUTOFF[1], 23, 59)


# ── Càrrega i control de qualitat ─────────────────────────────────────────────
def load_site(folder):
    files = glob.glob(os.path.join(DATA_BASE, folder, '*_Database_T_*.txt'))
    if not files:
        raise FileNotFoundError(f'No hi ha cap Database_T a {folder}')
    path = max(files, key=os.path.getsize)
    raw = pd.read_csv(path, sep='\t', dtype={'Date': str, 'Time': str})
    idx = pd.to_datetime(raw['Date'] + ' ' + raw['Time'], format='%d/%m/%Y %H:%M:%S')
    df = raw.drop(columns=['Date', 'Time']).apply(pd.to_numeric, errors='coerce')
    df.index = idx
    df = df[~df.index.duplicated()].sort_index()
    df = df[df.index.year <= YEAR]
    df = df.loc[:, df.notna().any()]
    df.columns = [int(c) for c in df.columns]
    return df[sorted(df.columns)], path


def quality_control(df):
    """Elimina lectures de sensors fora de l'aigua. L'aigua en profunditat no pot
    estar més calenta que les capes superiors: cada profunditat es compara amb el
    màxim (±24 h, per no confondre-ho amb ones internes) de les ja depurades de sobre."""
    clean = df.where((df >= QC_RANGE[0]) & (df <= QC_RANGE[1]))
    flags = df.notna() & clean.isna()
    cols = list(df.columns)
    for i, d in enumerate(cols[1:], start=1):
        ref = clean[cols[:i]].max(axis=1).rolling('49h', center=True, min_periods=1).max()
        bad = (clean[d] > ref + QC_INVERSION_TOL).fillna(False)
        flags[d] |= bad
        clean.loc[bad, d] = np.nan
    dates = pd.Index(df.index.date)
    per_day = flags.groupby(dates).sum()
    for d in cols:
        bad_days = per_day.index[per_day[d] >= QC_DAY_FLAGS]
        if len(bad_days):
            clean.loc[dates.isin(bad_days), d] = np.nan
    removed = clean.notna().ne(df.notna())
    episodes = sorted({(ts.strftime('%Y-%m-%d'), int(d)) for ts, d in removed.stack()[removed.stack()].index})
    return clean, int(removed.sum().sum()), episodes


def coverage(daily, year, months=None):
    """Fracció de dies amb dades dins la finestra de comparació de l'any."""
    days = year_days(year)
    days = days[in_window(days)]
    if months:
        days = days[days.month.isin(months)]
    if len(days) == 0:
        return 0.0
    sub = daily.reindex(days)
    has = sub.notna().any(axis=1) if isinstance(sub, pd.DataFrame) else sub.notna()
    return float(has.mean())


def comparable_depths(daily, prev_years, months=None):
    """Profunditats amb dades suficients aquest any i en algun any anterior: els valors
    de l'any i les referències es calculen sempre sobre el mateix conjunt."""
    return [d for d in daily.columns
            if coverage(daily[d], YEAR, months) >= MIN_COVERAGE
            and any(coverage(daily[d], y, months) >= MIN_COVERAGE for y in prev_years)]


def reference(by_year, kind):
    """Rècord (amb l'any) i mitjana dels anys anteriors vàlids."""
    by_year = by_year.dropna()
    if by_year.empty:
        return None, None
    yr = by_year.idxmax() if kind == 'max' else by_year.idxmin()
    return {'value': r2(by_year[yr]), 'year': int(yr)}, r2(by_year.mean())


def indicator(value, by_year_prev, kind='max', **extra):
    record, mean = reference(by_year_prev, kind)
    out = {'value': r2(value), 'record': record, 'mean': mean}
    if value is not None and record is not None:
        out['isRecord'] = bool(value > record['value'] if kind == 'max' else value < record['value'])
    if value is not None and mean is not None:
        out['vsMean'] = 'above' if value > mean else 'below' if value < mean else 'equal'
    out.update(extra)
    return out


# ── Indicadors de temperatura (df i daily ja retallats a la finestra) ─────────
def temperature_indicators(df, daily):
    prev = [y for y in sorted(set(df.index.year)) if y < YEAR]
    d_summer = comparable_depths(daily, prev, SUMMER)
    d_year = comparable_depths(daily, prev)

    def extreme(y, kind, depths):
        stacked = df.loc[df.index.year == y, depths].stack()
        if stacked.empty:
            return None, None, None
        ts, depth = stacked.idxmax() if kind == 'max' else stacked.idxmin()
        return stacked[(ts, depth)], int(depth), ts

    max_prev = pd.Series({y: extreme(y, 'max', d_summer)[0] for y in prev
                          if coverage(daily[d_summer], y, SUMMER) >= MIN_COVERAGE}, dtype=float)
    min_prev = pd.Series({y: extreme(y, 'min', d_year)[0] for y in prev
                          if coverage(daily[d_year], y) >= MIN_COVERAGE}, dtype=float)
    vmax, dmax, tmax = extreme(YEAR, 'max', d_summer)
    vmin, dmin, tmin = extreme(YEAR, 'min', d_year)

    max_temp = indicator(vmax, max_prev, 'max', depth=dmax, date=tmax.strftime('%Y-%m-%d') if tmax else None)
    if max_temp['record']:
        max_temp['record']['depth'] = extreme(max_temp['record']['year'], 'max', d_summer)[1]
    min_temp = indicator(vmin, min_prev, 'min', depth=dmin, date=tmin.strftime('%Y-%m-%d') if tmin else None)
    if min_temp['record']:
        min_temp['record']['depth'] = extreme(min_temp['record']['year'], 'min', d_year)[1]

    # Mitjana (entre profunditats) de la temperatura màxima d'estiu de cada profunditat
    def summer_max_by_depth(y):
        sub = df[(df.index.year == y) & (df.index.month.isin(SUMMER))]
        return {d: sub[d].max() for d in d_summer
                if coverage(daily[d], y, SUMMER) >= MIN_COVERAGE and sub[d].notna().any()}

    cur_depths = summer_max_by_depth(YEAR)
    smm_prev = {}
    for y in prev:
        vals = summer_max_by_depth(y)
        if d_summer and len(vals) >= MIN_DEPTH_FRACTION * len(d_summer):
            smm_prev[y] = np.mean(list(vals.values()))
    summer_max_mean = indicator(np.mean(list(cur_depths.values())) if cur_depths else None,
                                pd.Series(smm_prev, dtype=float), 'max', depths=sorted(cur_depths))

    # Mitjana de les 30 temperatures mitjanes diàries més altes (profunditats comparables)
    def top30(y):
        vals = daily.loc[daily.index.year == y, d_summer].stack()
        return vals.nlargest(30).mean() if len(vals) >= 30 else None

    top30_prev = pd.Series({y: top30(y) for y in prev if coverage(daily[d_summer], y, SUMMER) >= MIN_COVERAGE},
                           dtype=float)
    top30_mean = indicator(top30(YEAR), top30_prev, 'max')

    return {
        'maxTemp': max_temp,
        'minTemp': min_temp,
        'summerMaxMean': summer_max_mean,
        'top30Mean': top30_mean,
    }


# ── Onades de calor marines (Hobday et al. 2016) ──────────────────────────────
def detect_depth(daily_s, clim):
    s = daily_s.loc[daily_s.first_valid_index():daily_s.last_valid_index()]
    full = pd.date_range(s.index[0], s.index[-1], freq='D')
    s = s.reindex(full)
    cs, ce = max(clim[0], full[0].year), min(clim[1], full[-1].year)
    ref = s[(s.index.year >= cs) & (s.index.year <= ce)]
    if cs >= ce or ref.notna().sum() < 365:
        return None
    t = np.array([d.toordinal() for d in full.date])
    events, climatology = mhw.detect(t, s.values.astype(float), climatologyPeriod=[cs, ce], maxPadLength=10)
    return events, climatology, full, (cs, ce)


def mhw_analysis(daily, clim):
    detections, rows = {}, []
    for d in daily.columns:
        res = detect_depth(daily[d], clim)
        if res is None:
            continue
        events, climatology, full, period = res
        detections[d] = (climatology, full, period)
        for i in range(events['n_events']):
            rows.append({
                'depth': int(d),
                'start': pd.Timestamp(events['date_start'][i]),
                'end': pd.Timestamp(events['date_end'][i]),
                'peak': pd.Timestamp(events['date_peak'][i]),
                'duration': int(events['duration'][i]),
                'maxIntensity': float(events['intensity_max'][i]),
                'category': str(events['category'][i]),
            })
    ev = pd.DataFrame(rows)
    if not ev.empty:
        ev['year'] = ev['start'].dt.year
    return ev, detections


def mhw_indicators(ev, daily, daily_full, detections):
    prev = [y for y in sorted(set(daily.index.year)) if y < YEAR]
    detected = set(detections)
    d_year = [d for d in comparable_depths(daily, prev) if d in detected]
    d_season = [d for d in comparable_depths(daily, prev, MHW_SEASON) if d in detected]

    def clipped(e, y):
        """En un any parcial, l'episodi es retalla a la finestra de comparació."""
        if not is_partial() or e['end'] <= cutoff_date(y):
            return e['duration'], e['maxIntensity'], e['end']
        end = cutoff_date(y).normalize()
        climatology, full, _ = detections[e['depth']]
        rng = (full >= e['start']) & (full <= end)
        anomaly = daily_full[e['depth']].reindex(full).values[rng] - climatology['seas'][rng]
        return (end - e['start']).days + 1, float(np.nanmax(anomaly)), end

    def best(y, key):
        if ev.empty:
            return 0.0, None
        sub = ev[(ev['year'] == y) & (ev['depth'].isin(d_year)) & (ev['start'] <= cutoff_date(y))]
        rows = [(e,) + clipped(e, y) for _, e in sub.iterrows()]
        if not rows:
            return 0.0, None
        i = 1 if key == 'duration' else 2
        top = max(rows, key=lambda r: r[i])
        return float(top[i]), top

    def season_days(y):
        if ev.empty:
            return 0
        lo = pd.Timestamp(y, 6, 1)
        hi = min(pd.Timestamp(y, 10, 31), cutoff_date(y).normalize())
        days = set()
        for _, e in ev[ev['depth'].isin(d_season) & (ev['start'] <= hi) & (ev['end'] >= lo)].iterrows():
            days.update(pd.date_range(max(e['start'], lo), min(e['end'], hi), freq='D'))
        return len(days)

    annual_ok = [y for y in prev if d_year and coverage(daily[d_year], y) >= MIN_COVERAGE]
    season_ok = [y for y in prev if d_season and coverage(daily[d_season], y, MHW_SEASON) >= MIN_COVERAGE]

    v_int, w_int = best(YEAR, 'intensity')
    v_dur, w_dur = best(YEAR, 'duration')
    intensity = indicator(v_int, pd.Series({y: best(y, 'intensity')[0] for y in annual_ok}, dtype=float), 'max',
                          depth=None if w_int is None else int(w_int[0]['depth']),
                          date=None if w_int is None else w_int[0]['peak'].strftime('%Y-%m-%d'),
                          category=None if w_int is None else w_int[0]['category'])
    duration = indicator(v_dur, pd.Series({y: best(y, 'duration')[0] for y in annual_ok}, dtype=float), 'max',
                         depth=None if w_dur is None else int(w_dur[0]['depth']),
                         start=None if w_dur is None else w_dur[0]['start'].strftime('%Y-%m-%d'),
                         end=None if w_dur is None else w_dur[3].strftime('%Y-%m-%d'))
    days = indicator(season_days(YEAR), pd.Series({y: season_days(y) for y in season_ok}, dtype=float), 'max')
    for ind, key in ((intensity, 'intensity'), (duration, 'duration')):
        if ind['record']:
            top = best(ind['record']['year'], key)[1]
            if top is not None:
                ind['record']['depth'] = int(top[0]['depth'])

    return {'mhwMaxIntensity': intensity, 'mhwMaxDuration': duration, 'mhwDaysJJASO': days}, d_year


# ── Dades de les gràfiques ────────────────────────────────────────────────────
def temperature_cycle(df, daily):
    days = year_days(YEAR)
    doy_key = days.strftime('%m-%d')
    current, climatology = {}, {}
    prev_daily = daily[daily.index.year < YEAR]
    for d in df.columns:
        nona = df[d][df.index.year == YEAR].dropna()
        if nona.empty:
            continue
        sm = pd.Series(uniform_filter1d(nona.values, size=min(TCYCLE_SMOOTH_HOURS, len(nona))), index=nona.index)
        current[str(d)] = series_list(sm.resample('D').mean().reindex(days).values)

        p = prev_daily[d].dropna()
        if p.empty:
            continue
        clim = p.groupby(p.index.strftime('%m-%d')).mean().reindex(doy_key).interpolate(limit_direction='both')
        if clim.notna().all():
            climatology[str(d)] = series_list(uniform_filter1d(clim.values, size=CLIM_SMOOTH_DAYS, mode='wrap'))
    return {'current': current, 'climatology': climatology}


def exposure(df, daily):
    rows = []
    for d in df.columns:
        cur = df[d][(df.index.year == YEAR) & (df.index.month.isin(SUMMER))]
        if cur.dropna().empty:
            continue
        hist = {}
        for y in sorted(set(df.index.year)):
            if y >= YEAR or coverage(daily[d], y, SUMMER) < MIN_COVERAGE:
                continue
            s = df[d][(df.index.year == y) & (df.index.month.isin(SUMMER))]
            hist[y] = [round((s >= t).sum() / 24) for t in THRESHOLDS]
        hist_max, hist_year = [], []
        for i in range(len(THRESHOLDS)):
            if not hist:
                hist_max.append(None)
                hist_year.append(None)
                continue
            top = max(hist, key=lambda y: (hist[y][i], -y))
            hist_max.append(int(hist[top][i]))
            hist_year.append(int(top) if hist[top][i] > 0 else None)
        rows.append({
            'depth': int(d),
            'current': [int(round((cur >= t).sum() / 24)) for t in THRESHOLDS],
            'historicalMax': hist_max,
            'historicalMaxYear': hist_year,
            'coverage': round(coverage(daily[d], YEAR, SUMMER), 2),
        })
    years = [y for y in sorted(set(df.index.year)) if y < YEAR]
    return {'thresholds': THRESHOLDS, 'referencePeriod': [years[0], years[-1]], 'rows': rows}


def anomaly(daily, ev, detections, preferred):
    days = year_days(YEAR)
    series = {}
    for d, (climatology, full, period) in detections.items():
        mask = full.year == YEAR
        if not mask.any():
            continue
        idx = full[mask]
        series[str(d)] = {
            'temperature': series_list(daily[d].reindex(days).values),
            'climatology': series_list(pd.Series(climatology['seas'][mask], index=idx).reindex(days).values),
            'threshold': series_list(pd.Series(climatology['thresh'][mask], index=idx).reindex(days).values),
            'climatologyPeriod': list(period),
        }
    events = []
    if not ev.empty:
        cur = ev[(ev['end'] >= pd.Timestamp(YEAR, 1, 1)) & (ev['start'] <= pd.Timestamp(YEAR, 12, 31))]
        for _, e in cur.sort_values(['depth', 'start']).iterrows():
            events.append({
                'depth': int(e['depth']),
                'start': e['start'].strftime('%Y-%m-%d'),
                'end': e['end'].strftime('%Y-%m-%d'),
                'peak': e['peak'].strftime('%Y-%m-%d'),
                'duration': int(e['duration']),
                'maxIntensity': r2(e['maxIntensity']),
                'category': e['category'],
            })
    candidates = [d for d in preferred if str(d) in series] or sorted(int(k) for k in series)
    return {'defaultDepth': min(candidates) if candidates else None, 'series': series, 'events': events}


def depth_notes(df_full, daily):
    """Profunditats de l'any que queden fora d'algun indicador (sèrie nova o parcial)."""
    prev = [y for y in sorted(set(daily.index.year)) if y < YEAR]
    notes = []
    for d in df_full.columns:
        s = df_full[d][df_full.index.year == YEAR].dropna()
        if s.empty:
            continue
        new = not any(coverage(daily[d], y) >= MIN_COVERAGE or coverage(daily[d], y, SUMMER) >= MIN_COVERAGE
                      for y in prev)
        if new or coverage(daily[d], YEAR) < MIN_COVERAGE:
            notes.append({'depth': int(d), 'from': s.index[0].strftime('%Y-%m-%d'),
                          'to': s.index[-1].strftime('%Y-%m-%d'), 'reason': 'new' if new else 'partial'})
    return notes


# ── Estació ───────────────────────────────────────────────────────────────────
def build_site(cfg):
    global CUTOFF
    raw, path = load_site(cfg['folder'])
    df_full, qc_removed, qc_episodes = quality_control(raw)
    data_end = df_full[df_full.index.year == YEAR].dropna(how='all').index.max()
    CUTOFF = (12, 31) if data_end.date() >= dt.date(YEAR, 12, 31) else (data_end.month, data_end.day)

    df = df_full[in_window(df_full.index)]
    daily_full = df_full.resample('D').mean()
    daily = daily_full[in_window(daily_full.index)]

    print(f"\n[{cfg['name']}]  {os.path.basename(path)}")
    print(f"  {df_full.index[0]:%Y-%m-%d} – {data_end:%Y-%m-%d}  profunditats {list(df_full.columns)}"
          + (f"  (provisional: finestra 01-01 – {CUTOFF[1]:02d}-{CUTOFF[0]:02d})" if is_partial() else ''))
    qc_days = sorted({day for day, _ in qc_episodes})
    print(f"  QC: {qc_removed} registres eliminats en {len(qc_days)} dies")

    ev, detections = mhw_analysis(daily_full, cfg['mhw_clim'])
    indicators = {'records': {
        'value': int(df_full[df_full.index.year == YEAR].notna().sum().sum()),
        'total': int(df_full.notna().sum().sum()),
    }}
    indicators.update(temperature_indicators(df, daily))
    mhw_ind, d_mhw = mhw_indicators(ev, daily, daily_full, detections)
    indicators.update(mhw_ind)

    periods = {tuple(p) for (_, _, p) in detections.values()}
    years = sorted(set(df_full.index.year))
    site = {
        'key': cfg['key'],
        'code': cfg['code'],
        'name': cfg['name'],
        'station': cfg['station'],
        'lat': cfg['lat'],
        'lon': cfg['lon'],
        'firstYear': int(years[0]),
        'lastYear': YEAR,
        'dataEnd': data_end.strftime('%Y-%m-%d'),
        'partial': is_partial(),
        'comparisonWindow': {'start': '01-01', 'end': f'{CUTOFF[0]:02d}-{CUTOFF[1]:02d}'},
        'referencePeriod': [int(years[0]), YEAR - 1],
        'mhwClimatology': [min(p[0] for p in periods), max(p[1] for p in periods)],
        'depths': [int(d) for d in df_full.columns if df_full[d][df_full.index.year == YEAR].notna().any()],
        'depthNotes': depth_notes(df_full, daily),
        'qcRemoved': qc_removed,
        'qcEpisodes': [{'date': day, 'depths': sorted(d for dd, d in qc_episodes if dd == day)} for day in qc_days],
        'indicators': indicators,
        'charts': {
            'temperatureCycle': temperature_cycle(df_full, daily_full),
            'exposure': exposure(df, daily),
            'anomaly': anomaly(daily_full, ev, detections, d_mhw),
        },
    }
    i = indicators
    print(f"  registres {i['records']['value']:,} ({i['records']['total']:,})")
    for k in ('maxTemp', 'minTemp', 'summerMaxMean', 'top30Mean', 'mhwMaxIntensity', 'mhwMaxDuration', 'mhwDaysJJASO'):
        print(f"  {k:<16} {i[k]['value']}  rècord {i[k]['record']}  mitjana {i[k]['mean']}")
    for n in site['depthNotes']:
        print(f"  nota: {n['depth']} m {n['reason']} ({n['from']} – {n['to']})")
    return site


def main():
    global YEAR
    ap = argparse.ArgumentParser()
    ap.add_argument('--year', type=int, default=YEAR)
    ap.add_argument('--no-pdf', action='store_true')
    ap.add_argument('--no-web', action='store_true', help='no copia el JSON/PDF a la web (C:\\TMEDNET)')
    args = ap.parse_args()
    YEAR = args.year

    sites = [build_site(cfg) for cfg in SITES]
    report = {
        'id': f'{REGION_KEY}-{YEAR}',
        'year': YEAR,
        'region': REGION_NAME,
        'generatedAt': dt.date.today().isoformat(),
        'partial': any(s['partial'] for s in sites),
        'dataEnd': max(s['dataEnd'] for s in sites),
        'thresholds': THRESHOLDS,
        'sites': sites,
    }

    out_dir = os.path.join(DATA_BASE, f'Informe anual {YEAR}')
    os.makedirs(out_dir, exist_ok=True)
    json_name = f'{REGION_KEY}-{YEAR}.json'
    json_path = os.path.join(out_dir, json_name)
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, separators=(',', ':'))
    print(f'\nJSON  {json_path}  ({os.path.getsize(json_path) // 1024} KB)')

    pdf_name = None
    if not args.no_pdf:
        from generate_annual_report_pdf import render_pdf
        pdf_path = render_pdf(report, out_dir)
        pdf_name = os.path.basename(pdf_path)
        print(f'PDF   {pdf_path}')

    if not args.no_web and os.path.isdir(os.path.dirname(WEB_STATIC_DIR)):
        os.makedirs(WEB_STATIC_DIR, exist_ok=True)
        shutil.copy2(json_path, os.path.join(WEB_STATIC_DIR, json_name))
        if pdf_name:
            shutil.copy2(os.path.join(out_dir, pdf_name), os.path.join(WEB_STATIC_DIR, pdf_name))
        update_web_index(json_name, pdf_name)
        print(f'Web   {WEB_STATIC_DIR}')


def update_web_index(json_name, pdf_name):
    index_path = os.path.join(WEB_STATIC_DIR, 'index.json')
    index = {'reports': []}
    if os.path.exists(index_path):
        with open(index_path, encoding='utf-8') as f:
            index = json.load(f)
    rid = f'{REGION_KEY}-{YEAR}'
    entry = {'id': rid, 'year': YEAR, 'region': REGION_NAME['en'], 'data': json_name}
    if pdf_name:
        entry['pdf'] = pdf_name
    else:
        old = next((r for r in index['reports'] if r['id'] == rid), None)
        if old and old.get('pdf'):
            entry['pdf'] = old['pdf']
    index['reports'] = [r for r in index['reports'] if r['id'] != rid] + [entry]
    index['reports'].sort(key=lambda r: (-r['year'], r['region']))
    with open(index_path, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()

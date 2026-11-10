"""
Escritura de Database_T (.txt + .zip) y Stat_Report (.xlsx) a partir de una serie horaria completa.
Misma lógica y formato que los scripts generate_*_plots.py (hojas Daily … 30Tmax, MHW, MHW_MAX).
"""
import os
import zipfile

import numpy as np
import pandas as pd


def write_database_t(df, out_dir, code, name, today):
    t0, t1 = df.index[0], df.index[-1]
    rng = f"{t0:%Y%m}-{t1:%Y%m}"
    txt = os.path.join(out_dir, f"{code}_Database_T_{name}_{rng}_{today}.txt")
    db = df.copy()
    db.insert(0, 'Date', df.index.strftime('%d/%m/%Y'))
    db.insert(1, 'Time', df.index.strftime('%H:%M:%S'))
    db.to_csv(txt, sep='\t', index=False, float_format='%.3f')
    zp = os.path.join(out_dir, f"Database_T_{code}_{name}_{rng}_{today}.zip")
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(txt, arcname=f"Database_T_{code}_{name}_{rng}_{today}.txt")
    return txt, zp, rng


def _mhw_sheets(dfexcel, clim_start, clim_end):
    import marineHeatWaves as _mhw
    cn = {'Moderate': 'Moderat', 'Strong': 'Fort', 'Severe': 'Sever', 'Extreme': 'Extrem'}
    ev = []
    for depth in sorted(dfexcel['depth(m)'].unique()):
        sub = dfexcel[dfexcel['depth(m)'] == depth][['date', 'mean']].copy()
        sub['date'] = pd.to_datetime(sub['date'])
        sub = sub.dropna(subset=['mean']).sort_values('date')
        if sub.empty:
            continue
        fy, ly = int(sub['date'].dt.year.min()), int(sub['date'].dt.year.max())
        es, ee = max(clim_start, fy), min(clim_end, ly)
        if ((sub['date'].dt.year >= es) & (sub['date'].dt.year <= ee)).sum() < 365 or es >= ee:
            continue
        t = np.array([d.toordinal() for d in sub['date'].dt.date])
        try:
            m, _ = _mhw.detect(t, sub['mean'].values, climatologyPeriod=[es, ee], maxPadLength=10)
        except Exception:
            continue
        for i in range(m.get('n_events', 0)):
            ev.append({'year': m['date_start'][i].year, 'depth(m)': depth,
                       'start': m['date_start'][i], 'end': m['date_end'][i], 'peak_date': m['date_peak'][i],
                       'duration_days': int(m['duration'][i]),
                       'max_temp(ºC)': round(float(m['intensity_max_abs'][i]), 2),
                       'max_intensity(ºC)': round(float(m['intensity_max'][i]), 2),
                       'mean_intensity(ºC)': round(float(m['intensity_mean'][i]), 2),
                       'cum_intensity(ºC·day)': round(float(m['intensity_cumulative'][i]), 2),
                       'category': cn.get(m['category'][i], str(m['category'][i])), 'clim_period': f'{es}-{ee}'})
    if not ev:
        return pd.DataFrame(), pd.DataFrame()
    df_mhw = pd.DataFrame(ev).sort_values(['depth(m)', 'start'])
    co = {'Moderat': 1, 'Fort': 2, 'Sever': 3, 'Extrem': 4}
    smr = []
    for (yr, dep), g in df_mhw.groupby(['year', 'depth(m)']):
        smr.append({'year': yr, 'depth(m)': dep, 'n_events': len(g), 'total_days': int(g['duration_days'].sum()),
                     'max_temp(ºC)': round(float(g['max_temp(ºC)'].max()), 2),
                     'max_intensity(ºC)': round(float(g['max_intensity(ºC)'].max()), 2),
                     'max_duration_days': int(g['duration_days'].max()),
                     'cum_intensity(ºC·day)': round(float(g['cum_intensity(ºC·day)'].sum()), 2),
                     'worst_category': max(g['category'], key=lambda c: co.get(c, 0)), 'clim_period': g['clim_period'].iloc[0]})
    return df_mhw, pd.DataFrame(smr).sort_values(['depth(m)', 'year'])


def build_sheets(df, mhw_clim=None):
    cols = [c for c in df.columns if c != '0']
    day = pd.to_datetime(df.index.strftime('%Y-%m-%d'))
    yr, mo = df.index.year, df.index.month
    sea = df[df.index.month.isin([7, 8, 9])]
    daily_p, monthly_p, seasonal_p = [], [], []
    for col in cols:
        depth = int(col)
        d = df.groupby(day)[col].agg(['count', 'mean', 'std', 'max', 'min']).round(3)
        d.columns = ['N', 'mean', 'std', 'max', 'min']
        d = d.reset_index().rename(columns={'index': 'date'})
        d['depth(m)'] = depth
        daily_p.append(d[['date', 'depth(m)', 'N', 'mean', 'std', 'max', 'min']])
        m = df.groupby([yr, mo])[col].agg(['count', 'mean', 'std', 'max', 'min']).round(3)
        m.columns = ['N', 'mean', 'std', 'max', 'min']
        m = m.reset_index(); m.columns = ['year', 'month', 'N', 'mean', 'std', 'max', 'min']
        m['depth(m)'] = depth
        for thr in [24, 25, 26]:
            m[f'Ndays>={thr}'] = np.round((df[col] >= thr).astype(int).groupby([yr, mo]).sum().values / 24)
        monthly_p.append(m[['year', 'month', 'depth(m)', 'N', 'mean', 'std', 'max', 'min', 'Ndays>=24', 'Ndays>=25', 'Ndays>=26']])
        if not sea.empty:
            s = sea.groupby(sea.index.year)[col].agg(['count', 'mean', 'std', 'max', 'min']).round(3)
            s.columns = ['N', 'mean', 'std', 'max', 'min']
            s = s.reset_index(); s.columns = ['year', 'N', 'mean', 'std', 'max', 'min']
            s['season'] = 3; s['depth(m)'] = depth
            for thr in [23, 24, 25, 26, 27, 28]:
                v = (sea[col] >= thr).astype(int).groupby(sea.index.year).sum()
                s[f'Ndays>={thr}'] = np.round(v.reindex(s['year']).fillna(0).values / 24)
            seasonal_p.append(s[['year', 'season', 'depth(m)', 'N', 'mean', 'std', 'max', 'min',
                                 'Ndays>=23', 'Ndays>=24', 'Ndays>=25', 'Ndays>=26', 'Ndays>=27', 'Ndays>=28']])
    daily = pd.concat(daily_p, ignore_index=True).sort_values(['date', 'depth(m)'])
    monthly = pd.concat(monthly_p, ignore_index=True).sort_values(['year', 'month', 'depth(m)'])
    seasonal = pd.concat(seasonal_p, ignore_index=True).sort_values(['year', 'depth(m)']) if seasonal_p else pd.DataFrame()
    daily['year'] = pd.DatetimeIndex(daily['date']).year
    daily['month'] = pd.DatetimeIndex(daily['date']).month
    daily['date'] = daily['date'].apply(lambda x: x.date())
    nona = daily.dropna(subset=['max'])
    sheets = {
        'Daily': daily, 'Monthly': monthly, 'Seasonal': seasonal,
        'Maxes': daily.loc[nona.groupby('year')['max'].idxmax()][['year', 'date', 'max']].sort_values('max', ascending=False),
        'Maxes depth': daily.loc[nona.groupby(['year', 'depth(m)'])['max'].idxmax()][['year', 'depth(m)', 'date', 'max']]
        .sort_values(['depth(m)', 'max'], ascending=False),
        'Maxes month': daily.loc[nona.groupby(['year', 'month'])['max'].idxmax()][['year', 'month', 'date', 'max']]
        .sort_values('max', ascending=False),
        'Maxes depth month': daily.loc[nona.groupby(['year', 'month', 'depth(m)'])['max'].idxmax()]
        [['year', 'month', 'depth(m)', 'date', 'max']].sort_values(['depth(m)', 'max'], ascending=False),
    }
    t30 = daily.groupby('year')['mean'].apply(lambda g: round(float(g.nlargest(30).mean()), 2)).reset_index()
    t30.columns = ['year', '30tmax']
    sheets['30Tmax'] = t30
    if mhw_clim:
        sheets['MHW'], sheets['MHW_MAX'] = _mhw_sheets(daily, *mhw_clim)
    return sheets


def write_stat_report(df, out_dir, code, name, rng, today, mhw_clim=None, extra_sheets=None):
    sheets = build_sheets(df, mhw_clim)
    if extra_sheets:
        sheets.update(extra_sheets)
    xl = os.path.join(out_dir, f"{code}_Stat_Report_{name}_{rng}_{today}.xlsx")
    with pd.ExcelWriter(xl, engine='openpyxl') as w:
        for sh, d in sheets.items():
            if not d.empty:
                d.to_excel(w, sheet_name=sh, index=False)
    return xl, sheets

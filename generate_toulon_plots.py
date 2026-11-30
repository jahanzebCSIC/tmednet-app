"""
Generates all T-MEDNet plots for Toulon / Cap Sicié (site 38):
  T-Cycle, Anomaly, Stratification, Thresholds 23-27°C  (per year)
  Database_T .zip  +  Stat_Report .xlsx  (merged full history)

Data sources (ver GAP_FILL en Config):
  Campaña normal:  Database_T histórico + HOBO de la campaña nueva (posterior al histórico)
  Relleno huecos:  Database_T del 28-10-2026 + .hobo antiguos del admin que nunca se integraron
                   (Downloads/Toulon_(Cap Sicié)_huecos/…); salida en Cap Sicie/relleno_huecos/

Output:  Desktop/temperatures t-mednet/Cap Sicie/
           <year>/  -->  T-Cycle, anomaly, stratification, thresholds 23-27°C
                         (only the years covered by the HOBO campaign)
           Database_T_38_Cap_Sicie_..._<date>.zip
           38_Stat_Report_Cap_Sicie_..._<date>.xlsx
"""

import os, sys, zipfile, shutil, unicodedata
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'core'))

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
from scipy.ndimage import uniform_filter1d
from pandas import ExcelWriter
from data_manager import DataManager
import re as _re

# ── Config ────────────────────────────────────────────────────────────────────
SITE_NAME   = "Cap Sicié"
SITE_CODE   = 38
MHW_CLIM_START = 2015
MHW_CLIM_END   = 2022
LAT, LON    = 43.073, 5.854
OUTPUT_BASE = os.path.join(os.path.expanduser("~"),
                           "Desktop", "temperatures t-mednet", "Cap Sicie")
SST_CSV     = os.path.join(OUTPUT_BASE, "toulon_sst_copernicus.csv")

# GAP_FILL = True  → los .txt de HOBO_DIR son .hobo antiguos que nunca entraron en el histórico:
#   solo rellenan horas VACÍAS (el histórico manda), se recortan las horas de puesta/recogida,
#   se regeneran solo los años que ganan datos y todo va a OUTPUT_RUN (carpeta aparte para subir).
# GAP_FILL = False → campaña nueva normal (posterior al histórico), como hasta ahora.
GAP_FILL    = os.environ.get("TOULON_GAP_FILL", "0") == "1"   # True solo para rellenar huecos antiguos
if GAP_FILL:
    # 1.ª tanda (6-11-2026): Database_T del 28-10 + .hobo del admin nunca integrados → relleno_huecos/
    # 2.ª tanda (9-11-2026): Database_T del 6-11 + ficheros enviados por Stéphane (2021 abr-jun,
    #   2024 sep-oct 14 y 5 m oct-dic) → relleno_huecos_2026-11-09/
    # 3.ª tanda (9-11-2026, tarde): Database_T de la 2.ª tanda + relève_150421 de Stéphane
    #   (2021, 17 feb – 15 abr) → relleno_huecos_2026-11-09_b/
    HIST_ZIP   = os.path.join(OUTPUT_BASE, "relleno_huecos_2026-11-09",
                              "Database_T_38_Cap Sicié_201401-202610_2026-11-09.zip")
    HOBO_DIR   = [r"C:\Users\jahan\Downloads\Toulon_(Cap Sicié)_Stephane_2026-11-09\relève_150421\procesados"]
    OUTPUT_RUN = os.path.join(OUTPUT_BASE, "relleno_huecos_2026-11-09_b")
else:
    HIST_ZIP   = r"C:\Users\jahan\Downloads\Toulon_(Cap Sicié)_v2\procesados\Database_T_38_Cap Sicié_201401-202609_2026-10-02_2026-10-01 (1).zip"
    HOBO_DIR   = r"C:\Users\jahan\Downloads\Toulon_(Cap Sicié)_v2\procesados"
    OUTPUT_RUN = OUTPUT_BASE
# Comprobaciones: re-pintar con otra Database_T / otra carpeta sin tocar la configuración de arriba
HIST_ZIP   = os.environ.get('TOULON_HIST_ZIP', HIST_ZIP)
HOBO_DIR   = os.environ['TOULON_HOBO_DIR'].split(';') if os.environ.get('TOULON_HOBO_DIR') else HOBO_DIR
OUTPUT_RUN = os.environ.get('TOULON_OUT', OUTPUT_RUN)
EDGE_JUMP_C = 1.5   # °C: hora de borde que se aparta así de la mediana de las 6 h vecinas = fuera del agua
DPI         = 150

# ASCII version of site name for filenames (strips accent from é)
def _ascii(s):
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')

SITE_NAME_FILE = _ascii(SITE_NAME).replace(' ', '_').replace('-', '_')  # Cap_Sicie

COLOR_DICT = {
    '5':  '#e8504a', '10': '#f58e6e', '15': '#fca95a', '20': '#fde5a3',
    '25': '#e4f4f8', '30': '#a7d6e7', '35': '#9ec6de', '40': '#3a6daf',
    '45': '#2a5091', '50': '#1a3070',
}
plt.rc('legend', fontsize='medium')

# ── DataManager helpers ───────────────────────────────────────────────────────
class _C:
    def __call__(self, msg, mode='info', *a): pass
class _TB:
    def insert(self, *a): pass
    def delete(self, *a): pass
    def get(self, *a): return ''
class _L:
    def __init__(self): self._i = []
    def size(self): return len(self._i)
    def insert(self, i, item): self._i.append(item)

_HOBO_PAT = _re.compile(r'^\d+_\d{8}-\d{2}_\d{8}-\d{2}_\d+\.txt$')

def _trim_edges(df, t0, t1):
    """Relleno de huecos: quita la hora de puesta y la de recogida y, mientras la hora del
    borde se aparte > EDGE_JUMP_C de la mediana de las 6 h vecinas, sigue recortando
    (lecturas en cubierta / subiendo el logger)."""
    df = df.loc[(df.index >= t0 + pd.Timedelta('1h')) & (df.index <= t1 - pd.Timedelta('1h'))]
    s = pd.to_numeric(df.iloc[:, 0], errors='coerce')
    h = s.groupby(pd.to_datetime(s.index).floor('h')).mean().dropna()
    lo, hi = 0, len(h)
    while hi - lo > 13 and abs(h.iloc[lo] - h.iloc[lo+1:lo+7].median()) > EDGE_JUMP_C:
        lo += 1
    while hi - lo > 13 and abs(h.iloc[hi-1] - h.iloc[hi-7:hi-1].median()) > EDGE_JUMP_C:
        hi -= 1
    if lo or hi < len(h):
        print(f"    recorte de borde: {lo} h al inicio, {len(h)-hi} h al final")
    if hi - lo <= 0:
        return df.iloc[0:0]
    keep_from, keep_to = h.index[lo], h.index[hi-1] + pd.Timedelta('59min')
    ts = pd.to_datetime(df.index)
    return df.loc[(ts >= keep_from) & (ts <= keep_to)]

def load_hobo_dir(folder):
    folders = [folder] if isinstance(folder, str) else [f for f in folder if os.path.isdir(f)]
    mdata = []
    for fd in folders:   # DataManager guarda UNA sola carpeta: una instancia por carpeta
        txts = tuple(sorted([
            os.path.join(fd, f).replace('\\', '/')
            for f in os.listdir(fd) if f.endswith('.txt') and _HOBO_PAT.match(f)
        ]))
        if not txts:
            continue
        dm = DataManager(_C(), [])
        lister = _L()
        dm.openfile(txts, _TB(), lister)
        dm.files = lister._i; dm.newfiles = len(dm.files); dm.load_data()
        mdata.extend(dm.mdata)
    if not mdata:
        return pd.DataFrame()
    for dat in mdata:
        t0, t1 = dat['datainici'], dat['datafin']
        dat['df'] = dat['df'].loc[(dat['df'].index >= t0) & (dat['df'].index <= t1)]
        if GAP_FILL:
            print(f"  {int(dat['depth']):>2} m  {t0:%Y-%m-%d %H}h → {t1:%Y-%m-%d %H}h")
            dat['df'] = _trim_edges(dat['df'], t0, t1)
    # Una columna por profundidad. dm.list_to_df() hace merge por columnas y, con varios
    # ficheros de la misma profundidad (relleno de huecos), duplicaría columnas (5_x, 5_y).
    cols = {}
    for dat in mdata:
        if not len(dat['df']):
            continue
        d = str(int(dat['depth']))
        s = pd.Series(pd.to_numeric(dat['df'].iloc[:, 0], errors='coerce').values,
                      index=pd.to_datetime(dat['df'].index))
        s = s[~s.index.duplicated(keep='first')]
        s = s.mask((s < -50) | (s > 50))
        cols[d] = s if d not in cols else cols[d].combine_first(s)
    df_all = pd.DataFrame(cols)
    return df_all.sort_index()

def read_database_t_zip(zip_path):
    # Lector tolerante (core/database_t.py): las horas mal escritas del histórico ("0:00:010") se perdían
    from database_t import read_database_t
    return read_database_t(zip_path)

# ── 1. Load data ──────────────────────────────────────────────────────────────
print("Cargando Database_T historico...")
df_hist = read_database_t_zip(HIST_ZIP)
HIST_START_YEAR = df_hist.index.year.min()
print(f"  {df_hist.index[0]} --> {df_hist.index[-1]}  ({len(df_hist)} filas)")
print(f"  Profundidades: {list(df_hist.columns)}")

print("\nCargando HOBO campaña actual...")
df_hobo = load_hobo_dir(HOBO_DIR)

# Los HOBO de Cap Sicié registran cada 30 min; la Database_T y el Stat_Report
# (días >= umbral = horas / 24) son horarios → todo a medias horarias.
df_hist = df_hist.resample('h').mean().dropna(how='all')
df_hobo = df_hobo.resample('h').mean().dropna(how='all')
print(f"  {df_hobo.index[0]} --> {df_hobo.index[-1]}  ({len(df_hobo)} filas)")
print(f"  Profundidades: {sorted(df_hobo.columns.tolist(), key=int)}")

# ── 2. Merge historico + HOBO ─────────────────────────────────────────────────
all_depth_cols = sorted(
    {c for src in [df_hist, df_hobo] for c in src.columns},
    key=int)
if GAP_FILL:
    # El histórico manda: los .hobo recuperados solo ocupan horas vacías
    df_hist = df_hist.apply(pd.to_numeric, errors='coerce')
    hist_on_hobo = df_hist.reindex(index=df_hobo.index, columns=df_hobo.columns)
    df_fill = df_hobo.where(hist_on_hobo.isna()).dropna(how='all')
    df_full = df_hist.combine_first(df_fill)[all_depth_cols].sort_index()
    print("\nHoras rellenadas por año y profundidad (solo donde el histórico estaba vacío):")
    print(df_fill.notna().groupby(df_fill.index.year).sum()
              .reindex(columns=all_depth_cols, fill_value=0).to_string())
    YEARS_TO_PLOT = sorted(set(df_fill.index.year))
else:
    df_full = pd.concat(
        [src[[c for c in all_depth_cols if c in src.columns]]
         for src in [df_hist, df_hobo] if not src.empty],
        axis=0).sort_index()
    df_full = df_full[~df_full.index.duplicated(keep='last')].sort_index()
    df_full = df_full[all_depth_cols]
    YEARS_TO_PLOT = sorted(set(df_hobo.index.year))
# `python generate_toulon_plots.py 2024 [...]` → solo las gráficas de esos años (sin Database_T ni Stat_Report),
# p. ej. para rehacer un año cuyas gráficas publicadas se quedaron antiguas
CLI_YEARS = [int(a) for a in sys.argv[1:] if a.isdigit()]
if CLI_YEARS:
    YEARS_TO_PLOT = CLI_YEARS
print(f"\nAños a regenerar: {YEARS_TO_PLOT}")

# ── Control de calidad: exclusiones revisadas (qc_exclusions.csv) y alarmas > 32 °C / < 5 °C / inversión ──
from temperature_qc import DEFAULT_EXCLUSIONS, apply_exclusions, load_exclusions, run_qc
df_full = run_qc(df_full, SITE_NAME, SITE_CODE)
df_hist, _ = apply_exclusions(df_hist.apply(pd.to_numeric, errors='coerce'),
                              load_exclusions(DEFAULT_EXCLUSIONS, SITE_CODE), 'histórico')
if GAP_FILL:
    # La climatología (años < año objetivo) debe incluir también los años ya rellenados
    df_hist = df_full.copy()
print(f"\nDataset completo: {df_full.index[0]} --> {df_full.index[-1]}  "
      f"({len(df_full)} filas, profundidades {all_depth_cols})")

os.makedirs(OUTPUT_BASE, exist_ok=True)
os.makedirs(OUTPUT_RUN, exist_ok=True)

# ── 3. Copernicus SST (0 m) for stratification ────────────────────────────────
sst_series = None
sst_cached = None   # copia del CSV: si la nueva descarga falla, se usa esta
if os.path.exists(SST_CSV):
    try:
        _s = pd.read_csv(SST_CSV, index_col=0, parse_dates=True)
        _s.index = pd.to_datetime(_s.index).tz_localize(None)
        sst_series = sst_cached = _s.iloc[:, 0]
        print(f"\nSST Copernicus cargada desde CSV: {len(sst_series)} días")
        if sst_series.index.max() < df_full.index.max().normalize() - pd.Timedelta(days=1):
            print(f"  El CSV acaba el {sst_series.index.max():%Y-%m-%d}: se vuelve a descargar")
            sst_series = None
        elif sst_series.index.min() > pd.Timestamp(f"{min(YEARS_TO_PLOT)}-05-01"):
            print(f"  El CSV empieza el {sst_series.index.min():%Y-%m-%d} y hay que pintar "
                  f"{min(YEARS_TO_PLOT)}: se vuelve a descargar")
            sst_series = None
    except Exception as e:
        print(f"\nAviso: no se pudo leer SST CSV — {e}")

if sst_series is None:
    print("\nDescargando SST Copernicus...")
    try:
        import copernicusmarine
        ds = copernicusmarine.open_dataset(
            dataset_id="SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_c_V2",
            variables=["analysed_sst"],
            minimum_longitude=LON - 0.4, maximum_longitude=LON + 0.4,
            minimum_latitude=LAT - 0.4,  maximum_latitude=LAT + 0.4,
            start_datetime=f"{min(min(YEARS_TO_PLOT), 2025)}-01-01",
            end_datetime=df_full.index.max().strftime('%Y-%m-%d'),
        )
        # Snap to nearest non-land-masked pixel
        sst_grid = ds["analysed_sst"]
        sst_mean = sst_grid.mean(dim='time')
        lats = ds.latitude.values
        lons = ds.longitude.values
        lat_g, lon_g = np.meshgrid(lats, lons, indexing='ij')
        dist = np.sqrt((lat_g - LAT)**2 + (lon_g - LON)**2)
        valid_mask = ~np.isnan(sst_mean.values)
        dist[~valid_mask] = np.inf
        idx = np.unravel_index(dist.argmin(), dist.shape)
        best_lat, best_lon = float(lats[idx[0]]), float(lons[idx[1]])
        print(f"  Pixel SST más cercano válido: ({best_lat:.4f}°N, {best_lon:.4f}°E)")
        sst_series = sst_grid.sel(latitude=best_lat, longitude=best_lon).to_series()
        if sst_series.mean() > 100:
            sst_series = sst_series - 273.15
        sst_series.index = pd.to_datetime(sst_series.index).tz_localize(None)
        sst_series = sst_series.dropna()
        if sst_cached is not None:   # no perder días que ya teníamos
            sst_series = sst_series.combine_first(sst_cached)
        sst_series.to_csv(SST_CSV, header=True)
        print(f"  Descargada y guardada: {len(sst_series)} días "
              f"({sst_series.index.min():%Y-%m-%d} → {sst_series.index.max():%Y-%m-%d})")
    except Exception as e:
        print(f"  SST no disponible: {e}")
        sst_series = sst_cached
        if sst_cached is not None:
            print(f"  Se usa la copia guardada ({sst_cached.index.min():%Y-%m-%d} → "
                  f"{sst_cached.index.max():%Y-%m-%d})")


# ══════════════════════════════════════════════════════════════════════════════
# Plot helpers
# ══════════════════════════════════════════════════════════════════════════════

def _save(fig, path, **kw):
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass
    fig.savefig(path, **kw)


def _add_sst(df, depths_in_df):
    """Insert Copernicus SST as column '0' aligned to df index."""
    if sst_series is None or sst_series.empty:
        return df, depths_in_df
    sst_h = sst_series.resample('h').interpolate(method='linear')
    sst_a = sst_h.reindex(df.index, method='nearest', tolerance=pd.Timedelta('2h'))
    df = df.copy()
    df.insert(0, '0', sst_a)
    return df, ['0'] + list(depths_in_df)


def plot_annual_T_cycle(df_year, year, out_dir, hist_df=None):
    yr = int(year)
    fig = plt.figure(figsize=(10, 5))
    ax  = fig.add_subplot(111)

    if hist_df is not None and not hist_df.empty:
        clim_raw = hist_df[hist_df.index.year < yr]
        avail = [c for c in all_depth_cols if c in clim_raw.columns]
        if not clim_raw.empty and avail:
            clim_raw2 = clim_raw[avail].copy()
            clim_raw2['_m'] = clim_raw2.index.month
            clim_raw2['_d'] = clim_raw2.index.day
            daily_clim = clim_raw2.groupby(['_m', '_d'])[avail].mean()
            dates, rows = [], []
            for (m, d), row in daily_clim.iterrows():
                try:
                    dates.append(pd.Timestamp(f'{yr}-{int(m):02d}-{int(d):02d}'))
                    rows.append(row)
                except Exception:
                    pass
            if dates:
                ord_df = pd.DataFrame(rows, index=dates).sort_index()
                for col in avail:
                    if col in ord_df.columns:
                        s = ord_df[col].interpolate(limit_direction='both')
                        ord_df[col] = uniform_filter1d(s.values, size=min(30, len(ord_df)))
                for col in avail:
                    if col in ord_df.columns:
                        ax.plot(ord_df.index, ord_df[col], color='#e9e8e8',
                                label='_nolegend_', zorder=5)
                prev_col = None
                for col in avail:
                    if col not in ord_df.columns:
                        continue
                    if prev_col is not None:
                        ax.fill_between(ord_df.index, ord_df[prev_col], ord_df[col],
                                        facecolor='lightgrey', zorder=0)
                    prev_col = col
                ax.text(0.1, 0.1, "multi-year mean", backgroundcolor='grey',
                        transform=ax.transAxes, color='white', fontsize=9)

    plot_cols = [c for c in all_depth_cols if c in df_year.columns]
    for col in plot_cols:
        col_full = df_year[col] if col in df_year.columns else pd.Series(dtype=float)
        if col_full.dropna().empty:
            continue
        color = COLOR_DICT.get(col, '#333333')
        # Rolling mean respects NaN boundaries — avoids smoothing across data gaps
        smoothed = col_full.rolling(window=360, center=True, min_periods=30).mean()
        ax.plot(smoothed.index, smoothed.values, color=color, label=col, zorder=10)

    vals = df_year[plot_cols].values.flatten()
    vals = vals[~np.isnan(vals)]
    if len(vals):
        ax.set_yticks(np.arange(10, int(np.nanmax(vals)) + 2, 2))
    ax.set_xlim([pd.Timestamp(f'{yr}-01-01'), pd.Timestamp(f'{yr+1}-01-01')])
    ax.legend(title='Depth (m)')
    ax.set(ylabel='Temperature (ºC) smoothed',
           title=f'{SITE_NAME}  year {year}')
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))

    t0, t1 = df_year.index[0], df_year.index[-1]
    slug = _ascii(SITE_NAME).lower().replace(' ', '_')
    out = os.path.join(out_dir,
        f"{slug}_{SITE_CODE}_annual_T_cycle"
        f"_{t0.strftime('%Y%m%d')}_{t1.strftime('%Y%m%d')}.png")
    _save(fig, out, dpi=DPI, bbox_inches='tight')
    plt.close(fig)
    print(f"  [T-Cycle]  {os.path.basename(out)}  ({os.path.getsize(out)//1024} KB)")


def plot_anomaly(df_year, year, out_dir, hist_df=None):
    target_year = int(year)
    candidate = ['10', '25', '40']
    avail_hist = list(hist_df.columns) if hist_df is not None and not hist_df.empty else []
    avail_yr   = [c for c in df_year.columns if df_year[c].notna().any()]
    depths_anom = [d for d in candidate
                   if d in avail_yr and (d in avail_hist or hist_df is None)]
    if not depths_anom:
        depths_anom = [c for c in avail_yr if c in avail_hist][:3]
    if not depths_anom:
        print(f"  [anomaly]  Sin profundidades comunes — omitido")
        return

    full_idx = pd.date_range('2020-01-01', '2020-12-31', freq='D').strftime('%m-%d').tolist()
    last_legend_dict, this_legend_dict = {}, {}
    concated = None

    for depth in depths_anom:
        clim_lbl = f"{HIST_START_YEAR}-{target_year-1} Climatology ({depth}m)"
        curr_lbl = f"{target_year} ({depth}m)"
        last_legend_dict[depth] = clim_lbl
        this_legend_dict[depth] = curr_lbl

        if hist_df is not None and not hist_df.empty and depth in hist_df.columns:
            col_hist = hist_df[depth].dropna()
            col_hist = col_hist[col_hist.index.year < target_year]
            if not col_hist.empty:
                smoothed_vals = uniform_filter1d(col_hist.values, size=min(360, len(col_hist)))
                col_hist_sm = pd.Series(smoothed_vals, index=col_hist.index)
                tmp = pd.DataFrame({'val': col_hist_sm.values,
                                    'month': col_hist_sm.index.month,
                                    'day': col_hist_sm.index.day})
                grp = tmp.groupby(['month', 'day'])['val'].mean()
                clim_s = pd.Series(np.nan, index=full_idx, name=clim_lbl)
                for (m, d), v in grp.items():
                    k = f'{int(m):02d}-{int(d):02d}'
                    if k in clim_s.index: clim_s[k] = v
            else:
                clim_s = pd.Series(np.nan, index=full_idx, name=clim_lbl)
        else:
            clim_s = pd.Series(np.nan, index=full_idx, name=clim_lbl)

        if depth in df_year.columns:
            col_yr = df_year[depth].dropna()
            col_yr = col_yr[col_yr.index.year == target_year]
            tmp2 = pd.DataFrame({'val': col_yr.values,
                                 'month': col_yr.index.month,
                                 'day': col_yr.index.day})
            grp2 = tmp2.groupby(['month', 'day'])['val'].mean()
            curr_s = pd.Series(np.nan, index=full_idx, name=curr_lbl)
            for (m, d), v in grp2.items():
                k = f'{int(m):02d}-{int(d):02d}'
                if k in curr_s.index: curr_s[k] = v
        else:
            curr_s = pd.Series(np.nan, index=full_idx, name=curr_lbl)

        pair = pd.concat([clim_s, curr_s], axis=1)
        concated = pair if concated is None else pd.concat([concated, pair], axis=1)

    _x_idx    = np.arange(len(concated))
    _idx_list = list(concated.index)
    fig = plt.figure(figsize=(10, 5))
    ax  = plt.axes()
    _line_colors   = ['black', '#444444', '#777777']
    _plotted_lines = []

    for i, depth in enumerate(depths_anom):
        clim_col = last_legend_dict[depth]
        curr_col = this_legend_dict[depth]
        _color   = _line_colors[min(i, len(_line_colors)-1)]
        _y_clim  = concated[clim_col].values
        _y_curr  = concated[curr_col].values
        _lc, = ax.plot(_x_idx, _y_clim, color=_color, linewidth=0.7, alpha=1.0)
        ax.plot(_x_idx, _y_curr, color=_color, linewidth=0.7, alpha=0.7)
        _plotted_lines.append(_lc)
        ax.fill_between(_x_idx, _y_clim, _y_curr, where=(_y_curr > _y_clim),
                        color='#fa5a5a')
        ax.fill_between(_x_idx, _y_clim, _y_curr, where=(_y_curr < _y_clim),
                        color='#5aaaff')
        try:
            from labellines import labelLine as _labelLine
            _labelLine(_lc, 200 + int(depth), label=depth, fontsize=9,
                       ha='left', va='center', color=_color)
        except Exception:
            pass

    _month_codes  = ['01-01','02-01','03-01','04-01','05-01','06-01',
                     '07-01','08-01','09-01','10-01','11-01','12-01']
    _month_labels = ['Jan','Feb','Mar','Apr','May','Jun',
                     'Jul','Aug','Sep','Oct','Nov','Dec']
    _tick_pos    = [_idx_list.index(c) for c in _month_codes if c in _idx_list]
    _tick_labels = [_month_labels[i] for i, c in enumerate(_month_codes)
                    if c in _idx_list]
    ax.set_xticks(_tick_pos); ax.set_xticklabels(_tick_labels)
    ax.set_xlim(0, len(concated) - 1)
    plt.xlabel('')
    plt.title(f'Anomalies in {SITE_NAME} in {target_year}')
    red_patch  = mpatches.Patch(color='#fa5a5a', label='[+] anomaly')
    blue_patch = mpatches.Patch(color='#5aaaff', label='[-] anomaly')
    ax.legend(handles=[_plotted_lines[0], red_patch, blue_patch],
              labels=['Multi-Year Mean', '[+] anomaly', '[-] anomaly'])

    t0, t1 = df_year.index[0], df_year.index[-1]
    slug = _ascii(SITE_NAME).lower().replace(' ', '_')
    out = os.path.join(out_dir,
        f"{slug}_{SITE_CODE}_anomaly"
        f"_{t0.strftime('%Y%m%d')}_{t1.strftime('%Y%m%d')}.png")
    _save(fig, out, dpi=DPI, bbox_inches='tight')
    plt.close(fig)
    print(f"  [anomaly]  {os.path.basename(out)}  ({os.path.getsize(out)//1024} KB)")


def plot_stratification(df_year, year, out_dir):
    yr = int(year)
    t_may = pd.Timestamp(f'{yr}-05-01')
    t_dec = pd.Timestamp(f'{yr}-12-01')

    in_situ_dcols = [c for c in df_year.columns
                     if c.strip().lstrip('-').isdigit()]
    df_sst, depth_cols_with_sst = _add_sst(df_year, in_situ_dcols)
    df_window = df_sst[(df_sst.index >= t_may) & (df_sst.index < t_dec)]

    plot_dcols = [c for c in depth_cols_with_sst if df_window[c].notna().any()] \
                 if not df_window.empty else []
    depths_num = np.array([float(c) for c in plot_dcols]) if plot_dcols else np.array([])

    fig = plt.figure(figsize=(10, 5))
    ax  = fig.add_subplot(111)
    max_depth = float(depths_num[-1]) if len(depths_num) else 50.0
    ax.set_ylim(0, -max_depth)
    ax.invert_yaxis()
    if len(depths_num):
        ax.set_yticks([-d for d in depths_num if d == int(d)])
    ax.set_xlim(t_may, t_dec)

    if not df_window.empty and plot_dcols:
        df_plot = df_window[plot_dcols].copy()
        # Clip pre-deployment spikes (Cap Sicié never exceeds 30°C)
        df_plot[df_plot > 30] = np.nan
        # Fill only 1 consecutive missing depth level from valid neighbors
        # (limit=1 → SST at 0m fills 5m during gap; 10m+ stays blank — no over-extrapolation)
        df_plot = df_plot.interpolate(method='linear', axis=1, limit=1)
        df_plot = df_plot.interpolate(method='linear', axis=0, limit=12)
        hmin, hmax = np.nanmin(df_plot.values), np.nanmax(df_plot.values)
        lv2 = np.arange(np.floor(hmin), hmax, 0.1)
        lv1 = np.arange(np.floor(hmin), hmax, 1)
        data_masked = np.ma.masked_invalid(df_plot.values.T)
        cf = ax.contourf(df_plot.index.to_pydatetime(), -depths_num,
                         data_masked, 256, extend='both',
                         cmap='RdYlBu_r', levels=lv2)
        plt.colorbar(cf, ax=ax, label='Temperature (ºC)', ticks=lv1)

    ax.set(ylabel='Depth (m)', title=f'{SITE_NAME} {year}')
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))
    ax.xaxis.tick_top()

    t0, t1 = df_year.index[0], df_year.index[-1]
    slug = _ascii(SITE_NAME).lower().replace(' ', '_')
    out = os.path.join(out_dir,
        f"{slug}_{SITE_CODE}_stratification"
        f"_{t0.strftime('%Y%m%d')}_{t1.strftime('%Y%m%d')}.png")
    _save(fig, out, dpi=DPI, bbox_inches='tight')
    plt.close(fig)
    print(f"  [strat]    {os.path.basename(out)}  ({os.path.getsize(out)//1024} KB)")


def plot_thresholds(df_year, year, out_dir, hist_df=None):
    target_year = int(year)

    jas_yr = df_year[(df_year.index.month >= 7) & (df_year.index.month <= 9)]
    if hist_df is not None and not hist_df.empty:
        jas_hist = hist_df[(hist_df.index.month >= 7) & (hist_df.index.month <= 9) &
                           (hist_df.index.year < target_year)]
        all_depths_t = sorted(
            set(jas_hist.columns.tolist()) | set(jas_yr.columns.tolist()), key=int)
    else:
        jas_hist = pd.DataFrame()
        all_depths_t = sorted(jas_yr.columns.tolist(), key=int)

    if jas_yr.empty:
        print(f"  [thresh]   Sin datos JAS {target_year} — omitido")
        return
    _missing = [m for m in (7, 8, 9) if m not in set(jas_yr.dropna(how='all').index.month)]
    if _missing:
        print(f"  [thresh]   JAS {target_year} incompleto (faltan los meses {_missing}) — omitido")
        return

    all_depths_t = [d for d in all_depths_t if d.strip().lstrip('-').isdigit()]
    depths_int_t = np.array([int(d) for d in all_depths_t])
    maxdepth_t   = int(depths_int_t.max())

    def compute_thresh_year(df_jas):
        N_rec = {d: int(df_jas[d].dropna().__len__()) if d in df_jas.columns else 0
                 for d in all_depths_t}
        max_N = max(N_rec.values()) if N_rec else 0
        result = {}
        for thr in range(23, 28):
            row = {}
            for d in all_depths_t:
                n = N_rec.get(d, 0)
                if n < 720 or (max_N - n) > 240:
                    row[d] = np.nan
                else:
                    col = df_jas[d] if d in df_jas.columns else pd.Series(dtype=float)
                    row[d] = round((col >= thr).sum() / 24)
            result[thr] = row
        return result

    year_data = {}
    if not jas_hist.empty:
        for yr in sorted(jas_hist.index.year.unique()):
            year_data[str(yr)] = compute_thresh_year(
                jas_hist[jas_hist.index.year == yr])
    year_data[str(target_year)] = compute_thresh_year(jas_yr)
    all_years_t = sorted(year_data.keys())

    markers_list = ['+', 'o', 'x', 's', 'd', '^', 'v', 'p', 'h', '*']
    colors_dec   = ['b', 'b', 'k', 'k']
    lines_dec    = ['solid', 'dotted', 'solid', 'dotted']

    def style_for_year(yr_str, last_yr):
        yr = int(yr_str)
        if yr < 2000:   c, ls, mk = colors_dec[0], lines_dec[0], markers_list[(yr-1990) % 10]
        elif yr < 2010: c, ls, mk = colors_dec[1], lines_dec[1], markers_list[(yr-2000) % 10]
        elif yr < 2020: c, ls, mk = colors_dec[2], lines_dec[2], markers_list[(yr-2010) % 10]
        else:           c, ls, mk = colors_dec[3], lines_dec[3], markers_list[(yr-2020) % 10]
        if yr_str == last_yr: c = 'tab:orange'
        return c, ls, mk

    last_yr = all_years_t[-1]

    for thr in range(23, 28):
        maxdays = max(
            (v for yr in all_years_t for d in all_depths_t
             if not np.isnan(v := year_data[yr][thr].get(d, np.nan))),
            default=5)
        ticks = 10 if maxdays >= 30 else (5 if maxdays >= 20 else 2)

        fig = plt.figure(figsize=(10, 6))
        ax  = fig.add_subplot(111)
        ax.set_ylim(0, maxdepth_t + 2)
        ax.set_xlim(-2, max(int(maxdays) + 2, 5))
        ax.set_xticks(np.arange(0, max(int(maxdays) + 2, 5), ticks))
        ax.invert_yaxis()
        ax.xaxis.tick_top()
        ax.xaxis.grid(True, linestyle='dashed')

        for yr in all_years_t:
            c, ls, mk = style_for_year(yr, last_yr)
            ndays_arr = np.array([year_data[yr][thr].get(d, np.nan)
                                  for d in all_depths_t], dtype=float)
            dep_arr   = depths_int_t.astype(float)
            mask = ~np.isnan(ndays_arr)
            if mask.any():
                ax.plot(ndays_arr[mask], dep_arr[mask],
                        marker=mk, color=c, linestyle=ls, label=yr)

        box = ax.get_position()
        ax.set_position([box.x0, box.y0, box.width * 0.8, box.height])
        ax.legend(title='Year', loc='center left',
                  bbox_to_anchor=(1, 0.5), fontsize=7)
        ax.set(ylabel='Depth (m)',
               title=f'{SITE_NAME}  Summer (JAS) days >= {thr}C  {target_year}')

        t0, t1 = df_year.index[0], df_year.index[-1]
        slug = _ascii(SITE_NAME).lower().replace(' ', '_')
        out = os.path.join(out_dir,
            f"{slug}_{SITE_CODE}_thresholds_{thr}C"
            f"_{t0.strftime('%Y%m%d')}_{t1.strftime('%Y%m%d')}.png")
        _save(fig, out, dpi=DPI, bbox_inches='tight')
        plt.close(fig)
        print(f"  [thresh {thr}C]  {os.path.basename(out)}  ({os.path.getsize(out)//1024} KB)")


# ══════════════════════════════════════════════════════════════════════════════
# Generate plots per year
# ══════════════════════════════════════════════════════════════════════════════

for year in YEARS_TO_PLOT:
    df_year = df_full[df_full.index.year == year].copy()
    if df_year.empty:
        print(f"\nYear {year}: sin datos — omitido")
        continue
    # Detect data gaps > 7 days (before resampling, on the raw timestamps)
    raw_gaps = df_year.index.to_series().diff()
    big_gaps = raw_gaps[raw_gaps > pd.Timedelta('7D')]
    if not big_gaps.empty:
        for gap_end, dur in big_gaps.items():
            gap_start = gap_end - dur
            print(f"  AVISO — Sin datos: {gap_start.strftime('%d %b')} → "
                  f"{gap_end.strftime('%d %b %Y')} ({int(dur.days)} días) — se mostrará en blanco")
    # Resample to hourly — gaps become explicit NaN rows so plots show blank
    # instead of interpolating a straight line across missing periods
    df_year = df_year.resample('h').mean()
    t0y, t1y = df_year.dropna(how='all').index[0], df_year.dropna(how='all').index[-1]
    print(f"\n{'='*60}\nYear {year}: {t0y.strftime('%d %b %Y')} "
          f"--> {t1y.strftime('%d %b %Y')}  ({len(df_year)} filas)")

    out_dir = os.path.join(OUTPUT_RUN, str(year))
    os.makedirs(out_dir, exist_ok=True)

    plot_annual_T_cycle(df_year, str(year), out_dir, hist_df=df_hist)
    plot_anomaly(df_year, str(year), out_dir, hist_df=df_hist)
    plot_stratification(df_year, str(year), out_dir)
    plot_thresholds(df_year, str(year), out_dir, hist_df=df_full)

    # ── Rename to T-MEDNet convention ─────────────────────────────────────────
    today_rename = pd.Timestamp.now().strftime('%Y-%m-%d')
    site_tag     = f"{SITE_CODE:02d}"
    _rename_map  = {
        'annual_T_cycle':  f"{site_tag}_2_{year}_{SITE_NAME_FILE}_{today_rename}.png",
        'anomaly':         f"{site_tag}_4_{year}_{SITE_NAME_FILE}_{today_rename}.png",
        'stratification':  f"{site_tag}_1_{year}_{SITE_NAME_FILE}_{today_rename}.png",
    }
    for thr in range(23, 28):
        _rename_map[f'thresholds_{thr}C'] = \
            f"{site_tag}_3_{thr}_{year}_{SITE_NAME_FILE}_{today_rename}.png"

    print()
    for fname in os.listdir(out_dir):
        if not fname.endswith('.png'):
            continue
        for key, new_name in _rename_map.items():
            if key in fname:
                src = os.path.join(out_dir, fname)
                dst = os.path.join(out_dir, new_name)
                if os.path.exists(dst):
                    os.remove(dst)
                os.rename(src, dst)
                print(f"  [rename]  {fname}  →  {new_name}")
                break


# ══════════════════════════════════════════════════════════════════════════════
# Database_T merged  (historical + HOBO)
# ══════════════════════════════════════════════════════════════════════════════

if CLI_YEARS:
    print(f"\nSolo gráficas de {CLI_YEARS} (no se regeneran Database_T ni Stat_Report). En: {OUTPUT_RUN}")
    sys.exit(0)

print("\n" + "="*60)
print("Generando Database_T y Stat_Report completos...")

insitu_cols = [c for c in all_depth_cols if c != '0']
# La Database_T se escribe con 3 decimales: el Stat_Report se calcula con ESOS mismos valores
# (antes salía del df sin redondear → difs. de 0,001 °C con su propia Database_T en las medias
# horarias de :00 y :30). Las filas que el QC deja vacías no se escriben.
df_full = df_full.round(3).dropna(how='all')
t0_all = df_full.index[0]; t1_all = df_full.index[-1]
date_range = f"{t0_all.strftime('%Y%m')}-{t1_all.strftime('%Y%m')}"
today_str  = pd.Timestamp.now().strftime('%Y-%m-%d')

txt_name = f"{SITE_CODE}_Database_T_{SITE_NAME}_{date_range}_{today_str}.txt"
txt_path = os.path.join(OUTPUT_RUN, txt_name)
df_db = df_full[insitu_cols].copy()
df_db.insert(0, 'Date', df_full.index.strftime('%d/%m/%Y'))
df_db.insert(1, 'Time', df_full.index.strftime('%H:%M:%S'))
df_db.to_csv(txt_path, sep='\t', index=False, float_format='%.3f')
print(f"\n  [Database_T .txt]  {txt_name}  ({os.path.getsize(txt_path)//1024} KB)")

zip_name = f"Database_T_{SITE_CODE}_{SITE_NAME}_{date_range}_{today_str}.zip"
zip_path = os.path.join(OUTPUT_RUN, zip_name)
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    internal = f"Database_T_{SITE_CODE}_{SITE_NAME}_{date_range}_{today_str}.txt"
    zf.write(txt_path, arcname=internal)
print(f"  [Database_T .zip]  {zip_name}  ({os.path.getsize(zip_path)//1024} KB)  <- t-outputs")

# ══════════════════════════════════════════════════════════════════════════════
# Stat_Report Excel
# ══════════════════════════════════════════════════════════════════════════════

df_ex_date = pd.to_datetime(df_full.index.strftime('%Y-%m-%d'))
ex_month   = df_full.index.month
ex_year    = df_full.index.year
df_season  = df_full[df_full.index.month.isin([7, 8, 9])]
s_year     = df_season.index.year

daily_p, monthly_p, seasonal_p = [], [], []

for col in insitu_cols:
    depth = int(col)
    sys.stdout.write(f"  depth {col}m... "); sys.stdout.flush()

    agg_d = df_full.groupby(df_ex_date)[col].agg(['count','mean','std','max','min']).round(3)
    agg_d.columns = ['N','mean','std','max','min']
    agg_d = agg_d.reset_index().rename(columns={'index':'date'})
    agg_d['depth(m)'] = depth
    daily_p.append(agg_d[['date','depth(m)','N','mean','std','max','min']])

    agg_m = df_full.groupby([ex_year, ex_month])[col].agg(['count','mean','std','max','min']).round(3)
    agg_m.columns = ['N','mean','std','max','min']
    agg_m = agg_m.reset_index(); agg_m.columns = ['year','month','N','mean','std','max','min']
    agg_m['depth(m)'] = depth
    for thr in [24, 25, 26]:
        agg_m[f'Ndays>={thr}'] = np.round(
            (df_full[col] >= thr).astype(int).groupby([ex_year, ex_month]).sum().values / 24)
    monthly_p.append(agg_m[['year','month','depth(m)','N','mean','std','max','min',
                              'Ndays>=24','Ndays>=25','Ndays>=26']])

    if not df_season.empty and col in df_season.columns:
        agg_s = df_season.groupby(s_year)[col].agg(['count','mean','std','max','min']).round(3)
        agg_s.columns = ['N','mean','std','max','min']
        agg_s = agg_s.reset_index(); agg_s.columns = ['year','N','mean','std','max','min']
        agg_s['season'] = 3; agg_s['depth(m)'] = depth
        for thr in [23, 24, 25, 26, 27, 28]:
            vals = (df_season[col] >= thr).astype(int).groupby(s_year).sum()
            agg_s[f'Ndays>={thr}'] = np.round(
                vals.reindex(agg_s['year']).fillna(0).values / 24)
        seasonal_p.append(agg_s[['year','season','depth(m)','N','mean','std','max','min',
                                   'Ndays>=23','Ndays>=24','Ndays>=25',
                                   'Ndays>=26','Ndays>=27','Ndays>=28']])
    print("ok")

dfexcel   = pd.concat(daily_p,   ignore_index=True).sort_values(['date','depth(m)'])
dfmonthly = pd.concat(monthly_p, ignore_index=True).sort_values(['year','month','depth(m)'])
dfseasonal= pd.concat(seasonal_p,ignore_index=True).sort_values(['year','depth(m)']) \
            if seasonal_p else pd.DataFrame()

dfexcel['year']  = pd.DatetimeIndex(dfexcel['date']).year
dfexcel['month'] = pd.DatetimeIndex(dfexcel['date']).month
dfexcel['date']  = dfexcel['date'].apply(lambda d: d.date())

_nona        = dfexcel.dropna(subset=['max'])
dfmaxes      = dfexcel.loc[_nona.groupby('year')['max'].idxmax()]\
                        [['year','date','max']].sort_values('max', ascending=False)
dfmaxes_dep  = dfexcel.loc[_nona.groupby(['year','depth(m)'])['max'].idxmax()]\
                        [['year','depth(m)','date','max']]\
                        .sort_values(['depth(m)','max'], ascending=False)
dfmaxes_mon  = dfexcel.loc[_nona.groupby(['year','month'])['max'].idxmax()]\
                        [['year','month','date','max']].sort_values('max', ascending=False)
dfmaxes_dm   = dfexcel.loc[_nona.groupby(['year','month','depth(m)'])['max'].idxmax()]\
                        [['year','month','depth(m)','date','max']]\
                        .sort_values(['depth(m)','max'], ascending=False)
df30 = dfexcel.groupby('year')['mean']\
              .apply(lambda g: round(float(g.nlargest(30).mean()), 2))\
              .reset_index()
df30.columns = ['year','30tmax']

def _compute_mhw_sheets(dfexcel, clim_start, clim_end):
    """Detect MHW events per depth (Hobday et al. 2016) using core/marineHeatWaves.py."""
    try:
        import marineHeatWaves as _mhw
    except ImportError:
        return pd.DataFrame(), pd.DataFrame()
    _cn = {'Moderate': 'Moderat', 'Strong': 'Fort', 'Severe': 'Sever', 'Extreme': 'Extrem'}
    all_ev = []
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
        t    = np.array([d.toordinal() for d in sub['date'].dt.date])
        temp = sub['mean'].values
        try:
            mhws, _ = _mhw.detect(t, temp, climatologyPeriod=[es, ee], maxPadLength=10)
        except Exception:
            continue
        for i in range(mhws.get('n_events', 0)):
            all_ev.append({
                'year': mhws['date_start'][i].year, 'depth(m)': depth,
                'start': mhws['date_start'][i], 'end': mhws['date_end'][i],
                'peak_date': mhws['date_peak'][i],
                'duration_days': int(mhws['duration'][i]),
                'max_temp(ºC)':          round(float(mhws['intensity_max_abs'][i]),  2),
                'max_intensity(ºC)':     round(float(mhws['intensity_max'][i]),       2),
                'mean_intensity(ºC)':    round(float(mhws['intensity_mean'][i]),      2),
                'cum_intensity(ºC·day)': round(float(mhws['intensity_cumulative'][i]),2),
                'category': _cn.get(mhws['category'][i], str(mhws['category'][i])),
                'clim_period': f'{es}-{ee}',
            })
    if not all_ev:
        return pd.DataFrame(), pd.DataFrame()
    df_mhw = pd.DataFrame(all_ev).sort_values(['depth(m)', 'start'])
    _co = {'Moderat': 1, 'Fort': 2, 'Sever': 3, 'Extrem': 4}
    smr = []
    for (yr, dep), g in df_mhw.groupby(['year', 'depth(m)']):
        wc = max(g['category'], key=lambda c: _co.get(c, 0))
        smr.append({
            'year': yr, 'depth(m)': dep, 'n_events': len(g),
            'total_days': int(g['duration_days'].sum()),
            'max_temp(ºC)':          round(float(g['max_temp(ºC)'].max()),        2),
            'max_intensity(ºC)':     round(float(g['max_intensity(ºC)'].max()),   2),
            'max_duration_days':     int(g['duration_days'].max()),
            'cum_intensity(ºC·day)': round(float(g['cum_intensity(ºC·day)'].sum()), 2),
            'worst_category': wc, 'clim_period': g['clim_period'].iloc[0],
        })
    return df_mhw, pd.DataFrame(smr).sort_values(['depth(m)', 'year'])


df_mhw, df_mhw_max = _compute_mhw_sheets(dfexcel, MHW_CLIM_START, MHW_CLIM_END)
print(f"  MHW events: {len(df_mhw)}")

xl_name = f"{SITE_CODE}_Stat_Report_{SITE_NAME}_{date_range}_{today_str}.xlsx"
xl_path = os.path.join(OUTPUT_RUN, xl_name)
with ExcelWriter(xl_path, engine='openpyxl') as writer:
    dfexcel.to_excel(writer,     sheet_name='Daily',             index=False)
    dfmonthly.to_excel(writer,   sheet_name='Monthly',           index=False)
    if not dfseasonal.empty:
        dfseasonal.to_excel(writer, sheet_name='Seasonal',       index=False)
    dfmaxes.to_excel(writer,     sheet_name='Maxes',             index=False)
    dfmaxes_dep.to_excel(writer, sheet_name='Maxes depth',       index=False)
    dfmaxes_mon.to_excel(writer, sheet_name='Maxes month',       index=False)
    dfmaxes_dm.to_excel(writer,  sheet_name='Maxes depth month', index=False)
    df30.to_excel(writer,        sheet_name='30Tmax',            index=False)
    df_mhw.to_excel(writer,      sheet_name='MHW',               index=False)
    df_mhw_max.to_excel(writer,  sheet_name='MHW_MAX',           index=False)

print(f"  [Excel]  {xl_name}  ({os.path.getsize(xl_path)//1024} KB)  <- t-outputs")
print(f"\nHecho. Todo en: {OUTPUT_RUN}")

"""
generate_mpa_dashboard_data.py
==============================
Datos del dashboard MPA·MHW (mpa-dashboard/src/data/) a partir de la SST diaria de
Copernicus de TODO el Mediterráneo:

  1. Descarga 1982–YEAR_END a resolución completa (0.05°) en un memmap int16 (reanudable).
  2. Detecta olas de calor (Hobday et al. 2016, climatología fija CLIM) en cada píxel de mar
     (multiproceso) y guarda los indicadores de verano por píxel y año.
  3. Indicadores por AMP con la SST media de todos los píxeles cuyo centro cae dentro del
     polígono MAPAMED (o el píxel de mar más cercano si no contiene ninguno), más el % de su
     superficie con ola de calor cada verano.
  4. Estadísticas por año del Mediterráneo y de cada ecorregión MEOW (mar y red de AMPs).

    python generate_mpa_dashboard_data.py
"""
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'core'))

# ── Configuración ──────────────────────────────────────────────────────────────
DATASET_ID = 'cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021'
YEAR_START, YEAR_END = 1982, 2025
CLIM = (1982, 2011)
LON_MIN = -6.0                      # el Atlántico queda fuera
SUMMER = ((6, 1), (9, 30))          # 1 junio – 30 septiembre
FILL = -32768
CACHE = r'C:\tmednet-app\cache\med_sst'
GPKG = r'C:\Users\jahan\Downloads\MAPAMED\MAPAMED_2019_edition_version_2\MAPAMED_2019_v2_spatial_data_epsg3035.gpkg'
MEOW = r'C:\tmednet-app\cache\meow_mediterranean.geojson'
DATA_DIR = r'C:\tmednet-app\mpa-dashboard\src\data'
WORKERS = max(1, (os.cpu_count() or 2) - 1)
CAT = {'Moderate': 1, 'Strong': 2, 'Severe': 3, 'Extreme': 4}

SST_FILE = os.path.join(CACHE, f'sst_{YEAR_START}_{YEAR_END}.int16')
COORDS_FILE = os.path.join(CACHE, f'coords_{YEAR_START}_{YEAR_END}.npz')
PROGRESS_FILE = SST_FILE + '.progress'
PIXEL_FILE = os.path.join(CACHE, f'pixel_summer_{YEAR_START}_{YEAR_END}.npz')
MPA_SERIES_FILE = os.path.join(CACHE, f'mpa_mean_series_{YEAR_START}_{YEAR_END}.npz')


# ── 1. Descarga ────────────────────────────────────────────────────────────────
def download():
    import copernicusmarine as cm
    os.makedirs(CACHE, exist_ok=True)
    ds = cm.open_dataset(dataset_id=DATASET_ID, variables=['analysed_sst'])
    v = ds['analysed_sst'].sel(time=slice(f'{YEAR_START}-01-01', f'{YEAR_END}-12-31'),
                               longitude=slice(LON_MIN, None))
    times = v['time'].values.astype('datetime64[D]')
    lats, lons = v['latitude'].values, v['longitude'].values
    shape = (len(times), len(lats), len(lons))
    np.savez(COORDS_FILE, times=times, lats=lats, lons=lons)
    done = int(open(PROGRESS_FILE).read()) if os.path.exists(PROGRESS_FILE) else 0
    if done >= shape[0]:
        print(f'Descarga ya completa: {shape}')
        return
    mm = np.memmap(SST_FILE, dtype='int16', mode='r+' if os.path.exists(SST_FILE) else 'w+', shape=shape)
    step = 92
    t0 = time.time()
    for i in range(done, shape[0], step):
        block = v.isel(time=slice(i, i + step)).values
        if np.nanmean(block) > 100:
            block = block - 273.15
        mm[i:i + block.shape[0]] = np.where(np.isnan(block), FILL, np.round(block * 100)).astype('int16')
        mm.flush()
        with open(PROGRESS_FILE, 'w') as f:
            f.write(str(i + block.shape[0]))
        el = time.time() - t0
        frac = (i + block.shape[0] - done) / (shape[0] - done)
        print(f'  {str(times[i])} … {100 * (i + block.shape[0]) / shape[0]:5.1f}%  ({el / 60:.1f} min, quedan ~{el / frac * (1 - frac) / 60:.1f} min)', flush=True)
    del mm


# ── Indicadores de verano a partir de los eventos de Hobday ──────────────────────
def summer_windows(years):
    import datetime as dt
    return np.array([(dt.date(y, *SUMMER[0]).toordinal(), dt.date(y, *SUMMER[1]).toordinal()) for y in years])


def summer_stats(ev, windows):
    """Para cada verano: nº eventos, días dentro de la ventana, intensidad máx./acum./media y categoría."""
    n = len(windows)
    out = {'events': np.zeros(n, 'uint8'), 'days': np.zeros(n, 'uint8'), 'cat': np.zeros(n, 'uint8'),
           'imax': np.full(n, np.nan, 'float32'), 'icum': np.full(n, np.nan, 'float32'), 'imean': np.full(n, np.nan, 'float32')}
    if not ev['n_events']:
        return out
    st = np.array([d.toordinal() for d in ev['date_start']])
    en = np.array([d.toordinal() for d in ev['date_end']])
    cat = np.array([CAT.get(str(c), 0) for c in ev['category']])
    imax, icum, imean = (np.asarray(ev[k], float) for k in ('intensity_max', 'intensity_cumulative', 'intensity_mean'))
    for k, (w0, w1) in enumerate(windows):
        m = (st <= w1) & (en >= w0)
        if not m.any():
            continue
        out['events'][k] = m.sum()
        out['days'][k] = (np.minimum(en[m], w1) - np.maximum(st[m], w0) + 1).sum()
        out['cat'][k] = cat[m].max()
        out['imax'][k] = imax[m].max()
        out['icum'][k] = icum[m].sum()
        out['imean'][k] = imean[m].mean()
    return out


# ── 2. Detección por píxel (multiproceso, una fila de latitud por tarea) ─────────
_G = {}


def _init(shape, t_ord, windows, summer_idx, mpa_rows):
    import marineHeatWaves
    _G.update(shape=shape, t=t_ord, windows=windows, summer_idx=summer_idx, mpa_rows=mpa_rows, mhw=marineHeatWaves)


def _process_row(y):
    shape, t, windows = _G['shape'], _G['t'], _G['windows']
    mm = np.memmap(SST_FILE, dtype='int16', mode='r', shape=shape)
    raw = np.array(mm[:, y, :])
    del mm
    nx, ny = shape[2], len(windows)
    res = {k: np.zeros((nx, ny), 'uint8') for k in ('cat', 'days')}
    res['imax'] = np.full((nx, ny), np.nan, 'float32')
    res['sst'] = np.full((nx, ny), np.nan, 'float32')
    sea = np.where((raw != FILL).mean(axis=0) > 0.98)[0]
    for x in sea:
        s = raw[:, x].astype('float64')
        s[raw[:, x] == FILL] = np.nan
        s /= 100
        res['sst'][x] = [np.nanmean(s[idx]) for idx in _G['summer_idx']]
        ev, _ = _G['mhw'].detect(t, s, climatologyPeriod=list(CLIM), pctile=90)
        st = summer_stats(ev, windows)
        res['cat'][x], res['days'][x], res['imax'][x] = st['cat'], st['days'], st['imax']
    # sumas diarias de SST de los píxeles de cada AMP en esta fila
    sums = {}
    for mpa, xs in _G['mpa_rows'].get(y, {}).items():
        block = raw[:, xs].astype('float64')
        valid = block != FILL
        sums[mpa] = (np.where(valid, block, 0).sum(axis=1) / 100, valid.sum(axis=1))
    return y, res, sea, sums


# ── 3. Píxeles de cada AMP y ecorregión de cada píxel ────────────────────────────
def mpa_pixels(lats, lons, sea_mask, mpas):
    import geopandas as gpd
    import shapely
    gdf = gpd.read_file(GPKG, layer=0).to_crs(4326)
    gdf['MAPAMED_ID'] = gdf['MAPAMED_ID'].astype(int)
    # algunos polígonos de MAPAMED tienen topología inválida (anillos sueltos) → make_valid antes de unir
    gdf['geometry'] = shapely.make_valid(gdf.geometry.values)
    geoms = gdf.groupby('MAPAMED_ID').geometry.apply(lambda g: shapely.union_all(g.values))
    lat_step, lon_step = float(np.diff(lats).mean()), float(np.diff(lons).mean())
    sea_y, sea_x = np.where(sea_mask)
    tree_pts = np.c_[lats[sea_y], lons[sea_x]]
    out = {}
    for m in mpas:
        mid = int(m['MAPAMED_ID'])
        pix = []
        geom = geoms.get(mid)
        if geom is not None and not geom.is_empty:
            x0, y0, x1, y1 = geom.bounds
            iy = np.where((lats >= y0 - lat_step) & (lats <= y1 + lat_step))[0]
            ix = np.where((lons >= x0 - lon_step) & (lons <= x1 + lon_step))[0]
            if len(iy) and len(ix):
                gy, gx = np.meshgrid(iy, ix, indexing='ij')
                inside = shapely.contains_xy(geom, lons[gx], lats[gy]) & sea_mask[gy, gx]
                pix = list(zip(gy[inside].tolist(), gx[inside].tolist()))
        method = 'polygon'
        if not pix:
            d2 = (tree_pts[:, 0] - m['Lat']) ** 2 + ((tree_pts[:, 1] - m['Lon']) * np.cos(np.radians(m['Lat']))) ** 2
            k = int(np.argmin(d2))
            if np.sqrt(d2[k]) <= 0.15:
                pix, method = [(int(sea_y[k]), int(sea_x[k]))], 'nearest'
            else:
                method = 'none'
        out[mid] = {'pixels': pix, 'method': method}
    return out


def ecoregion_grid(lats, lons, sea_mask):
    import geopandas as gpd
    import shapely
    eco = gpd.read_file(MEOW)
    names = eco['ecoregion'].tolist()
    grid = np.full(sea_mask.shape, -1, 'int8')
    sy, sx = np.where(sea_mask)
    px, py = lons[sx], lats[sy]
    for i, g in enumerate(eco.geometry):
        grid[sy[shapely.contains_xy(g, px, py)], sx[shapely.contains_xy(g, px, py)]] = i
    # píxeles de costa fuera de los polígonos (contornos MEOW poco detallados) → ecorregión más cercana
    miss = np.where(grid[sy, sx] < 0)[0]
    if len(miss):
        pts = shapely.points(px[miss], py[miss])
        dist = np.vstack([shapely.distance(g, pts) for g in eco.geometry])
        grid[sy[miss], sx[miss]] = dist.argmin(axis=0)
    return grid, names


# ── 4. Principal ─────────────────────────────────────────────────────────────────
def main():
    from scipy import stats
    import marineHeatWaves as mhw

    download()
    c = np.load(COORDS_FILE)
    times, lats, lons = c['times'], c['lats'], c['lons']
    shape = (len(times), len(lats), len(lons))
    years = list(range(YEAR_START, YEAR_END + 1))
    t_ord = np.array([int(d) for d in (times - np.datetime64('0001-01-01')).astype(int)]) + 1
    windows = summer_windows(years)
    summer_idx = [np.where((t_ord >= w0) & (t_ord <= w1))[0] for w0, w1 in windows]

    mm = np.memmap(SST_FILE, dtype='int16', mode='r', shape=shape)
    sea_mask = (np.array(mm[0]) != FILL) & (np.array(mm[-1]) != FILL)
    del mm
    print(f'Malla {shape[1]}×{shape[2]}, píxeles de mar: {sea_mask.sum():,}')

    with open(os.path.join(DATA_DIR, 'mpas.json'), encoding='utf-8') as f:
        mpas = json.load(f)
    pix = mpa_pixels(lats, lons, sea_mask, mpas)
    n_poly = sum(1 for p in pix.values() if p['method'] == 'polygon')
    n_near = sum(1 for p in pix.values() if p['method'] == 'nearest')
    print(f'AMPs: {n_poly} con píxeles dentro del polígono, {n_near} con el más cercano, {len(pix) - n_poly - n_near} sin datos')
    mpa_rows = {}
    for mid, p in pix.items():
        for yy, xx in p['pixels']:
            mpa_rows.setdefault(yy, {}).setdefault(mid, []).append(xx)

    if os.path.exists(PIXEL_FILE) and os.path.exists(MPA_SERIES_FILE):
        print('Detección por píxel ya calculada (cache)')
        px = dict(np.load(PIXEL_FILE))
        ms = np.load(MPA_SERIES_FILE)
        mpa_sum = dict(zip(ms['ids'].tolist(), ms['sums']))
        mpa_cnt = dict(zip(ms['ids'].tolist(), ms['counts']))
    else:
        ny = len(years)
        px = {k: np.zeros((shape[1], shape[2], ny), 'uint8') for k in ('cat', 'days')}
        px['imax'] = np.full((shape[1], shape[2], ny), np.nan, 'float32')
        px['sst'] = np.full((shape[1], shape[2], ny), np.nan, 'float32')
        mpa_sum, mpa_cnt = {}, {}
        t0 = time.time()
        with mp.Pool(WORKERS, initializer=_init, initargs=(shape, t_ord, windows, summer_idx, mpa_rows)) as pool:
            for k, (y, res, _sea, sums) in enumerate(pool.imap_unordered(_process_row, range(shape[1]))):
                for key in px:
                    px[key][y] = res[key]
                for mid, (s, n) in sums.items():
                    mpa_sum[mid] = mpa_sum.get(mid, 0) + s
                    mpa_cnt[mid] = mpa_cnt.get(mid, 0) + n
                if (k + 1) % 10 == 0:
                    el = time.time() - t0
                    print(f'  filas {k + 1}/{shape[1]}  ({el / 60:.1f} min, quedan ~{el / (k + 1) * (shape[1] - k - 1) / 60:.1f} min)', flush=True)
        np.savez_compressed(PIXEL_FILE, **px)
        ids = sorted(mpa_sum)
        np.savez_compressed(MPA_SERIES_FILE, ids=np.array(ids), sums=np.array([mpa_sum[i] for i in ids]),
                            counts=np.array([mpa_cnt[i] for i in ids]))

    # ── Indicadores por AMP (SST media de sus píxeles) ──
    eco_grid, eco_names = ecoregion_grid(lats, lons, sea_mask)
    summaries, rows = [], []
    for m in mpas:
        mid = int(m['MAPAMED_ID'])
        p = pix[mid]
        rec = {k: m.get(k) for k in ('MAPAMED_ID', 'NAME', 'Country', 'DESIG_ENG', 'DESIG_TYPE', 'SITE_TYPE',
                                     'IUCN_CAT', 'GIS_M_AREA', 'GIS_M_PCT', 'STATUS_YR', 'Lat', 'Lon')}
        rec['N_pixels'] = len(p['pixels'])
        rec['Pixel_method'] = p['method']
        if p['pixels']:
            eco_ids = [eco_grid[yy, xx] for yy, xx in p['pixels']]
            rec['Ecoregion'] = eco_names[max(set(eco_ids), key=eco_ids.count)]
        else:
            rec['Ecoregion'] = None
        if mid not in mpa_sum:
            rec.update(Years_with_data=0, Years_with_MHW=0, Pct_MHW=None, Max_intensity_ever=None,
                       Max_category_ever=None, Warming_trend_per_decade=None, Trend_R2=None, Trend_p=None, SST_available=False)
            summaries.append(rec)
            continue
        series = np.where(mpa_cnt[mid] > 0, mpa_sum[mid] / np.maximum(mpa_cnt[mid], 1), np.nan)
        ev, _ = mhw.detect(t_ord, series, climatologyPeriod=list(CLIM), pctile=90)
        st = summer_stats(ev, windows)
        sst_y = np.array([np.nanmean(series[idx]) for idx in summer_idx])
        pys, pxs = np.array(p['pixels']).T
        area_pct = (px['days'][pys, pxs] > 0).mean(axis=0) * 100
        slope, _, r, pval, _ = stats.linregress(years, sst_y)
        n_mhw = int((st['events'] > 0).sum())
        rec.update(
            Years_with_data=len(years), Year_min=YEAR_START, Year_max=YEAR_END, Years_with_MHW=n_mhw,
            Pct_MHW=round(100 * n_mhw / len(years)),
            Max_intensity_ever=round(float(np.nanmax(st['imax'])), 2) if n_mhw else None,
            Max_category_ever=int(st['cat'].max()) if n_mhw else None,
            Warming_trend_per_decade=round(slope * 10, 3), Trend_R2=round(r ** 2, 3), Trend_p=round(pval, 4),
            SST_available=True)
        summaries.append(rec)
        for k, y in enumerate(years):
            rows.append({
                'id': mid, 'Year': y, 'SST_summer_mean': round(float(sst_y[k]), 3),
                'N_events': int(st['events'][k]), 'Total_days': int(st['days'][k]),
                'Max_intensity': None if np.isnan(st['imax'][k]) else round(float(st['imax'][k]), 2),
                'Cum_intensity': None if np.isnan(st['icum'][k]) else round(float(st['icum'][k]), 2),
                'Mean_intensity': None if np.isnan(st['imean'][k]) else round(float(st['imean'][k]), 2),
                'Max_category': int(st['cat'][k]), 'Area_pct': round(float(area_pct[k]), 1),
            })

    # ── Estadísticas por región (mar y red de AMPs, ponderadas por área) ──
    weight = np.cos(np.radians(lats))[:, None] * np.ones(len(lons))[None, :]
    in_mpa = np.zeros(sea_mask.shape, bool)
    for p in pix.values():
        for yy, xx in p['pixels']:
            in_mpa[yy, xx] = True
    regions = ['Mediterranean'] + eco_names
    region_mask = {'Mediterranean': sea_mask & (eco_grid >= 0)}
    for i, nme in enumerate(eco_names):
        region_mask[nme] = sea_mask & (eco_grid == i)

    def area_stats(mask):
        w = weight[mask]
        cat, days, sst = px['cat'][mask], px['days'][mask], px['sst'][mask]
        tot = w.sum()
        return {
            'pct_mhw': [round(float((w * (days[:, k] > 0)).sum() / tot * 100), 1) for k in range(len(years))],
            'pct_cat': [[round(float((w * (cat[:, k] == c)).sum() / tot * 100), 1) for c in (1, 2, 3, 4)] for k in range(len(years))],
            'mean_days': [round(float((w * days[:, k]).sum() / tot), 1) for k in range(len(years))],
            'sst': [round(float(np.nansum(w * sst[:, k]) / tot), 3) for k in range(len(years))],
            'pixels': int(mask.sum()),
        }

    by_id = {r['MAPAMED_ID']: r for r in summaries}
    region_out = {'years': years, 'regions': {}}
    for nme in regions:
        msk = region_mask[nme]
        mpa_ids = [int(r['MAPAMED_ID']) for r in summaries if r['SST_available'] and (nme == 'Mediterranean' or r['Ecoregion'] == nme)]
        mrows = [r for r in rows if r['id'] in set(mpa_ids)]
        region_out['regions'][nme] = {
            'sea': area_stats(msk),
            'mpa_area': area_stats(msk & in_mpa) if (msk & in_mpa).any() else None,
            'mpas': {
                'n': len(mpa_ids),
                'with_mhw': [sum(1 for r in mrows if r['Year'] == y and r['N_events'] > 0) for y in years],
                'by_cat': [[sum(1 for r in mrows if r['Year'] == y and r['Max_category'] == c) for c in (1, 2, 3, 4)] for y in years],
            },
        }
    region_out['meta'] = {'clim': list(CLIM), 'summer': 'Jun 1 – Sep 30', 'dataset': DATASET_ID,
                          'mpa_pixels_polygon': n_poly, 'mpa_pixels_nearest': n_near}

    with open(os.path.join(DATA_DIR, 'mpas.json'), 'w', encoding='utf-8') as f:
        json.dump(summaries, f, ensure_ascii=False, indent=1)
    # formato compacto (columnas + filas): ~3× más ligero que una lista de objetos
    cols = list(rows[0])
    with open(os.path.join(DATA_DIR, 'mpa_years.json'), 'w', encoding='utf-8') as f:
        json.dump({'columns': cols, 'rows': [[r[c] for c in cols] for r in rows]}, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA_DIR, 'region_years.json'), 'w', encoding='utf-8') as f:
        json.dump(region_out, f, ensure_ascii=False, separators=(',', ':'))
    print('Escritos mpas.json, mpa_years.json y region_years.json')
    med = region_out['regions']['Mediterranean']
    print('Mediterráneo % superficie con OCM (últimos 5 años):', med['sea']['pct_mhw'][-5:])
    print('AMPs con OCM (últimos 5 años):', med['mpas']['with_mhw'][-5:], 'de', med['mpas']['n'])


if __name__ == '__main__':
    main()

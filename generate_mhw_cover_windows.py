"""
generate_mhw_cover_windows.py
=============================
% de superficie con ola de calor por categoría para otras ventanas además del verano del dashboard
(año entero, junio–noviembre como en los métodos de Garrabou et al. 2022), para plot_mhw_cover.py.

Repite la detección de Hobday en todos los píxeles de mar (misma malla, climatología y criterio que
generate_mpa_dashboard_data.py) y guarda la categoría máxima de cada mes por píxel; cualquier ventana de
meses enteros sale de ahí sin recalcular. Comprueba que la ventana jun–sep reproduce region_years.json.

    python generate_mhw_cover_windows.py      # ~50 min la primera vez (cache), segundos después
"""
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_mpa_dashboard_data import (CACHE, CAT, CLIM, COORDS_FILE, DATA_DIR, FILL, SST_FILE, WORKERS,
                                         YEAR_END, YEAR_START, ecoregion_grid)

MONTHLY_FILE = os.path.join(CACHE, f'pixel_monthly_cat_{YEAR_START}_{YEAR_END}.npz')
OUT_FILE = os.path.join(CACHE, f'cover_windows_{YEAR_START}_{YEAR_END}.json')
WINDOWS = {'jun-sep': range(6, 10), 'jun-nov': range(6, 12), 'annual': range(1, 13)}
_G = {}


def _init(shape, t_ord):
    import marineHeatWaves
    _G.update(shape=shape, t=t_ord, mhw=marineHeatWaves)


def _row(y):
    """Categoría máxima por mes (eventos que tocan el mes) de cada píxel de mar de la fila y."""
    shape = _G['shape']
    mm = np.memmap(SST_FILE, dtype='int16', mode='r', shape=shape)
    raw = np.array(mm[:, y, :])
    del mm
    n_months = (YEAR_END - YEAR_START + 1) * 12
    out = np.zeros((shape[2], n_months), 'uint8')
    for x in np.where((raw != FILL).mean(axis=0) > 0.98)[0]:
        s = raw[:, x].astype('float64')
        s[raw[:, x] == FILL] = np.nan
        s /= 100
        ev, _ = _G['mhw'].detect(_G['t'], s, climatologyPeriod=list(CLIM), pctile=90)
        for d0, d1, c in zip(ev['date_start'], ev['date_end'], ev['category']):
            m0 = (d0.year - YEAR_START) * 12 + d0.month - 1
            m1 = (d1.year - YEAR_START) * 12 + d1.month - 1
            out[x, m0:m1 + 1] = np.maximum(out[x, m0:m1 + 1], CAT.get(str(c), 0))
    return y, out


def monthly_cat(shape, t_ord):
    if os.path.exists(MONTHLY_FILE):
        print('Categoría mensual por píxel ya calculada (cache)')
        return np.load(MONTHLY_FILE)['cat']
    cat = np.zeros((shape[1], shape[2], (YEAR_END - YEAR_START + 1) * 12), 'uint8')
    t0 = time.time()
    with mp.Pool(WORKERS, initializer=_init, initargs=(shape, t_ord)) as pool:
        for k, (y, out) in enumerate(pool.imap_unordered(_row, range(shape[1]))):
            cat[y] = out
            if (k + 1) % 10 == 0:
                el = time.time() - t0
                print(f'  filas {k + 1}/{shape[1]}  ({el / 60:.1f} min, quedan ~{el / (k + 1) * (shape[1] - k - 1) / 60:.1f} min)', flush=True)
    np.savez_compressed(MONTHLY_FILE, cat=cat)
    return cat


def main():
    c = np.load(COORDS_FILE)
    times, lats, lons = c['times'], c['lats'], c['lons']
    shape = (len(times), len(lats), len(lons))
    years = list(range(YEAR_START, YEAR_END + 1))
    t_ord = np.array([int(d) for d in (times - np.datetime64('0001-01-01')).astype(int)]) + 1
    mm = np.memmap(SST_FILE, dtype='int16', mode='r', shape=shape)
    sea_mask = (np.array(mm[0]) != FILL) & (np.array(mm[-1]) != FILL)
    del mm

    cat_m = monthly_cat(shape, t_ord).reshape(shape[1], shape[2], len(years), 12)
    eco_grid, eco_names = ecoregion_grid(lats, lons, sea_mask)
    weight = np.cos(np.radians(lats))[:, None] * np.ones(len(lons))[None, :]
    masks = {'Mediterranean': sea_mask & (eco_grid >= 0)}
    masks.update({n: sea_mask & (eco_grid == i) for i, n in enumerate(eco_names)})

    out = {'years': years, 'clim': list(CLIM), 'windows': {k: [min(v), max(v)] for k, v in WINDOWS.items()}, 'regions': {}}
    for name, msk in masks.items():
        w = weight[msk]
        out['regions'][name] = {}
        for wn, months in WINDOWS.items():
            cw = cat_m[msk][:, :, [m - 1 for m in months]].max(axis=2)       # [píxel, año]
            out['regions'][name][wn] = [[round(float((w * (cw[:, k] == cc)).sum() / w.sum() * 100), 1) for cc in (1, 2, 3, 4)]
                                        for k in range(len(years))]
    with open(OUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))

    # comprobación: jun–sep debe ser lo mismo que el dashboard
    with open(os.path.join(DATA_DIR, 'region_years.json'), encoding='utf-8') as f:
        ref = json.load(f)
    worst = max(abs(a - b) for r in masks
                for ra, rb in zip(out['regions'][r]['jun-sep'], ref['regions'][r]['sea']['pct_cat']) for a, b in zip(ra, rb))
    print(f'Comprobación jun-sep vs region_years.json: diferencia máxima {worst:.1f} puntos')
    med = out['regions']['Mediterranean']
    for wn in WINDOWS:
        sp = [round(sum(r[1:]), 1) for r in med[wn]]
        print(f'  Strong+ {wn:8s}: ' + ' '.join(f'{y}:{v:.0f}' for y, v in zip(years, sp)))
    print(f'-> {OUT_FILE}')


if __name__ == '__main__':
    main()

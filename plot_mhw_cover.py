"""
plot_mhw_cover.py
=================
Figura para presentaciones: % de la superficie del Mediterráneo afectada cada verano por olas de calor
de categoría Strong o superior (II+), con la barra dividida por la categoría más alta alcanzada en cada
píxel (como la Fig. 1d de Garrabou et al. 2022, sin el océano global). Se generan dos versiones: sin y con
las medias quinquenales (barras negras, bloques que acaban en 1985, 1990 … 2025; el primero es 1982–1985),
y cada una en dos estilos: el del dashboard y el del artículo (barras contiguas, marco completo, colores
de heatwaveR).

Por defecto lee los mismos datos que el dashboard (mpa-dashboard/src/data/region_years.json, generados
por generate_mpa_dashboard_data.py: SST Copernicus MED L4 REP, Hobday et al. 2016, climatología 1982–2011,
verano 1 junio – 30 septiembre). Con --window annual / jun-nov usa los de generate_mhw_cover_windows.py
(mismo método, otra ventana) y guarda en una subcarpeta.

    python plot_mhw_cover.py                          # Mediterráneo entero, verano
    python plot_mhw_cover.py "Western Mediterranean"  # una ecorregión MEOW
    python plot_mhw_cover.py --window annual          # año entero (pie de la Fig. 1d del artículo)
    python plot_mhw_cover.py --window jun-nov         # junio–noviembre (métodos del artículo)
"""
import argparse
import json
import os
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

DATA = r'C:\tmednet-app\mpa-dashboard\src\data\region_years.json'
WINDOWS_DATA = r'C:\tmednet-app\cache\med_sst\cover_windows_1982_2025.json'
OUT_DIR = os.path.join(os.path.expanduser('~'), 'Desktop', 'MHW cover Mediterrani')
# ventana: (etiqueta en el nombre del fichero, subcarpeta)
WINDOW_OUT = {'jun-sep': ('', ''), 'jun-nov': ('_Jun-Nov', 'Jun-Nov'), 'annual': ('_annual', 'Annual (Jan-Dec)')}
CAT_NAMES = {2: 'Strong', 3: 'Severe', 4: 'Extreme'}
STYLES = {
    # mismos colores que el dashboard (lib/mpa.js → CAT_COLOR)
    '': {'colors': {2: '#e8934a', 3: '#d94f3d', 4: '#8b0000'}, 'width': 0.9, 'grid': True, 'box': False},
    # estilo de la Fig. 1d: colores por defecto de heatwaveR (R), barras contiguas, marco completo
    '_paper_style': {'colors': {2: '#ff6900', 3: '#9e0000', 4: '#2d0000'}, 'width': 1.0, 'grid': False, 'box': True},
}


def five_year_blocks(years):
    """Bloques que acaban en múltiplos de 5 (…–1985, 1986–1990 … 2021–2025)."""
    ends = list(range(int(np.ceil(years[0] / 5) * 5), years[-1] + 1, 5))
    if ends[-1] < years[-1]:
        ends.append(years[-1])
    starts = [years[0]] + [e + 1 for e in ends[:-1]]
    return list(zip(starts, ends))


def draw(years, pct, style, blocks=None):
    st = STYLES[style]
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 15})
    fig, ax = plt.subplots(figsize=(10, 5.2))
    bottom = np.zeros(len(years))
    for c in (2, 3, 4):
        col = st['colors'][c]
        # barras contiguas: el borde del mismo color tapa las rendijas del antialiasing
        # (solo barras con altura > 0, si no el borde dibuja una raya encima de la barra de abajo)
        m = pct[:, c - 1] > 0
        ax.bar(years[m], pct[m, c - 1], width=st['width'], bottom=bottom[m], color=col,
               edgecolor=col if st['width'] == 1.0 else 'none', linewidth=0.5, zorder=2)
        bottom += pct[:, c - 1]
    handles = [Patch(color=st['colors'][c], label=CAT_NAMES[c]) for c in (4, 3, 2)]
    if blocks:
        half = 0.5 if st['box'] else 0.45
        for (a, b), m in blocks:
            ax.hlines(m, a - half, b + half, color='black', linewidth=4, zorder=3)
        handles.append(Line2D([], [], color='black', linewidth=4, label='5-year mean'))

    pad = 0.5 if st['box'] else 0.7
    ax.set_xlim(years[0] - pad, years[-1] + pad)
    ax.set_xticks(range(1985, years[-1] + 1, 5))
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xlabel('Year', fontweight='bold')
    ax.set_ylabel('Cover (%)', fontweight='bold')
    if st['grid']:
        ax.grid(axis='y', color='#dde3e7', linewidth=0.8, zorder=0)
    if st['box']:
        for s in ax.spines.values():
            s.set_linewidth(1.2)
    else:
        for s in ('top', 'right'):
            ax.spines[s].set_visible(False)
    ax.tick_params(length=4, width=1.2 if st['box'] else 0.8)
    ax.legend(handles=handles, loc='upper left', frameon=False, fontsize=13,
              title='MHW category', title_fontsize=13, alignment='left')
    fig.tight_layout()
    return fig


def save(fig, path):
    # en el Escritorio Windows bloquea a veces un momento el fichero recién sobrescrito (Errno 22)
    for i in range(5):
        try:
            return fig.savefig(path, dpi=300)
        except OSError:
            if i == 4:
                raise
            time.sleep(1)


def main(region='Mediterranean', window='jun-sep'):
    if window == 'jun-sep':
        with open(DATA, encoding='utf-8') as f:
            d = json.load(f)
        pct = d['regions'][region]['sea']['pct_cat']
    else:
        with open(WINDOWS_DATA, encoding='utf-8') as f:
            d = json.load(f)
        pct = d['regions'][region][window]
    years = np.array(d['years'])
    pct = np.array(pct)   # [año, categoría 1..4]
    tot = pct[:, 1:].sum(axis=1)
    blocks = [((a, b), float(tot[(years >= a) & (years <= b)].mean())) for a, b in five_year_blocks(years)]

    wtag, sub = WINDOW_OUT[window]
    out_dir = os.path.join(OUT_DIR, sub)
    os.makedirs(out_dir, exist_ok=True)
    tag = 'Mediterranean' if region == 'Mediterranean' else region.replace(' ', '_')
    base = os.path.join(out_dir, f'MHW_cover_StrongPlus_{tag}_{years[0]}-{years[-1]}{wtag}')
    for style in STYLES:
        for suffix, blk in (('', None), ('_5yr_means', blocks)):
            fig = draw(years, pct, style, blk)
            save(fig, base + style + suffix + '.png')
            save(fig, base + style + suffix + '.svg')
            plt.close(fig)
            print(f'-> {os.path.basename(base + style + suffix)}.png / .svg')

    print(f'{region}: % superficie con OCM Strong+ ({window})')
    print('  ' + '  '.join(f'{y}:{v:.0f}' for y, v in zip(years, tot)))
    print('  medias quinquenales: ' + '  '.join(f'{a}-{b}: {m:.1f}%' for (a, b), m in blocks))
    print(f'  carpeta: {out_dir}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('region', nargs='?', default='Mediterranean')
    ap.add_argument('--window', choices=list(WINDOW_OUT), default='jun-sep')
    a = ap.parse_args()
    main(a.region, a.window)

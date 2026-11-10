"""
PDF (català) de l'informe anual a partir del JSON de generate_annual_report.py.
HTML + Chromium (Playwright) en A4 apaïsat; gràfiques amb matplotlib (SVG).
Mateix disseny que la pàgina web: Poppins, icones Material i colors T-MEDNet.
"""
import base64
import html
import io
import math
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import requests  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
FONT_DIR = os.path.join(CACHE_DIR, 'fonts')
TILE_DIR = os.path.join(CACHE_DIR, 'tiles')
FONT_URL = 'https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-{}.ttf'
FONT_WEIGHTS = {'Regular': 400, 'Medium': 500, 'SemiBold': 600, 'Bold': 700}
TILE_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/{}/MapServer/tile/{}/{}/{}'
MAP_ATTRIBUTION = 'Mapa: Esri, GEBCO, NOAA, National Geographic, Garmin, HERE, Geonames.org i altres col·laboradors'

# ── Tokens (els mateixos que client/src/components/annualReport/reportStyle.ts) ─
INK, TEXT, MUTED, RULE, TINT = '#343434', '#444444', '#746F81', '#dde5e4', '#f0f7f7'
ACCENT, WARM, COOL, CLIMATOLOGY, BAND = '#ec5400', '#c0392b', '#2364aa', '#5f6b6a', '#d9dedd'
DEPTH_COLORS = {1: '#9e1a14', 5: '#d4261d', 10: '#ec6a48', 15: '#f2982f', 20: '#d1aa2c',
                25: '#6fb6d2', 30: '#4a95c4', 35: '#3576b3', 40: '#24508f'}
THRESHOLD_COLORS = ['#fdd49e', '#fdbb84', '#fc8d59', '#ef6548', '#d7301f', '#990000']
MHW_COLORS = {'Moderate': '#f6c453', 'Strong': '#f07c22', 'Severe': '#b8231c', 'Extreme': '#4a0c0a'}

MONTHS = ['gen.', 'febr.', 'març', 'abr.', 'maig', 'juny', 'jul.', 'ag.', 'set.', 'oct.', 'nov.', 'des.']
CATEGORY = {'Moderate': 'moderada', 'Strong': 'forta', 'Severe': 'severa', 'Extreme': 'extrema'}

# Icones Material (Apache 2.0), les mateixes que la web
ICONS = {
    'records': 'M2 20h20v-4H2zm2-3h2v2H4zM2 4v4h20V4zm4 3H4V5h2zm-4 7h20v-4H2zm2-3h2v2H4z',
    'maxTemp': 'M15 13V5c0-1.66-1.34-3-3-3S9 3.34 9 5v8c-1.21.91-2 2.37-2 4 0 2.76 2.24 5 5 5s5-2.24 5-5c0-1.63-.79-3.09-2-4m-4-2V5c0-.55.45-1 1-1s1 .45 1 1v1h-1v1h1v2h-1v1h1v1z',
    'minTemp': 'M22 11h-4.17l3.24-3.24-1.41-1.42L15 11h-2V9l4.66-4.66-1.42-1.41L13 6.17V2h-2v4.17L7.76 2.93 6.34 4.34 11 9v2H9L4.34 6.34 2.93 7.76 6.17 11H2v2h4.17l-3.24 3.24 1.41 1.42L9 13h2v2l-4.66 4.66 1.42 1.41L11 17.83V22h2v-4.17l3.24 3.24 1.42-1.41L13 15v-2h2l4.66 4.66 1.41-1.42L17.83 13H22z',
    'summerMaxMean': 'm6.76 4.84-1.8-1.79-1.41 1.41 1.79 1.79zM4 10.5H1v2h3zm9-9.95h-2V3.5h2zm7.45 3.91-1.41-1.41-1.79 1.79 1.41 1.41zm-3.21 13.7 1.79 1.8 1.41-1.41-1.8-1.79zM20 10.5v2h3v-2zm-8-5c-3.31 0-6 2.69-6 6s2.69 6 6 6 6-2.69 6-6-2.69-6-6-6m-1 16.95h2V19.5h-2zm-7.45-3.91 1.41 1.41 1.79-1.8-1.41-1.41z',
    'top30Mean': 'm12 12.9-2.13 2.09c-.56.56-.87 1.29-.87 2.07C9 18.68 10.35 20 12 20s3-1.32 3-2.94c0-.78-.31-1.52-.87-2.07zM16 6l-.44.55C14.38 8.02 12 7.19 12 5.3V2S4 6 4 13c0 2.92 1.56 5.47 3.89 6.86-.56-.79-.89-1.76-.89-2.8 0-1.32.52-2.56 1.47-3.5L12 10.1l3.53 3.47c.95.93 1.47 2.17 1.47 3.5 0 1.02-.31 1.96-.85 2.75 1.89-1.15 3.29-3.06 3.71-5.3.66-3.55-1.07-6.9-3.86-8.52',
    'mhwMaxIntensity': 'M17 16.99c-1.35 0-2.2.42-2.95.8-.65.33-1.18.6-2.05.6-.9 0-1.4-.25-2.05-.6-.75-.38-1.57-.8-2.95-.8s-2.2.42-2.95.8c-.65.33-1.17.6-2.05.6v1.95c1.35 0 2.2-.42 2.95-.8.65-.33 1.17-.6 2.05-.6s1.4.25 2.05.6c.75.38 1.57.8 2.95.8s2.2-.42 2.95-.8c.65-.33 1.18-.6 2.05-.6.9 0 1.4.25 2.05.6.75.38 1.58.8 2.95.8v-1.95c-.9 0-1.4-.25-2.05-.6-.75-.38-1.6-.8-2.95-.8m0-4.45c-1.35 0-2.2.43-2.95.8-.65.32-1.18.6-2.05.6-.9 0-1.4-.25-2.05-.6-.75-.38-1.57-.8-2.95-.8s-2.2.43-2.95.8c-.65.32-1.17.6-2.05.6v1.95c1.35 0 2.2-.43 2.95-.8.65-.35 1.15-.6 2.05-.6s1.4.25 2.05.6c.75.38 1.57.8 2.95.8s2.2-.43 2.95-.8c.65-.35 1.15-.6 2.05-.6s1.4.25 2.05.6c.75.38 1.58.8 2.95.8v-1.95c-.9 0-1.4-.25-2.05-.6-.75-.38-1.6-.8-2.95-.8m2.95-8.08c-.75-.38-1.58-.8-2.95-.8s-2.2.42-2.95.8c-.65.32-1.18.6-2.05.6-.9 0-1.4-.25-2.05-.6-.75-.37-1.57-.8-2.95-.8s-2.2.42-2.95.8c-.65.33-1.17.6-2.05.6v1.93c1.35 0 2.2-.43 2.95-.8.65-.33 1.17-.6 2.05-.6s1.4.25 2.05.6c.75.38 1.57.8 2.95.8s2.2-.43 2.95-.8c.65-.32 1.18-.6 2.05-.6.9 0 1.4.25 2.05.6.75.38 1.58.8 2.95.8V5.04c-.9 0-1.4-.25-2.05-.58M17 8.09c-1.35 0-2.2.43-2.95.8-.65.35-1.15.6-2.05.6s-1.4-.25-2.05-.6c-.75-.38-1.57-.8-2.95-.8s-2.2.43-2.95.8c-.65.35-1.15.6-2.05.6v1.95c1.35 0 2.2-.43 2.95-.8.65-.32 1.18-.6 2.05-.6s1.4.25 2.05.6c.75.38 1.57.8 2.95.8s2.2-.43 2.95-.8c.65-.32 1.18-.6 2.05-.6.9 0 1.4.25 2.05.6.75.38 1.58.8 2.95.8V9.49c-.9 0-1.4-.25-2.05-.6-.75-.38-1.6-.8-2.95-.8',
    'mhwMaxDuration': 'm18 22-.01-6L14 12l3.99-4.01L18 2H6v6l4 4-4 3.99V22zM8 7.5V4h8v3.5l-4 4z',
    'mhwDaysJJASO': 'M19 4h-1V2h-2v2H8V2H6v2H5c-1.11 0-1.99.9-1.99 2L3 20c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2m0 16H5V10h14zM9 14H7v-2h2zm4 0h-2v-2h2zm4 0h-2v-2h2zm-8 4H7v-2h2zm4 0h-2v-2h2zm4 0h-2v-2h2z',
}

# (clau, unitat, tipus, etiqueta, etiqueta curta, definició)
INDICATORS = [
    ('maxTemp', 'c', 'max', 'Temperatura màxima', 'Temp. màxima',
     "Temperatura horària més alta registrada durant l'any a qualsevol profunditat."),
    ('minTemp', 'c', 'min', 'Temperatura mínima', 'Temp. mínima',
     "Temperatura horària més baixa registrada durant l'any a qualsevol profunditat. El rècord és el valor més baix "
     "dels anys anteriors; el vermell indica un mínim més suau (més càlid) que la mitjana."),
    ('summerMaxMean', 'c', 'max', "Promig de la temperatura màxima d'estiu", 'Promig màx. estiu',
     "Per a cada profunditat amb dades com a mínim el 80 % de juliol–setembre es pren la temperatura horària més alta "
     "de l'estiu; l'indicador és la mitjana d'aquests màxims entre profunditats. Els anys anteriors es comparen amb les "
     "mateixes profunditats (almenys el 75 % disponibles)."),
    ('top30Mean', 'c', 'max', 'Promig de les 30 temperatures màximes', 'Promig 30 màximes',
     "Mitjana de les 30 temperatures mitjanes diàries més altes de l'any, considerant conjuntament les mitjanes diàries "
     "de totes les profunditats."),
    ('mhwMaxIntensity', 'c', 'max', "Intensitat màxima d'onada de calor", 'Intensitat màx. OCM',
     "Diferència més gran entre la temperatura i la climatologia estacional assolida durant una onada de calor marina "
     "(OCM) de l'any, a qualsevol profunditat."),
    ('mhwMaxDuration', 'd', 'max', "Màxima durada d'onada de calor", 'Durada màx. OCM',
     "Durada de l'onada de calor marina més llarga iniciada durant l'any, a qualsevol profunditat."),
    ('mhwDaysJJASO', 'd', 'max', "Total de dies d'onada de calor (juny–octubre)", 'Dies OCM (jun–oct)',
     "Nombre de dies entre l'1 de juny i el 31 d'octubre amb una onada de calor marina activa en una o més profunditats."),
]
GLANCE = ['maxTemp', 'summerMaxMean', 'top30Mean', 'mhwDaysJJASO', 'mhwMaxDuration']

CHART_W_MM, CHART_H_MM = 112, 47
CHART_ADJUST = dict(left=0.085, right=0.985, top=0.95, bottom=0.12)


# ── Format ────────────────────────────────────────────────────────────────────
def num(v, decimals=2):
    return f'{v:,.{decimals}f}'.replace(',', '\x00').replace('.', ',').replace('\x00', '.')


def fmt_value(v, unit):
    if unit == 'c':
        return f'{num(v)} °C'
    n = int(round(v))
    return f"{n} {'dia' if n == 1 else 'dies'}"


def fmt_delta(ind, unit):
    if ind.get('value') is None or ind.get('mean') is None:
        return None
    d = ind['value'] - ind['mean']
    sign = '+' if d > 0 else '−' if d < 0 else '±'
    return f'{sign}{num(abs(d))} °C' if unit == 'c' else f'{sign}{int(round(abs(d)))} d'


def fmt_date(iso):
    y, m, d = (int(p) for p in iso.split('-'))
    return f'{d} {MONTHS[m - 1]}'


MONTHS_LONG = ['de gener', 'de febrer', 'de març', "d'abril", 'de maig', 'de juny', 'de juliol', "d'agost",
               'de setembre', "d'octubre", 'de novembre', 'de desembre']


def long_date(iso):
    y, m, d = (int(p) for p in iso.split('-'))
    return f'{d} {MONTHS_LONG[m - 1]} de {y}'


def window_end(site):
    """Data final de la finestra de comparació ('25 set.') o None si l'any és complet."""
    if not site.get('partial'):
        return None
    m, d = (int(p) for p in site['comparisonWindow']['end'].split('-'))
    return f'{d} {MONTHS[m - 1]}'


def indicator_label(key, label, site):
    end = window_end(site)
    if end and key == 'mhwDaysJJASO':
        return f"Total de dies d'onada de calor (1 juny – {end})"
    return label


def _qc_spans(episodes):
    """Agrupa dies consecutius amb les mateixes profunditats: [('28/05–03/06/2022', [10]), ...]."""
    import datetime as dt
    spans = []
    for e in episodes:
        day = dt.date.fromisoformat(e['date'])
        if spans and spans[-1][2] == e['depths'] and (day - spans[-1][1]).days == 1:
            spans[-1][1] = day
        else:
            spans.append([day, day, e['depths']])
    return [(f'{a:%d/%m/%Y}' if a == b else f'{a:%d/%m}–{b:%d/%m/%Y}', depths) for a, b, depths in spans]


def state_color(ind):
    return {'above': WARM, 'below': COOL}.get(ind.get('vsMean'), INK)


def esc(s):
    return html.escape(str(s))


def icon_svg(key, color=MUTED, size='5mm'):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" aria-hidden="true">'
            f'<path d="{ICONS[key]}" fill="{color}"/></svg>')


# ── Fonts ─────────────────────────────────────────────────────────────────────
def ensure_fonts():
    os.makedirs(FONT_DIR, exist_ok=True)
    faces = []
    for name, weight in FONT_WEIGHTS.items():
        path = os.path.join(FONT_DIR, f'Poppins-{name}.ttf')
        if not os.path.exists(path):
            r = requests.get(FONT_URL.format(name), timeout=60)
            r.raise_for_status()
            with open(path, 'wb') as f:
                f.write(r.content)
        font_manager.fontManager.addfont(path)
        with open(path, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode()
        faces.append(f"@font-face{{font-family:'Poppins';font-weight:{weight};"
                     f"src:url(data:font/ttf;base64,{b64}) format('truetype');}}")
    plt.rcParams.update({
        'font.family': 'Poppins', 'font.size': 6.5, 'svg.fonttype': 'none',
        'axes.edgecolor': RULE, 'axes.labelcolor': MUTED, 'xtick.color': MUTED, 'ytick.color': MUTED,
        'xtick.labelsize': 6, 'ytick.labelsize': 6,
    })
    return '\n'.join(faces)


# ── Mapa base (Esri Ocean, el mateix estil que la web) ────────────────────────
def _world_px(lon, lat, z):
    n = 256 * 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def _tile(layer, z, x, y):
    path = os.path.join(TILE_DIR, layer.replace('/', '_'), str(z), f'{x}_{y}.png')
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = requests.get(TILE_URL.format(layer, z, y, x), timeout=30)
        r.raise_for_status()
        Image.open(io.BytesIO(r.content)).convert('RGBA').save(path)
    return Image.open(path).convert('RGBA')


def basemap(bbox, z=10):
    lon0, lat0, lon1, lat1 = bbox
    x0, y0 = _world_px(lon0, lat1, z)
    x1, y1 = _world_px(lon1, lat0, z)
    tx0, ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int(x1 // 256), int(y1 // 256)
    canvas = Image.new('RGBA', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            tile = _tile('World_Ocean_Base', z, tx, ty)
            tile.alpha_composite(_tile('World_Ocean_Reference', z, tx, ty))
            canvas.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
    crop = (int(x0 - tx0 * 256), int(y0 - ty0 * 256), int(x1 - tx0 * 256), int(y1 - ty0 * 256))
    img = canvas.crop(crop).convert('RGB')
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=88)

    def project(lon, lat):
        px, py = _world_px(lon, lat, z)
        return (px - x0) / (x1 - x0) * 100, (py - y0) / (y1 - y0) * 100

    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode(), img.size, project


def map_html(sites, bbox, selected=None, labels=True, cls='map'):
    src, (w, h), project = basemap(bbox)
    markers = []
    for s in sites:
        x, y = project(s['lon'], s['lat'])
        sel = s['key'] == selected
        dot = 'dot sel' if sel else ('dot' if selected is None else 'dot dim')
        label = ''
        if labels or sel:
            label = (f'<span class="mlabel{" sel" if sel else ""}"><b>{esc(s["name"])}</b>'
                     f'<span>{s["firstYear"]}–{s["lastYear"]}</span></span>')
        side = ' left' if label and x > 60 and selected is not None else ''
        markers.append(f'<div class="marker{side}" style="left:{x:.2f}%;top:{y:.2f}%"><span class="{dot}"></span>{label}</div>')
    return (f'<div class="{cls}" style="aspect-ratio:{w}/{h}"><img src="{src}" alt="">{"".join(markers)}</div>')


# ── Gràfiques ─────────────────────────────────────────────────────────────────
def _fig():
    fig, ax = plt.subplots(figsize=(CHART_W_MM / 25.4, CHART_H_MM / 25.4))
    fig.subplots_adjust(**CHART_ADJUST)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color(RULE)
    ax.tick_params(length=0, pad=2)
    return fig, ax


def _svg(fig):
    buf = io.StringIO()
    fig.savefig(buf, format='svg', transparent=True)
    plt.close(fig)
    svg = buf.getvalue()
    return svg[svg.index('<svg'):]


def _month_axis(ax, year, n):
    starts = [(np.datetime64(f'{year}-{m:02d}-01') - np.datetime64(f'{year}-01-01')).astype(int) for m in range(1, 13)]
    ax.set_xticks([s + 14 for s in starts])
    ax.set_xticklabels(MONTHS)
    ax.set_xlim(0, n - 1)


def _temperature_axis(ax, values):
    lo, hi = np.nanmin(values), np.nanmax(values)
    ax.set_ylim(math.floor(lo) - 0.5, math.ceil(hi) + 0.5)
    ax.set_yticks(range(int(math.ceil(lo / 2) * 2), int(hi) + 2, 2))
    ax.grid(axis='y', color=RULE, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.set_ylabel('°C', fontsize=6, labelpad=2)


def chart_cycle(site, year):
    tc = site['charts']['temperatureCycle']
    depths = [d for d in site['depths'] if str(d) in tc['current']]
    clim = [np.array(tc['climatology'][str(d)], dtype=float) for d in depths if str(d) in tc['climatology']]
    cur = {d: np.array(tc['current'][str(d)], dtype=float) for d in depths}
    n = len(next(iter(cur.values())))
    x = np.arange(n)
    fig, ax = _fig()
    if clim:
        ax.fill_between(x, np.nanmin(clim, axis=0), np.nanmax(clim, axis=0), color=BAND, linewidth=0)
        for c in clim:
            ax.plot(x, c, color='#f7f9f9', linewidth=0.5)
    for d in depths:
        ax.plot(x, cur[d], color=DEPTH_COLORS.get(d, '#6b6b6b'), linewidth=0.9)
    _temperature_axis(ax, np.concatenate([*cur.values(), *clim]))
    _month_axis(ax, year, n)
    return _svg(fig)


def chart_exposure(site, year):
    ex = site['charts']['exposure']
    rows = ex['rows']
    fig, ax = _fig()
    ax.spines['bottom'].set_visible(False)
    max_days = max([10] + [r['current'][0] for r in rows] + [r['historicalMax'][0] or 0 for r in rows])
    for i, r in enumerate(rows):
        partial = r['coverage'] < 0.8
        for k, color in enumerate(THRESHOLD_COLORS[:len(ex['thresholds'])]):
            hist = r['historicalMax'][k] or 0
            if hist:
                ax.barh(i, -hist, height=0.66, color=color, linewidth=0)
            if r['current'][k]:
                ax.barh(i, r['current'][k], height=0.66, color=color, linewidth=0, alpha=0.55 if partial else 1)
    ax.axvline(0, color=INK, linewidth=0.7)
    lim = max_days * 1.06
    ax.set_xlim(-lim, lim)
    ax.set_ylim(len(rows) - 0.4, -1.1)
    ticks = [t for t in (np.arange(0, lim, 20 if max_days > 50 else 10)) if t > 0]
    xt = sorted([-t for t in ticks] + [0] + list(ticks))
    ax.set_xticks(xt)
    ax.set_xticklabels([str(int(abs(t))) for t in xt])
    for t in xt:
        ax.axvline(t, color=RULE, linewidth=0.5, zorder=0)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{r['depth']} m{'*' if r['coverage'] < 0.8 else ''}" for r in rows], color=INK)
    p0, p1 = ex['referencePeriod']
    ax.text(-lim * 0.02, -0.95, f'Màxim {p0}–{p1}', ha='right', va='center', fontsize=6.3, color=MUTED, fontweight=600)
    ax.text(lim * 0.02, -0.95, str(year), ha='left', va='center', fontsize=6.3, color=INK, fontweight=600)
    return _svg(fig)


def chart_anomaly(site, year):
    an = site['charts']['anomaly']
    depth = an['defaultDepth']
    s = an['series'][str(depth)]
    temp, clim, thr = (np.array(s[k], dtype=float) for k in ('temperature', 'climatology', 'threshold'))
    n = len(temp)
    x = np.arange(n)
    fig, ax = _fig()
    events = [e for e in an['events'] if e['depth'] == depth]
    start = np.datetime64(f'{year}-01-01')
    for e in events:
        a = max(0, int((np.datetime64(e['start']) - start).astype(int)))
        b = min(n - 1, int((np.datetime64(e['end']) - start).astype(int)))
        ax.axvspan(a, b, color=MHW_COLORS[e['category']], alpha=0.13, linewidth=0)
        ax.add_patch(Rectangle((a, 1.0), max(b - a, 1.5), 0.045, transform=ax.get_xaxis_transform(),
                               color=MHW_COLORS[e['category']], clip_on=False, linewidth=0))
    valid = ~np.isnan(temp) & ~np.isnan(clim)
    ax.fill_between(x, temp, clim, where=valid & (temp >= clim), interpolate=True, color=WARM, alpha=0.6, linewidth=0)
    ax.fill_between(x, temp, clim, where=valid & (temp < clim), interpolate=True, color=COOL, alpha=0.5, linewidth=0)
    ax.plot(x, thr, color='#8a8a8a', linewidth=0.6, linestyle=(0, (4, 3)))
    ax.plot(x, clim, color=CLIMATOLOGY, linewidth=1.1)
    ax.plot(x, temp, color=INK, linewidth=0.55)
    _temperature_axis(ax, np.concatenate([temp, clim, thr]))
    _month_axis(ax, year, n)
    return _svg(fig), depth, events, s['climatologyPeriod']


# ── Peces HTML ────────────────────────────────────────────────────────────────
def legend_item(color, label, kind='line'):
    sw = (f'<i class="sw box" style="background:{color}"></i>' if kind == 'box'
          else f'<i class="sw {kind}" style="border-color:{color}"></i>')
    return f'<span class="li">{sw}{esc(label)}</span>'


def reference_html(ind, unit, period):
    parts = []
    rec = ind.get('record')
    if rec:
        depth = f" · {rec['depth']} m" if rec.get('depth') else ''
        word = 'Rècord anterior' if ind.get('isRecord') else 'Rècord'
        parts.append(f"{word}: <b>{fmt_value(rec['value'], unit)}</b> ({rec['year']}{depth})")
    if ind.get('mean') is not None:
        parts.append(f"Mitjana {period}: {fmt_value(ind['mean'], unit)}")
    return '<br>'.join(parts) or 'Sense anys de referència'


def indicator_context(ind):
    parts = []
    if ind.get('depth'):
        parts.append(f"{ind['depth']} m")
    if ind.get('date'):
        parts.append(fmt_date(ind['date']))
    if ind.get('start') and ind.get('end'):
        parts.append(f"{fmt_date(ind['start'])} – {fmt_date(ind['end'])}")
    if ind.get('category'):
        parts.append(f"categoria {CATEGORY[ind['category']]}")
    if ind.get('depths'):
        parts.append(f"mitjana de {len(ind['depths'])} profunditats")
    return ' · '.join(parts)


def indicator_row(key, unit, kind, label, ind, year, period):
    is_mhw = key.startswith('mhw')
    if ind.get('value') is None:
        value = '—'
    elif is_mhw and not ind['value']:
        value = '<span style="color:%s">Cap onada</span>' % MUTED
    else:
        value = f'<span style="color:{state_color(ind)}">{fmt_value(ind["value"], unit)}</span>'
    delta = fmt_delta(ind, unit)
    chips = ''
    if ind.get('isRecord'):
        chips += f'<span class="badge" style="background:{COOL if kind == "min" else WARM}">{"Rècord de mínima" if kind == "min" else "Nou rècord"}</span>'
    if delta and not (is_mhw and not ind['value']):
        word = 'sobre' if ind.get('vsMean') == 'above' else 'sota' if ind.get('vsMean') == 'below' else 'igual a'
        chips += f'<span class="chip" style="color:{state_color(ind)};border-color:{state_color(ind)}">{delta} {word} la mitjana</span>'
    ctx = indicator_context(ind)
    return (f'<div class="ind"><div class="ind-icon">{icon_svg(key)}</div><div class="ind-body">'
            f'<div class="ind-label">{esc(label)} {year}</div>'
            f'<div class="ind-value">{value}{f"<span class=ctx>{esc(ctx)}</span>" if ctx else ""}</div>'
            f'{f"<div class=chips>{chips}</div>" if chips else ""}'
            f'<div class="ind-ref">{reference_html(ind, unit, period)}</div></div></div>')


def records_row(site, year):
    r = site['indicators']['records']
    until = f" (fins al {fmt_date(site['dataEnd'])})" if site.get('partial') else ''
    return (f'<div class="ind"><div class="ind-icon">{icon_svg("records")}</div><div class="ind-body">'
            f'<div class="ind-label">Nº de registres de temperatura {year}{until}</div>'
            f'<div class="ind-value"><span>{num(r["value"], 0)}</span>'
            f'<span class="ctx">valors horaris vàlids, totes les profunditats</span></div>'
            f'<div class="ind-ref">Total des de {site["firstYear"]}: <b>{num(r["total"], 0)}</b></div></div></div>')


def chart_block(title, subtitle, legend, svg, note=''):
    return (f'<figure class="chart"><figcaption><b>{esc(title)}</b><span>{esc(subtitle)}</span></figcaption>'
            f'<div class="legend">{legend}</div>{svg}{f"<p class=note>{esc(note)}</p>" if note else ""}</figure>')


def running_header(report, page, total):
    provisional = ' (provisional)' if report.get('partial') else ''
    return (f'<div class="running"><span><b>T-MEDNet</b> · Informe anual de temperatura del mar {report["year"]}'
            f'{provisional} · {esc(report["region"]["ca"])}</span><span>{page} / {total}</span></div>')


def short_label(key, report):
    short = next(i[4] for i in INDICATORS if i[0] == key)
    if key == 'mhwDaysJJASO' and report.get('partial'):
        end_month = min(int(s['comparisonWindow']['end'][:2]) for s in report['sites'])
        short = f"Dies OCM (jun–{MONTHS[end_month - 1].rstrip('.')})"
    return short


def glance_table(report):
    year = report['year']
    head = ''.join(f'<th>{esc(short_label(k, report))}</th>' for k in GLANCE)
    rows = []
    for s in report['sites']:
        cells = []
        for k in GLANCE:
            unit = next(i[1] for i in INDICATORS if i[0] == k)
            ind = s['indicators'][k]
            if ind.get('value') is None:
                cells.append('<td>—</td>')
                continue
            mark = '<span class="rmark">R</span>' if ind.get('isRecord') else ''
            delta = fmt_delta(ind, unit) or ''
            cells.append(f'<td><b>{mark}{fmt_value(ind["value"], unit)}</b>'
                         f'<span style="color:{state_color(ind)}">{delta}</span></td>')
        rows.append(f'<tr><th scope="row"><b>{esc(s["name"])}</b><span>{s["firstYear"]}–{s["lastYear"]}</span></th>{"".join(cells)}</tr>')
    return (f'<table class="glance"><thead><tr><th>Estació</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
            f'<p class="caption">Sota cada valor: diferència respecte de la mitjana dels anys anteriors de l\'estació '
            f'(vermell: més càlid; blau: més fred). <span class="rmark">R</span> Nou rècord {year}.</p>')


MAX_DETAILED_RECORDS = 9


def new_records(report):
    """Llista de rècords; si n'hi ha massa per a la portada, s'agrupen per estació."""
    found = [(s, key, unit, kind, label, short) for s in report['sites']
             for key, unit, kind, label, short, _ in INDICATORS
             if s['indicators'][key].get('isRecord') and s['indicators'][key].get('record')]
    if len(found) > MAX_DETAILED_RECORDS:
        items = []
        for s in report['sites']:
            names = [short_label(key, report) for site, key, _, _, _, _ in found if site is s]
            if names:
                items.append(f'<li><b>{esc(s["name"])}</b> ({len(names)}): {esc(", ".join(names))}</li>')
        return items
    items = []
    for s, key, unit, kind, label, _ in found:
        ind = s['indicators'][key]
        rec = ind['record']
        name = indicator_label(key, label, s)
        items.append(f'<li><b>{esc(s["name"])}</b> — {esc(name[0].lower() + name[1:])}: '
                     f'<b style="color:{COOL if kind == "min" else WARM}">{fmt_value(ind["value"], unit)}</b> '
                     f'(anterior: {fmt_value(rec["value"], unit)}, {rec["year"]})</li>')
    return items


# ── Pàgines ───────────────────────────────────────────────────────────────────
OVERVIEW_BBOX = (2.62, 41.74, 3.72, 42.42)
LOCATOR_BBOX = (2.80, 41.76, 3.55, 42.42)


def cover_page(report, total):
    year = report['year']
    records = new_records(report)
    partial = report.get('partial')
    rec_title = f'Nous rècords a data ({year})' if partial else f'Nous rècords el {year}'
    rec_html = (f'<div class="records"><h3>{rec_title}</h3><ul>{"".join(records)}</ul></div>'
                if records else '')
    notice = ''
    if partial:
        ends = sorted({s['dataEnd'] for s in report['sites']})
        if len(ends) == 1:
            span = long_date(ends[0])
        elif ends[0][:7] == ends[-1][:7]:
            span = f'{int(ends[0][8:])}–{long_date(ends[-1])} (segons l\'estació)'
        else:
            span = f'{fmt_date(ends[0])} – {long_date(ends[-1])} (segons l\'estació)'
        notice = (f'<p class="notice"><b>Informe provisional.</b> Dades fins al {span}. Per comparar en igualtat de '
                  f'condicions, cada estació es compara amb el mateix període (de l\'1 de gener fins a la seva última '
                  f'data amb dades) dels anys anteriors.</p>')
    return f'''<section class="page cover">
  {running_header(report, 1, total)}
  <div class="cover-grid">
    <div class="cover-text">
      <p class="eyebrow">Informe anual · {year}{' · provisional' if partial else ''}</p>
      <h1>Temperatura del mar a la {esc(report["region"]["ca"].lower())}</h1>
      <p class="lead">Temperatura de l'aigua mesurada in situ per la xarxa T-MEDNet a {len(report["sites"])} estacions
        de la costa catalana, entre 5 i 40 m de fondària. Cada indicador de {year} es compara amb la història de la
        mateixa estació: el rècord anterior, amb l'any en què es va assolir, i la mitjana dels anys anteriors.</p>
      {notice}
      {rec_html}
    </div>
    <div class="cover-map">{map_html(report["sites"], OVERVIEW_BBOX)}<p class="attrib">{MAP_ATTRIBUTION}</p></div>
  </div>
  <h2 class="glance-title">L'any {year} d'un cop d'ull</h2>
  {glance_table(report)}
</section>'''


def site_page(report, site, page, total):
    year = report['year']
    ind = site['indicators']
    period = f"{site['referencePeriod'][0]}–{site['referencePeriod'][1]}"
    rows = [records_row(site, year)] + [
        indicator_row(key, unit, kind, indicator_label(key, label, site), ind[key], year, period)
        for key, unit, kind, label, _, _ in INDICATORS]
    end = window_end(site)
    extra_meta = f'<dt>Dades {year}</dt><dd>1 gen. – {fmt_date(site["dataEnd"])}</dd>' if end else ''
    if end:
        extra_meta += f'<dt>Comparació</dt><dd class="small">Mateix període (1 gen. – {end}) de cada any anterior</dd>'
    notes = []
    for n in site.get('depthNotes', []):
        span = f"{fmt_date(n['from'])} – {fmt_date(n['to'])}"
        notes.append(f"{n['depth']} m: sensor nou ({span})" if n['reason'] == 'new' else f"{n['depth']} m: dades parcials ({span})")
    if notes:
        extra_meta += ('<dt>Fora dels indicadors</dt><dd class="small">' + '<br>'.join(esc(x) for x in notes)
                       + '<br><span class="muted">Sense prou dades per comparar-les amb els anys anteriors.</span></dd>')

    tc = site['charts']['temperatureCycle']
    cycle_legend = ''.join(legend_item(DEPTH_COLORS.get(d, '#6b6b6b'), f'{d} m') for d in site['depths'] if str(d) in tc['current'])
    cycle_legend += legend_item(BAND, f'Mitjana plurianual {period}', 'box')
    exp = site['charts']['exposure']
    exp_legend = ''.join(legend_item(c, f'≥ {t} °C', 'box') for t, c in zip(exp['thresholds'], THRESHOLD_COLORS))
    partial = any(r['coverage'] < 0.8 for r in exp['rows'])
    an_svg, depth, events, (c0, c1) = chart_anomaly(site, year)
    an_legend = (legend_item(INK, f'Mitjana diària {year}') + legend_item(CLIMATOLOGY, f'Climatologia {c0}–{c1}')
                 + legend_item('#8a8a8a', 'Llindar OCM (p90)', 'dashed')
                 + legend_item(WARM, 'Per sobre', 'box') + legend_item(COOL, 'Per sota', 'box')
                 + ''.join(legend_item(MHW_COLORS[c], f'OCM {CATEGORY[c]}', 'box')
                           for c in MHW_COLORS if any(e['category'] == c for e in events)))

    charts = (chart_block(f'Cicle anual de temperatura {year}',
                          'Temperatura horària per profunditat, suavitzada 15 dies, i mitjana plurianual',
                          cycle_legend, chart_cycle(site, year))
              + chart_block("Dies d'exposició a temperatures altes per profunditat",
                            f"Dies d'estiu (jul–set) per sobre de cada llindar: {year} a la dreta, màxim dels anys anteriors a l'esquerra",
                            exp_legend, chart_exposure(site, year),
                            "* Menys del 80 % de l'estiu amb dades en aquesta profunditat (barres més clares)." if partial else '')
              + chart_block(f'Anomalies de temperatura i onades de calor {year} · {depth} m',
                            "Mitjana diària respecte de la climatologia estacional amb què es detecten les onades de calor marines (OCM)",
                            an_legend, an_svg,
                            '' if events else f'Cap onada de calor detectada a {depth} m aquest any.'))

    station = f'<p class="station">Estació {esc(site["station"])}</p>' if site.get('station') else ''
    return f'''<section class="page site">
  {running_header(report, page, total)}
  <div class="site-grid">
    <aside class="site-aside">
      <h2>{esc(site["name"])}</h2>{station}
      {map_html(report["sites"], LOCATOR_BBOX, selected=site["key"], labels=False, cls="map locator")}
      <dl class="meta">
        <dt>Període de mesures</dt><dd>{site["firstYear"]}–{site["lastYear"]}</dd>
        <dt>Profunditats</dt><dd>{min(site["depths"])}–{max(site["depths"])} m · {len(site["depths"])} sensors</dd>
        <dt>Anys de referència</dt><dd>{period}</dd>
        <dt>Climatologia onades de calor</dt><dd>{site["mhwClimatology"][0]}–{site["mhwClimatology"][1]}</dd>
        {extra_meta}
      </dl>
    </aside>
    <div class="indicators">{"".join(rows)}</div>
    <div class="charts">{charts}</div>
  </div>
</section>'''


def methodology_page(report, page, total):
    year = report['year']
    defs = ''.join(f'<dt>{esc(label)}</dt><dd>{esc(definition)}</dd>' for _, _, _, label, _, definition in INDICATORS)
    defs = ('<dt>Nº de registres de temperatura</dt><dd>Nombre de valors horaris de temperatura vàlids registrats durant '
            "l'any, sumant totes les profunditats, després del control de qualitat.</dd>") + defs
    periods = ''.join(
        f'<tr><td>{esc(s["name"])}</td><td>{s["firstYear"]}–{s["lastYear"]}</td>'
        f'<td>{s["referencePeriod"][0]}–{s["referencePeriod"][1]}</td>'
        f'<td>{s["mhwClimatology"][0]}–{s["mhwClimatology"][1]}</td><td>{num(s["qcRemoved"], 0)}</td></tr>'
        for s in report['sites'])
    qc_notes = []
    for s in report['sites']:
        if s.get('qcEpisodes'):
            eps = ', '.join(f"{span} ({', '.join(str(d) for d in depths)} m)" for span, depths in _qc_spans(s['qcEpisodes']))
            qc_notes.append(f'{esc(s["name"])}: {eps}')
    qc_text = (' Dies afectats: ' + '; '.join(qc_notes) + '.') if qc_notes else ''
    provisional_html = ''
    if report.get('partial'):
        ends = '; '.join(f"{esc(s['name'])}: {fmt_date(s['dataEnd'])}" for s in report['sites'] if s.get('partial'))
        provisional_html = (
            f'<h3>Informe provisional</h3><p>L\'any {year} encara no té dades completes (darrera data per estació: {ends}). '
            f'Per comparar en igualtat de condicions, tots els anys anteriors s\'avaluen només entre l\'1 de gener i '
            f'aquesta mateixa data: rècords, mitjanes, dies d\'exposició i dies d\'onada de calor es refereixen a aquest '
            f'període. Els episodis d\'onada de calor en curs a la data final es comptabilitzen fins a aquella data. '
            f'Els valors poden canviar quan es completi l\'any.</p>')
    short = [s for s in report['sites'] if s['mhwClimatology'][1] - s['mhwClimatology'][0] < 9]
    short_text = (' ' + ', '.join(esc(s['name']) for s in short) + ' té una sèrie curta: la seva climatologia de '
                  'referència cobreix pocs anys i els seus indicadors d\'onades de calor s\'han d\'interpretar amb prudència.'
                  ) if short else ''
    return f'''<section class="page method">
  {running_header(report, page, total)}
  <h2>Metodologia i dades</h2>
  <div class="method-grid">
    <div>
      <h3>Com llegir els indicadors</h3>
      <p>Cada indicador mostra el valor de {year} i dues referències de la mateixa estació calculades amb els anys
        anteriors: el <b>rècord</b>, amb l'any (i la profunditat) en què es va assolir, i la <b>mitjana</b> del període de
        referència. El color del valor indica si és més alt (<b style="color:{WARM}">vermell</b>, més càlid) o més baix
        (<b style="color:{COOL}">blau</b>) que la mitjana. <span class="badge" style="background:{WARM}">Nou rècord</span>
        indica que {year} supera tots els anys anteriors (en la temperatura mínima, que en queda per sota).</p>
      <h3>Definicions</h3>
      <dl class="defs">{defs}</dl>
    </div>
    <div>
      <h3>Dades</h3>
      <p>Sèries horàries de temperatura in situ de la xarxa T-MEDNet, registrades amb sensors autònoms cada 5 m entre
        5 i 40 m de fondària. Les mitjanes diàries es calculen a partir dels valors horaris. Un any anterior només
        s'utilitza com a referència si té dades com a mínim el 80 % dels dies del període pertinent: l'estiu
        (juliol–setembre) per a la temperatura màxima i els indicadors d'estiu; l'any sencer per a la mínima i per a la
        intensitat i la durada de les onades de calor; juny–octubre per als dies d'onada de calor. Cada indicador es
        calcula, tant per a l'any com per a les referències, només amb les profunditats que tenen dades com a mínim
        el 80 % del període aquest any i en algun any anterior.</p>
      {provisional_html}
      <h3>Control de qualitat</h3>
      <p>S'eliminen els valors fora de l'interval 8–30 °C i les lectures més de 1,5 °C per sobre del màxim dels sensors
        més soms en ±24 h, que corresponen a sensors fora de l'aigua durant el manteniment. Els dies amb tres o més hores
        marcades es descarten per a aquella profunditat.{esc(qc_text)}</p>
      <h3>Onades de calor marines (OCM)</h3>
      <p>Es detecten per a cada profunditat sobre la temperatura mitjana diària seguint Hobday et al. (2016): almenys 5
        dies consecutius per sobre del percentil 90 de la climatologia estacional (finestra d'11 dies, suavitzat de 31
        dies); s'uneixen els episodis separats per 2 dies o menys i s'interpolen buits de fins a 10 dies. Les categories
        (moderada, forta, severa, extrema) són múltiples de la diferència entre el percentil 90 i la climatologia. Cada
        estació fa servir el mateix període climatològic que les pestanyes MHW dels informes estadístics (Stat_Report)
        de T-MEDNet.{short_text}</p>
      <table class="periods"><thead><tr><th>Estació</th><th>Període de mesures</th><th>Anys de referència</th>
        <th>Climatologia OCM</th><th>Registres eliminats (QC)</th></tr></thead><tbody>{periods}</tbody></table>
      <p class="refs">Hobday, A. J. et al. (2016). A hierarchical approach to defining marine heatwaves.
        <i>Progress in Oceanography</i>, 141, 227–238.<br>{MAP_ATTRIBUTION}.<br>Dades processades el {long_date(report["generatedAt"])}.</p>
    </div>
  </div>
</section>'''


CSS = '''
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; }
body { font-family: 'Poppins', Arial, sans-serif; color: %(TEXT)s; font-size: 7.4pt; line-height: 1.4;
       font-variant-numeric: tabular-nums; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 297mm; height: 210mm; padding: 8mm 10mm 7mm; position: relative; overflow: hidden;
        page-break-after: always; break-after: page; }
.page:last-child { page-break-after: auto; break-after: auto; }
.running { display: flex; justify-content: space-between; font-size: 6.6pt; color: %(MUTED)s;
           border-bottom: 1.2pt solid %(ACCENT)s; padding-bottom: 1.6mm; margin-bottom: 4mm; }
.running b { color: %(ACCENT)s; }
h1, h2, h3 { color: %(INK)s; margin: 0; text-wrap: balance; }
.eyebrow { color: %(ACCENT)s; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; font-size: 7pt; margin: 0 0 1.5mm; }
/* Portada */
.cover-grid { display: grid; grid-template-columns: 1fr 138mm; gap: 8mm; }
.cover h1 { font-size: 24pt; line-height: 1.12; font-weight: 700; }
.lead { font-size: 9pt; line-height: 1.55; margin: 4mm 0 0; max-width: 115mm; }
.records { margin-top: 5mm; padding: 3.5mm 4mm; background: %(TINT)s; border-radius: 2mm; }
.records h3 { font-size: 8.5pt; margin-bottom: 1.5mm; }
.records ul { margin: 0; padding-left: 4mm; }
.records li { margin: .6mm 0; font-size: 7.3pt; }
.cover-map .map { width: 138mm; }
.attrib { font-size: 5.2pt; color: %(MUTED)s; margin: 1mm 0 0; }
.glance-title { font-size: 10pt; margin: 4mm 0 1.5mm; }
table.glance { width: 100%%; border-collapse: collapse; font-size: 7.6pt; }
.glance th, .glance td { padding: 1.2mm 2mm; border-bottom: .5pt solid %(RULE)s; text-align: right; vertical-align: top; }
.glance thead th { font-size: 6.6pt; color: %(MUTED)s; font-weight: 600; vertical-align: bottom; }
.glance thead th:first-child, .glance tbody th { text-align: left; }
.glance tbody th b, .glance td b { color: %(INK)s; font-weight: 600; display: block; }
.glance tbody th span, .glance td span { font-size: 6.4pt; }
.glance tbody th span { color: %(MUTED)s; }
.caption { font-size: 6.3pt; color: %(MUTED)s; margin: 1.2mm 0 0; }
.rmark { display: inline-block; width: 3.1mm; height: 3.1mm; line-height: 3.1mm; border-radius: 50%%; background: %(WARM)s;
         color: #fff; font-size: 5pt; font-weight: 700; text-align: center; margin-right: .8mm; vertical-align: .2mm; }
/* Mapa */
.map { position: relative; border-radius: 1.5mm; overflow: hidden; }
.map img { display: block; width: 100%%; height: 100%%; }
.marker { position: absolute; display: flex; align-items: center; gap: 1mm; transform: translate(-1.4mm, -50%%); }
.marker.left { flex-direction: row-reverse; transform: translate(calc(-100%% + 1.4mm), -50%%); }
.dot { width: 2.8mm; height: 2.8mm; border-radius: 50%%; background: %(INK)s; border: .5mm solid #fff;
       box-shadow: 0 0 0 .2mm rgba(0,0,0,.3); flex: none; }
.dot.sel { background: %(ACCENT)s; width: 3.6mm; height: 3.6mm; }
.dot.dim { background: #8a8f8e; width: 2.2mm; height: 2.2mm; }
.mlabel { display: flex; flex-direction: column; background: rgba(255,255,255,.9); border: .3mm solid transparent;
          border-radius: .8mm; padding: .4mm 1.2mm; font-size: 6.4pt; line-height: 1.25; white-space: nowrap; }
.mlabel b { color: %(INK)s; font-weight: 600; }
.mlabel span { color: %(MUTED)s; }
.mlabel.sel { border-color: %(ACCENT)s; }
/* Estació */
.site-grid { display: grid; grid-template-columns: 56mm 95mm 112mm; gap: 7mm; height: 181mm; }
.site-aside h2 { font-size: 15pt; line-height: 1.15; }
.station { color: %(MUTED)s; margin: .5mm 0 3mm; font-size: 8pt; }
.locator { width: 56mm; margin-top: 3mm; }
.meta { margin: 4mm 0 0; display: grid; gap: .3mm; }
.meta dt { font-size: 5.8pt; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: %(MUTED)s; margin-top: 1.8mm; }
.meta dd { margin: 0; font-size: 8.4pt; font-weight: 600; color: %(INK)s; }
.meta dd.small { font-size: 6.6pt; font-weight: 500; line-height: 1.4; }
.meta .muted { color: %(MUTED)s; font-weight: 400; }
.notice { margin: 3.5mm 0 0; padding: 2.5mm 3.5mm; border-left: .8mm solid %(ACCENT)s; background: #fff6f0;
          font-size: 7.6pt; line-height: 1.5; max-width: 115mm; }
.indicators { display: flex; flex-direction: column; justify-content: space-between; }
.ind { display: grid; grid-template-columns: 6.5mm 1fr; gap: 2mm; padding: 1.4mm 0; border-bottom: .5pt solid %(RULE)s; }
.ind:last-child { border-bottom: 0; }
.ind-icon { padding-top: .4mm; }
.ind-label { font-size: 7pt; font-weight: 600; color: %(INK)s; }
.ind-value { font-size: 14pt; font-weight: 600; line-height: 1.15; color: %(INK)s; display: flex; align-items: baseline; gap: 2mm; flex-wrap: wrap; }
.ind-value .ctx { font-size: 6.4pt; font-weight: 400; color: %(MUTED)s; }
.chips { display: flex; gap: 1.2mm; margin: .6mm 0 .3mm; flex-wrap: wrap; }
.chip, .badge { font-size: 5.9pt; font-weight: 600; border-radius: 3mm; padding: .1mm 1.6mm; white-space: nowrap; }
.chip { border: .3mm solid; }
.badge { color: #fff; }
.ind-ref { font-size: 6.3pt; color: %(MUTED)s; line-height: 1.45; }
.ind-ref b { color: %(TEXT)s; font-weight: 600; }
.charts { display: flex; flex-direction: column; justify-content: space-between; }
.chart { margin: 0; }
.chart figcaption b { display: block; font-size: 7.8pt; color: %(INK)s; }
.chart figcaption span { display: block; font-size: 6.1pt; color: %(MUTED)s; line-height: 1.3; }
.chart svg { display: block; width: %(CW)smm; height: %(CH)smm; }
.legend { display: flex; flex-wrap: wrap; gap: .3mm 2.4mm; margin: .8mm 0 .2mm; font-size: 5.8pt; color: %(INK)s; }
.li { display: inline-flex; align-items: center; gap: .9mm; white-space: nowrap; }
.sw { display: inline-block; width: 3.6mm; }
.sw.line { border-top: .6mm solid; }
.sw.dashed { border-top: .4mm dashed; }
.sw.box { height: 2mm; border-radius: .3mm; }
.note { font-size: 5.6pt; color: %(MUTED)s; margin: 0; }
/* Metodologia */
.method h2 { font-size: 15pt; margin-bottom: 3mm; }
.method-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9mm; }
.method h3 { font-size: 8.4pt; margin: 3mm 0 1mm; }
.method p { margin: 0 0 1mm; font-size: 7.2pt; line-height: 1.5; }
.defs { margin: 0; font-size: 7pt; line-height: 1.45; }
.defs dt { font-weight: 600; color: %(INK)s; margin-top: 1.4mm; }
.defs dd { margin: 0; }
table.periods { border-collapse: collapse; font-size: 6.8pt; margin-top: 2mm; width: 100%%; }
.periods th { text-align: left; color: %(MUTED)s; font-weight: 600; border-bottom: .5pt solid %(RULE)s; padding: .8mm 1.5mm .8mm 0; }
.periods td { border-bottom: .5pt solid %(RULE)s; padding: .8mm 1.5mm .8mm 0; }
.refs { margin-top: 3mm !important; font-size: 6.2pt !important; color: %(MUTED)s; }
'''


def render_pdf(report, out_dir):
    from playwright.sync_api import sync_playwright

    font_css = ensure_fonts()
    total = len(report['sites']) + 2
    pages = [cover_page(report, total)]
    pages += [site_page(report, s, i + 2, total) for i, s in enumerate(report['sites'])]
    pages.append(methodology_page(report, total, total))
    css = CSS % dict(INK=INK, TEXT=TEXT, MUTED=MUTED, RULE=RULE, TINT=TINT, ACCENT=ACCENT, WARM=WARM,
                     CW=CHART_W_MM, CH=CHART_H_MM)
    doc = (f'<!doctype html><html lang="ca"><head><meta charset="utf-8">'
           f'<title>T-MEDNet · Informe anual {report["year"]} · {esc(report["region"]["ca"])}</title>'
           f'<style>{font_css}{css}</style></head><body>{"".join(pages)}</body></html>')

    name = f'T-MEDNet_Informe_anual_{report["year"]}_{report["region"]["ca"].replace(" ", "_")}'
    if report.get('partial'):
        name += '_provisional'
    with open(os.path.join(out_dir, f'{name}.html'), 'w', encoding='utf-8') as f:
        f.write(doc)
    pdf_path = os.path.join(out_dir, f'{name}.pdf')
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(doc, wait_until='load')
        page.evaluate('document.fonts.ready')
        page.pdf(path=pdf_path, prefer_css_page_size=True, print_background=True)
        browser.close()
    return pdf_path


if __name__ == '__main__':
    import json
    import sys
    src = sys.argv[1]
    with open(src, encoding='utf-8') as f:
        data = json.load(f)
    print(render_pdf(data, os.path.dirname(os.path.abspath(src))))

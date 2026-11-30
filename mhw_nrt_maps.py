"""
mhw_nrt_maps.py
===============
Mapas de olas de calor marinas (MHW) del Mediterráneo para la página «Marine Heatwaves» de t-mednet.org
(/images/heatwaves/<año>/), reproduciendo el generador original de Marc Jou (repositorio público
marcjou/tMednet, mhw_creator_uploader/mhw_mapper.py, clase MHWMapper):

  anim_MHW_days_<Mes>.gif   días de MHW acumulados en el mes (un fotograma por día; plasma, 0–31)
  anim_MHW_imax_<Mes>.gif   intensidad máxima acumulada en el mes (°C sobre la climatología; gist_heat_r, 0–7)
  anim_SST_<Mes>.gif        SST diaria (RdYlBu_r, 15–32 °C)
  img_MHW_days_<Mes>.png    último día del mes (mismo mapa que el último fotograma)
  img_MHW_imax_<Mes>.png

Los NetCDF de entrada del original (/mnt/MHW/<año>_MHW.nc con MHW = intensidad y MHW_days, y lastTemp.nc con
la SST) los generaba otro proceso que ya no corre; aquí se rehacen con el mismo método:
  • SST diaria NRT L4 de Copernicus a 1/16° (SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_a_V2), «4 km NRT».
  • Climatología fija 1982–2011 de Hobday et al. (2016) calculada con la SST L4 REP de Copernicus a 0,05°
    (cache del dashboard MPA, cache/med_sst), exactamente como core/marineHeatWaves.detect: percentil 90 y media
    en una ventana de ±5 días, 29-feb = media de 28-feb y 1-mar, media móvil circular de 31 días.
  • Detección: SST > umbral ≥ 5 días seguidos; se unen los eventos separados por ≤ 2 días (el hueco cuenta).
    MHW = SST − climatología (media) los días de ola; MHW_days = 1 esos días; NaN el resto.

Uso:
  python mhw_nrt_maps.py clim                     # climatología (una vez, ~30 min) → cache/mhw_clim_1982_2011.npz
  python mhw_nrt_maps.py download 2025-10-01 2026-11-30
  python mhw_nrt_maps.py detect 2026              # → cache/mhw_nrt/2026_MHW.nc y 2026_SST.nc
  python mhw_nrt_maps.py maps 2026 May Jun …      # → Desktop/temperatures t-mednet/MHW web/2026/
"""
import os
import sys
import calendar
import datetime as dt

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
REP_DIR = os.path.join(CACHE, "med_sst")
REP_SST = os.path.join(REP_DIR, "sst_1982_2025.int16")
REP_COORDS = os.path.join(REP_DIR, "coords_1982_2025.npz")
CLIM_FILE = os.path.join(CACHE, "mhw_clim_1982_2011.npz")
NRT_DIR = os.path.join(CACHE, "mhw_nrt")
NRT_ID = "SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_a_V2"
OUT_BASE = os.path.join(os.path.expanduser("~"), "Desktop", "temperatures t-mednet", "MHW web")
FILL = -32768
CLIM = (1982, 2011)
PCTILE, HALF_W, SMOOTH_W, MIN_DUR, MAX_GAP = 90, 5, 31, 5, 2
# imageio actual mide la duración del GIF en MILISEGUNDOS (el 0.7 del original daba 0 ms y sin bucle). 0,7 s por día, como los originales.
GIF_MS = 700
LAT_RANGE, LON_RANGE = (30.0, 46.2), (-6.0, 36.3)


def doy_leap(dates):
    """Día del año en un calendario bisiesto (29-feb = 60; 1-mar = 61 también en años no bisiestos)."""
    d = np.array([(x.month, x.day) for x in dates])
    base = np.array([dt.date(2000, m, dd).timetuple().tm_yday for m, dd in d])
    return base


def runavg(ts, w):
    """marineHeatWaves.runavg sobre el eje 0 (serie periódica)."""
    n = ts.shape[0]
    t3 = np.concatenate([ts, ts, ts], axis=0)
    k = np.ones(w) / w
    out = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, t3)
    return out[n:2 * n]


# ── 1. Climatología ───────────────────────────────────────────────────────────
def compute_clim():
    c = np.load(REP_COORDS)
    times = c["times"].astype("datetime64[D]").astype(object)
    lats, lons = c["lats"], c["lons"]
    mm = np.memmap(REP_SST, dtype="int16", mode="r", shape=(len(times), len(lats), len(lons)))
    years = np.array([t.year for t in times])
    doy = doy_leap(times)
    cs = np.where(years == CLIM[0])[0][0]
    ce = np.where(years == CLIM[1])[0][-1]
    T = len(times)
    thresh = np.full((366, len(lats), len(lons)), np.nan, dtype="float32")
    seas = np.full((366, len(lats), len(lons)), np.nan, dtype="float32")
    t0 = dt.datetime.now()
    for d in range(1, 367):
        if d == 60:
            continue
        tt0 = cs + np.where(doy[cs:ce + 1] == d)[0]
        tt = np.concatenate([tt0 + w for w in range(-HALF_W, HALF_W + 1)])
        tt = tt[(tt >= 0) & (tt < T)]
        block = mm[np.sort(tt)].astype("float32")
        block[block == FILL] = np.nan
        block /= 100.0
        with np.errstate(all="ignore"):
            thresh[d - 1] = np.nanpercentile(block, PCTILE, axis=0)
            seas[d - 1] = np.nanmean(block, axis=0)
        if d % 30 == 0:
            print(f"  doy {d}/366  ({(dt.datetime.now() - t0).seconds // 60} min)", flush=True)
    thresh[59] = 0.5 * thresh[58] + 0.5 * thresh[60]
    seas[59] = 0.5 * seas[58] + 0.5 * seas[60]
    thresh = runavg(thresh, SMOOTH_W).astype("float32")
    seas = runavg(seas, SMOOTH_W).astype("float32")
    np.savez_compressed(CLIM_FILE, thresh=thresh, seas=seas, lats=lats, lons=lons)
    print("climatología guardada:", CLIM_FILE, thresh.shape)


# ── 2. Descarga NRT ───────────────────────────────────────────────────────────
def download(start, end):
    import copernicusmarine as cm
    os.makedirs(NRT_DIR, exist_ok=True)
    ds = cm.open_dataset(dataset_id=NRT_ID, variables=["analysed_sst"])
    v = ds["analysed_sst"].sel(time=slice(start, end), latitude=slice(*LAT_RANGE), longitude=slice(*LON_RANGE))
    out = os.path.join(NRT_DIR, f"nrt_sst_{start}_{end}.nc")
    v.to_dataset().to_netcdf(out)
    print("NRT guardada:", out, dict(v.sizes))


# ── 3. Detección ──────────────────────────────────────────────────────────────
def nearest_index(src, dst):
    return np.abs(src[None, :] - dst[:, None]).argmin(axis=1)


def _events(exceed):
    """Hobday: rachas de exceed ≥ MIN_DUR días; se unen las separadas por ≤ MAX_GAP días (el hueco cuenta)."""
    mhw = np.zeros_like(exceed)
    T = exceed.shape[0]
    for j in range(exceed.shape[1]):
        e = exceed[:, j, :]
        for k in np.where(e.any(axis=0))[0]:
            col = e[:, k]
            starts, ends = [], []
            i = 0
            while i < T:
                if col[i]:
                    s0 = i
                    while i < T and col[i]:
                        i += 1
                    if i - s0 >= MIN_DUR:
                        starts.append(s0); ends.append(i - 1)
                else:
                    i += 1
            m = 0
            while m < len(starts) - 1:
                if starts[m + 1] - ends[m] - 1 <= MAX_GAP:
                    ends[m] = ends[m + 1]; del starts[m + 1]; del ends[m + 1]
                else:
                    m += 1
            for s0, f in zip(starts, ends):
                mhw[s0:f + 1, j, k] = True
    return mhw


def detect(year):
    """Serie diaria en la malla REP (0,05°, la de la climatología):
    · REP (cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021) mientras exista: cache 1982–2025 + rep_sst_<año>…nc;
    · después, NRT 1/16° (SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_a_V2) llevada al píxel más cercano y corregida con
      la diferencia media REP − NRT de cada píxel en los últimos 31 días comunes («corrected_sst» del original).
    En 2026 la NRT sale hasta 0,3 °C más fría que la REP (este en primavera): sin corregir se pierden olas de calor."""
    import xarray as xr
    C = np.load(CLIM_FILE)
    lats, lons = C["lats"], C["lons"]
    c = np.load(REP_COORDS)
    ctimes = c["times"].astype("datetime64[D]")
    mm = np.memmap(REP_SST, dtype="int16", mode="r", shape=(len(ctimes), len(lats), len(lons)))
    lead0 = np.datetime64(f"{year - 1}-10-01")
    parts_t, parts_v, src = [], [], []
    i0 = np.where(ctimes >= lead0)[0]
    if len(i0):
        blk = mm[i0[0]:].astype("float32"); blk[blk == FILL] = np.nan; blk /= 100.0
        parts_t.append(ctimes[i0[0]:]); parts_v.append(blk); src += ["REP"] * len(i0)
    for f in sorted(x for x in os.listdir(NRT_DIR) if x.startswith(f"rep_sst_{year}")):
        r = xr.open_dataset(os.path.join(NRT_DIR, f))["analysed_sst"]
        v = r.values.astype("float32"); v = v - 273.15 if np.nanmean(v) > 100 else v
        parts_t.append(r.time.values.astype("datetime64[D]")); parts_v.append(v); src += ["REP"] * v.shape[0]
    rep_t = np.concatenate(parts_t); rep_v = np.concatenate(parts_v)
    nrt_file = sorted(x for x in os.listdir(NRT_DIR) if x.startswith("nrt_sst_"))[-1]
    n = xr.open_dataset(os.path.join(NRT_DIR, nrt_file))["analysed_sst"]
    iy, ix = nearest_index(n.latitude.values, lats), nearest_index(n.longitude.values, lons)
    n_t = n.time.values.astype("datetime64[D]")
    n_v = n.values.astype("float32")[:, iy][:, :, ix]
    n_v = n_v - 273.15 if np.nanmean(n_v) > 100 else n_v
    last_rep = rep_t[-1]
    common = (n_t > last_rep - np.timedelta64(31, "D")) & (n_t <= last_rep)
    ri = np.searchsorted(rep_t, n_t[common])
    with np.errstate(all="ignore"):
        bias = np.nanmean(rep_v[ri] - n_v[common], axis=0)
    print(f"REP hasta {last_rep}; NRT corregida desde el día siguiente (corrección media {np.nanmean(bias):+.3f} °C, "
          f"p5–p95 {np.nanpercentile(bias, 5):+.2f} / {np.nanpercentile(bias, 95):+.2f})")
    after = n_t > last_rep
    times = np.concatenate([rep_t, n_t[after]])
    sst = np.concatenate([rep_v, n_v[after] + bias[None]])
    src += ["NRT corregida"] * int(after.sum())
    # solo el Mediterráneo: fuera el Atlántico (golfo de Cádiz al oeste de Gibraltar y golfo de Vizcaya)
    LON, LAT = np.meshgrid(lons, lats)
    med = np.isfinite(C["thresh"][0]) & ~((LAT > 42.5) & (LON < 0)) & ~(LON < -5.5)
    doy = doy_leap(times.astype(object))
    thresh, seas = C["thresh"][doy - 1], C["seas"][doy - 1]
    t_fill = np.where(np.isnan(sst), seas, sst)               # como detect(): lo que falta = climatología
    exceed = ((t_fill - thresh) > 0) & med[None]
    mhw = _events(exceed)
    inten = np.where(mhw, t_fill - seas, np.nan).astype("float32")
    days = np.where(mhw, 1.0, np.nan).astype("float32")
    sel = (times >= np.datetime64(f"{year}-01-01")) & (times <= np.datetime64(f"{year}-12-31"))
    tt = times[sel].astype("datetime64[ns]")
    out = xr.Dataset({"MHW": (("time", "lat", "lon"), inten[sel]), "MHW_days": (("time", "lat", "lon"), days[sel])},
                     coords={"time": tt, "lat": lats, "lon": lons})
    out["source"] = ("time", np.array(src)[sel])
    out.attrs.update(source="SST L4 REP de Copernicus (0,05°) y, después, NRT 1/16° corregida a la REP; climatología "
                            f"{CLIM[0]}–{CLIM[1]} de la REP", method="Hobday et al. 2016 (pctile 90, ±5 d, suavizado 31 d, ≥5 d, huecos ≤2 d)")
    out.to_netcdf(os.path.join(NRT_DIR, f"{year}_MHW.nc"))
    sst_k = np.where(med[None], sst + 273.15, np.nan)[sel].astype("float32")
    xr.Dataset({"corrected_sst": (("time", "lat", "lon"), sst_k)}, coords={"time": tt, "lat": lats, "lon": lons})         .to_netcdf(os.path.join(NRT_DIR, f"{year}_SST.nc"))
    print(f"{year}_MHW.nc y {year}_SST.nc: {int(sel.sum())} días, {str(times[sel][0])} → {str(times[sel][-1])} "
          f"(REP {sum(1 for k, x in zip(sel, src) if k and x == 'REP')}, NRT corregida {sum(1 for k, x in zip(sel, src) if k and x != 'REP')})")


# ── 4. Mapas (como MHWMapper) ─────────────────────────────────────────────────
def ax_setter():
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    from cartopy.mpl.gridliner import LONGITUDE_FORMATTER, LATITUDE_FORMATTER
    plt.figure(figsize=(20 / 2.54, 15 / 2.54))
    ax = plt.axes(projection=ccrs.Mercator())
    ax.set_extent([-9.5, 37., 28., 50.], crs=ccrs.PlateCarree())
    ax.add_feature(cf.OCEAN)
    ax.add_feature(cf.LAND)
    ax.coastlines(resolution="10m")
    ax.add_feature(cf.BORDERS, linestyle=":", alpha=1)
    gl = ax.gridlines(crs=ccrs.PlateCarree(), linewidth=1, color="grey", alpha=0.3, linestyle="--", draw_labels=True)
    gl.top_labels = False
    gl.left_labels = True
    gl.right_labels = False
    gl.xlines = True
    gl.xformatter = LONGITUDE_FORMATTER
    gl.yformatter = LATITUDE_FORMATTER
    p = ax.get_window_extent()
    plt.annotate("Source: T-MEDNet MHW Tracker / Generated using E.U. Copernicus Marine Service information",
                 xy=(-0.2, -0.3), xycoords=p, xytext=(0.1, 0), textcoords="offset points", va="center", ha="left")
    plt.annotate("t-mednet.org", xy=(0.01, 0.03), xycoords=p, xytext=(0.1, 0), textcoords="offset points",
                 va="center", ha="left", alpha=0.5)
    return ax, gl


def maps(year, months, modes=("duration", "intensity", "temperature")):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import imageio
    import xarray as xr
    out_dir = os.path.join(OUT_BASE, str(year))
    tmp = os.path.join(out_dir, "_frames")
    os.makedirs(tmp, exist_ok=True)
    M = xr.open_dataset(os.path.join(NRT_DIR, f"{year}_MHW.nc"))
    S = xr.open_dataset(os.path.join(NRT_DIR, f"{year}_SST.nc"))
    abbr = {calendar.month_abbr[i]: i for i in range(1, 13)}
    for mon in months:
        m = abbr[mon]
        a = np.datetime64(f"{year}-{m:02d}-01")
        b = np.datetime64(f"{year}-{m:02d}-{calendar.monthrange(year, m)[1]}")
        sl = slice(str(a), str(b))
        Mm, Sm = M.sel(time=sl), S.sel(time=sl)
        if Mm.sizes["time"] == 0:
            print(f"{mon}: sin datos"); continue
        dates = [str(t)[:10] for t in Mm.time.values]
        lons, lats = M.lon, M.lat
        LON2, LAT2 = np.meshgrid(lons.values, lats.values)
        for mode in modes:
            if mode == "temperature":
                ds = Sm.corrected_sst - 273.15
                ticks, levels, cmap, ylabel = np.arange(15, 32, 1), np.arange(15, 32, 0.1), "RdYlBu_r", "Temperature (ºC)"
            elif mode == "duration":
                midi = xr.where(Mm.MHW_days >= 1, 1, Mm.MHW_days)
                ds = midi.rolling(time=midi.shape[0], min_periods=1).sum()
                ticks, levels, cmap, ylabel = np.arange(0, 32, 15), np.arange(0, 32, 1), "plasma", "Duration (Nº days)"
            else:
                ds = Mm.MHW.rolling(time=Mm.MHW.shape[0], min_periods=1).max()
                ticks, levels, cmap, ylabel = np.arange(0, 7, 1), np.arange(0, 7, 0.1), "gist_heat_r", "Max Intensity (ºC)"
            ds = ds.values
            frames = []
            for i in range(ds.shape[0]):
                ax, gl = ax_setter()
                # transform_first: contornos calculados ya en la proyección; sin esto, con campos muy uniformes
                # (SST de verano) cartopy invierte el polígono y pinta todo el mapa, tierra incluida
                temp = ax.contourf(LON2, LAT2, ds[i], levels=levels, transform=ccrs.PlateCarree(), cmap=cmap,
                                   transform_first=True)
                plt.colorbar(temp, location="right", ticks=ticks, label=ylabel)
                if mode == "duration":
                    plt.suptitle("Marine Heatwaves days " + dates[i], y=0.85, x=0.45, fontsize=18)
                elif mode == "intensity":
                    plt.suptitle("Marine Heatwaves intensity " + dates[i], y=0.85, x=0.45, fontsize=18)
                else:
                    plt.suptitle("Sea Surface Temperature " + dates[i], y=0.85, x=0.45, fontsize=18)
                plt.title("reference period 1982-2011", fontsize=10)
                f = os.path.join(tmp, f"{mode}_{i:02d}.png")
                plt.savefig(f, bbox_inches="tight")
                plt.close("all")
                frames.append(f)
            typ = {"duration": "MHW_days", "intensity": "MHW_imax", "temperature": "SST"}[mode]
            with imageio.get_writer(os.path.join(out_dir, f"anim_{typ}_{mon}.gif"), mode="I", duration=GIF_MS, loop=0) as w:
                for f in frames:
                    w.append_data(imageio.v3.imread(f))
            if mode != "temperature":
                import shutil
                shutil.copy(frames[-1], os.path.join(out_dir, f"img_{typ}_{mon}.png"))
            for f in frames:
                os.remove(f)
            print(f"  {mon} {mode}: {len(frames)} días ({dates[0]} → {dates[-1]})", flush=True)
    os.rmdir(tmp)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "clim":
        compute_clim()
    elif cmd == "download":
        download(sys.argv[2], sys.argv[3])
    elif cmd == "detect":
        detect(int(sys.argv[2]))
    elif cmd == "maps":
        args = sys.argv[3:]
        if args and args[0] == "--solo-sst":
            maps(int(sys.argv[2]), args[1:], modes=("temperature",))
        else:
            maps(int(sys.argv[2]), args)

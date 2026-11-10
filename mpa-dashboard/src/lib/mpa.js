import mpas from '../data/mpas.json'
import mpaYears from '../data/mpa_years.json'
import regionYears from '../data/region_years.json'

export { mpas, regionYears }

export const YEARS = regionYears.years
export const YEAR_FIRST = YEARS[0]
export const YEAR_LAST = YEARS.at(-1)
export const N_SUMMERS = YEARS.length
export const DATA_PERIOD = `${YEAR_FIRST}–${YEAR_LAST}`
export const CLIM_PERIOD = regionYears.meta.clim.join('–')

// MEOW ecoregions (Spalding et al. 2007), west to east — same names as the T-MEDNet platform
export const ECOREGIONS = [
  'Alboran Sea', 'Western Mediterranean', 'Adriatic Sea', 'Ionian Sea',
  'Tunisian Plateau/Gulf of Sidra', 'Aegean Sea', 'Levantine Sea',
]
export const REGIONS = ['Mediterranean', ...ECOREGIONS]

export const CAT_NAMES = ['None', 'Moderate', 'Strong', 'Severe', 'Extreme']
export const CAT_COLOR = { 0: '#5aab6e', 1: '#f0c040', 2: '#e8934a', 3: '#d94f3d', 4: '#8b0000' }
export const catLabel = c => (c === null || c === undefined ? '—' : CAT_NAMES[c] ?? '—')
export const catTextColor = c => (c === 1 ? '#8a6500' : CAT_COLOR[c])

export const NO_DATA_COLOR = '#b0b8c4'

// Summer MHW frequency bands (% of summers) — 5-point steps that split the 1982–2025 MPA values (43–84%) evenly
export const FREQ_BANDS = [
  { id: 'f4', label: '≥ 70%', color: '#8b0000', test: p => p >= 70 },
  { id: 'f3', label: '65–70%', color: '#d94f3d', test: p => p >= 65 && p < 70 },
  { id: 'f2', label: '60–65%', color: '#e8934a', test: p => p >= 60 && p < 65 },
  { id: 'f1', label: '55–60%', color: '#f0c040', test: p => p >= 55 && p < 60 },
  { id: 'f0', label: '< 55%', color: '#4db8d8', test: p => p < 55 },
]
export const freqColor = pct => (pct === null || pct === undefined ? NO_DATA_COLOR : FREQ_BANDS.find(b => b.test(pct))?.color ?? NO_DATA_COLOR)

export const TREND_BANDS = [
  { id: 't4', label: '> 0.5', color: '#b2182b', test: t => t > 0.5 },
  { id: 't3', label: '0.4–0.5', color: '#e8934a', test: t => t > 0.4 && t <= 0.5 },
  { id: 't2', label: '0.3–0.4', color: '#f0c040', test: t => t > 0.3 && t <= 0.4 },
  { id: 't1', label: '≤ 0.3', color: '#4db8d8', test: t => t <= 0.3 },
]
export const trendColor = t => (t === null || t === undefined ? NO_DATA_COLOR : TREND_BANDS.find(b => b.test(t))?.color ?? NO_DATA_COLOR)

export const DAYS_BANDS = [
  { id: 'd0', label: '0', color: '#5aab6e', test: d => d === 0 },
  { id: 'd1', label: '1–15', color: '#f0c040', test: d => d > 0 && d <= 15 },
  { id: 'd2', label: '16–30', color: '#e8934a', test: d => d > 15 && d <= 30 },
  { id: 'd3', label: '31–60', color: '#d94f3d', test: d => d > 30 && d <= 60 },
  { id: 'd4', label: '> 60', color: '#8b0000', test: d => d > 60 },
]
export const daysColor = d => (d === null || d === undefined ? NO_DATA_COLOR : DAYS_BANDS.find(b => b.test(d))?.color ?? NO_DATA_COLOR)

export const fmt = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v) ? '—' : v.toFixed(d))
export const fmtInt = v => (v === null || v === undefined ? '—' : Math.round(v).toLocaleString('en-GB'))

export const mpaById = Object.fromEntries(mpas.map(m => [String(m.MAPAMED_ID), m]))
export const withSst = mpas.filter(m => m.SST_available)

// Annual summer indicators per MPA, keyed by MAPAMED_ID
export const yearSeries = (() => {
  const byId = {}
  const { columns, rows } = mpaYears
  for (const values of rows) {
    const r = Object.fromEntries(columns.map((c, i) => [c, values[i]]))
    const cat = r.Max_category || 0
    ;(byId[r.id] ??= []).push({
      year: r.Year,
      cat,
      catDisplay: cat === 0 ? 0.35 : cat,
      sst: r.SST_summer_mean ?? null,
      events: r.N_events ?? 0,
      days: r.Total_days ?? 0,
      maxInt: r.Max_intensity ?? null,
      cumInt: r.Cum_intensity ?? null,
      meanInt: r.Mean_intensity ?? null,
      areaPct: r.Area_pct ?? null,
    })
  }
  for (const k in byId) byId[k].sort((a, b) => a.year - b.year)
  return byId
})()

export const seriesOf = mpa => yearSeries[mpa.MAPAMED_ID] ?? []
export const yearRow = (mpa, year) => seriesOf(mpa).find(r => r.year === year) ?? null

export function maxIntensityYear(mpa) {
  const best = seriesOf(mpa).reduce((acc, r) => (r.maxInt !== null && (!acc || r.maxInt > acc.maxInt) ? r : acc), null)
  return best?.year ?? null
}

// Share (%) of MPAs with a lower value — position of an MPA among a group
export function percentile(value, values) {
  const vals = values.filter(v => v !== null && v !== undefined)
  if (value === null || value === undefined || !vals.length) return null
  return Math.round(100 * vals.filter(v => v < value).length / vals.length)
}

export const pixelText = m => (m.Pixel_method === 'polygon'
  ? `average of ${m.N_pixels} satellite pixel${m.N_pixels === 1 ? '' : 's'} inside the MPA`
  : m.Pixel_method === 'nearest' ? 'nearest satellite sea pixel (MPA smaller than a pixel)' : 'no satellite sea pixel')

// Plain-language definitions shown on mouse-over (InfoTip)
export const INFO = {
  mpas: 'Marine protected areas of the MAPAMED database (2019 edition, v2) that have a marine component.',
  countries: 'Countries with at least one MPA in the analysis.',
  period: `Daily satellite sea surface temperature, ${DATA_PERIOD} (Copernicus Marine, 0.05°). Each MPA uses the average of all satellite pixels whose centre lies inside it, or the nearest sea pixel if it is smaller than a pixel.`,
  frequency: `Percentage of summers (${DATA_PERIOD}) with at least one marine heatwave in June–September. A marine heatwave is at least 5 consecutive days above the 90th percentile of the ${CLIM_PERIOD} daily climatology (Hobday et al. 2016).`,
  meanFrequency: 'Summer MHW frequency averaged over all MPAs with satellite data.',
  severe: `MPAs that recorded at least one summer marine heatwave of category Severe or Extreme between ${YEAR_FIRST} and ${YEAR_LAST}.`,
  maxIntensity: 'Largest daily temperature excess above the climatological mean reached during a summer marine heatwave (Hobday intensity).',
  maxIntensityAll: 'Largest daily temperature excess above the climatological mean reached during a summer marine heatwave, over all MPAs and years. It is a single extreme value, not an average.',
  maxCategory: `Highest heatwave category reached in summer between ${YEAR_FIRST} and ${YEAR_LAST} (Hobday et al. 2018): Moderate, Strong, Severe or Extreme.`,
  trend: `Linear trend of the mean summer (June–September) sea surface temperature, ${DATA_PERIOD}, in °C per decade.`,
  meanTrend: `Summer sea surface temperature trend (${DATA_PERIOD}) averaged over all MPAs with satellite data. It describes the MPAs only, not the whole Mediterranean.`,
  r2: 'Share of the year-to-year variability explained by the linear trend (0 = none, 1 = all).',
  severeShare: `Percentage of MPAs with satellite data that recorded at least one Severe or Extreme summer marine heatwave (${DATA_PERIOD}).`,
  area: 'Marine area of the MPA according to MAPAMED.',
  nMpas: 'Number of MPAs in the analysis (including those without satellite data).',
  ecoregion: 'Marine ecoregion (Spalding et al. 2007, Marine Ecoregions of the World) where most of the MPA pixels lie — the same ecoregions used by the T-MEDNet platform.',
  areaPct: 'Share of the MPA surface (satellite pixels inside it) that had at least one marine heatwave day in that summer.',
  medSurface: 'Share of the sea surface (all satellite pixels of the region, weighted by area) that had at least one marine heatwave day in summer. It is the reference to compare the MPAs with their surroundings.',
  mhwDays: 'Number of days between 1 June and 30 September with a marine heatwave.',
  cumIntensity: 'Sum of the daily temperature excess above the climatological mean over the heatwaves of the summer (°C·days). It combines intensity and duration.',
  percentile: 'Position of the MPA among the other MPAs: the percentage of MPAs with a lower value.',
}

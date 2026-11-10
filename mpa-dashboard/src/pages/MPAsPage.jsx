import { useCallback, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { IconDownload } from '../components/Icons'
import InfoTip from '../components/InfoTip'
import MpaModal from '../components/MpaModal'
import {
  CAT_COLOR, CAT_NAMES, DATA_PERIOD, ECOREGIONS, INFO, NO_DATA_COLOR, YEARS, catLabel, catTextColor, fmt, freqColor,
  mpas, seriesOf, trendColor, yearRow,
} from '../lib/mpa'

function FrequencyBar({ value }) {
  if (value === null || value === undefined) return <span className="muted small">No data</span>
  const color = freqColor(value)
  return (
    <div className="share-bar">
      <div className="share-track"><div style={{ width: `${value}%`, background: color }} /></div>
      <span style={{ color }}>{value}%</span>
    </div>
  )
}

function CatBadge({ cat }) {
  if (cat === null || cat === undefined) return <span className="badge badge-no-sst">No data</span>
  if (!cat) return <span className="badge badge-none">No MHW</span>
  return <span className="badge" style={{ background: `${CAT_COLOR[cat]}22`, color: catTextColor(cat) }}>{catLabel(cat)}</span>
}

const DESIG_TYPES = ['all', 'National', 'International', 'Regional']
const TEXT_COLS = ['NAME', 'Country', 'Ecoregion']
const CAT_KEYS = ['c4', 'c3', 'c2', 'c1', 'c0', 'nd']
const keyColor = k => (k === 'nd' ? NO_DATA_COLOR : CAT_COLOR[Number(k[1])])
const keyLabel = k => (k === 'nd' ? 'No satellite data' : k === 'c0' ? 'No MHW' : CAT_NAMES[Number(k[1])])

// Highest heatwave category of an MPA in the chosen period (whole period or one summer); null = no data
const catIn = (m, period) => {
  if (!m.SST_available) return null
  if (period === 'all') return m.Max_category_ever ?? 0
  return yearRow(m, period)?.cat ?? null
}
const catKey = c => (c === null || c === undefined ? 'nd' : `c${c}`)

const num = (v, d, unit = '') => (v === null || v === undefined ? '—' : <><strong>{fmt(v, d)}</strong>{unit}</>)

const PERIOD_COLUMNS = [
  { key: 'freq', label: 'Years with MHW', info: INFO.frequency, get: m => m.Pct_MHW, render: v => <FrequencyBar value={v} /> },
  { key: 'maxInt', label: 'Max. intensity', info: INFO.maxIntensity, get: m => m.Max_intensity_ever, render: v => num(v, 1, ' °C'), numeric: true },
  { key: 'cat', label: 'Max. category', info: INFO.maxCategory, get: m => catIn(m, 'all'), render: v => <CatBadge cat={v} /> },
  {
    key: 'trend', label: 'Trend °C/dec', info: INFO.trend, get: m => m.Warming_trend_per_decade, numeric: true,
    render: v => (v === null || v === undefined ? '—' : <strong style={{ color: trendColor(v) }}>{v > 0 ? '+' : ''}{fmt(v)}</strong>),
  },
]
const yearColumns = year => [
  { key: 'cat', label: 'Category', info: INFO.maxCategory, get: m => catIn(m, year), render: v => <CatBadge cat={v} /> },
  { key: 'days', label: 'MHW days', info: INFO.mhwDays, get: m => yearRow(m, year)?.days ?? null, render: v => num(v, 0), numeric: true },
  { key: 'area', label: 'Area affected', info: INFO.areaPct, get: m => yearRow(m, year)?.areaPct ?? null, render: v => num(v, 0, '%'), numeric: true },
  { key: 'maxInt', label: 'Max. intensity', info: INFO.maxIntensity, get: m => yearRow(m, year)?.maxInt ?? null, render: v => num(v, 1, ' °C'), numeric: true },
  { key: 'sst', label: 'Summer SST', info: 'Mean sea surface temperature from 1 June to 30 September.', get: m => yearRow(m, year)?.sst ?? null, render: v => num(v, 1, ' °C'), numeric: true },
]

const EXPORT_COLUMNS = [
  ['MAPAMED ID', m => m.MAPAMED_ID],
  ['MPA', m => m.NAME, 40],
  ['Country', m => m.Country, 14],
  ['Ecoregion (MEOW)', m => m.Ecoregion, 24],
  ['Designation type', m => m.DESIG_TYPE],
  ['Designation', m => m.DESIG_ENG, 36],
  ['Year designated', m => m.STATUS_YR],
  ['Marine area (km²)', m => m.GIS_M_AREA],
  ['Latitude', m => m.Lat],
  ['Longitude', m => m.Lon],
  ['Satellite pixels', m => m.N_pixels],
  ['Pixel method', m => m.Pixel_method],
  [`Summers with data (${DATA_PERIOD})`, m => m.Years_with_data],
  ['Summers with MHW', m => m.Years_with_MHW],
  ['Summer MHW frequency (%)', m => m.Pct_MHW],
  ['Max. MHW category', m => (m.Max_category_ever ? catLabel(m.Max_category_ever) : null)],
  ['Max. MHW intensity (°C)', m => m.Max_intensity_ever],
  ['Summer SST trend (°C/decade)', m => m.Warming_trend_per_decade],
  ['Trend R²', m => m.Trend_R2],
  ['Trend p-value', m => m.Trend_p],
]
const exportYearColumns = year => [
  [`MHW category ${year}`, m => { const c = catIn(m, year); return c === null ? null : (c ? CAT_NAMES[c] : 'No MHW') }],
  [`MHW days ${year}`, m => yearRow(m, year)?.days],
  [`Area affected ${year} (%)`, m => yearRow(m, year)?.areaPct],
  [`Max. intensity ${year} (°C)`, m => yearRow(m, year)?.maxInt],
  [`Cum. intensity ${year} (°C·days)`, m => yearRow(m, year)?.cumInt],
  [`Mean summer SST ${year} (°C)`, m => yearRow(m, year)?.sst],
]
const ANNUAL_COLUMNS = [
  ['MAPAMED ID', r => r.m.MAPAMED_ID],
  ['MPA', r => r.m.NAME, 40],
  ['Country', r => r.m.Country, 14],
  ['Ecoregion (MEOW)', r => r.m.Ecoregion, 24],
  ['Summer', r => r.r.year, 10],
  ['MHW category', r => (r.r.cat ? CAT_NAMES[r.r.cat] : 'No MHW')],
  ['MHW events', r => r.r.events],
  ['MHW days', r => r.r.days],
  ['Area affected (%)', r => r.r.areaPct],
  ['Max. intensity (°C)', r => r.r.maxInt],
  ['Mean intensity (°C)', r => r.r.meanInt],
  ['Cum. intensity (°C·days)', r => r.r.cumInt],
  ['Mean summer SST (°C)', r => r.r.sst],
]

async function downloadExcel(rows, cols, fileName) {
  const { default: writeExcelFile } = await import('write-excel-file/browser')
  const columns = cols.map(([header, get, width]) => ({
    header: { value: header, fontWeight: 'bold' },
    cell: x => ({ value: get(x) ?? null }),
    width: width ?? 16,
  }))
  await writeExcelFile(rows, { columns }).toFile(fileName)
}

// Clickable row of a breakdown: name, stacked bar of categories, count
function BreakdownRow({ name, counts, total, active, selectedKey, onClick }) {
  const withMhw = ['c1', 'c2', 'c3', 'c4'].reduce((s, k) => s + (counts[k] || 0), 0)
  const shown = selectedKey ? counts[selectedKey] || 0 : withMhw
  return (
    <button className={`bd-row${active ? ' on' : ''}`} onClick={onClick} aria-pressed={active}>
      <span className="bd-name" title={name}>{name}</span>
      <span className="bd-bar">
        {CAT_KEYS.filter(k => counts[k]).map(k => (
          <i key={k} style={{ width: `${(100 * counts[k]) / total}%`, background: keyColor(k), opacity: selectedKey && selectedKey !== k ? 0.18 : 1 }} />
        ))}
      </span>
      <span className="bd-count">{shown}<span className="muted">/{total}</span></span>
    </button>
  )
}

function Breakdown({ title, groups, active, selectedKey, onPick }) {
  return (
    <div className="bd">
      <h3 className="bd-title">{title}</h3>
      <div className="bd-list">
        {groups.map(g => (
          <BreakdownRow key={g.name} name={g.name} counts={g.counts} total={g.total} active={active === g.name}
            selectedKey={selectedKey} onClick={() => onPick(active === g.name ? 'all' : g.name)} />
        ))}
      </div>
    </div>
  )
}

const countBy = (list, period) => {
  const c = {}
  list.forEach(m => { const k = catKey(catIn(m, period)); c[k] = (c[k] || 0) + 1 })
  return c
}
const groupCounts = (list, field, period, order) => {
  const g = {}
  list.forEach(m => { if (m[field]) (g[m[field]] ??= []).push(m) })
  const names = order ?? Object.keys(g).sort((a, b) => g[b].length - g[a].length)
  return names.filter(n => g[n]).map(n => ({ name: n, total: g[n].length, counts: countBy(g[n], period) }))
}

export default function MPAsPage() {
  const [params, setParams] = useSearchParams()
  const period = YEARS.includes(Number(params.get('year'))) ? Number(params.get('year')) : 'all'
  const cat = CAT_KEYS.includes(params.get('cat')) ? params.get('cat') : null
  const eco = params.get('eco') ?? 'all'
  const country = params.get('country') ?? 'all'
  const desigType = params.get('desig') ?? 'all'
  const setParam = useCallback(changes => {
    setParams(prev => {
      const next = new URLSearchParams(prev)
      Object.entries(changes).forEach(([k, v]) => (v === null || v === 'all' ? next.delete(k) : next.set(k, v)))
      return next
    }, { replace: true })
  }, [setParams])

  const [search, setSearch] = useState('')
  const [sort, setSort] = useState({ col: 'freq', dir: 'desc' })
  const [open, setOpen] = useState(null)
  const [exporting, setExporting] = useState(null)

  const columns = useMemo(() => (period === 'all' ? PERIOD_COLUMNS : yearColumns(period)), [period])
  const sortCol = columns.some(c => c.key === sort.col) || TEXT_COLS.includes(sort.col) ? sort.col : columns[0].key

  // Filters other than the one being broken down, so each breakdown shows all its options
  const base = useMemo(() => {
    const q = search.toLowerCase()
    return mpas.filter(m => (desigType === 'all' || m.DESIG_TYPE === desigType) && (!q
      || m.NAME.toLowerCase().includes(q) || m.Country.toLowerCase().includes(q) || (m.DESIG_ENG || '').toLowerCase().includes(q)))
  }, [search, desigType])
  const scoped = useMemo(() => base.filter(m => (eco === 'all' || m.Ecoregion === eco) && (country === 'all' || m.Country === country)), [base, eco, country])
  const catCounts = useMemo(() => countBy(scoped, period), [scoped, period])
  const ecoGroups = useMemo(() => groupCounts(base.filter(m => country === 'all' || m.Country === country), 'Ecoregion', period, ECOREGIONS), [base, country, period])
  const countryGroups = useMemo(() => groupCounts(base.filter(m => eco === 'all' || m.Ecoregion === eco), 'Country', period), [base, eco, period])
  const countries = useMemo(() => [...new Set(mpas.map(m => m.Country))].sort(), [])

  const filtered = useMemo(() => {
    const data = cat ? scoped.filter(m => catKey(catIn(m, period)) === cat) : scoped
    const col = columns.find(c => c.key === sortCol)
    const get = col ? col.get : m => m[sortCol]
    const dir = sort.dir === 'asc' ? 1 : -1
    return [...data].sort((a, b) => {
      const av = get(a), bv = get(b)
      if (av === null || av === undefined) return bv === null || bv === undefined ? 0 : 1
      if (bv === null || bv === undefined) return -1
      if (typeof av === 'string') return dir * av.localeCompare(bv)
      return dir * (av - bv)
    })
  }, [scoped, cat, period, columns, sortCol, sort.dir])

  const toggleSort = col => setSort(s => (col === sortCol
    ? { col, dir: s.dir === 'asc' ? 'desc' : 'asc' }
    : { col, dir: TEXT_COLS.includes(col) ? 'asc' : 'desc' }))
  const th = (col, label, info) => (
    <th key={col} onClick={() => toggleSort(col)} className="sortable" aria-sort={sortCol === col ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}>
      {label} {sortCol === col ? (sort.dir === 'asc' ? '↑' : '↓') : <span className="sort-hint">↕</span>}
      {info && <span onClick={e => e.stopPropagation()}><InfoTip text={info} align="right" /></span>}
    </th>
  )

  const fileStem = `MPA_MHW_Mediterranean_${period === 'all' ? DATA_PERIOD.replace('–', '-') : `summer${period}`}`
  const exportTable = async () => {
    setExporting('table')
    try {
      await downloadExcel(filtered, period === 'all' ? EXPORT_COLUMNS : [...EXPORT_COLUMNS, ...exportYearColumns(period)], `${fileStem}.xlsx`)
    } finally { setExporting(null) }
  }
  const exportAnnual = async () => {
    setExporting('annual')
    try {
      const rows = filtered.flatMap(m => seriesOf(m).map(r => ({ m, r })))
      await downloadExcel(rows, ANNUAL_COLUMNS, `MPA_MHW_Mediterranean_annual_${DATA_PERIOD.replace('–', '-')}.xlsx`)
    } finally { setExporting(null) }
  }

  const mapLink = useMemo(() => {
    const q = new URLSearchParams()
    if (period === 'all') q.set('view', 'maxcat')
    else { q.set('view', 'cat'); q.set('year', period) }
    if (cat) q.set('cls', cat === 'nd' ? 'none' : cat)
    if (eco !== 'all') q.set('eco', eco)
    if (country !== 'all') q.set('country', country)
    return `/map?${q}`
  }, [period, cat, eco, country])

  const periodLabel = period === 'all' ? `${DATA_PERIOD} (highest category)` : `summer ${period}`
  const activeFilters = [
    cat && [`${keyLabel(cat)}`, () => setParam({ cat: null })],
    eco !== 'all' && [eco, () => setParam({ eco: null })],
    country !== 'all' && [country, () => setParam({ country: null })],
  ].filter(Boolean)

  return (
    <div className="page">
      <h1 className="page-title">Marine Protected Areas</h1>
      <p className="page-lead">
        Choose a period, then click a heatwave category, an ecoregion or a country to filter the table.
        Click a column to sort and a row to open the MPA sheet.
      </p>

      <section className="panel guide">
        <div className="panel-head">
          <h2>MPAs by highest summer heatwave category <InfoTip text={INFO.maxCategory} /></h2>
          <div className="year-stepper">
            <select className="filter-select" value={period} aria-label="Period"
              onChange={e => setParam({ year: e.target.value === 'all' ? null : e.target.value })}>
              <option value="all">Whole period {DATA_PERIOD}</option>
              {[...YEARS].reverse().map(y => <option key={y} value={y}>Summer {y}</option>)}
            </select>
          </div>
        </div>

        <div className="cat-chips" role="group" aria-label="Heatwave category">
          {CAT_KEYS.map(k => {
            const n = catCounts[k] || 0
            if (!n && (k === 'nd' || k === 'c0')) return null
            return (
              <button key={k} className={`cat-chip${cat === k ? ' on' : ''}`} aria-pressed={cat === k} disabled={!n}
                style={{ '--chip': keyColor(k) }} onClick={() => setParam({ cat: cat === k ? null : k })}>
                <i />{keyLabel(k)}<b>{n.toLocaleString('en-GB')}</b>
              </button>
            )
          })}
        </div>
        <p className="panel-note">
          {period === 'all'
            ? `Highest category reached in any summer of ${DATA_PERIOD}.`
            : `Highest category reached in summer ${period} (1 June–30 September). "No MHW": no heatwave that summer.`}
        </p>

        <div className="guide-grid">
          <Breakdown title="By ecoregion" groups={ecoGroups} active={eco} selectedKey={cat} onPick={v => setParam({ eco: v })} />
          <Breakdown title="By country" groups={countryGroups} active={country} selectedKey={cat} onPick={v => setParam({ country: v })} />
        </div>
        <p className="panel-note">
          Bars: share of the MPAs of each ecoregion or country by category ({periodLabel}). Numbers: MPAs
          {cat ? ` in the selected category (${keyLabel(cat)})` : ' with a heatwave'} / all MPAs.
        </p>
      </section>

      <div className="filter-bar">
        <input className="search-input" placeholder="Search by name, country or designation…" value={search}
          onChange={e => setSearch(e.target.value)} style={{ flex: '1 1 220px' }} aria-label="Search MPAs" />
        <select className="filter-select" value={eco} onChange={e => setParam({ eco: e.target.value })} aria-label="Ecoregion">
          <option value="all">All ecoregions</option>
          {ECOREGIONS.map(e => <option key={e} value={e}>{e}</option>)}
        </select>
        <select className="filter-select" value={country} onChange={e => setParam({ country: e.target.value })} aria-label="Country">
          <option value="all">All countries</option>
          {countries.map(c => <option key={c} value={c}>{c}</option>)}
        </select>
        <select className="filter-select" value={desigType} onChange={e => setParam({ desig: e.target.value })} aria-label="Designation type">
          {DESIG_TYPES.map(t => <option key={t} value={t}>{t === 'all' ? 'All designation types' : t}</option>)}
        </select>
      </div>

      <div className="table-toolbar">
        <span className="muted small">
          <strong className="ink">{filtered.length.toLocaleString('en-GB')}</strong> of {mpas.length.toLocaleString('en-GB')} MPAs · {periodLabel}
        </span>
        {activeFilters.map(([label, clear]) => (
          <button key={label} className="filter-chip" onClick={clear} aria-label={`Remove filter ${label}`}>{label} ✕</button>
        ))}
        <span className="toolbar-spacer" />
        <Link to={mapLink} className="btn-ghost">Show on map →</Link>
        <button className="btn-download" onClick={exportTable} disabled={!!exporting || !filtered.length}>
          <IconDownload width={16} height={16} />
          {exporting === 'table' ? 'Preparing…' : 'Excel: table'}
        </button>
        <button className="btn-download secondary" onClick={exportAnnual} disabled={!!exporting || !filtered.length}
          title={`One row per MPA and summer, ${DATA_PERIOD}`}>
          <IconDownload width={16} height={16} />
          {exporting === 'annual' ? 'Preparing…' : 'Excel: every summer'}
        </button>
      </div>

      <div className="table-wrap">
        <table className="dense">
          <thead>
            <tr>
              {th('NAME', 'MPA')}
              {th('Country', 'Country')}
              {th('Ecoregion', 'Ecoregion', INFO.ecoregion)}
              {columns.map(c => th(c.key, c.label, c.info))}
            </tr>
          </thead>
          <tbody>
            {filtered.map(m => (
              <tr key={m.MAPAMED_ID} className="row-link" onClick={() => setOpen(m)}>
                <td className="cell-name" title={`${m.NAME}${m.DESIG_ENG ? ` — ${m.DESIG_ENG}` : ''}`}>
                  {m.NAME}
                  {m.DESIG_ENG && <span className="cell-sub">{m.DESIG_ENG}</span>}
                </td>
                <td style={{ whiteSpace: 'nowrap' }}>{m.Country}</td>
                <td className="small muted" style={{ whiteSpace: 'nowrap' }}>{m.Ecoregion ?? '—'}</td>
                {columns.map(c => <td key={c.key} className={c.numeric ? 'num' : undefined}>{c.render(c.get(m))}</td>)}
              </tr>
            ))}
            {!filtered.length && <tr><td colSpan={3 + columns.length} className="muted">No MPA matches these filters.</td></tr>}
          </tbody>
        </table>
      </div>

      {open && <MpaModal mpa={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

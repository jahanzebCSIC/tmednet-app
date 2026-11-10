import { useMemo, useState } from 'react'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import InfoTip from '../components/InfoTip'
import MpaModal from '../components/MpaModal'
import {
  CAT_COLOR, DATA_PERIOD, ECOREGIONS, INFO, YEARS, catLabel, catTextColor, fmt, freqColor, seriesOf,
  trendColor, withSst,
} from '../lib/mpa'

// Year-based heatwave indicators: value of a summer row, formatting and help text
const YEAR_INDICATORS = {
  maxInt: { label: 'Highest intensity', unit: '°C', get: r => r.maxInt, fmt: v => `${fmt(v)} °C`, info: INFO.maxIntensity },
  days: { label: 'Heatwave days', unit: 'days', get: r => (r.days > 0 ? r.days : null), fmt: v => `${v} d`, info: INFO.mhwDays },
  cumInt: { label: 'Cumulative intensity', unit: '°C·d', get: r => r.cumInt, fmt: v => `${fmt(v, 1)} °C·d`, info: INFO.cumIntensity },
  areaPct: { label: 'Area affected', unit: '%', get: r => (r.areaPct > 0 ? r.areaPct : null), fmt: v => `${fmt(v, 0)}%`, info: INFO.areaPct },
  cat: { label: 'Highest category', unit: '', get: r => (r.cat > 0 ? r.cat + (r.maxInt ?? 0) / 100 : null), fmt: v => catLabel(Math.floor(v)), info: INFO.maxCategory },
}

const BAR_INDICATORS = {
  trend: { label: 'Warming trend (°C/decade)', field: 'Warming_trend_per_decade', color: trendColor, fmt: v => `+${fmt(v)} °C/dec`, short: v => `+${fmt(v)}`, info: INFO.trend },
  freq: { label: 'Summer MHW frequency (%)', field: 'Pct_MHW', color: freqColor, fmt: v => `${v}%`, short: v => `${v}%`, info: INFO.frequency },
  maxInt: { label: 'Highest intensity (°C)', field: 'Max_intensity_ever', color: () => '#d94f3d', fmt: v => `${fmt(v, 1)} °C`, short: v => fmt(v, 1), info: INFO.maxIntensity },
}

function RankingBars({ rows, ind, onOpen, title }) {
  const data = rows.map(m => ({ name: m.NAME, value: m[ind.field], mpa: m }))
  return (
    <div className="ranking-col">
      <h3 className="chart-title">{title} · {ind.label}</h3>
      <ResponsiveContainer width="100%" height={Math.max(160, data.length * 18 + 30)}>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 44, bottom: 0, left: 0 }} barCategoryGap={2}>
          <XAxis type="number" hide domain={[0, 'dataMax']} />
          <YAxis type="category" dataKey="name" width={210} tick={{ fontSize: 10.5 }} interval={0}
            tickFormatter={n => (n.length > 32 ? `${n.slice(0, 31)}…` : n)} />
          <Tooltip formatter={v => [ind.fmt(v), ind.label]} labelFormatter={(l, p) => `${l} · ${p?.[0]?.payload?.mpa?.Country ?? ''}`} />
          <Bar dataKey="value" cursor="pointer" onClick={d => onOpen(d.payload?.mpa ?? d.mpa)} isAnimationActive={false}
            label={{ position: 'right', fontSize: 10, fill: 'var(--ink-60)', formatter: v => ind.short(v) }}>
            {data.map(d => <Cell key={d.mpa.MAPAMED_ID} fill={ind.color(d.value)} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function RankingsPage() {
  const [open, setOpen] = useState(null)
  const [indicator, setIndicator] = useState('maxInt')
  const [period, setPeriod] = useState('all')
  const [eco, setEco] = useState('all')
  const [topN, setTopN] = useState(20)
  const [barInd, setBarInd] = useState('trend')
  const [barEco, setBarEco] = useState('all')
  const [barN, setBarN] = useState(25)

  const ind = YEAR_INDICATORS[indicator]
  const pool = useMemo(() => withSst.filter(m => eco === 'all' || m.Ecoregion === eco), [eco])

  const top = useMemo(() => {
    const scored = pool.map(m => {
      const rows = seriesOf(m).filter(r => period === 'all' || r.year === Number(period))
      let best = null
      for (const r of rows) {
        const v = ind.get(r)
        if (v !== null && v !== undefined && (!best || v > best.v)) best = { v, r }
      }
      return best && { m, ...best }
    }).filter(Boolean)
    return scored.sort((a, b) => b.v - a.v).slice(0, topN)
  }, [pool, period, ind, topN])

  const bar = BAR_INDICATORS[barInd]
  const sorted = useMemo(() => withSst
    .filter(m => (barEco === 'all' || m.Ecoregion === barEco) && m[bar.field] !== null && m[bar.field] !== undefined)
    .sort((a, b) => b[bar.field] - a[bar.field]), [bar, barEco])
  const highest = sorted.slice(0, barN)
  const lowest = sorted.slice(-barN).reverse()

  return (
    <div className="page">
      <h1 className="page-title">Rankings</h1>
      <p className="page-lead">
        The MPAs with the most extreme summer marine heatwaves and the strongest or weakest warming, in the whole
        Mediterranean or in one ecoregion. Click an MPA to open its sheet.
      </p>

      <section className="panel">
        <div className="panel-head">
          <h2>Top MPAs by heatwave indicator <InfoTip text={ind.info} /></h2>
        </div>
        <div className="filter-bar">
          <select className="filter-select" value={indicator} onChange={e => setIndicator(e.target.value)} aria-label="Indicator">
            {Object.entries(YEAR_INDICATORS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <select className="filter-select" value={period} onChange={e => setPeriod(e.target.value)} aria-label="Period">
            <option value="all">Whole period ({DATA_PERIOD}) — worst summer</option>
            {[...YEARS].reverse().map(y => <option key={y} value={y}>Summer {y}</option>)}
          </select>
          <select className="filter-select" value={eco} onChange={e => setEco(e.target.value)} aria-label="Ecoregion">
            <option value="all">All ecoregions</option>
            {ECOREGIONS.map(e => <option key={e} value={e}>{e}</option>)}
          </select>
          <select className="filter-select" value={topN} onChange={e => setTopN(Number(e.target.value))} aria-label="Number of MPAs">
            {[10, 20, 50].map(n => <option key={n} value={n}>Top {n}</option>)}
          </select>
        </div>
        <div className="table-wrap">
          <table className="dense">
            <thead>
              <tr><th>#</th><th>MPA</th><th>Country</th><th>Ecoregion</th><th>{ind.label}</th>{period === 'all' && <th>Summer</th>}<th>Category</th></tr>
            </thead>
            <tbody>
              {top.map(({ m, v, r }, i) => (
                <tr key={m.MAPAMED_ID} className="row-link" onClick={() => setOpen(m)}>
                  <td className="num muted">{i + 1}</td>
                  <td className="cell-name" title={m.NAME}>{m.NAME}{m.DESIG_ENG && <span className="cell-sub">{m.DESIG_ENG}</span>}</td>
                  <td>{m.Country}</td>
                  <td className="small muted">{m.Ecoregion ?? '—'}</td>
                  <td className="num"><strong>{ind.fmt(v)}</strong></td>
                  {period === 'all' && <td className="num">{r.year}</td>}
                  <td>{r.cat ? <span className="badge" style={{ background: `${CAT_COLOR[r.cat]}22`, color: catTextColor(r.cat) }}>{catLabel(r.cat)}</span> : '—'}</td>
                </tr>
              ))}
              {!top.length && <tr><td colSpan={7} className="muted">No MPA had a summer heatwave with this filter.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Highest and lowest values <InfoTip text={bar.info} /></h2>
        </div>
        <div className="filter-bar">
          <select className="filter-select" value={barInd} onChange={e => setBarInd(e.target.value)} aria-label="Indicator">
            {Object.entries(BAR_INDICATORS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <select className="filter-select" value={barEco} onChange={e => setBarEco(e.target.value)} aria-label="Ecoregion">
            <option value="all">All ecoregions</option>
            {ECOREGIONS.map(e => <option key={e} value={e}>{e}</option>)}
          </select>
          <select className="filter-select" value={barN} onChange={e => setBarN(Number(e.target.value))} aria-label="Number of MPAs">
            {[15, 25, 50, 100].map(n => <option key={n} value={n}>{n} highest / {n} lowest</option>)}
          </select>
          <span className="muted small">{sorted.length.toLocaleString('en-GB')} MPAs · {DATA_PERIOD}</span>
        </div>
        <div className="ranking-grid">
          <RankingBars rows={highest} ind={bar} onOpen={setOpen} title={`${barN} highest`} />
          <RankingBars rows={lowest} ind={bar} onOpen={setOpen} title={`${barN} lowest`} />
        </div>
        <p className="panel-note">Values for the whole period {DATA_PERIOD}. The map can show the same indicator with a colour code for every MPA.</p>
      </section>

      {open && <MpaModal mpa={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

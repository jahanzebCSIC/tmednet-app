import { useMemo, useState } from 'react'
import { Bar, BarChart, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import {
  CAT_COLOR, CAT_NAMES, DATA_PERIOD, INFO, N_SUMMERS, catLabel, fmt, maxIntensityYear, percentile, pixelText,
  seriesOf, withSst,
} from '../lib/mpa'
import { IconShield, IconTrend, IconWave } from './Icons'
import InfoTip from './InfoTip'
import { StatGroup, StatTile } from './StatTiles'

const ROMAN = ['', 'I', 'II', 'III', 'IV']

// Regression line through the mean point with the stored slope (°C/decade)
function trendLine(rows, trend) {
  if (!rows.length || trend === null || trend === undefined) return null
  const xs = rows.map(r => r.year)
  const xMid = xs.reduce((a, b) => a + b, 0) / xs.length
  const yMid = rows.reduce((a, r) => a + r.sst, 0) / rows.length
  const slope = trend / 10
  return [
    { x: xs[0], y: yMid + slope * (xs[0] - xMid) },
    { x: xs.at(-1), y: yMid + slope * (xs.at(-1) - xMid) },
  ]
}

function YearPanel({ row, isLatest }) {
  if (!row) return null
  const items = [
    ['Category', row.cat ? <span key="cat" style={{ color: CAT_COLOR[row.cat], fontWeight: 700 }}>{CAT_NAMES[row.cat]}</span> : 'No MHW'],
    ['MHW days', row.days],
    ['Area affected', row.areaPct !== null ? `${fmt(row.areaPct, 0)}%` : '—'],
    ['Max. intensity', row.maxInt !== null ? `${fmt(row.maxInt)} °C` : '—'],
    ['Cum. intensity', row.cumInt !== null ? `${fmt(row.cumInt, 1)} °C·d` : '—'],
    ['Mean summer SST', row.sst !== null ? `${fmt(row.sst)} °C` : '—'],
  ]
  return (
    <div className="year-panel">
      <div className="year-panel-title">Summer {row.year}{isLatest && <span> · latest year</span>}</div>
      <dl className="year-panel-grid">
        {items.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>
    </div>
  )
}

function PositionRow({ label, value, field, mpa }) {
  const med = percentile(value, withSst.map(m => m[field]))
  const eco = mpa.Ecoregion ? percentile(value, withSst.filter(m => m.Ecoregion === mpa.Ecoregion).map(m => m[field])) : null
  if (med === null) return null
  return (
    <div className="position-row">
      <div className="position-label">{label}</div>
      <div className="position-bars">
        <div><span>Mediterranean</span><div className="pos-track"><i style={{ left: `${med}%` }} /></div><b>{med}%</b></div>
        {eco !== null && <div><span>{mpa.Ecoregion}</span><div className="pos-track"><i style={{ left: `${eco}%` }} /></div><b>{eco}%</b></div>}
      </div>
    </div>
  )
}

export default function MpaDetail({ mpa }) {
  const rows = seriesOf(mpa)
  const latest = rows.at(-1) ?? null
  const [selected, setSelected] = useState(null)
  const shown = selected ?? latest
  const hasSst = !!mpa.SST_available
  const sstRows = useMemo(() => rows.filter(r => r.sst !== null), [rows])
  const peakYear = maxIntensityYear(mpa)
  const trend = mpa.Warming_trend_per_decade
  const trendSegment = trendLine(sstRows, trend)

  return (
    <div className="mpa-detail">
      <header className="mpa-detail-head">
        <h2>{mpa.NAME}</h2>
        <p>{[mpa.Country, mpa.Ecoregion, mpa.DESIG_ENG, mpa.STATUS_YR ? `designated ${mpa.STATUS_YR}` : null].filter(Boolean).join(' · ')}</p>
      </header>

      <div className="stat-groups">
        <StatGroup tone="base" icon={<IconShield />} title="MPA">
          <StatTile value={mpa.GIS_M_AREA != null ? `${fmt(mpa.GIS_M_AREA, 1)} km²` : '—'} label="Marine area" info={INFO.area} />
          <StatTile value={hasSst ? DATA_PERIOD : 'No data'} label="Satellite SST" info={INFO.period} sub={pixelText(mpa)} />
        </StatGroup>
        {hasSst && (
          <StatGroup tone="mhw" icon={<IconWave />} title="Summer marine heatwaves">
            <StatTile value={`${mpa.Pct_MHW}%`} label="Summers with MHW" info={INFO.frequency}
              sub={`${mpa.Years_with_MHW} of ${N_SUMMERS} summers`} />
            <StatTile value={catLabel(mpa.Max_category_ever)} label="Max. category" info={INFO.maxCategory}
              valueColor={CAT_COLOR[mpa.Max_category_ever]} />
            <StatTile value={`${fmt(mpa.Max_intensity_ever, 1)} °C`} label="Max. intensity" info={INFO.maxIntensity}
              sub={peakYear ? `summer ${peakYear}` : null} />
          </StatGroup>
        )}
        {hasSst && (
          <StatGroup tone="warm" icon={<IconTrend />} title="Warming">
            <StatTile value={`${trend > 0 ? '+' : ''}${fmt(trend)} °C/dec`} label="Summer SST trend" info={INFO.trend}
              sub={`R² ${fmt(mpa.Trend_R2)}`} />
          </StatGroup>
        )}
      </div>

      {hasSst && (
        <section className="position-block">
          <h4 className="chart-title">Position among MPAs <InfoTip text={INFO.percentile} /></h4>
          <PositionRow label="Summer MHW frequency" value={mpa.Pct_MHW} field="Pct_MHW" mpa={mpa} />
          <PositionRow label="Highest intensity" value={mpa.Max_intensity_ever} field="Max_intensity_ever" mpa={mpa} />
          <PositionRow label="Warming trend" value={trend} field="Warming_trend_per_decade" mpa={mpa} />
        </section>
      )}

      {!hasSst && <p className="mpa-detail-empty">No satellite temperature data is available for this MPA.</p>}

      {rows.length > 0 && (
        <>
          <h4 className="chart-title">Highest summer heatwave category per year</h4>
          <ResponsiveContainer width="100%" height={120}>
            <BarChart data={rows} margin={{ top: 4, right: 6, bottom: 0, left: -24 }} onMouseLeave={() => setSelected(null)}>
              <XAxis dataKey="year" tick={{ fontSize: 10 }} minTickGap={18} />
              <YAxis domain={[0, 4]} ticks={[1, 2, 3, 4]} tickFormatter={v => ROMAN[v]} tick={{ fontSize: 10 }} />
              <Bar dataKey="catDisplay" radius={[2, 2, 0, 0]} cursor="pointer" onMouseEnter={d => setSelected(d?.payload ?? d)}>
                {rows.map(r => <Cell key={r.year} fill={r === shown ? '#1a6b8a' : CAT_COLOR[r.cat]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div className="cat-legend">
            {[1, 2, 3, 4].map(c => <span key={c}><i style={{ background: CAT_COLOR[c] }} />{ROMAN[c]} {CAT_NAMES[c]}</span>)}
            <span><i style={{ background: CAT_COLOR[0] }} />No MHW</span>
          </div>
          <YearPanel row={shown} isLatest={!selected} />

          {sstRows.length > 0 && (
            <>
              <h4 className="chart-title">Mean summer SST (Jun–Sep) and linear trend</h4>
              <ResponsiveContainer width="100%" height={130}>
                <LineChart data={sstRows} margin={{ top: 6, right: 6, bottom: 0, left: -18 }}>
                  <XAxis dataKey="year" tick={{ fontSize: 10 }} minTickGap={18} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10 }} tickFormatter={v => v.toFixed(1)} />
                  <Tooltip formatter={v => [`${Number(v).toFixed(2)} °C`, 'Mean summer SST']} labelFormatter={l => `Summer ${l}`} />
                  <Line type="monotone" dataKey="sst" dot={false} stroke="#2589ad" strokeWidth={2} />
                  {trendSegment && <ReferenceLine segment={trendSegment} stroke="#d94f3d" strokeDasharray="5 4" strokeWidth={1.6} />}
                </LineChart>
              </ResponsiveContainer>
              <div className="cat-legend">
                <span><i style={{ background: '#2589ad', height: 3 }} />Mean summer SST</span>
                <span><i style={{ background: '#d94f3d', height: 2 }} />Linear trend</span>
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}

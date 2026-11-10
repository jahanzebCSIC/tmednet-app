import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import InfoTip from '../components/InfoTip'
import YearlyCategoryChart from '../components/YearlyCategoryChart'
import { DATA_PERIOD, INFO, REGIONS, YEARS, YEAR_LAST, regionYears } from '../lib/mpa'

const regionLabel = r => (r === 'Mediterranean' ? 'Whole Mediterranean' : r)

function Toggle({ options, value, onChange, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([v, l]) => (
        <button key={v} aria-pressed={value === v} className={value === v ? 'on' : ''} onClick={() => onChange(v)}>{l}</button>
      ))}
    </div>
  )
}

export default function TrendsPage() {
  const [region, setRegion] = useState('Mediterranean')
  const [mpaUnit, setMpaUnit] = useState('%')
  const [surface, setSurface] = useState('sea')
  const [severity, setSeverity] = useState('all')
  const surfaceCats = severity === 'strong' ? [2, 3, 4] : [1, 2, 3, 4]
  const R = regionYears.regions[region]

  const mpaData = useMemo(() => YEARS.map((year, k) => {
    const row = { year, line: R.sea.pct_mhw[k] }
    R.mpas.by_cat[k].forEach((n, i) => { row[`c${i + 1}`] = mpaUnit === '%' ? (100 * n) / R.mpas.n : n })
    return row
  }), [R, mpaUnit])

  const area = surface === 'mpa' && R.mpa_area ? R.mpa_area : R.sea
  const surfaceData = useMemo(() => YEARS.map((year, k) => {
    const seaLine = severity === 'strong' ? R.sea.pct_cat[k].slice(1).reduce((a, b) => a + b, 0) : R.sea.pct_mhw[k]
    const row = { year, line: surface === 'mpa' ? seaLine : null }
    area.pct_cat[k].forEach((v, i) => { row[`c${i + 1}`] = v })
    return row
  }), [R, area, surface, severity])

  const compare = useMemo(() => YEARS.map((year, k) => ({
    year,
    seaSst: R.sea.sst[k], mpaSst: R.mpa_area?.sst[k] ?? null,
    seaDays: R.sea.mean_days[k], mpaDays: R.mpa_area?.mean_days[k] ?? null,
  })), [R])

  const sstTicks = useMemo(() => {
    const v = compare.flatMap(r => [r.seaSst, r.mpaSst]).filter(x => x !== null && x !== undefined)
    const lo = Math.floor(Math.min(...v)), hi = Math.ceil(Math.max(...v))
    return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)
  }, [compare])

  const placeName = region === 'Mediterranean' ? 'the Mediterranean' : `the ${region}`
  const k = YEARS.length - 1
  const lastPctMpas = Math.round((100 * R.mpas.with_mhw[k]) / R.mpas.n)
  const recent = YEARS.map((y, i) => [y, R.mpas.with_mhw[i] / R.mpas.n]).filter(([y]) => y >= YEAR_LAST - 9)
  const recentMean = Math.round(100 * recent.reduce((s, [, v]) => s + v, 0) / recent.length)
  const early = YEARS.map((y, i) => [y, R.mpas.with_mhw[i] / R.mpas.n]).filter(([y]) => y < YEARS[0] + 10)
  const earlyMean = Math.round(100 * early.reduce((s, [, v]) => s + v, 0) / early.length)

  return (
    <div className="page">
      <h1 className="page-title">Marine heatwaves year by year</h1>
      <p className="page-lead">
        How many MPAs, and how much of the sea around them, had a summer (June–September) marine heatwave each year,
        {' '}{DATA_PERIOD}. Choose a region to compare the MPAs of an ecoregion with the ecoregion as a whole.
      </p>

      <div className="filter-bar">
        <label className="field-label" htmlFor="trend-region" style={{ margin: 0 }}>Region</label>
        <select id="trend-region" className="filter-select" value={region} onChange={e => setRegion(e.target.value)}>
          {REGIONS.map(r => <option key={r} value={r}>{regionLabel(r)}</option>)}
        </select>
        <span className="muted small">{R.mpas.n.toLocaleString('en-GB')} MPAs with satellite data</span>
      </div>

      <p className="key-figures">
        In <strong>{YEAR_LAST}</strong>, <strong>{lastPctMpas}%</strong> of the MPAs in {placeName} had a summer marine
        heatwave, and <strong>{R.sea.pct_mhw[k].toFixed(0)}%</strong> of the sea surface of {placeName} was affected.
        The share of MPAs affected went from <strong>{earlyMean}%</strong> per year in {YEARS[0]}–{YEARS[0] + 9} to
        {' '}<strong>{recentMean}%</strong> in {YEAR_LAST - 9}–{YEAR_LAST}.
      </p>

      <section className="panel">
        <div className="panel-head">
          <h2>MPAs with a summer marine heatwave, by highest category <InfoTip text={INFO.frequency} /></h2>
          <Toggle label="Unit" value={mpaUnit} onChange={setMpaUnit} options={[['%', '% of MPAs'], ['n', 'Number of MPAs']]} />
        </div>
        <YearlyCategoryChart data={mpaData} unit={mpaUnit} lineLabel={mpaUnit === '%' ? `% of ${region === 'Mediterranean' ? 'Mediterranean' : 'ecoregion'} sea surface with MHW` : null} />
        <p className="panel-note">
          Bars: MPAs whose average temperature had at least one heatwave in summer, coloured by the highest category reached.
          Line: share of the whole sea surface of the region with at least one heatwave day — the surroundings of the MPAs.
        </p>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Surface affected by summer marine heatwaves, by highest category <InfoTip text={INFO.medSurface} /></h2>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
            <Toggle label="Categories" value={severity} onChange={setSeverity} options={[['all', 'All categories'], ['strong', 'Strong or higher']]} />
            <Toggle label="Surface" value={surface} onChange={setSurface} options={[['sea', 'Whole sea surface'], ['mpa', 'Surface inside MPAs']]} />
          </div>
        </div>
        <YearlyCategoryChart data={surfaceData} unit="%" cats={surfaceCats}
          lineLabel={surface === 'mpa' ? `Whole sea surface with MHW (${severity === 'strong' ? 'Strong or higher' : 'any category'})` : null} />
        <p className="panel-note">
          Share of the {surface === 'mpa' ? 'surface protected by MPAs' : 'sea surface'} of the region (area-weighted satellite pixels)
          where the highest heatwave category reached during the summer was {severity === 'strong' ? 'Strong, Severe or Extreme. Moderate events are left out to show how the most intense heatwaves have spread.' : 'Moderate, Strong, Severe or Extreme.'}
        </p>
      </section>

      <div className="two-col">
        <section className="panel">
          <div className="panel-head"><h2>Mean summer sea surface temperature</h2></div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={compare} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="#eef2f4" vertical={false} />
              <XAxis dataKey="year" tick={{ fontSize: 11 }} minTickGap={16} />
              <YAxis tick={{ fontSize: 11 }} width={44} domain={[sstTicks[0], sstTicks.at(-1)]} ticks={sstTicks}
                tickFormatter={v => `${v} °C`} />
              <Tooltip formatter={v => `${Number(v).toFixed(2)} °C`} labelFormatter={l => `Summer ${l}`} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line name="Whole sea" dataKey="seaSst" stroke="#2589ad" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line name="Inside MPAs" dataKey="mpaSst" stroke="#d94f3d" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </section>
        <section className="panel">
          <div className="panel-head"><h2>Mean heatwave days per summer <InfoTip text={INFO.mhwDays} align="right" /></h2></div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={compare} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="#eef2f4" vertical={false} />
              <XAxis dataKey="year" tick={{ fontSize: 11 }} minTickGap={16} />
              <YAxis tick={{ fontSize: 11 }} width={44} />
              <Tooltip formatter={v => `${Number(v).toFixed(1)} days`} labelFormatter={l => `Summer ${l}`} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line name="Whole sea" dataKey="seaDays" stroke="#2589ad" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line name="Inside MPAs" dataKey="mpaDays" stroke="#d94f3d" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </section>
      </div>
    </div>
  )
}

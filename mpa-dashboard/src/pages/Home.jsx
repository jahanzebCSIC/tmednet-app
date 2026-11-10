import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import tmednetLogo from '../assets/tmednet-logo.png'
import { IconCalendar, IconGlobe, IconShield, IconTrend, IconWave } from '../components/Icons'
import InfoTip from '../components/InfoTip'
import MpaModal from '../components/MpaModal'
import { StatGroup, StatTile } from '../components/StatTiles'
import YearlyCategoryChart from '../components/YearlyCategoryChart'
import {
  CAT_COLOR, CLIM_PERIOD, DATA_PERIOD, ECOREGIONS, INFO, N_SUMMERS, YEARS, YEAR_LAST, catLabel, fmt, maxIntensityYear,
  mpas, regionYears, trendColor, withSst,
} from '../lib/mpa'

function CatBadge({ cat }) {
  if (!cat) return <span className="badge badge-none">—</span>
  return <span className="badge" style={{ background: `${CAT_COLOR[cat]}22`, color: CAT_COLOR[cat] === '#f0c040' ? '#8a6500' : CAT_COLOR[cat] }}>{catLabel(cat)}</span>
}

const mean = list => (list.length ? list.reduce((a, b) => a + b, 0) / list.length : null)

const uniqueByName = list => {
  const seen = new Set()
  return list.filter(m => (seen.has(m.NAME) ? false : seen.add(m.NAME)))
}

export default function Home() {
  const [open, setOpen] = useState(null)

  const stats = useMemo(() => {
    const meanFreq = Math.round(withSst.reduce((s, m) => s + m.Pct_MHW, 0) / withSst.length)
    const severe = withSst.filter(m => (m.Max_category_ever || 0) >= 3).length
    const peak = withSst.reduce((a, m) => (m.Max_intensity_ever > (a?.Max_intensity_ever ?? -1) ? m : a), null)
    const meanTrend = withSst.reduce((s, m) => s + m.Warming_trend_per_decade, 0) / withSst.length
    return { meanFreq, severe, peak, peakYear: maxIntensityYear(peak), meanTrend, countries: new Set(mpas.map(m => m.Country)).size }
  }, [])

  const topFrequency = useMemo(() => uniqueByName([...withSst].sort((a, b) => b.Pct_MHW - a.Pct_MHW)).slice(0, 5), [])
  const topWarming = useMemo(() => uniqueByName([...withSst].sort((a, b) => b.Warming_trend_per_decade - a.Warming_trend_per_decade)).slice(0, 5), [])

  const byCountry = useMemo(() => {
    const groups = {}
    for (const m of mpas) (groups[m.Country] ??= []).push(m)
    return Object.entries(groups).map(([country, list]) => {
      const sst = list.filter(m => m.Pct_MHW !== null)
      return {
        country,
        n: list.length,
        severeShare: sst.length ? Math.round(100 * sst.filter(m => (m.Max_category_ever || 0) >= 3).length / sst.length) : null,
        meanFreq: sst.length ? Math.round(sst.reduce((s, m) => s + m.Pct_MHW, 0) / sst.length) : null,
      }
    }).sort((a, b) => b.n - a.n)
  }, [])

  const byEcoregion = useMemo(() => ECOREGIONS.map(eco => {
    const list = withSst.filter(m => m.Ecoregion === eco)
    const sea = regionYears.regions[eco]?.sea
    return {
      eco,
      n: list.length,
      meanFreq: list.length ? Math.round(mean(list.map(m => m.Pct_MHW))) : null,
      severeShare: list.length ? Math.round(100 * list.filter(m => (m.Max_category_ever || 0) >= 3).length / list.length) : null,
      meanTrend: list.length ? mean(list.map(m => m.Warming_trend_per_decade)) : null,
      seaFreq: sea ? Math.round(mean(sea.pct_mhw)) : null,
    }
  }), [])

  const med = regionYears.regions.Mediterranean
  const yearly = useMemo(() => YEARS.map((year, k) => {
    const row = { year, line: med.sea.pct_mhw[k] }
    med.mpas.by_cat[k].forEach((n, i) => { row[`c${i + 1}`] = (100 * n) / med.mpas.n })
    return row
  }), [med])
  const kLast = YEARS.length - 1
  const lastPct = Math.round((100 * med.mpas.with_mhw[kLast]) / med.mpas.n)

  return (
    <div>
      <div className="page-hero">
        <div className="hero-cat-bar">
          {['#4db8d8', '#f0c040', '#e8934a', '#d94f3d', '#8b0000'].map(c => <span key={c} style={{ background: c }} />)}
        </div>
        <div className="page-hero-inner">
          <div className="hero-top-row">
            <img src={tmednetLogo} alt="T-MEDNet" className="hero-logo" />
            <span className="hero-divider" />
            <span className="hero-eyebrow">Marine heatwaves · Mediterranean</span>
          </div>
          <h1 className="hero-title">
            {mpas.length.toLocaleString('en-GB')} marine protected areas<br />
            <span className="hero-title-accent">under the spotlight of ocean warming</span>
          </h1>
          <div className="hero-meta-row">
            <span>{DATA_PERIOD}</span>
            <span className="hero-meta-dot" />
            <span>{stats.countries} countries</span>
            <span className="hero-meta-dot" />
            <span>Copernicus SST L4 · 0.05°</span>
            <span className="hero-meta-dot" />
            <span>Hobday et al. 2016</span>
          </div>
          <div className="hero-ctas">
            <Link to="/map" className="hero-cta-primary">Open interactive map →</Link>
            <Link to="/trends" className="hero-cta-ghost">Year by year</Link>
            <Link to="/mpas" className="hero-cta-ghost">Explore all MPAs</Link>
          </div>
        </div>
      </div>

      <div className="page">
        <div className="stat-groups home">
          <StatGroup tone="base" icon={<IconShield />} title="Analysis base">
            <StatTile value={mpas.length.toLocaleString('en-GB')} label="MPAs analysed" info={INFO.mpas}
              sub={`${withSst.length.toLocaleString('en-GB')} with satellite data`} />
            <StatTile value={stats.countries} label="Countries" info={INFO.countries} />
            <StatTile value={N_SUMMERS} label="Summers of data" info={INFO.period} sub={`${DATA_PERIOD}, every MPA`} />
          </StatGroup>
          <StatGroup tone="mhw" icon={<IconWave />} title="Summer marine heatwaves (Jun–Sep)">
            <StatTile value={`${stats.meanFreq}%`} label="Mean summer MHW frequency" info={INFO.meanFrequency + ' ' + INFO.frequency} sub="% of years with MHW" />
            <StatTile value={stats.severe} label="MPAs with Severe+ MHW" info={INFO.severe} sub={`of ${withSst.length.toLocaleString('en-GB')} MPAs`} />
            <StatTile value={`${fmt(stats.peak.Max_intensity_ever, 1)} °C`} label="Highest intensity" info={INFO.maxIntensityAll}
              sub={`${stats.peak.NAME}${stats.peakYear ? `, ${stats.peakYear}` : ''}`} infoAlign="right" />
          </StatGroup>
          <StatGroup tone="warm" icon={<IconTrend />} title="Warming">
            <StatTile value={`+${fmt(stats.meanTrend)} °C`} label="Mean warming per decade" info={INFO.meanTrend} sub={`summer SST, ${DATA_PERIOD}`} infoAlign="right" />
          </StatGroup>
        </div>

        <section className="panel">
          <div className="panel-head">
            <h2>Share of MPAs with a summer marine heatwave, {DATA_PERIOD} <InfoTip text={INFO.frequency} /></h2>
            <Link to="/trends" className="panel-link">Year by year, by ecoregion →</Link>
          </div>
          <p className="key-figures">
            In summer <strong>{YEAR_LAST}</strong>, <strong>{lastPct}%</strong> of the MPAs had a marine heatwave and
            {' '}<strong>{med.sea.pct_mhw[kLast].toFixed(0)}%</strong> of the Mediterranean sea surface was affected.
          </p>
          <YearlyCategoryChart data={yearly} unit="%" height={220} lineLabel="% of Mediterranean sea surface with MHW" />
        </section>

        <h2 className="section-title">MPAs by ecoregion <InfoTip text={INFO.ecoregion} /></h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ecoregion</th>
                <th>MPAs <InfoTip text="MPAs with satellite data in the ecoregion." /></th>
                <th>Mean MHW frequency <InfoTip text={INFO.meanFrequency} /></th>
                <th>Whole sea <InfoTip text={`Share of the ecoregion sea surface with a summer marine heatwave, averaged over ${DATA_PERIOD}. Reference for the MPAs.`} /></th>
                <th>With Severe+ MHW <InfoTip text={INFO.severeShare} /></th>
                <th>Mean trend <InfoTip text={INFO.meanTrend} align="right" /></th>
              </tr>
            </thead>
            <tbody>
              {byEcoregion.map(e => (
                <tr key={e.eco}>
                  <td><Link to={`/mpas?eco=${encodeURIComponent(e.eco)}`}>{e.eco}</Link></td>
                  <td className="num">{e.n}</td>
                  <td className="num">{e.meanFreq !== null ? `${e.meanFreq}%` : '—'}</td>
                  <td className="num muted">{e.seaFreq !== null ? `${e.seaFreq}%` : '—'}</td>
                  <td>
                    {e.severeShare === null ? '—' : (
                      <div className="share-bar">
                        <div className="share-track"><div style={{ width: `${e.severeShare}%` }} /></div>
                        <span>{e.severeShare}%</span>
                      </div>
                    )}
                  </td>
                  <td className="num"><strong style={{ color: trendColor(e.meanTrend) }}>{e.meanTrend !== null ? `+${fmt(e.meanTrend)} °C/dec` : '—'}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="home-tables">
          <div>
            <h2 className="section-title">MPAs with the highest summer MHW frequency
              <InfoTip text={INFO.frequency} />
            </h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>MPA</th><th>Country</th><th>Years with MHW</th><th>Max. category</th></tr></thead>
                <tbody>
                  {topFrequency.map(m => (
                    <tr key={m.MAPAMED_ID} className="row-link" onClick={() => setOpen(m)}>
                      <td className="cell-name" title={m.NAME}>{m.NAME}</td>
                      <td>{m.Country}</td>
                      <td><strong>{m.Pct_MHW}%</strong></td>
                      <td><CatBadge cat={m.Max_category_ever} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h2 className="section-title">MPAs by country</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Country</th>
                    <th>MPAs <InfoTip text={INFO.nMpas} /></th>
                    <th>With Severe+ MHW <InfoTip text={INFO.severeShare} /></th>
                    <th>Mean MHW frequency <InfoTip text={INFO.meanFrequency} align="right" /></th>
                  </tr>
                </thead>
                <tbody>
                  {byCountry.map(c => (
                    <tr key={c.country}>
                      <td>{c.country}</td>
                      <td className="num">{c.n}</td>
                      <td>
                        {c.severeShare === null ? '—' : (
                          <div className="share-bar">
                            <div className="share-track"><div style={{ width: `${c.severeShare}%` }} /></div>
                            <span>{c.severeShare}%</span>
                          </div>
                        )}
                      </td>
                      <td className="num">{c.meanFreq !== null ? `${c.meanFreq}%` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <h2 className="section-title">MPAs with the strongest warming (summer SST linear trend, {DATA_PERIOD})
          <InfoTip text={INFO.trend} />
          <Link to="/rankings" className="panel-link">All rankings →</Link>
        </h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>MPA</th><th>Country</th><th>Trend (°C/decade)</th><th>R² <InfoTip text={INFO.r2} /></th><th>Years with MHW</th></tr>
            </thead>
            <tbody>
              {topWarming.map(m => (
                <tr key={m.MAPAMED_ID} className="row-link" onClick={() => setOpen(m)}>
                  <td className="cell-name" title={m.NAME}>{m.NAME}</td>
                  <td>{m.Country}</td>
                  <td><strong style={{ color: trendColor(m.Warming_trend_per_decade) }}>+{fmt(m.Warming_trend_per_decade)} °C</strong></td>
                  <td className="num muted">{fmt(m.Trend_R2)}</td>
                  <td><strong>{m.Pct_MHW}%</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="explainer">
          <h2 className="section-title" style={{ marginTop: 0 }}>What is a marine heatwave?</h2>
          <p>
            A marine heatwave (MHW) is a period of at least <strong>5 consecutive days</strong> in which sea surface
            temperature stays above the <strong>90th percentile of the daily climatology</strong> (here, {CLIM_PERIOD}),
            following Hobday et al. (2016). Heatwaves are classified into four categories — <strong>Moderate, Strong,
            Severe and Extreme</strong> — according to how many times the temperature excess over the climatological
            mean exceeds the local difference between the 90th percentile and the mean (Hobday et al. 2018). Temperatures
            come from the daily Copernicus Marine satellite product
            (<em>cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021</em>, 0.05° ≈ 5 km).
          </p>
          <p className="muted"><IconCalendar width={14} height={14} /> All indicators refer to summer (June–September) of {DATA_PERIOD}. <IconGlobe width={14} height={14} /> Each MPA is represented by the average of the satellite pixels inside it — see the Methodology.</p>
        </div>
      </div>

      {open && <MpaModal mpa={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

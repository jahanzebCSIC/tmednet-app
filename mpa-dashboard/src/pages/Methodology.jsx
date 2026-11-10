import {
  CLIM_PERIOD, DATA_PERIOD, ECOREGIONS, FREQ_BANDS, N_SUMMERS, YEARS, YEAR_FIRST, YEAR_LAST, fmt, mpas, regionYears, withSst,
} from '../lib/mpa'

const mean = a => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null)
const median = a => {
  const s = [...a].sort((x, y) => x - y), n = s.length
  return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : null
}
const slopePerDecade = (xs, ys) => {
  const mx = mean(xs), my = mean(ys)
  return (10 * xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0)) / xs.reduce((s, x) => s + (x - mx) ** 2, 0)
}
const n = v => v.toLocaleString('en-GB')

// Every figure quoted in the text is computed from the data files
const F = (() => {
  const med = regionYears.regions.Mediterranean
  const poly = mpas.filter(m => m.Pixel_method === 'polygon')
  const largest = poly.reduce((a, m) => (m.N_pixels > (a?.N_pixels ?? 0) ? m : a), null)
  const share = YEARS.map((y, k) => ({ y, p: (100 * med.mpas.with_mhw[k]) / med.mpas.n }))
  const last10 = share.slice(-10), first10 = share.slice(0, 10)
  const trends = withSst.map(m => m.Warming_trend_per_decade)
  const top20 = [...withSst].sort((a, b) => b.Warming_trend_per_decade - a.Warming_trend_per_decade).slice(0, 20)
  const topCountries = Object.entries(top20.reduce((c, m) => ({ ...c, [m.Country]: (c[m.Country] || 0) + 1 }), {}))
    .sort((a, b) => b[1] - a[1])
  const ecoTrend = ECOREGIONS
    .map(e => ({ e, t: mean(withSst.filter(m => m.Ecoregion === e).map(m => m.Warming_trend_per_decade)) }))
    .filter(x => x.t !== null).sort((a, b) => b.t - a.t)
  const meanFreq = Math.round(mean(withSst.map(m => m.Pct_MHW)))
  return {
    nMpas: mpas.length,
    nCountries: new Set(mpas.map(m => m.Country)).size,
    nSst: withSst.length,
    nNone: mpas.length - withSst.length,
    nPoly: poly.length,
    nNear: mpas.filter(m => m.Pixel_method === 'nearest').length,
    medArea: median(mpas.map(m => m.GIS_M_AREA).filter(v => v !== null && v !== undefined)),
    medPix: median(poly.map(m => m.N_pixels)),
    over10: poly.filter(m => m.N_pixels >= 10).length,
    largest,
    meanFreq,
    exampleYears: Math.round((meanFreq / 100) * N_SUMMERS),
    allHad: withSst.every(m => m.Years_with_MHW > 0),
    firstShare: Math.round(mean(first10.map(r => r.p))),
    lastShare: Math.round(mean(last10.map(r => r.p))),
    lastOver90: last10.filter(r => r.p >= 90).length,
    lastMin: last10.reduce((a, r) => (r.p < a.p ? r : a)),
    meanTrend: mean(trends),
    minTrend: Math.min(...trends),
    maxTrend: Math.max(...trends),
    topCountry: topCountries[0],
    ecoHigh: ecoTrend[0],
    ecoLow: ecoTrend.at(-1),
    seaPixels: med.sea.pixels,
    seaTrend: slopePerDecade(YEARS, med.sea.sst),
    seaFirst: Math.round(mean(med.sea.pct_mhw.slice(0, 10))),
    seaLast: Math.round(mean(med.sea.pct_mhw.slice(-10))),
  }
})()

const TEAL = 'var(--teal-700)'
const TEAL_LIGHT = 'var(--teal-50)'
const TEAL_BORDER = 'var(--teal-200)'
const INK = 'var(--ink)'
const INK60 = 'var(--ink-60)'
const WHITE = 'var(--white)'

const CAT_ROWS = [
  { cat: 'I – Moderate', range: '1 ≤ ratio < 2', color: '#f0c040' },
  { cat: 'II – Strong', range: '2 ≤ ratio < 3', color: '#e8934a' },
  { cat: 'III – Severe', range: '3 ≤ ratio < 4', color: '#d94f3d' },
  { cat: 'IV – Extreme', range: 'ratio ≥ 4', color: '#8b0000' },
]

const METRICS = [
  { field: 'N_events', label: 'MHW events', desc: 'Number of marine heatwaves that overlap the summer window (1 June – 30 September) of the year.' },
  { field: 'Total_days', label: 'MHW days', desc: 'Number of heatwave days inside the summer window.' },
  { field: 'Max_intensity', label: 'Maximum intensity (°C)', desc: 'Largest daily excess of temperature over the climatological mean during those heatwaves.' },
  { field: 'Cum_intensity', label: 'Cumulative intensity (°C·days)', desc: 'Sum of the daily excess over the climatological mean along those heatwaves (whole events). A proxy of the total heat received.' },
  { field: 'Mean_intensity', label: 'Mean intensity (°C)', desc: 'Average of the mean intensity of those heatwaves.' },
  { field: 'Max_category', label: 'Maximum category', desc: 'Highest Hobday category (I–IV) reached by those heatwaves.' },
  { field: 'Area_pct', label: 'Area affected (%)', desc: 'Share of the satellite pixels inside the MPA with at least one heatwave day in the summer (each pixel analysed on its own).' },
  { field: 'Pct_MHW', label: 'Summer MHW frequency (%)', desc: `Percentage of summers (${DATA_PERIOD}) with at least one heatwave. Long-term summary per MPA. Called "co-occurrence" in earlier versions of this dashboard.` },
  { field: 'Max_intensity_ever', label: 'Highest intensity', desc: `Largest maximum intensity of any summer, ${DATA_PERIOD}.` },
  { field: 'Max_category_ever', label: 'Highest category', desc: `Highest category of any summer, ${DATA_PERIOD}.` },
  { field: 'Warming_trend_per_decade', label: 'Summer SST trend (°C/decade)', desc: `Slope of the ordinary least-squares regression of mean summer SST on year, ${DATA_PERIOD}. Positive = warming.` },
]

function SectionTitle({ num, children }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.1rem', marginTop: '2.5rem' }}>
      <div style={{
        width: 32, height: 32, borderRadius: '50%', flexShrink: 0, background: TEAL, color: '#fff',
        display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '0.8rem',
      }}>{num}</div>
      <h2 style={{ fontFamily: "'DM Serif Display', serif", fontSize: '1.25rem', color: INK, lineHeight: 1.2 }}>{children}</h2>
    </div>
  )
}

function Card({ children, style = {} }) {
  return (
    <div style={{ background: WHITE, borderRadius: 10, padding: '1.25rem 1.5rem', boxShadow: '0 1px 4px rgba(0,0,0,0.07)', marginBottom: '1rem', ...style }}>
      {children}
    </div>
  )
}

function CodeBox({ children }) {
  return (
    <pre style={{
      background: '#f3f6f8', border: '1px solid #dde4ea', borderRadius: 8, padding: '0.9rem 1.1rem',
      fontSize: '0.8rem', lineHeight: 1.8, color: '#1a2e3b', fontFamily: "'Courier New', monospace",
      overflowX: 'auto', margin: '0.75rem 0 0',
    }}>{children}</pre>
  )
}

function Callout({ color = '#2589ad', children }) {
  return (
    <div style={{
      background: `${color}0f`, border: `1px solid ${color}35`, borderLeft: `3px solid ${color}`,
      borderRadius: '0 6px 6px 0', padding: '0.65rem 1rem', margin: '0.75rem 0',
      fontSize: '0.84rem', color: INK, lineHeight: 1.7,
    }}>{children}</div>
  )
}

const P = ({ children, style }) => <p style={{ fontSize: '0.88rem', color: INK60, lineHeight: 1.8, marginBottom: '0.75rem', ...style }}>{children}</p>
const Label = ({ children }) => (
  <div style={{ fontWeight: 700, fontSize: '0.82rem', color: TEAL, marginBottom: '0.4rem', textTransform: 'uppercase', letterSpacing: '0.04em' }}>{children}</div>
)

function KeyValueTable({ rows }) {
  return (
    <table style={{ width: '100%', fontSize: '0.78rem', borderCollapse: 'collapse' }}>
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k} style={{ borderBottom: '1px solid #f0f0f0' }}>
            <td style={{ padding: '0.3rem 0.5rem 0.3rem 0', color: INK60, fontWeight: 600, whiteSpace: 'nowrap', verticalAlign: 'top' }}>{k}</td>
            <td style={{ padding: '0.3rem 0', color: INK }}>{v}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

// Conceptual sketch: summer SST crossing the 90th-percentile threshold
function MhwDiagram() {
  const W = 620, H = 160
  const sst = [21.2, 21.5, 21.8, 22.1, 22.5, 23.0, 23.6, 24.1, 24.5, 24.8, 25.0, 25.2, 25.1, 24.8, 24.4, 24.0,
    23.5, 23.2, 23.0, 23.3, 23.7, 24.2, 24.8, 25.3, 25.7, 26.0, 26.1, 25.8, 25.3, 24.7, 24.2, 23.8]
  const p90 = 24.3
  const days = sst.length
  const padL = 42, padR = 12, padT = 16, padB = 30
  const innerW = W - padL - padR, innerH = H - padT - padB
  const minY = 20.5, maxY = 27.0
  const xOf = i => padL + (i / (days - 1)) * innerW
  const yOf = v => padT + innerH - ((v - minY) / (maxY - minY)) * innerH
  const path = sst.map((v, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(' ')
  const p90y = yOf(p90)

  const segments = []
  let seg = null
  sst.forEach((v, i) => {
    if (v > p90) (seg ??= []).push(i)
    else if (seg) { segments.push(seg); seg = null }
  })
  if (seg) segments.push(seg)
  const fillD = segments.map(s => {
    const top = s.map((i, k) => `${k === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(sst[i]).toFixed(1)}`).join(' ')
    const bottom = [...s].reverse().map(i => `L${xOf(i).toFixed(1)},${p90y.toFixed(1)}`).join(' ')
    return `${top} ${bottom} Z`
  }).join(' ')

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', maxWidth: W, display: 'block', margin: '0.5rem auto' }} role="img"
      aria-label="Sketch of summer sea surface temperature exceeding the 90th percentile threshold twice">
      {[21, 22, 23, 24, 25, 26, 27].map(v => <line key={v} x1={padL} x2={W - padR} y1={yOf(v)} y2={yOf(v)} stroke="#e8edf0" />)}
      <line x1={padL} x2={W - padR} y1={p90y} y2={p90y} stroke="#d94f3d" strokeWidth="1.5" strokeDasharray="6 3" />
      <text x={W - padR - 2} y={p90y - 4} textAnchor="end" fontSize="9" fill="#d94f3d" fontWeight="700">90th percentile threshold</text>
      <path d={fillD} fill="#d94f3d" fillOpacity="0.18" />
      <path d={path} fill="none" stroke="#2589ad" strokeWidth="2" strokeLinejoin="round" />
      {[21, 22, 23, 24, 25, 26, 27].map(v => <text key={v} x={padL - 4} y={yOf(v) + 3} textAnchor="end" fontSize="8" fill="#6b8091">{v}</text>)}
      <text x={padL} y={H - 4} fontSize="8" fill="#6b8091">Jun</text>
      <text x={(padL + W - padR) / 2} y={H - 4} textAnchor="middle" fontSize="8" fill="#6b8091">Aug</text>
      <text x={W - padR} y={H - 4} textAnchor="end" fontSize="8" fill="#6b8091">Sep</text>
      <text x={8} y={H / 2} textAnchor="middle" fontSize="8" fill="#6b8091" transform={`rotate(-90, 8, ${H / 2})`}>SST (°C)</text>
      {segments.map((s, fi) => {
        const topY = Math.min(...s.map(i => yOf(sst[i])))
        return (
          <g key={fi}>
            <rect x={xOf(s[0]) - 1} y={topY - 18} width={xOf(s.at(-1)) - xOf(s[0]) + 2} height={14} rx="3" fill="#d94f3d" fillOpacity="0.85" />
            <text x={(xOf(s[0]) + xOf(s.at(-1))) / 2} y={topY - 8} textAnchor="middle" fontSize="7.5" fill="#fff" fontWeight="700">MHW ({s.length} d)</text>
          </g>
        )
      })}
    </svg>
  )
}

function Pipeline() {
  const steps = [
    { num: '01', label: 'SST data', sub: `Copernicus · 0.05° · daily · ${DATA_PERIOD}` },
    { num: '02', label: 'Pixels of each MPA', sub: 'MAPAMED 2019 v2 · pixels inside the polygon' },
    { num: '03', label: 'Climatology & threshold', sub: `${CLIM_PERIOD} · 90th percentile` },
    { num: '04', label: 'MHW detection', sub: 'Hobday et al. 2016 · every MPA and sea pixel' },
    { num: '05', label: 'Summer indicators', sub: 'June–September · per MPA, ecoregion and year' },
  ]
  return (
    <div style={{ margin: '1.5rem 0 0.25rem', overflowX: 'auto' }}>
      <div style={{ display: 'flex', alignItems: 'stretch', minWidth: 520 }}>
        {steps.map((s, i) => (
          <div key={s.label} style={{ display: 'flex', alignItems: 'center', flex: 1 }}>
            <div style={{
              flex: 1, padding: '0.7rem 0.9rem', background: WHITE, border: `1px solid ${TEAL_BORDER}`,
              borderRadius: i === 0 ? '6px 0 0 6px' : i === steps.length - 1 ? '0 6px 6px 0' : 0,
              borderRight: i < steps.length - 1 ? 'none' : `1px solid ${TEAL_BORDER}`,
            }}>
              <div style={{ fontSize: '0.6rem', fontWeight: 700, color: TEAL, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: '0.2rem' }}>{s.num}</div>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: INK, lineHeight: 1.3 }}>{s.label}</div>
              <div style={{ fontSize: '0.62rem', color: INK60, marginTop: '0.2rem', lineHeight: 1.4 }}>{s.sub}</div>
            </div>
            {i < steps.length - 1 && (
              <svg width="20" height="36" viewBox="0 0 20 36" style={{ flexShrink: 0, zIndex: 1 }} aria-hidden="true">
                <polyline points="0,0 14,18 0,36" fill="none" stroke={TEAL_BORDER} strokeWidth="1.5" />
                <polyline points="1,0 15,18 1,36" fill={WHITE} stroke="none" />
              </svg>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export default function Methodology() {
  return (
    <div className="page" style={{ maxWidth: 900 }}>
      <div style={{ marginBottom: '0.5rem' }}>
        <h1 style={{ fontFamily: "'DM Serif Display', serif", fontSize: '2rem', marginBottom: '0.4rem' }}>Methodology</h1>
        <p style={{ color: INK60, fontSize: '0.95rem', maxWidth: 640 }}>
          How satellite temperatures are processed, how marine heatwaves are detected and how the indicators of the
          {' '}{n(F.nMpas)} Mediterranean MPAs of the MAPAMED inventory, of the ecoregions and of the whole sea are calculated.
        </p>
      </div>

      <Pipeline />

      <SectionTitle num="01">Data sources</SectionTitle>
      <div className="method-data-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
        <Card>
          <div style={{ marginBottom: '0.65rem', paddingBottom: '0.5rem', borderBottom: `1px solid ${TEAL_BORDER}` }}>
            <div style={{ fontWeight: 700, fontSize: '0.9rem', color: INK }}>SST — Copernicus Marine</div>
            <div style={{ fontSize: '0.7rem', color: INK60, marginTop: '0.1rem' }}>CMEMS · L4 reprocessed · Mediterranean</div>
          </div>
          <KeyValueTable rows={[
            ['Dataset ID', 'cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021'],
            ['Type', 'Multi-sensor, gap-free analysis (L4)'],
            ['Spatial resolution', '0.05° ≈ 5 km'],
            ['Temporal resolution', 'Daily'],
            ['Period used', DATA_PERIOD],
            ['Variable', 'analysed_sst (K → °C)'],
          ]} />
        </Card>
        <Card>
          <div style={{ marginBottom: '0.65rem', paddingBottom: '0.5rem', borderBottom: `1px solid ${TEAL_BORDER}` }}>
            <div style={{ fontWeight: 700, fontSize: '0.9rem', color: INK }}>Marine Protected Areas — MAPAMED</div>
            <div style={{ fontSize: '0.7rem', color: INK60, marginTop: '0.1rem' }}>MedPAN & SPA/RAC · 2019 edition, v2</div>
          </div>
          <KeyValueTable rows={[
            ['Source', 'MAPAMED 2019 edition, version 2'],
            ['Format', 'GeoPackage (EPSG:3035)'],
            ['Selection', 'MPAs with a marine component in Mediterranean countries'],
            ['MPAs analysed', `${n(F.nMpas)} (${F.nCountries} countries)`],
            ['With satellite data', `${n(F.nSst)} (${F.nNone} without a sea pixel)`],
            ['Map polygons', 'Same layer, simplified for the web'],
          ]} />
        </Card>
        <Card style={{ gridColumn: '1 / -1' }}>
          <div style={{ marginBottom: '0.65rem', paddingBottom: '0.5rem', borderBottom: `1px solid ${TEAL_BORDER}` }}>
            <div style={{ fontWeight: 700, fontSize: '0.9rem', color: INK }}>Ecoregions — Marine Ecoregions of the World (MEOW)</div>
            <div style={{ fontSize: '0.7rem', color: INK60, marginTop: '0.1rem' }}>Spalding et al. 2007 · same ecoregions as the T-MEDNet platform</div>
          </div>
          <KeyValueTable rows={[
            ['Ecoregions', ECOREGIONS.join(', ')],
            ['Source', 'MEOW polygons served by the Flanders Marine Institute (VLIZ) geoserver'],
          ]} />
        </Card>
      </div>

      <SectionTitle num="02">Satellite pixels of each MPA</SectionTitle>
      <Card>
        <P>
          Each MPA is represented by the <strong>average of all the satellite pixels inside it</strong>:
        </P>
        <ol style={{ fontSize: '0.84rem', color: INK60, lineHeight: 1.9, paddingLeft: '1.2rem', marginBottom: '0.75rem' }}>
          <li>A pixel is <em>sea</em> if the satellite product has valid data for it.</li>
          <li>The pixels of an MPA are the sea pixels whose centre lies inside its MAPAMED polygon ({n(F.nPoly)} MPAs).
            Their daily SST is averaged into one series, on which heatwaves are detected.</li>
          <li>MPAs too small or too close to the coast to contain a pixel centre use the nearest sea pixel within
            0.15° of the MPA ({n(F.nNear)} MPAs). {F.nNone} MPA{F.nNone === 1 ? ' has' : 's have'} no sea pixel nearby
            and appear{F.nNone === 1 ? 's' : ''} as “No data”.</li>
        </ol>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem', margin: '0.5rem 0 0.75rem' }} className="method-figures">
          {[
            { v: '≈ 23 km²', l: 'Area of one pixel at 42° N' },
            { v: `${fmt(F.medArea, 1)} km²`, l: 'Median MPA marine area' },
            { v: F.medPix !== null ? n(F.medPix) : '—', l: 'Median pixels per MPA (MPAs with pixels inside)' },
            { v: n(F.over10), l: 'MPAs with 10 pixels or more' },
          ].map(({ v, l }) => (
            <div key={l} style={{ background: TEAL_LIGHT, borderRadius: 7, padding: '0.5rem 0.65rem', borderLeft: `3px solid ${TEAL}` }}>
              <div style={{ fontSize: '1.05rem', fontWeight: 700, color: TEAL }}>{v}</div>
              <div style={{ fontSize: '0.68rem', color: INK60 }}>{l}</div>
            </div>
          ))}
        </div>
        <Callout color="#e8934a">
          Averaging smooths local extremes: the heatwaves of a large MPA are detected on its mean temperature, so a
          heatwave that affects only part of it may not show in its category. The <strong>area affected</strong>
          {' '}indicator gives that information: each pixel of the MPA is analysed on its own and the share of pixels with
          a heatwave is reported. The largest MPA, {F.largest?.NAME}, contains {n(F.largest?.N_pixels ?? 0)} pixels.
          Small neighbouring MPAs that use the same nearest pixel have identical series.
        </Callout>
      </Card>

      <SectionTitle num="03">Marine heatwave detection</SectionTitle>
      <Card>
        <P>
          Detection follows <strong>Hobday et al. (2016)</strong>, using the reference Python implementation of the method.
          A <strong>marine heatwave</strong> is a period of at least <strong>5 consecutive days</strong> with daily SST
          above the <strong>90th percentile</strong> of the climatology for that day of the year. Events separated by
          <strong> 2 days or less</strong> are merged into one.
        </P>
        <div className="method-detect-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem', marginBottom: '0.75rem' }}>
          <div>
            <Label>Climatology</Label>
            <P>
              For each day of the year, the climatological mean and the 90th percentile are computed from all the days
              within ±5 days (11-day window) over the 30 reference years, and then smoothed with a 31-day moving window.
            </P>
            <Callout color="#2589ad">
              Reference period: <strong>{CLIM_PERIOD}</strong> (30 years), the baseline length recommended by Hobday et al. (2016).
              It is fixed: it does not move with time.
            </Callout>
          </div>
          <div>
            <Label>Threshold and intensity</Label>
            <CodeBox>{`threshold(d) = 90th percentile of
  SST[year, d ± 5 days], year ∈ ${CLIM_PERIOD}

intensity(t) = SST(t) − climatological mean(d)`}</CodeBox>
            <P style={{ marginTop: '0.6rem' }}>
              Intensities are always measured <strong>above the climatological mean</strong>, not above the threshold.
            </P>
          </div>
        </div>
        <Label>Sketch — summer SST with two detected heatwaves</Label>
        <div style={{ background: '#f8fbfd', borderRadius: 8, border: `1px solid ${TEAL_BORDER}`, padding: '0.5rem' }}>
          <MhwDiagram />
        </div>
        <div style={{ fontSize: '0.72rem', color: INK60, textAlign: 'center', marginTop: '0.4rem' }}>
          Shaded in red: days above the threshold that form a heatwave. Labels show the duration of each event.
        </div>
      </Card>

      <SectionTitle num="04">Heatwave categories</SectionTitle>
      <Card>
        <P>
          Each heatwave is classified following <strong>Hobday et al. (2018)</strong> by comparing its temperature
          excess with the local gap between the 90th percentile and the climatological mean:
        </P>
        <CodeBox>{`ratio = (SST − climatological mean) / (90th percentile − climatological mean)

category = highest ratio class reached during the event`}</CodeBox>
        <div style={{ overflowX: 'auto', marginTop: '1rem' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
            <thead>
              <tr style={{ background: '#f0f4f6' }}>
                {['Category', 'Condition', 'Colour'].map(h => (
                  <th key={h} style={{ padding: '0.55rem 0.75rem', textAlign: 'left', fontWeight: 700, color: INK, fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.04em' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {CAT_ROWS.map((r, i) => (
                <tr key={r.cat} style={{ borderBottom: '1px solid #eef0f2', background: i % 2 === 0 ? '#fff' : '#fafbfc' }}>
                  <td style={{ padding: '0.6rem 0.75rem', fontWeight: 700, color: r.color }}>{r.cat}</td>
                  <td style={{ padding: '0.6rem 0.75rem', color: INK60, fontFamily: 'monospace', fontSize: '0.78rem' }}>{r.range}</td>
                  <td style={{ padding: '0.6rem 0.75rem' }}><div style={{ width: 16, height: 16, borderRadius: 3, background: r.color }} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <SectionTitle num="05">Focus on summer</SectionTitle>
      <Card>
        <P>
          Heatwaves are detected over the whole year, but every indicator of this dashboard refers to the
          <strong> summer window, 1 June – 30 September</strong>: a heatwave counts for a year if it overlaps that
          window, and its days are counted only inside it. Summer is when the water column is stratified, temperatures
          are highest and most documented mass mortality events in the Mediterranean have occurred (Garrabou et al. 2022).
        </P>
        <P style={{ marginBottom: 0 }}>
          The mean summer SST of each year (average of the daily SST from June to September) is the basis of the warming trend.
        </P>
      </Card>

      <SectionTitle num="06">Indicators per MPA</SectionTitle>
      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.81rem' }}>
          <thead>
            <tr style={{ background: '#f0f4f6' }}>
              {[['Field', '22%'], ['Name', '25%'], ['Description']].map(([h, w]) => (
                <th key={h} style={{ padding: '0.6rem 1rem', textAlign: 'left', fontWeight: 700, color: INK, fontSize: '0.72rem', textTransform: 'uppercase', letterSpacing: '0.04em', width: w }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {METRICS.map((m, i) => (
              <tr key={m.field} style={{ borderBottom: '1px solid #eef0f2', background: i % 2 === 0 ? '#fff' : '#fafbfc' }}>
                <td style={{ padding: '0.55rem 1rem', fontFamily: 'monospace', fontSize: '0.75rem', color: '#2589ad', fontWeight: 600 }}>{m.field}</td>
                <td style={{ padding: '0.55rem 1rem', fontWeight: 600, color: INK }}>{m.label}</td>
                <td style={{ padding: '0.55rem 1rem', color: INK60, lineHeight: 1.6 }}>{m.desc}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <SectionTitle num="07">Summer MHW frequency</SectionTitle>
      <Card>
        <P>The main summary indicator of each MPA is the percentage of summers with at least one marine heatwave:</P>
        <CodeBox>{`Summer MHW frequency = summers with ≥ 1 heatwave / summers with data × 100

Example: ${N_SUMMERS} summers with data, ${F.exampleYears} with a heatwave → ${Math.round((100 * F.exampleYears) / N_SUMMERS)}%`}</CodeBox>
        <P style={{ margin: '0.85rem 0 0.4rem' }}>Colour classes used on the map (number of MPAs in each):</P>
        <div className="method-figures" style={{ display: 'grid', gridTemplateColumns: `repeat(${FREQ_BANDS.length}, 1fr)`, gap: '0.5rem', margin: '0 0 0.85rem' }}>
          {FREQ_BANDS.map(({ id, label, color, test }) => (
            <div key={id} style={{ background: `${color}18`, border: `1px solid ${color}50`, borderRadius: 7, padding: '0.55rem 0.7rem' }}>
              <div style={{ fontWeight: 700, color, fontSize: '0.88rem' }}>{label}</div>
              <div style={{ fontSize: '0.68rem', color: INK60, marginTop: '0.15rem' }}>{n(withSst.filter(m => test(m.Pct_MHW)).length)} MPAs</div>
            </div>
          ))}
        </div>
        <Callout color="#d94f3d">
          The mean over the {n(F.nSst)} MPAs with satellite data is <strong>{F.meanFreq}%</strong>
          {F.allHad ? ', and all of them had at least one summer heatwave' : ''}. Because the reference period is fixed
          ({CLIM_PERIOD}) and the sea is warming, the share of MPAs with a summer heatwave went from {F.firstShare}% per
          year in {YEAR_FIRST}–{YEAR_FIRST + 9} to {F.lastShare}% in {YEAR_LAST - 9}–{YEAR_LAST}; in {F.lastOver90} of the
          last 10 summers more than 90% of the MPAs were affected (lowest: {Math.round(F.lastMin.p)}% in {F.lastMin.y}).
          A high frequency therefore reflects to a large extent the long-term warming.
        </Callout>
      </Card>

      <SectionTitle num="08">Warming trend</SectionTitle>
      <Card>
        <P>For each MPA, the warming trend is the slope of an ordinary least-squares regression of the mean summer SST on time:</P>
        <CodeBox>{`mean summer SST(year) = mean(daily SST, June–September)

mean summer SST = α + β × year + ε        (${DATA_PERIOD}, ${N_SUMMERS} summers)

Warming_trend_per_decade = β × 10   (°C per decade)
Trend_R2                 = coefficient of determination
Trend_p                  = p-value of the slope`}</CodeBox>
        <P style={{ marginTop: '0.75rem', marginBottom: 0 }}>
          The average over the MPAs is <strong>+{fmt(F.meanTrend)} °C per decade</strong> (range
          {' '}{F.minTrend > 0 ? '+' : ''}{fmt(F.minTrend)} to +{fmt(F.maxTrend)}); the whole Mediterranean sea surface warmed
          {' '}+{fmt(F.seaTrend)} °C per decade in summer.
          {F.topCountry && ` ${F.topCountry[1]} of the 20 highest values are in ${F.topCountry[0]}.`}
          {' '}By ecoregion, the MPAs of the {F.ecoHigh?.e} warm fastest (+{fmt(F.ecoHigh?.t)} °C per decade on average)
          and those of the {F.ecoLow?.e} slowest (+{fmt(F.ecoLow?.t)}). The dashed red line in the SST chart of each MPA
          represents this regression.
        </P>
      </Card>

      <SectionTitle num="09">Ecoregions and the whole Mediterranean</SectionTitle>
      <Card>
        <P>
          To compare the MPAs with their surroundings, heatwaves are also detected on <strong>each of the
          {' '}{n(F.seaPixels)} sea pixels</strong> of the Mediterranean, with exactly the same method and reference period.
        </P>
        <ul style={{ fontSize: '0.84rem', color: INK60, lineHeight: 1.9, paddingLeft: '1.2rem', marginBottom: '0.75rem' }}>
          <li><strong>Ecoregion of a pixel:</strong> the MEOW ecoregion polygon that contains it. Coastal pixels that fall
            just outside the generalised MEOW outlines take the nearest ecoregion.</li>
          <li><strong>Ecoregion of an MPA:</strong> the ecoregion of most of its pixels.</li>
          <li><strong>Sea surface with a heatwave:</strong> share of the pixels of a region with at least one heatwave day
            in summer, weighted by pixel area (cosine of latitude). By category: highest category reached in each pixel.</li>
          <li><strong>Surface inside MPAs:</strong> the same calculation restricted to the pixels inside MPA polygons.</li>
          <li><strong>MPAs with a heatwave:</strong> MPAs whose average series had at least one summer heatwave.</li>
        </ul>
        <Callout color="#2589ad">
          On average, {F.seaFirst}% of the Mediterranean sea surface had a summer heatwave each year in
          {' '}{YEAR_FIRST}–{YEAR_FIRST + 9}, and {F.seaLast}% in {YEAR_LAST - 9}–{YEAR_LAST}. The <em>Year by year</em> page
          shows these series for the whole sea, each ecoregion and the MPAs.
        </Callout>
      </Card>

      <SectionTitle num="10">Processing pipeline</SectionTitle>
      <Card>
        <P>All processing is done in Python:</P>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          {[
            { step: '1. SST grid', code: 'copernicusmarine.open_dataset(dataset_id, variables=["analysed_sst"])\n  .sel(longitude=slice(-6, None))  # whole Mediterranean, daily, 0.05°', desc: `Daily SST of every pixel, ${DATA_PERIOD}, read with the official copernicusmarine library and stored locally in 0.01 °C steps.` },
            { step: '2. Pixels', code: 'shapely.contains_xy(MPA polygon, pixel centres)\nshapely.contains_xy(MEOW ecoregion, pixel centres)', desc: 'Pixels inside each MPA, and ecoregion of every sea pixel.' },
            { step: '3. Detection', code: `marineHeatWaves.detect(t, sst, climatologyPeriod=[${CLIM_PERIOD.replace('–', ', ')}], pctile=90)`, desc: 'Run on the mean series of each MPA and on every sea pixel, with the reference implementation of Hobday et al. (2016).' },
            { step: '4. Indicators', code: `summer window 1 Jun – 30 Sep → yearly indicators\n${N_SUMMERS} summers → frequency, highest intensity/category, OLS trend\nregions → area-weighted shares per year and category`, desc: 'Yearly summer indicators, long-term summaries per MPA and regional statistics.' },
            { step: '5. Export', code: 'mpas.json          # summary per MPA\nmpa_years.json     # yearly series per MPA\nregion_years.json  # Mediterranean and ecoregions per year\nmpa_polygons.json  # simplified polygons for the map', desc: 'JSON files read directly by this web application (script generate_mpa_dashboard_data.py).' },
          ].map(({ step, code, desc }) => (
            <div key={step} style={{ display: 'flex', gap: '1rem', background: TEAL_LIGHT, border: `1px solid ${TEAL_BORDER}`, borderRadius: 8, padding: '0.75rem 1rem' }}>
              <div style={{ flexShrink: 0, fontWeight: 700, fontSize: '0.75rem', color: TEAL, width: 110, paddingTop: '0.1rem' }}>{step}</div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <pre style={{ background: '#e8f5fa', padding: '0.35rem 0.6rem', borderRadius: 5, fontSize: '0.72rem', fontFamily: 'monospace', color: '#1a4f6e', margin: '0 0 0.4rem', overflowX: 'auto' }}>{code}</pre>
                <div style={{ fontSize: '0.78rem', color: INK60, lineHeight: 1.6 }}>{desc}</div>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <SectionTitle num="11">Limitations</SectionTitle>
      <Card>
        <ul style={{ fontSize: '0.85rem', color: INK60, lineHeight: 2, paddingLeft: '1.3rem' }}>
          <li><strong>Averaged MPA series:</strong> the category of a large MPA describes its mean temperature; local
            heatwaves are reflected in the area affected (see section 02).</li>
          <li><strong>Spatial resolution:</strong> at 0.05° (≈ 5 km) the product cannot resolve very small MPAs, narrow
            bays or local coastal processes.</li>
          <li><strong>No data:</strong> {F.nNone} MPA{F.nNone === 1 ? '' : 's'} without a sea pixel nearby appear as “No data”.</li>
          <li><strong>Surface vs. bottom:</strong> satellite SST describes the sea surface. Temperature at the depth where
            benthic species live depends on depth, stratification and local circulation.</li>
          <li><strong>Fixed baseline:</strong> with a fixed {CLIM_PERIOD} climatology, recent warming makes heatwaves
            almost permanent in summer; the indicators combine long-term warming and short-term extremes.</li>
        </ul>
      </Card>

      <SectionTitle num="12">References</SectionTitle>
      <Card>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          {[
            { ref: 'Hobday, A.J. et al. (2016)', title: 'A hierarchical approach to defining marine heatwaves.', journal: 'Progress in Oceanography, 141, 227–238.', doi: 'https://doi.org/10.1016/j.pocean.2015.12.014' },
            { ref: 'Hobday, A.J. et al. (2018)', title: 'Categorizing and naming marine heatwaves.', journal: 'Oceanography, 31(2), 162–173.', doi: 'https://doi.org/10.5670/oceanog.2018.205' },
            { ref: 'Copernicus Marine Service', title: 'Mediterranean Sea High Resolution L4 Sea Surface Temperature Reprocessed.', journal: 'Dataset cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021.', doi: 'https://doi.org/10.48670/moi-00173' },
            { ref: 'Spalding, M.D. et al. (2007)', title: 'Marine Ecoregions of the World: a bioregionalization of coastal and shelf areas.', journal: 'BioScience, 57(7), 573–583.', doi: 'https://doi.org/10.1641/B570707' },
            { ref: 'MedPAN & SPA/RAC', title: 'MAPAMED, the database on Marine Protected Areas in the Mediterranean.', journal: '2019 edition, version 2.', doi: null },
            { ref: 'Garrabou, J. et al. (2022)', title: 'Marine heatwaves drive recurrent mass mortalities in the Mediterranean Sea.', journal: 'Global Change Biology, 28(19), 5708–5725.', doi: 'https://doi.org/10.1111/gcb.16301' },
          ].map(({ ref, title, journal, doi }) => (
            <div key={ref} style={{ paddingLeft: '0.75rem', borderLeft: `3px solid ${TEAL_BORDER}`, fontSize: '0.83rem', lineHeight: 1.7 }}>
              <strong style={{ color: INK }}>{ref}.</strong>{' '}
              <em style={{ color: INK }}>{title}</em>{' '}
              <span style={{ color: INK60 }}>{journal}</span>
              {doi && <> <a href={doi} target="_blank" rel="noopener noreferrer" style={{ color: TEAL, textDecoration: 'underline', fontSize: '0.78rem' }}>{doi}</a></>}
            </div>
          ))}
        </div>
      </Card>

      <div style={{ height: '2rem' }} />
    </div>
  )
}

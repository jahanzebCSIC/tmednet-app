import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, TileLayer, ZoomControl, useMap } from 'react-leaflet'
import { useSearchParams } from 'react-router-dom'
import 'leaflet/dist/leaflet.css'
import InfoTip from '../components/InfoTip'
import MpaDetail from '../components/MpaDetail'
import MpaModal from '../components/MpaModal'
import MpaSearch from '../components/MpaSearch'
import {
  CAT_COLOR, CAT_NAMES, DATA_PERIOD, DAYS_BANDS, ECOREGIONS, FREQ_BANDS, INFO, NO_DATA_COLOR, TREND_BANDS, YEARS,
  YEAR_LAST, fmt, mpaById, mpas, yearRow,
} from '../lib/mpa'

const AREA_BANDS = [
  { id: 'a0', label: '0%', color: '#5aab6e', test: v => v === 0 },
  { id: 'a1', label: '1–25%', color: '#f0c040', test: v => v > 0 && v <= 25 },
  { id: 'a2', label: '25–50%', color: '#e8934a', test: v => v > 25 && v <= 50 },
  { id: 'a3', label: '50–75%', color: '#d94f3d', test: v => v > 50 && v <= 75 },
  { id: 'a4', label: '75–100%', color: '#8b0000', test: v => v > 75 },
]
const CAT_BANDS = [0, 1, 2, 3, 4].map(c => ({ id: `c${c}`, label: c ? CAT_NAMES[c] : 'No MHW', color: CAT_COLOR[c], test: v => v === c }))

// What the map colours: value of each MPA, classes for legend/filter, help text
const VIEWS = {
  freq: { label: `Summer MHW frequency (${DATA_PERIOD})`, yearly: false, bands: FREQ_BANDS, info: INFO.frequency, value: m => m.Pct_MHW, fmt: v => `${v}%` },
  maxcat: { label: `Highest MHW category (${DATA_PERIOD})`, yearly: false, bands: CAT_BANDS, info: INFO.maxCategory, value: m => (m.SST_available ? m.Max_category_ever ?? 0 : null), fmt: v => (v ? CAT_NAMES[v] : 'No MHW') },
  cat: { label: 'Highest MHW category in a summer', yearly: true, bands: CAT_BANDS, info: INFO.maxCategory, value: (m, y) => yearRow(m, y)?.cat ?? null, fmt: v => (v ? CAT_NAMES[v] : 'No MHW') },
  days: { label: 'MHW days in a summer', yearly: true, bands: DAYS_BANDS, info: INFO.mhwDays, value: (m, y) => yearRow(m, y)?.days ?? null, fmt: v => `${v} days` },
  area: { label: 'Share of MPA area affected in a summer', yearly: true, bands: AREA_BANDS, info: INFO.areaPct, value: (m, y) => yearRow(m, y)?.areaPct ?? null, fmt: v => `${fmt(v, 0)}%` },
  trend: { label: `Summer SST warming trend (${DATA_PERIOD})`, yearly: false, bands: TREND_BANDS, info: INFO.trend, value: m => m.Warming_trend_per_decade, fmt: v => `+${fmt(v)} °C/dec` },
}

const bandOf = (view, v) => (v === null || v === undefined ? null : view.bands.find(b => b.test(v)) ?? null)

function MapController({ bounds }) {
  const map = useMap()
  const prev = useRef(null)
  useEffect(() => {
    const key = JSON.stringify(bounds)
    if (key === prev.current) return
    prev.current = key
    if (!bounds) map.flyTo([38, 15], 5, { duration: 1 })
    else map.flyToBounds(bounds, { padding: [40, 40], duration: 1 })
  }, [bounds, map])
  return null
}

function PolygonDisplayLayer({ geoData, visibleIds, selected, colorOf }) {
  const layerRefs = useRef({})
  const sortedData = useMemo(() => geoData && ({
    ...geoData,
    features: [...geoData.features].sort((a, b) => (b.properties.GIS_M_AREA ?? 0) - (a.properties.GIS_M_AREA ?? 0)),
  }), [geoData])

  useEffect(() => {
    const selId = selected ? String(selected.MAPAMED_ID) : null
    Object.entries(layerRefs.current).forEach(([id, layer]) => {
      const color = colorOf(mpaById[id])
      if (id === selId) {
        layer.setStyle({ fillColor: color, fillOpacity: 0.55, color: '#fff', weight: 2.5, opacity: 1 })
        layer.bringToFront()
      } else {
        const vis = visibleIds.has(id)
        layer.setStyle({ fillColor: color, fillOpacity: vis ? 0.18 : 0, color, weight: vis ? 1.2 : 0, opacity: vis ? 0.65 : 0 })
      }
    })
  }, [visibleIds, selected, colorOf])

  const onEachFeature = useCallback((feature, layer) => {
    layerRefs.current[String(feature.properties.MAPAMED_ID)] = layer
    layer.on('add', () => {
      if (layer._path) layer._path.style.pointerEvents = 'none'
      else if (layer._layers) Object.values(layer._layers).forEach(s => { if (s._path) s._path.style.pointerEvents = 'none' })
    })
  }, [])

  if (!sortedData) return null
  return <GeoJSON key="mpa-poly" data={sortedData} style={() => ({ weight: 0, fillOpacity: 0, opacity: 0 })} onEachFeature={onEachFeature} />
}

function FlyToSelected({ selected, geoData }) {
  const map = useMap()
  const prevId = useRef(null)
  useEffect(() => {
    const id = selected ? String(selected.MAPAMED_ID) : null
    if (!id || id === prevId.current) return
    prevId.current = id
    const feat = geoData?.features?.find(f => String(f.properties.MAPAMED_ID) === id)
    const coords = feat ? extractCoords(feat.geometry) : []
    if (!coords.length) {
      map.flyTo([selected.Lat, selected.Lon], 11, { duration: 0.8 })
      return
    }
    const lats = coords.map(c => c[1]), lons = coords.map(c => c[0])
    map.flyToBounds([[Math.min(...lats) - 0.05, Math.min(...lons) - 0.05], [Math.max(...lats) + 0.05, Math.max(...lons) + 0.05]],
      { padding: [50, 50], maxZoom: 14, duration: 0.8 })
  }, [selected, map, geoData])
  return null
}

function extractCoords(geom) {
  if (!geom) return []
  if (geom.type === 'Polygon') return geom.coordinates.flat()
  if (geom.type === 'MultiPolygon') return geom.coordinates.flat(2)
  return []
}

function useIsMobile() {
  const [mob, setMob] = useState(() => typeof window !== 'undefined' && window.innerWidth <= 768)
  useEffect(() => {
    const mq = window.matchMedia('(max-width: 768px)')
    const h = e => setMob(e.matches)
    mq.addEventListener('change', h)
    return () => mq.removeEventListener('change', h)
  }, [])
  return mob
}

export default function MapPage() {
  const [params, setParams] = useSearchParams()
  const viewId = VIEWS[params.get('view')] ? params.get('view') : 'freq'
  const view = VIEWS[viewId]
  const year = YEARS.includes(Number(params.get('year'))) ? Number(params.get('year')) : YEAR_LAST
  const cls = params.get('cls') ?? 'all'
  const country = params.get('country') ?? 'all'
  const eco = params.get('eco') ?? 'all'

  const setParam = useCallback((changes) => {
    setParams(prev => {
      const next = new URLSearchParams(prev)
      Object.entries(changes).forEach(([k, v]) => (v === null || v === 'all' ? next.delete(k) : next.set(k, v)))
      return next
    }, { replace: true })
  }, [setParams])

  const [selected, setSelected] = useState(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [geoData, setGeoData] = useState(null)
  const [cardExpanded, setCardExpanded] = useState(false)
  const [showMobileFilter, setShowMobileFilter] = useState(false)
  const isMobile = useIsMobile()

  useEffect(() => {
    import('../data/mpa_polygons.json').then(m => setGeoData(m.default ?? m)).catch(() => {})
  }, [])

  const valueOf = useCallback(m => (m ? view.value(m, year) : null), [view, year])
  const colorOf = useCallback(m => bandOf(view, valueOf(m))?.color ?? NO_DATA_COLOR, [view, valueOf])

  const countries = useMemo(() => ['all', ...[...new Set(mpas.map(m => m.Country))].sort()], [])
  const scoped = useMemo(() => mpas.filter(m => (country === 'all' || m.Country === country) && (eco === 'all' || m.Ecoregion === eco)), [country, eco])
  const visibleMpas = useMemo(() => scoped.filter(m => {
    if (cls === 'all') return true
    const b = bandOf(view, valueOf(m))
    return cls === 'none' ? !b : b?.id === cls
  }), [scoped, cls, view, valueOf])
  const visibleIds = useMemo(() => new Set(visibleMpas.map(m => String(m.MAPAMED_ID))), [visibleMpas])
  const counts = useMemo(() => {
    const c = { none: 0 }
    scoped.forEach(m => { const b = bandOf(view, valueOf(m)); c[b?.id ?? 'none'] = (c[b?.id ?? 'none'] || 0) + 1 })
    return c
  }, [scoped, view, valueOf])
  const mpaOptions = useMemo(() => [...scoped].sort((a, b) => a.NAME.localeCompare(b.NAME)), [scoped])

  const bounds = useMemo(() => {
    if (country === 'all' && eco === 'all') return null
    const lats = scoped.map(m => m.Lat), lons = scoped.map(m => m.Lon)
    if (!lats.length) return null
    return [[Math.min(...lats) - 0.5, Math.min(...lons) - 0.5], [Math.max(...lats) + 0.5, Math.max(...lons) + 0.5]]
  }, [scoped, country, eco])

  const handleSelect = useCallback(mpa => {
    setSelected(mpa)
    setCardExpanded(true)
    setShowMobileFilter(false)
    if (!isMobile) setModalOpen(true)
  }, [isMobile])
  const closeModal = useCallback(() => setModalOpen(false), [])

  const dragState = useRef({ startY: null, dragging: false })
  const onHandleTouchStart = useCallback(e => { dragState.current = { startY: e.touches[0].clientY, dragging: false } }, [])
  const onHandleTouchMove = useCallback(e => {
    if (dragState.current.startY !== null && Math.abs(e.touches[0].clientY - dragState.current.startY) > 8) dragState.current.dragging = true
  }, [])
  const onHandleTouchEnd = useCallback(e => {
    const { startY, dragging } = dragState.current
    dragState.current = { startY: null, dragging: false }
    if (startY === null) return
    const delta = e.changedTouches[0].clientY - startY
    e.preventDefault()
    if (!dragging || Math.abs(delta) < 15) setCardExpanded(o => !o)
    else if (delta > 30) setCardExpanded(false)
    else if (delta < -30) setCardExpanded(true)
  }, [])

  const yearIdx = YEARS.indexOf(year)
  const controls = (
    <>
      <label className="field-label" htmlFor="map-view">Show <InfoTip text={view.info} align="left" /></label>
      <select id="map-view" className="filter-select full" value={viewId} onChange={e => setParam({ view: e.target.value === 'freq' ? null : e.target.value, cls: null })}>
        {Object.entries(VIEWS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
      </select>
      {view.yearly && (
        <div className="year-stepper">
          <button onClick={() => setParam({ year: YEARS[yearIdx - 1] })} disabled={yearIdx <= 0} aria-label="Previous year">◀</button>
          <select className="filter-select" value={year} onChange={e => setParam({ year: e.target.value })} aria-label="Summer">
            {[...YEARS].reverse().map(y => <option key={y} value={y}>Summer {y}</option>)}
          </select>
          <button onClick={() => setParam({ year: YEARS[yearIdx + 1] })} disabled={yearIdx >= YEARS.length - 1} aria-label="Next year">▶</button>
        </div>
      )}
      <div className="legend-block">
        {view.bands.map(b => (
          <button key={b.id} className={`legend-btn${cls === b.id ? ' on' : ''}`} aria-pressed={cls === b.id}
            onClick={() => setParam({ cls: cls === b.id ? null : b.id })}>
            <span className="legend-dot" style={{ background: b.color }} />{b.label}<span className="legend-count">{counts[b.id] || 0}</span>
          </button>
        ))}
        <button className={`legend-btn${cls === 'none' ? ' on' : ''}`} aria-pressed={cls === 'none'} onClick={() => setParam({ cls: cls === 'none' ? null : 'none' })}>
          <span className="legend-dot" style={{ background: NO_DATA_COLOR }} />No satellite data<span className="legend-count">{counts.none || 0}</span>
        </button>
        <div className="muted small">Click a class to show only those MPAs.</div>
      </div>

      <label className="field-label" htmlFor="map-eco">Ecoregion <InfoTip text={INFO.ecoregion} align="left" /></label>
      <select id="map-eco" className="filter-select full" value={eco} onChange={e => { setParam({ eco: e.target.value }); setSelected(null) }}>
        <option value="all">All ecoregions</option>
        {ECOREGIONS.map(e => <option key={e} value={e}>{e}</option>)}
      </select>
      <label className="field-label" htmlFor="map-country">Country</label>
      <select id="map-country" className="filter-select full" value={country} onChange={e => { setParam({ country: e.target.value }); setSelected(null) }}>
        {countries.map(c => <option key={c} value={c}>{c === 'all' ? 'All countries' : c}</option>)}
      </select>
      <label className="field-label" htmlFor="map-mpa">MPA <span className="muted">({mpaOptions.length})</span></label>
      <MpaSearch id="map-mpa" options={mpaOptions} selected={selected}
        onSelect={mpa => (mpa ? handleSelect(mpa) : setSelected(null))} />
      <div className="muted small">{visibleMpas.length.toLocaleString('en-GB')} MPA{visibleMpas.length !== 1 ? 's' : ''} shown</div>
    </>
  )

  const selValue = selected ? valueOf(selected) : null
  return (
    <div className="map-shell">
      <div className="map-sidebar">
        <div className="sidebar-block">{controls}</div>
        {selected ? (
          <div className="sidebar-block sidebar-selected">
            <div className="sidebar-selected-head">
              <h3>{selected.NAME}</h3>
              <button onClick={() => setSelected(null)} aria-label="Clear selection" className="icon-btn">✕</button>
            </div>
            <p className="muted small">{[selected.Country, selected.Ecoregion].filter(Boolean).join(' · ')}</p>
            <dl className="mini-stats">
              <div><dt>{view.yearly ? `${view.label.replace(' in a summer', '')} (${year})` : view.label.replace(/ \(.*\)/, '')}</dt>
                <dd>{selValue === null || selValue === undefined ? '—' : view.fmt(selValue)}</dd></div>
            </dl>
            <button className="btn-primary" onClick={() => setModalOpen(true)}>Open MPA sheet</button>
          </div>
        ) : (
          <p className="sidebar-empty">Select an MPA on the map or from the list to open its sheet.</p>
        )}
      </div>

      <div className="map-area">
        <div className="mob-top-bar">
          <button onClick={() => setShowMobileFilter(o => !o)} className={`mob-filter-btn${showMobileFilter ? ' active' : ''}`}>Filters</button>
          <span className="mob-chip secondary">{view.yearly ? `Summer ${year}` : DATA_PERIOD}</span>
          <span className="mob-count">{visibleMpas.length} MPAs</span>
        </div>
        {showMobileFilter && (
          <div className="mob-filter-sheet">
            {controls}
            <button className="mob-apply-btn" onClick={() => setShowMobileFilter(false)}>Show on map</button>
          </div>
        )}

        {selected && isMobile && (
          <div className="mob-card" style={{ maxHeight: cardExpanded ? '78vh' : '7rem' }}>
            <div className="mob-card-handle" onTouchStart={onHandleTouchStart} onTouchMove={onHandleTouchMove}
              onTouchEnd={onHandleTouchEnd} onClick={() => setCardExpanded(o => !o)}>
              <div className="mob-card-bar" />
              <div className="mob-card-header">
                <div className="mob-card-dot" style={{ background: colorOf(selected) }} />
                <div className="mob-card-name">{selected.NAME}</div>
                <span className="mob-card-badge" style={{ background: colorOf(selected) }}>
                  {selValue === null || selValue === undefined ? 'No data' : view.fmt(selValue)}
                </span>
                <span className="mob-card-chevron">{cardExpanded ? '▼' : '▲'}</span>
              </div>
            </div>
            {cardExpanded && (
              <div className="mob-card-body">
                <MpaDetail key={selected.MAPAMED_ID} mpa={selected} />
                <button className="mob-card-close" onClick={() => setSelected(null)}>Close</button>
              </div>
            )}
          </div>
        )}

        <MapContainer center={[38, 15]} zoom={5} style={{ height: '100%', width: '100%' }} zoomControl={false}>
          <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' maxZoom={19} />
          <ZoomControl position="bottomright" />
          <MapController bounds={bounds} />
          {geoData && <PolygonDisplayLayer geoData={geoData} visibleIds={visibleIds} selected={selected} colorOf={colorOf} />}
          {selected && <FlyToSelected selected={selected} geoData={geoData} />}
          {visibleMpas.map(m => {
            const isSel = String(selected?.MAPAMED_ID) === String(m.MAPAMED_ID)
            return (
              <CircleMarker key={m.MAPAMED_ID} center={[m.Lat, m.Lon]} radius={isSel ? 11 : 7}
                pathOptions={{ fillColor: colorOf(m), fillOpacity: 1, color: isSel ? '#fff' : 'rgba(0,0,0,0.3)', weight: isSel ? 3 : 1.5, opacity: 1 }}
                eventHandlers={{
                  click: () => handleSelect(m),
                  mouseover: e => { if (!isSel) e.target.setStyle({ radius: 10, weight: 2.5, color: '#fff' }) },
                  mouseout: e => { if (!isSel) e.target.setStyle({ radius: 7, weight: 1.5, color: 'rgba(0,0,0,0.3)' }) },
                }} />
            )
          })}
        </MapContainer>
      </div>

      {modalOpen && selected && !isMobile && <MpaModal mpa={selected} onClose={closeModal} />}
    </div>
  )
}

import InfoTip from './InfoTip'

// Indicator groups: base of the analysis (blue), marine heatwaves (orange), warming (red)
export function StatGroup({ tone, icon, title, children }) {
  return (
    <section className={`stat-group tone-${tone}`}>
      <h3 className="stat-group-title">
        <span className="stat-group-icon">{icon}</span>
        {title}
      </h3>
      <div className="stat-group-tiles">{children}</div>
    </section>
  )
}

export function StatTile({ value, label, info, sub, valueColor, infoAlign }) {
  return (
    <div className="stat-tile">
      {info && <span className="stat-info"><InfoTip text={info} align={infoAlign ?? 'right'} /></span>}
      <div className="stat-num" style={valueColor ? { color: valueColor } : undefined}>{value}</div>
      <div className="stat-label">{label}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  )
}

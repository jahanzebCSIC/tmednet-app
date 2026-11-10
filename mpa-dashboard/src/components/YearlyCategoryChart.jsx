import { Bar, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CAT_COLOR, CAT_NAMES } from '../lib/mpa'

const ALL_CATS = [1, 2, 3, 4]

function TooltipBox({ active, payload, label, unit, lineLabel, cats }) {
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  const total = cats.reduce((s, c) => s + (row[`c${c}`] || 0), 0)
  const f = v => (unit === '%' ? `${v.toFixed(1)}%` : Math.round(v).toLocaleString('en-GB'))
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-title">Summer {label}</div>
      {[...cats].reverse().map(c => (
        <div key={c} className="chart-tooltip-row"><i style={{ background: CAT_COLOR[c] }} />{CAT_NAMES[c]}<b>{f(row[`c${c}`] || 0)}</b></div>
      ))}
      <div className="chart-tooltip-row total">{cats[0] === 1 ? 'Any category' : `${CAT_NAMES[cats[0]]} or higher`}<b>{f(total)}</b></div>
      {lineLabel && row.line !== undefined && row.line !== null && (
        <div className="chart-tooltip-row line"><i className="line-swatch" />{lineLabel}<b>{row.line.toFixed(1)}%</b></div>
      )}
    </div>
  )
}

// Stacked bars per year by highest heatwave category, with an optional comparison line (in %)
export default function YearlyCategoryChart({ data, unit = '%', lineLabel, height = 260, yMax, cats = ALL_CATS }) {
  const yearTicks = data.map(r => r.year).filter(y => y % 5 === 0)
  return (
    <div>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap={1}>
          <XAxis dataKey="year" tick={{ fontSize: 11 }} ticks={yearTicks} interval={0} />
          <YAxis tick={{ fontSize: 11 }} width={44} domain={[0, yMax ?? (unit === '%' ? 100 : 'auto')]} allowDataOverflow={unit === '%'}
            ticks={unit === '%' && !yMax ? [0, 25, 50, 75, 100] : undefined} tickFormatter={v => (unit === '%' ? `${v}%` : v)} />
          <Tooltip content={<TooltipBox unit={unit} lineLabel={lineLabel} cats={cats} />} cursor={{ fill: 'rgba(26,107,138,0.08)' }} />
          {cats.map(c => <Bar key={c} dataKey={`c${c}`} stackId="cat" fill={CAT_COLOR[c]} isAnimationActive={false} />)}
          {lineLabel && <Line dataKey="line" type="linear" stroke="#1c2b38" strokeWidth={2} dot={false} isAnimationActive={false} />}
        </ComposedChart>
      </ResponsiveContainer>
      <div className="cat-legend">
        {cats.map(c => <span key={c}><i style={{ background: CAT_COLOR[c] }} />{CAT_NAMES[c]}</span>)}
        {lineLabel && <span><i style={{ background: '#1c2b38', height: 2 }} />{lineLabel}</span>}
      </div>
    </div>
  )
}

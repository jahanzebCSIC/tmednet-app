import { useEffect, useMemo, useRef, useState } from 'react'

const norm = s => (s || '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
const MAX_RESULTS = 60

// Type-to-search MPA picker: short scrollable list instead of a 1,000-option native select
export default function MpaSearch({ options, selected, onSelect, id }) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const boxRef = useRef(null)
  const listRef = useRef(null)

  const indexed = useMemo(() => options.map(m => ({ m, key: norm(`${m.NAME} ${m.Country}`) })), [options])
  const results = useMemo(() => {
    const q = norm(query.trim())
    if (!q) return indexed.slice(0, MAX_RESULTS).map(x => x.m)
    const words = q.split(/\s+/)
    const hits = indexed.filter(x => words.every(w => x.key.includes(w)))
    // names that start with the query first
    hits.sort((a, b) => Number(!norm(a.m.NAME).startsWith(q)) - Number(!norm(b.m.NAME).startsWith(q)))
    return hits.slice(0, MAX_RESULTS).map(x => x.m)
  }, [indexed, query])

  useEffect(() => {
    if (!open) return
    const onDown = e => { if (!boxRef.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])

  useEffect(() => {
    listRef.current?.children[active]?.scrollIntoView({ block: 'nearest' })
  }, [active])

  const choose = m => {
    onSelect(m)
    setQuery('')
    setOpen(false)
  }

  const onKeyDown = e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setOpen(true); setActive(a => Math.min(a + 1, results.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(a => Math.max(a - 1, 0)) }
    else if (e.key === 'Enter' && open && results[active]) { e.preventDefault(); choose(results[active]) }
    else if (e.key === 'Escape') { setOpen(false); e.currentTarget.blur() }
  }

  const listId = `${id}-list`
  return (
    <div className="mpa-search" ref={boxRef}>
      <div className="mpa-search-field">
        <input id={id} type="text" className="search-input" autoComplete="off" role="combobox"
          aria-expanded={open} aria-controls={listId} aria-autocomplete="list"
          placeholder={selected ? selected.NAME : 'Type an MPA name…'}
          value={query}
          onChange={e => { setQuery(e.target.value); setActive(0); setOpen(true) }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown} />
        {selected && !query && (
          <button type="button" className="mpa-search-clear" aria-label="Clear selected MPA" onClick={() => onSelect(null)}>✕</button>
        )}
      </div>
      {open && (
        <ul className="mpa-search-list" id={listId} role="listbox" ref={listRef}>
          {results.map((m, i) => (
            <li key={m.MAPAMED_ID} role="option" aria-selected={i === active}
              className={i === active ? 'active' : undefined}
              onMouseEnter={() => setActive(i)} onMouseDown={e => { e.preventDefault(); choose(m) }}>
              <span className="mpa-search-name">{m.NAME}</span>
              <span className="mpa-search-sub">{[m.Country, m.DESIG_ENG].filter(Boolean).join(' · ')}</span>
            </li>
          ))}
          {!results.length && <li className="mpa-search-empty">No MPA matches “{query}”.</li>}
          {results.length === MAX_RESULTS && <li className="mpa-search-empty">Keep typing to narrow the list…</li>}
        </ul>
      )}
    </div>
  )
}

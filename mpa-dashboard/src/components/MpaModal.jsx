import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { IconClose } from './Icons'
import MpaDetail from './MpaDetail'

// Centred, scrollable MPA sheet — same content from the map and from the MPA table
export default function MpaModal({ mpa, onClose }) {
  const closeRef = useRef(null)

  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeRef.current?.focus()
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prevOverflow
    }
  }, [onClose])

  if (!mpa) return null
  return createPortal(
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={mpa.NAME} onClick={e => e.stopPropagation()}>
        <button ref={closeRef} className="modal-close" onClick={onClose} aria-label="Close">
          <IconClose />
        </button>
        <MpaDetail key={mpa.MAPAMED_ID} mpa={mpa} />
      </div>
    </div>,
    document.body
  )
}

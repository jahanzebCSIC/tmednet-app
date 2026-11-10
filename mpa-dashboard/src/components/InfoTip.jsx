// "i" badge that reveals a definition on mouse-over or keyboard focus
export default function InfoTip({ text, align = 'center' }) {
  return (
    <span className={`infotip infotip-${align}`} tabIndex={0} aria-label={text}>
      <span className="infotip-icon" aria-hidden="true">i</span>
      <span className="infotip-bubble" role="tooltip">{text}</span>
    </span>
  )
}

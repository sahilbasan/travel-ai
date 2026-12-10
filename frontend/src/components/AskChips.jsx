/** Tappable answers for the question Nomad just asked, plus "Other" (types your own) and "Just plan it". */
export default function AskChips({ ask, disabled, onPick, onOther }) {
  if (!ask) return null
  const chip = 'rounded-full border px-3.5 py-1.5 text-sm font-semibold transition-colors disabled:opacity-40'
  return (
    <div className="mt-3" role="group" aria-label={ask.question}>
      <p className="mb-2 text-xs font-extrabold uppercase tracking-wide text-moss">{ask.question}</p>
      <div className="flex flex-wrap gap-2">
        {ask.options.map((o) => (
          <button key={o.label} disabled={disabled} onClick={() => onPick(o.send)}
            className={`${chip} border-forest bg-white text-forest hover:bg-lime`}>
            {o.label}
          </button>
        ))}
        <button disabled={disabled} onClick={() => onOther(ask.other)}
          className={`${chip} border-dashed border-moss bg-transparent text-moss hover:bg-white`}>
          {ask.other.label}…
        </button>
        {ask.skip && (
          <button disabled={disabled} onClick={() => onPick('Just plan it')}
            className={`${chip} border-forest bg-forest text-white hover:bg-moss`}>
            Just plan it
          </button>
        )}
      </div>
    </div>
  )
}

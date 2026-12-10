import { useEffect, useState } from 'react'

const TYPE_MS = 55
const DELETE_MS = 28
const HOLD_MS = 1800
const GAP_MS = 350

/** Types each phrase, holds it, deletes it, then moves to the next, forever. */
export default function Typewriter({ phrases }) {
  const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const [index, setIndex] = useState(0)
  const [text, setText] = useState(reduced ? phrases[0] : '')
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    if (reduced) return undefined
    const full = phrases[index]
    let delay = deleting ? DELETE_MS : TYPE_MS
    if (!deleting && text === full) delay = HOLD_MS
    if (deleting && text === '') delay = GAP_MS
    const timer = setTimeout(() => {
      if (!deleting && text === full) setDeleting(true)
      else if (deleting && text === '') { setDeleting(false); setIndex((i) => (i + 1) % phrases.length) }
      else setText(deleting ? full.slice(0, text.length - 1) : full.slice(0, text.length + 1))
    }, delay)
    return () => clearTimeout(timer)
  }, [text, deleting, index, phrases, reduced])

  return (
    <>
      <span aria-hidden="true">{text}</span>
      {!reduced && <span className="type-caret" aria-hidden="true" />}
    </>
  )
}

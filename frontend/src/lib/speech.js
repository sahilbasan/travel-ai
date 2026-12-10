/** Turns a chat reply into text that sounds right when read aloud. */
export function speakable(text) {
  return String(text || '')
    .replace(/\*\*/g, '')
    .replace(/₹\s?([\d,]+)/g, (_, n) => `${n.replace(/,/g, '')} rupees`)
    .replace(/→/g, ' to ')
    .replace(/°C/g, ' degrees celsius')
    .replace(/\bkm\b/g, 'kilometres')
    .replace(/^\s*[-*•]\s+/gm, '')
    .replace(/·/g, ',')
    .replace(/\n+/g, '. ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function askToSpeech(ask) {
  if (!ask) return ''
  return `${speakable(ask.question)} Options: ${ask.options.map((o) => o.label).join(', ')}.`
}

const INTENT = /\b(weather|hotels?|stays?|trains?|buses|bus|flights?|plan|trip|cost|how|what|convert|help)\b/i

/** A bare answer such as "Mumbai" or "4" only makes sense for the question that was asked, so add that context. */
export function normalizeAnswer(ask, raw) {
  const t = raw.trim()
  if (!ask || !t || INTENT.test(t)) return t
  const words = t.split(/\s+/).length
  switch (ask.field) {
    case 'origin': return !/\b(from|to)\b/i.test(t) && words <= 3 && !/\d/.test(t) ? `From ${t}` : t
    case 'destination': return words <= 3 && !/\d/.test(t) ? `Trip to ${t}` : t
    case 'days': return /^\d+$/.test(t) ? `${t} days` : t
    case 'travellers':
      if (/^\d+$/.test(t)) return `${t} people`
      return /^(just me|myself|only me|me)$/i.test(t) ? 'Solo' : t
    case 'style':
      if (/budget|cheap/i.test(t)) return 'Budget style'
      if (/mid/i.test(t)) return 'Mid-range style'
      if (/luxury|premium/i.test(t)) return 'Luxury style'
      return t
    default: return t
  }
}

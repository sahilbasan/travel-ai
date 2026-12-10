import { API } from '../api'

/** Asks the backend to build the trip plan PDF from the cards shown in chat, then saves it. */
export async function downloadPlanPdf(cards, title = 'Trip plan', summary = '') {
  const res = await fetch(`${API}/api/plan-pdf`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, cards, summary }),
  })
  if (!res.ok) throw new Error(res.status === 400 ? 'Plan a trip first, then export it.' : 'PDF export failed.')
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'trip'
  a.href = url
  a.download = `nomad-${slug}.pdf`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
}

/** The cards that make up the latest plan: taken from the newest message that has a budget card. */
export function planCards(messages, budgetOverride) {
  const withCards = messages.filter((m) => m.role === 'assistant' && m.cards?.length)
  const plan = [...withCards].reverse().find((m) => m.cards.some((c) => c.type === 'budget')) || withCards[withCards.length - 1]
  if (!plan) return []
  return plan.cards.map((c) => (c.type === 'budget' && budgetOverride ? { type: 'budget', data: budgetOverride } : c))
}

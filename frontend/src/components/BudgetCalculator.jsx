import { useEffect, useRef, useState } from 'react'
import { Download, Minus, Plus, Wallet } from 'lucide-react'
import { API } from '../api'
import { downloadPlanPdf } from '../lib/pdf'

const inr = (n) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)
const SEGMENTS = ['#112214', '#4A5D4E', '#76FA4E', '#B5D376', '#DCE8CA', '#8FA58F']
const STYLES = [['budget', 'Budget'], ['mid', 'Mid-range'], ['luxury', 'Luxury']]

function Stepper({ label, value, min, max, onChange }) {
  return (
    <div>
      <p className="mb-1 text-xs font-bold text-moss">{label}</p>
      <div className="flex items-center gap-2">
        <button onClick={() => onChange(Math.max(min, value - 1))} aria-label={`Fewer ${label}`}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-white hover:border-forest"><Minus size={15} /></button>
        <span className="w-10 text-center text-lg font-black tabular-nums" aria-live="polite">{value}</span>
        <button onClick={() => onChange(Math.min(max, value + 1))} aria-label={`More ${label}`}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-white hover:border-forest"><Plus size={15} /></button>
      </div>
    </div>
  )
}

/** Live budget calculator. All maths happens on the server so chat and calculator always agree. */
export default function BudgetCalculator({ initial, embedded = false, onResult }) {
  const [destination, setDestination] = useState(initial?.destination || 'Goa')
  const [days, setDays] = useState(initial?.days || 3)
  const [travellers, setTravellers] = useState(initial?.travellers || 2)
  const [style, setStyle] = useState(initial?.style || 'budget')
  const [transport, setTransport] = useState(initial?.transport_cost || 0)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [pdfBusy, setPdfBusy] = useState(false)
  const cbRef = useRef(onResult)
  cbRef.current = onResult

  useEffect(() => {
    const ctrl = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const q = new URLSearchParams({ destination: destination.trim() || 'goa', days, travellers, style, transport_cost: transport || 0 })
        const res = await fetch(`${API}/api/budget?${q}`, { signal: ctrl.signal })
        if (!res.ok) throw new Error(String(res.status))
        const next = await res.json()
        setData(next)
        setError('')
        cbRef.current?.(next)
      } catch (e) {
        if (e.name !== 'AbortError') setError(`Can't reach the Nomad server at ${API}.`)
      }
    }, 250)
    return () => { clearTimeout(timer); ctrl.abort() }
  }, [destination, days, travellers, style, transport])

  const pdf = async () => {
    if (!data) return
    setPdfBusy(true)
    try { await downloadPlanPdf([{ type: 'budget', data }], `${data.destination} budget`) } catch (e) { setError(e.message) }
    setPdfBusy(false)
  }

  return (
    <div className={embedded ? 'mt-3 rounded-xl border border-line bg-canvas p-3' : 'mx-auto w-full max-w-2xl'}>
      {!embedded && (
        <>
          <h1 className="wordmark text-4xl md:text-5xl">Budget calculator</h1>
          <p className="mt-2 text-sm text-moss">Change anything. The total recalculates as you go.</p>
        </>
      )}
      <div className={`${embedded ? '' : 'mt-6 rounded-2xl border border-line bg-white p-5'} space-y-4`}>
        {!embedded && (
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-moss">Destination</span>
            <input value={destination} onChange={(e) => setDestination(e.target.value)} placeholder="Goa, Manali, Bali"
              className="w-full rounded-xl border border-line bg-white px-3 py-2.5 text-sm font-semibold outline-none focus:border-forest" />
          </label>
        )}
        <div className="flex flex-wrap gap-6">
          <Stepper label="Days" value={days} min={1} max={60} onChange={setDays} />
          <Stepper label="Travellers" value={travellers} min={1} max={30} onChange={setTravellers} />
          <label>
            <span className="mb-1 block text-xs font-bold text-moss">Travel cost per person (round trip)</span>
            <input type="number" min={0} step={100} value={transport} onChange={(e) => setTransport(Math.max(0, Number(e.target.value) || 0))}
              className="w-40 rounded-xl border border-line bg-white px-3 py-2 text-sm font-semibold outline-none focus:border-forest" />
          </label>
        </div>
        <div>
          <p className="mb-1 text-xs font-bold text-moss">Style</p>
          <div className="inline-flex gap-1 rounded-xl bg-canvas p-1" role="radiogroup" aria-label="Travel style">
            {STYLES.map(([key, label]) => (
              <button key={key} role="radio" aria-checked={style === key} onClick={() => setStyle(key)}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-bold ${style === key ? 'bg-forest text-white' : 'text-moss'}`}>{label}</button>
            ))}
          </div>
        </div>

        {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        {data && (
          <section aria-label="Calculated budget">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <p className="flex items-center gap-2 text-sm font-extrabold"><Wallet size={16} /> {data.destination}</p>
              <p className="text-xs text-moss">{data.days} days · {data.travellers} {data.travellers === 1 ? 'traveller' : 'travellers'}</p>
            </div>
            <p className="mt-1 text-3xl font-black tracking-tight">{inr(data.total)}</p>
            <p className="text-xs text-moss">{inr(data.per_person)} each · {inr(data.per_day)} per day</p>
            <div className="mt-3 flex h-3 overflow-hidden rounded-full bg-canvas" role="img" aria-label="Budget split">
              {data.items.map((it, i) => <div key={it.label} style={{ width: `${(it.amount / data.total) * 100}%`, background: SEGMENTS[i % SEGMENTS.length] }} />)}
            </div>
            <ul className="mt-3 grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
              {data.items.map((it, i) => (
                <li key={it.label} className="flex items-center justify-between text-sm">
                  <span className="flex items-center gap-2 text-moss"><span className="h-2.5 w-2.5 rounded-full" style={{ background: SEGMENTS[i % SEGMENTS.length] }} />{it.label}</span>
                  <span className="font-bold">{inr(it.amount)}</span>
                </li>
              ))}
            </ul>
            <button onClick={pdf} disabled={pdfBusy}
              className="mt-4 flex items-center gap-2 rounded-xl border border-forest px-3.5 py-2 text-sm font-bold hover:bg-lime disabled:opacity-50">
              <Download size={15} /> {pdfBusy ? 'Preparing PDF' : 'Download budget PDF'}
            </button>
            <p className="mt-2 text-xs text-moss">Planning estimates in INR, not live prices.</p>
          </section>
        )}
      </div>
    </div>
  )
}

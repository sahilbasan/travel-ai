import { useState } from 'react'
import { Bed, Bus, CloudRain, Plane, Ship, SlidersHorizontal, Star, TrainFront, Wallet, ArrowRightLeft } from 'lucide-react'
import BudgetCalculator from './BudgetCalculator'

const inr = (n) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)
const card = 'rounded-2xl border border-line bg-white p-4 shadow-[0_1px_0_#DCE8CA]'
const Estimate = ({ show }) => show ? <span className="rounded-full bg-canvas px-2 py-0.5 text-[11px] font-bold text-moss">Estimate</span> : null

function Hotels({ data }) {
  return (
    <section className={card} aria-label={`Hotels in ${data.destination}`}>
      <h3 className="mb-3 flex items-center gap-2 text-sm font-extrabold"><Bed size={16} /> Stays in {data.destination}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        {data.hotels.map((h) => (
          <article key={h.name} className="flex flex-col rounded-xl border border-line p-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-sm font-bold">{h.name}</p>
                <p className="text-xs text-moss">{h.area}</p>
              </div>
              <span className="sage-badge flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-xs font-extrabold"><Star size={11} fill="#112214" /> {h.rating}</span>
            </div>
            <p className="mt-2 flex flex-wrap gap-1.5">
              {h.amenities.map((a) => <span key={a} className="rounded-full bg-canvas px-2 py-0.5 text-[11px] text-moss">{a}</span>)}
            </p>
            <div className="mt-3 flex items-end justify-between">
              <p><span className="text-lg font-black">{inr(h.price_per_night)}</span><span className="text-xs text-moss"> / night</span></p>
              <Estimate show={h.estimated} />
            </div>
            {data.nights > 0 && <p className="text-xs text-moss">{inr(h.price_per_night * data.nights)} for {data.nights} {data.nights === 1 ? 'night' : 'nights'}</p>}
          </article>
        ))}
      </div>
    </section>
  )
}

const MODES = { train: ['Trains', TrainFront], bus: ['Buses', Bus], flight: ['Flights', Plane], ferry: ['Ferry', Ship] }

function Transport({ data }) {
  const available = Object.keys(MODES).filter((m) => data.options.some((o) => o.mode === m))
  const [mode, setMode] = useState(available[0])
  if (!available.length) {
    return <section className={card}><p className="text-sm text-moss">No direct options found{data.origin ? ` between ${data.origin} and ${data.destination}` : ''}.</p></section>
  }
  const list = data.options.filter((o) => o.mode === mode)
  const legs = [...new Set(list.map((o) => o.leg || 'Getting there'))]
  const Icon = MODES[mode][1]
  return (
    <section className={card} aria-label={data.origin ? `${data.origin} to ${data.destination}` : `Getting around ${data.destination}`}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-extrabold">
          <ArrowRightLeft size={16} />
          {data.origin ? `${data.origin} to ${data.destination}` : `Getting around ${data.destination}`}
          {data.origin && <span className="font-medium text-moss">· {data.distance_km} km {data.distance_kind === 'road' ? 'by road' : 'by air'}</span>}
        </h3>
        <div className="flex gap-1 rounded-xl bg-canvas p-1" role="tablist">
          {available.map((m) => {
            const I = MODES[m][1]
            return (
              <button key={m} role="tab" aria-selected={mode === m} onClick={() => setMode(m)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${mode === m ? 'bg-forest text-white' : 'text-moss'}`}>
                <I size={14} /> {MODES[m][0]}
              </button>
            )
          })}
        </div>
      </div>
      {legs.map((leg) => {
        const group = list.filter((o) => (o.leg || 'Getting there') === leg).sort((a, b) => a.price - b.price)
        return (
          <div key={leg} className="mb-2">
            {(legs.length > 1 || leg !== 'Getting there') && <p className="mb-1.5 text-[11px] font-extrabold uppercase tracking-wide text-moss">{leg}</p>}
            <ul className="space-y-2">
              {group.map((o, i) => (
                <li key={`${o.operator}${o.class}`} className="flex items-center gap-3 rounded-xl border border-line p-3">
                  <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${i === 0 ? 'bg-lime' : 'bg-canvas'}`}><Icon size={17} /></span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-bold">{o.operator} <span className="font-medium text-moss">· {o.class}</span></p>
                    <p className="text-xs text-moss">{o.depart ? `${o.depart} to ${o.arrive} · ${o.duration}` : o.duration}</p>
                    {o.note && <p className="mt-0.5 text-xs text-moss/80">{o.note}</p>}
                  </div>
                  <div className="text-right">
                    <p className="text-base font-black">{inr(o.price)}</p>
                    {i === 0 && group.length > 1 ? <span className="text-[11px] font-bold text-forest">Lowest fare</span> : <Estimate show={o.estimated} />}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )
      })}
      <p className="mt-2 text-xs text-moss">
        {data.origin && <>Distance computed by {data.source}. </>}Fares are typical per-person estimates. Confirm on the operator's site before booking.
      </p>
    </section>
  )
}

const SEGMENTS = ['#112214', '#4A5D4E', '#76FA4E', '#B5D376', '#DCE8CA']

function Budget({ data, onBudget }) {
  const [adjust, setAdjust] = useState(false)
  return (
    <section className={card} aria-label="Trip budget">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-extrabold"><Wallet size={16} /> Budget for {data.destination}</h3>
        <p className="text-xs text-moss">{data.days} days · {data.travellers} {data.travellers === 1 ? 'traveller' : 'travellers'}</p>
      </div>
      <p className="mt-2 text-3xl font-black tracking-tight">{inr(data.total)}</p>
      <p className="text-xs text-moss">About {inr(data.per_person)} each</p>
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
      <button onClick={() => setAdjust((v) => !v)} aria-expanded={adjust}
        className="mt-3 flex items-center gap-2 rounded-xl border border-forest px-3 py-1.5 text-sm font-bold hover:bg-lime">
        <SlidersHorizontal size={15} /> {adjust ? 'Hide calculator' : 'Adjust budget'}
      </button>
      {adjust && <BudgetCalculator embedded initial={data} onResult={onBudget} />}
    </section>
  )
}

function Weather({ data }) {
  const fmt = (d) => new Date(d).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' })
  const now = data.now
  return (
    <section className={card} aria-label={`Weather in ${data.destination}`}>
      <h3 className="mb-3 flex flex-wrap items-center gap-2 text-sm font-extrabold">
        <CloudRain size={16} /> Weather in {data.destination}
        {data.estimated ? <Estimate show /> : <span className="rounded-full bg-lime px-2 py-0.5 text-[11px] font-bold text-forest">Live</span>}
      </h3>
      {now && (
        <div className="mb-3 flex flex-wrap items-end gap-x-6 gap-y-1 rounded-xl bg-canvas p-3">
          <p className="text-4xl font-black tabular-nums">{now.temp}°<span className="text-lg font-bold text-moss">C</span></p>
          <div className="text-sm">
            <p className="font-bold">{now.sky}</p>
            <p className="text-xs text-moss">Feels {now.feels}° · Humidity {now.humidity}% · Wind {now.wind} km/h</p>
          </div>
        </div>
      )}
      <div className="grid grid-cols-5 gap-2">
        {data.days.map((d) => (
          <div key={d.date} className="rounded-xl bg-canvas p-2 text-center">
            <p className="text-[11px] font-semibold text-moss">{fmt(d.date)}</p>
            <p className="mt-1 text-base font-black">{d.max}°</p>
            <p className="text-xs text-moss">{d.min}°</p>
            <p className="mt-1 text-[11px] font-bold">{d.rain}% rain</p>
            {d.sky && <p className="mt-0.5 hidden text-[10px] leading-tight text-moss sm:block">{d.sky}</p>}
          </div>
        ))}
      </div>
    </section>
  )
}

function Currency({ data }) {
  return (
    <section className={card}>
      <p className="text-sm text-moss">{data.amount.toLocaleString('en-IN')} {data.from} is about</p>
      <p className="text-2xl font-black">{data.result.toLocaleString('en-IN')} {data.to}</p>
      <p className="text-xs text-moss">1 {data.from} = {data.rate} {data.to} <Estimate show={data.estimated} /></p>
    </section>
  )
}

const RENDERERS = { hotels: Hotels, transport: Transport, budget: Budget, weather: Weather, currency: Currency }

export default function TripCards({ cards = [], onBudget }) {
  if (!cards.length) return null
  return (
    <div className="mt-3 space-y-3">
      {cards.map((c, i) => {
        const Card = RENDERERS[c.type]
        return Card ? <Card key={`${c.type}-${i}`} data={c.data} onBudget={onBudget} /> : null
      })}
    </div>
  )
}

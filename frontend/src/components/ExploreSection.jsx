import { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion, motionValue, useMotionValue, useSpring, useTransform } from 'framer-motion'
import { ArrowRight, ChevronLeft, ChevronRight } from 'lucide-react'

const THEMES = {
  mountain: {
    sky: ['#7FB2DE', '#F6E8CF'], sun: '#FFF3C4', colors: ['#9DB4CC', '#5C7690', '#22384A'],
    paths: ['M0 560 L200 380 L360 520 L560 300 L780 540 L980 360 L1200 560 L1400 400 L1600 540 V900 H0Z',
      'M0 660 L240 470 L420 620 L640 450 L860 650 L1120 480 L1340 660 L1600 520 V900 H0Z',
      'M0 790 L300 640 L520 770 L800 620 L1060 780 L1360 650 L1600 770 V900 H0Z'],
  },
  beach: {
    sky: ['#FF9F6B', '#FFE9BE'], sun: '#FFF6D6', colors: ['#52B9C6', '#2A93A8', '#F2D49B'],
    paths: ['M0 600 H1600 V900 H0Z',
      'M0 690 Q200 650 400 690 T800 690 T1200 690 T1600 690 V900 H0Z',
      'M0 800 Q400 745 800 800 T1600 790 V900 H0Z'],
  },
  dunes: {
    sky: ['#F4A261', '#FBE3B1'], sun: '#FFF1CF', colors: ['#E9B872', '#C98A4B', '#8E5A2E'],
    paths: ['M0 650 Q300 520 620 620 T1240 600 T1600 650 V900 H0Z',
      'M0 730 Q360 610 760 710 T1600 700 V900 H0Z',
      'M0 830 Q420 730 900 810 T1600 800 V900 H0Z'],
  },
  water: {
    sky: ['#BFE3D0', '#F3F8E4'], sun: '#FFFBE0', colors: ['#7FB59A', '#3E8E86', '#1F5B57'],
    paths: ['M0 610 Q100 520 200 610 T400 600 T600 610 T800 590 T1000 610 T1200 600 T1400 610 T1600 600 V900 H0Z',
      'M0 660 H1600 V900 H0Z',
      'M0 810 Q400 765 800 810 T1600 800 V900 H0Z'],
  },
  hills: {
    sky: ['#CFE8F2', '#F2F7E6'], sun: '#FFFBE0', colors: ['#A8CC8A', '#6FA35C', '#2F6B3E'],
    paths: ['M0 570 Q300 450 640 550 T1300 530 T1600 570 V900 H0Z',
      'M0 660 Q350 550 760 650 T1600 630 V900 H0Z',
      'M0 780 Q400 690 900 770 T1600 750 V900 H0Z'],
  },
}

export const DESTINATIONS = [
  { id: 'ladakh', name: 'Ladakh', region: 'Jammu & Kashmir', theme: 'mountain', line: 'High passes, blue lakes and monasteries above the clouds.', season: 'Jun to Sep', cost: '₹16,000', days: 6 },
  { id: 'goa', name: 'Goa', region: 'Konkan coast', theme: 'beach', line: 'Quiet southern beaches, shack lunches and old Portuguese lanes.', season: 'Nov to Feb', cost: '₹9,000', days: 4 },
  { id: 'jaipur', name: 'Jaipur', region: 'Rajasthan', theme: 'dunes', line: 'Hill forts, bazaars and sunsets over the Aravallis.', season: 'Oct to Mar', cost: '₹8,000', days: 3 },
  { id: 'alleppey', name: 'Alleppey', region: 'Kerala', theme: 'water', line: 'Slow houseboats through coconut-lined backwaters.', season: 'Sep to Mar', cost: '₹10,000', days: 3 },
  { id: 'munnar', name: 'Munnar', region: 'Kerala', theme: 'hills', line: 'Tea slopes, mist at sunrise and cool evenings.', season: 'Sep to May', cost: '₹8,500', days: 3 },
  { id: 'bali', name: 'Bali', region: 'Indonesia', theme: 'beach', line: 'Rice terraces, surf towns and temples by the sea.', season: 'Apr to Oct', cost: '₹45,000', days: 6 },
]

const ZERO = motionValue(0)

function Layer({ d, fill, depth, px, py }) {
  const x = useTransform(px, (v) => v * depth)
  const y = useTransform(py, (v) => v * depth * 0.5)
  return <motion.path d={d} fill={fill} style={{ x, y }} />
}

export function Scene({ theme, px = ZERO, py = ZERO, drift = false }) {
  const t = THEMES[theme]
  const gid = `sky-${theme}-${drift ? 'l' : 's'}`
  return (
    <svg viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={t.sky[0]} />
          <stop offset="1" stopColor={t.sky[1]} />
        </linearGradient>
      </defs>
      <rect width="1600" height="900" fill={`url(#${gid})`} />
      <circle cx="1180" cy="290" r="110" fill={t.sun} opacity="0.9" />
      {drift && (
        <g style={{ animation: 'drift 24s ease-in-out infinite alternate' }} opacity="0.7" fill="#fff">
          <ellipse cx="420" cy="230" rx="150" ry="26" />
          <ellipse cx="520" cy="205" rx="90" ry="24" />
          <ellipse cx="1000" cy="150" rx="120" ry="20" />
        </g>
      )}
      {t.paths.map((d, i) => <Layer key={i} d={d} fill={t.colors[i]} depth={(i + 1) * -14} px={px} py={py} />)}
    </svg>
  )
}

export default function ExploreSection({ onPlan }) {
  const [index, setIndex] = useState(0)
  const [paused, setPaused] = useState(false)
  const mx = useMotionValue(0)
  const my = useMotionValue(0)
  const px = useSpring(mx, { stiffness: 60, damping: 18 })
  const py = useSpring(my, { stiffness: 60, damping: 18 })
  const dest = DESTINATIONS[index]
  const count = DESTINATIONS.length

  const go = useCallback((step) => setIndex((i) => (i + step + count) % count), [count])

  useEffect(() => {
    if (paused || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined
    const timer = setInterval(() => go(1), 7000)
    return () => clearInterval(timer)
  }, [paused, go])

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'ArrowRight') go(1)
      if (e.key === 'ArrowLeft') go(-1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [go])

  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    mx.set(((e.clientX - r.left) / r.width - 0.5) * 2)
    my.set(((e.clientY - r.top) / r.height - 0.5) * 2)
  }

  return (
    <section
      className="relative h-full w-full overflow-hidden bg-forest"
      aria-roledescription="carousel" aria-label="Explore destinations"
      onMouseMove={onMove} onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
    >
      <AnimatePresence initial={false}>
        <motion.div
          key={dest.id} className="absolute -inset-[3%]"
          initial={{ opacity: 0, scale: 1.08 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }}
          transition={{ duration: 0.9, ease: 'easeOut' }}
        >
          <Scene theme={dest.theme} px={px} py={py} drift />
        </motion.div>
      </AnimatePresence>
      <div className="absolute inset-x-0 bottom-0 h-3/5 bg-gradient-to-t from-forest via-forest/70 to-transparent" />

      <div className="absolute inset-x-0 bottom-0 flex flex-col gap-8 px-6 pb-8 md:flex-row md:items-end md:justify-between md:px-12 md:pb-12">
        <div className="max-w-xl" aria-live="polite">
          <AnimatePresence mode="wait">
            <motion.div key={dest.id} initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -12 }} transition={{ duration: 0.45 }}>
              <p className="text-sm font-bold text-lime">{dest.region}</p>
              <h2 className="wordmark text-6xl text-white md:text-8xl">{dest.name}.</h2>
              <p className="mt-3 max-w-md text-base text-white/85 md:text-lg">{dest.line}</p>
              <p className="mt-3 text-sm text-white/70">Best in {dest.season} · {dest.days}-day trip from about {dest.cost} a person</p>
              <button
                onClick={() => onPlan(`Plan a ${dest.days}-day budget trip to ${dest.name}`)}
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-lime px-5 py-3 text-sm font-extrabold text-forest transition-colors hover:bg-lime-hover"
              >
                Plan a trip to {dest.name} <ArrowRight size={16} />
              </button>
            </motion.div>
          </AnimatePresence>
        </div>

        <div className="on-dark flex items-center gap-3">
          <button onClick={() => go(-1)} className="rounded-full border border-white/30 p-2 text-white hover:bg-white/15" aria-label="Previous destination"><ChevronLeft size={18} /></button>
          <div className="flex gap-2" style={{ perspective: 900 }} role="group" aria-label="Choose a destination">
            {DESTINATIONS.map((d, i) => {
              const active = i === index
              return (
                <motion.button
                  key={d.id} onClick={() => setIndex(i)} aria-label={d.name} aria-current={active}
                  animate={{ rotateY: active ? 0 : -24, scale: active ? 1.08 : 0.9, opacity: active ? 1 : 0.7 }}
                  whileHover={{ rotateY: 0, opacity: 1 }}
                  transition={{ type: 'spring', stiffness: 220, damping: 20 }}
                  className={`relative h-24 w-14 overflow-hidden rounded-xl border-2 sm:h-28 sm:w-16 ${active ? 'border-lime' : 'border-white/30'}`}
                  style={{ transformStyle: 'preserve-3d' }}
                >
                  <Scene theme={d.theme} />
                </motion.button>
              )
            })}
          </div>
          <button onClick={() => go(1)} className="rounded-full border border-white/30 p-2 text-white hover:bg-white/15" aria-label="Next destination"><ChevronRight size={18} /></button>
        </div>
      </div>
    </section>
  )
}

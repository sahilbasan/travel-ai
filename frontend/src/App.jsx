import { useCallback, useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowUp, Download, Menu, Mic, Square, Volume2, VolumeX } from 'lucide-react'
import { supabase } from './supabaseClient'
import Sidebar, { CompassMark } from './components/Sidebar'
import AuthModal from './components/AuthModal'
import ExploreSection from './components/ExploreSection'
import TripCards from './components/TripCards'
import AskChips from './components/AskChips'
import Typewriter from './components/Typewriter'
import BudgetCalculator from './components/BudgetCalculator'
import useVoice from './hooks/useVoice'
import { API } from './api'
import { downloadPlanPdf, planCards } from './lib/pdf'
import { askToSpeech, normalizeAnswer, speakable } from './lib/speech'
const STORE = 'nomad.trips.v1'

const SUGGESTIONS = [
  'Goa',
  'Bali',
  'Cheapest way from Belgaum to Goa',
  'Weather in Manali',
]

const HEADLINES = [
  'Where to next?',
  'Sunsets in Goa?',
  'Bali on a budget?',
  'Hills, beaches or backwaters?',
  'Belgaum to Goa this weekend?',
  'Pack light. Go far.',
  'Your next trip starts here.',
]

const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`)

function loadLocal() {
  try {
    return JSON.parse(localStorage.getItem(STORE)) || []
  } catch {
    return []
  }
}

function RichText({ text }) {
  return (
    <div className="space-y-2 leading-relaxed">
      {text.split('\n').map((line, i) => {
        if (!line.trim()) return null
        const bullet = /^\s*[-*•]\s+/.test(line)
        const parts = line.replace(/^\s*[-*•]\s+/, '').split(/(\*\*[^*]+\*\*)/g)
          .map((p, j) => (p.startsWith('**') ? <strong key={j}>{p.slice(2, -2)}</strong> : p))
        return bullet ? <li key={i} className="ml-5 list-disc">{parts}</li> : <p key={i}>{parts}</p>
      })}
    </div>
  )
}

function Typing() {
  return (
    <div className="flex items-center gap-1.5 py-2" role="status" aria-label="Nomad is thinking">
      {[0, 1, 2].map((i) => <span key={i} className="typing-dot h-2 w-2 rounded-full bg-moss" style={{ animationDelay: `${i * 0.15}s` }} />)}
    </div>
  )
}

export default function App() {
  const [session, setSession] = useState(null)
  const [conversations, setConversations] = useState(loadLocal)
  const [activeId, setActiveId] = useState(null)
  const [view, setView] = useState('chat')
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [authOpen, setAuthOpen] = useState(false)
  const endRef = useRef(null)
  const areaRef = useRef(null)
  const inputRef = useRef(null)
  const sendRef = useRef(null)
  const spokenRef = useRef('')
  const voiceModeRef = useRef(false)
  const [placeholder, setPlaceholder] = useState('')
  const [voiceMode, setVoiceMode] = useState(false)
  const [budgetOverrides, setBudgetOverrides] = useState({})
  const [pdfState, setPdfState] = useState({ busy: false, error: '' })

  const user = session?.user || null
  const token = session?.access_token
  const active = conversations.find((c) => c.id === activeId) || null
  const messages = active?.messages || []
  const lastMsg = messages[messages.length - 1]
  const lastKey = active ? `${active.id}:${messages.length}` : ''
  voiceModeRef.current = voiceMode

  const voice = useVoice({ onTranscript: (t) => sendRef.current?.(t) })
  const { canListen, canSpeak, listening, interim, speaking, listen, stopListening, speak, stopSpeaking } = voice

  useEffect(() => {
    try {
      localStorage.setItem(STORE, JSON.stringify(conversations))
    } catch {
      /* storage full or unavailable: trips stay in memory for this session */
    }
  }, [conversations])

  useEffect(() => {
    if (!supabase) return undefined
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((_event, next) => {
      setSession(next)
      if (next) {
        setAuthOpen(false)
        if (window.location.hash.includes('access_token') || window.location.search.includes('code=')) {
          window.history.replaceState({}, '', window.location.pathname)
        }
      }
    })
    return () => data.subscription.unsubscribe()
  }, [])

  const authed = useCallback((extra = {}) => ({ ...extra, ...(token ? { Authorization: `Bearer ${token}` } : {}) }), [token])

  const pushRemote = useCallback((record) => {
    if (!token) return
    fetch(`${API}/api/trips/${record.id}`, {
      method: 'PUT', headers: authed({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ id: record.id, title: record.title, messages: record.messages, updated_at: new Date(record.updatedAt).toISOString() }),
    }).catch(() => {})
  }, [token, authed])

  useEffect(() => {
    if (!token) return
    fetch(`${API}/api/trips`, { headers: authed() })
      .then((r) => (r.ok ? r.json() : { trips: [] }))
      .then(({ trips }) => {
        const remote = trips.map((t) => ({ id: t.id, title: t.title, messages: t.messages || [], updatedAt: Date.parse(t.updated_at) || Date.now() }))
        setConversations((local) => {
          const byId = new Map(local.map((c) => [c.id, c]))
          remote.forEach((r) => { const l = byId.get(r.id); if (!l || r.updatedAt > l.updatedAt) byId.set(r.id, r) })
          const remoteIds = new Set(remote.map((r) => r.id))
          local.filter((c) => !remoteIds.has(c.id)).forEach(pushRemote)
          return [...byId.values()].sort((a, b) => b.updatedAt - a.updatedAt)
        })
      })
      .catch(() => {})
  }, [token]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages.length, busy])

  const commit = (record) => setConversations((prev) => [record, ...prev.filter((c) => c.id !== record.id)])

  const send = async (text) => {
    stopSpeaking()
    const prevAsk = lastMsg?.role === 'assistant' ? lastMsg.ask : null
    const content = normalizeAnswer(prevAsk, text.trim())
    if (!content || busy) return
    setPlaceholder('')
    const id = active?.id || uid()
    const title = active?.title || content.slice(0, 48)
    const withUser = [...messages, { role: 'user', content }]
    commit({ id, title, messages: withUser, updatedAt: Date.now() })
    setActiveId(id)
    setView('chat')
    setInput('')
    setBusy(true)
    let reply
    try {
      const res = await fetch(`${API}/api/chat`, {
        method: 'POST', headers: authed({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ messages: withUser.map(({ role, content: c }) => ({ role, content: c })) }),
      })
      if (!res.ok) throw new Error(String(res.status))
      const data = await res.json()
      reply = { role: 'assistant', content: data.reply, cards: data.cards || [], ask: data.ask || null }
    } catch {
      reply = { role: 'assistant', error: true, content: `I can't reach the Nomad server at ${API}. Start the backend (uvicorn main:app --reload in /backend) and send that again.` }
    }
    const record = { id, title, messages: [...withUser, reply], updatedAt: Date.now() }
    commit(record)
    setBusy(false)
    if (!reply.error) pushRemote(record)
  }

  const remove = (id) => {
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (id === activeId) setActiveId(null)
    if (token) fetch(`${API}/api/trips/${id}`, { method: 'DELETE', headers: authed() }).catch(() => {})
  }

  const googleSignIn = async () => {
    setMenuOpen(false)
    if (!supabase) { setAuthOpen(true); return }
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google', options: { redirectTo: window.location.origin, queryParams: { prompt: 'select_account' } },
    })
    if (error) setAuthOpen(true)
  }

  sendRef.current = send

  // Read new replies aloud in voice mode, then listen again (hands-free conversation).
  useEffect(() => {
    if (!voiceMode || !lastMsg || lastMsg.role !== 'assistant' || lastMsg.error || spokenRef.current === lastKey) return
    spokenRef.current = lastKey
    speak(`${speakable(lastMsg.content)} ${askToSpeech(lastMsg.ask)}`, () => { if (voiceModeRef.current && canListen) listen() })
  }, [lastKey, voiceMode]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (listening && interim) setInput(interim) }, [listening, interim])

  const toggleVoiceMode = () => {
    if (voiceMode) {
      setVoiceMode(false)
      stopSpeaking()
      stopListening()
      return
    }
    spokenRef.current = lastKey
    setVoiceMode(true)
    speak('Voice mode on. Say a destination.', () => { if (canListen) listen() })
  }

  const onMic = () => {
    if (listening) { stopListening(); return }
    stopSpeaking()
    listen()
  }

  const pickOther = (other) => {
    setInput(other.prefill || '')
    setPlaceholder(other.placeholder || '')
    setTimeout(() => {
      const el = inputRef.current
      if (!el) return
      el.focus()
      el.setSelectionRange(el.value.length, el.value.length)
    }, 0)
  }

  const exportPdf = async () => {
    const override = budgetOverrides[activeId]
    const cards = planCards(messages, override)
    const title = cards.find((c) => c.data?.destination)?.data.destination || active?.title || 'Trip plan'
    setPdfState({ busy: true, error: '' })
    try {
      await downloadPlanPdf(cards, `${title} trip plan`)
      setPdfState({ busy: false, error: '' })
    } catch (e) {
      setPdfState({ busy: false, error: e.message || 'PDF export failed.' })
    }
  }

  const startNew = () => { setActiveId(null); setView('chat'); setMenuOpen(false) }
  const planFromExplore = (prompt) => { setActiveId(null); setView('chat'); setTimeout(() => send(prompt), 0) }

  const onKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input) }
  }
  const grow = (e) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`
  }

  return (
    <div className="flex h-full overflow-hidden">
      <Sidebar
        conversations={conversations} activeId={activeId} view={view} user={user} open={menuOpen}
        onNew={startNew} onSelect={(id) => { setActiveId(id); setView('chat'); setMenuOpen(false) }} onDelete={remove}
        onExplore={() => { setView('explore'); setMenuOpen(false) }}
        onBudget={() => { setView('budget'); setMenuOpen(false) }}
        onSignIn={() => { setAuthOpen(true); setMenuOpen(false) }}
        onGoogle={googleSignIn} onSignOut={() => supabase?.auth.signOut()} onClose={() => setMenuOpen(false)}
      />

      <main className="relative flex min-w-0 flex-1 flex-col bg-canvas">
        <button onClick={() => setMenuOpen(true)} className="absolute left-3 top-3 z-20 rounded-xl bg-white/90 p-2.5 text-forest shadow md:hidden" aria-label="Open menu">
          <Menu size={20} />
        </button>

        {view === 'explore' ? (
          <ExploreSection onPlan={planFromExplore} />
        ) : view === 'budget' ? (
          <div className="scroll-soft flex-1 overflow-y-auto px-4 pb-8 pt-16 md:px-8 md:pt-10"><BudgetCalculator /></div>
        ) : (
          <>
            <div ref={areaRef} className="scroll-soft flex-1 overflow-y-auto px-4 pb-4 pt-16 md:px-8 md:pt-8">
              {messages.length === 0 ? (
                <div className="mx-auto flex min-h-full max-w-2xl flex-col justify-center pb-10">
                  <CompassMark size={52} />
                  <h1 className="wordmark mt-5 min-h-[2.1em] text-5xl leading-[1.02] md:text-6xl" aria-label="Where to next?"><Typewriter phrases={HEADLINES} /></h1>
                  <p className="mt-3 max-w-md text-base text-moss">Say or type a place. I'll ask the basics, calculate the route and distance, compare trains, buses and flights, check live weather, and work out the cost.</p>
                  <div className="mt-8 grid gap-3 sm:grid-cols-2">
                    {SUGGESTIONS.map((s) => (
                      <button key={s} onClick={() => send(s)} className="rounded-2xl border border-line bg-white p-4 text-left text-sm font-semibold leading-snug transition-colors hover:border-forest">
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="mx-auto max-w-3xl space-y-6">
                  {messages.map((m, i) => (
                    <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}
                      className={m.role === 'user' ? 'flex justify-end' : 'flex gap-3'}>
                      {m.role === 'user' ? (
                        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-forest px-4 py-2.5 text-sm text-white">{m.content}</div>
                      ) : (
                        <>
                          <div className="mt-0.5 shrink-0"><CompassMark size={28} /></div>
                          <div className="min-w-0 flex-1 text-sm">
                            <div className={m.error ? 'rounded-xl bg-red-50 px-3 py-2 text-red-700' : ''}><RichText text={m.content} /></div>
                            <TripCards cards={m.cards} onBudget={(b) => setBudgetOverrides((p) => ({ ...p, [activeId]: b }))} />
                            {m.cards?.some((c) => c.type === 'budget') && (
                              <div className="mt-3">
                                <button onClick={exportPdf} disabled={pdfState.busy}
                                  className="flex items-center gap-2 rounded-xl bg-forest px-4 py-2 text-sm font-bold text-white hover:bg-moss disabled:opacity-60">
                                  <Download size={15} /> {pdfState.busy ? 'Preparing PDF' : 'Download trip plan (PDF)'}
                                </button>
                                {pdfState.error && <p role="alert" className="mt-1.5 text-xs text-red-700">{pdfState.error}</p>}
                              </div>
                            )}
                            {i === messages.length - 1 && !busy && (
                              <AskChips ask={m.ask} onPick={send} onOther={pickOther} />
                            )}
                          </div>
                        </>
                      )}
                    </motion.div>
                  ))}
                  {busy && <div className="flex gap-3"><div className="shrink-0"><CompassMark size={28} /></div><Typing /></div>}
                  <div ref={endRef} />
                </div>
              )}
            </div>

            <div className="px-4 pb-4 md:px-8 md:pb-6">
              {voice.error && <p role="alert" className="mx-auto mb-2 max-w-3xl text-xs text-red-700">{voice.error}</p>}
              {voiceMode && <p role="status" className="mx-auto mb-2 max-w-3xl text-xs font-bold text-forest">{listening ? 'Listening…' : speaking ? 'Speaking…' : busy ? 'Working…' : 'Voice mode on. Tap the mic to talk.'}</p>}
              <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl border border-line bg-white p-2 pl-5 shadow-sm focus-within:border-forest">
                <textarea
                  ref={inputRef} value={input} onChange={grow} onKeyDown={onKey} rows={1} aria-label="Message Nomad"
                  placeholder={listening ? 'Listening…' : placeholder || 'Type or tap the mic: a place, a route, a budget'}
                  className="max-h-40 flex-1 resize-none bg-transparent py-2.5 text-sm outline-none placeholder:text-moss/60"
                />
                <button onClick={toggleVoiceMode} disabled={!canSpeak || !canListen} aria-pressed={voiceMode}
                  aria-label={voiceMode ? 'Turn voice mode off' : 'Turn voice mode on'}
                  title={canListen && canSpeak ? 'Voice mode: talk and hear replies' : 'Voice needs Chrome, Edge or Safari'}
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-30 ${voiceMode ? 'bg-forest text-lime' : 'text-moss hover:bg-canvas'}`}>
                  {voiceMode ? <Volume2 size={19} /> : <VolumeX size={19} />}
                </button>
                <button onClick={onMic} disabled={!canListen} aria-pressed={listening}
                  aria-label={listening ? 'Stop listening' : 'Speak'}
                  title={canListen ? 'Speak your request' : 'Voice input needs Chrome, Edge or Safari'}
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-30 ${listening ? 'animate-pulse bg-red-600 text-white' : 'text-forest hover:bg-canvas'}`}>
                  {listening ? <Square size={16} fill="currentColor" /> : <Mic size={19} />}
                </button>
                <button onClick={() => send(input)} disabled={!input.trim() || busy} aria-label="Send"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-lime text-forest transition-colors hover:bg-lime-hover disabled:opacity-40">
                  <ArrowUp size={20} strokeWidth={3} />
                </button>
              </div>
            </div>
          </>
        )}
      </main>

      {authOpen && <AuthModal onClose={() => setAuthOpen(false)} />}
    </div>
  )
}

import { useState } from 'react'
import { motion } from 'framer-motion'
import { Loader2, X } from 'lucide-react'
import { supabase, authEnabled } from '../supabaseClient'
import { CompassMark, GoogleG } from './Sidebar'

export default function AuthModal({ onClose }) {
  const [mode, setMode] = useState('signin')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const google = async () => {
    setError('')
    const { error: err } = await supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: window.location.origin, queryParams: { prompt: 'select_account' } } })
    if (err) setError(err.message)
  }

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      if (mode === 'signin') {
        const { error: err } = await supabase.auth.signInWithPassword({ email, password })
        if (err) throw err
        onClose()
      } else {
        const { data, error: err } = await supabase.auth.signUp({
          email, password, options: { data: { full_name: name.trim() }, emailRedirectTo: window.location.origin },
        })
        if (err) throw err
        if (data.session) onClose()
        else setNotice('Almost there. Open the confirmation link we emailed you, then sign in.')
      }
    } catch (err) {
      setError(err.message || 'Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const input = 'w-full rounded-xl border border-line bg-white px-4 py-3 text-sm outline-none placeholder:text-moss/60 focus:border-forest'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-forest/60 p-4" role="dialog" aria-modal="true" aria-label="Sign in to Nomad">
      <motion.div
        initial={{ opacity: 0, y: 16, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.2 }}
        className="relative w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl"
      >
        <button onClick={onClose} className="absolute right-4 top-4 rounded-lg p-1.5 text-moss hover:bg-canvas" aria-label="Close"><X size={18} /></button>
        <div className="mb-5 flex items-center gap-3">
          <CompassMark size={40} />
          <div>
            <h2 className="wordmark text-2xl leading-none">Nomad.</h2>
            <p className="mt-1 text-sm text-moss">Save trips and pick up where you left off.</p>
          </div>
        </div>

        {!authEnabled ? (
          <div className="rounded-2xl bg-canvas p-4 text-sm leading-relaxed text-moss">
            Sign-in isn't set up on this copy of Nomad yet. Add <code className="font-bold text-forest">VITE_SUPABASE_URL</code> and <code className="font-bold text-forest">VITE_SUPABASE_ANON_KEY</code> to <code className="font-bold text-forest">frontend/.env</code>, then restart. You can keep planning as a guest; trips stay on this device.
            <button onClick={onClose} className="mt-4 block w-full rounded-xl bg-lime py-3 font-extrabold text-forest hover:bg-lime-hover">Continue as guest</button>
          </div>
        ) : (
          <>
            <button onClick={google} className="flex w-full items-center justify-center gap-3 rounded-xl border border-line bg-white py-3 text-sm font-bold hover:bg-canvas">
              <GoogleG /> Continue with Gmail
            </button>
            <div className="my-5 flex items-center gap-3 text-xs text-moss"><span className="h-px flex-1 bg-line" />or use email<span className="h-px flex-1 bg-line" /></div>

            <div className="mb-4 grid grid-cols-2 rounded-xl bg-canvas p-1 text-sm font-bold" role="tablist">
              {[['signin', 'Sign in'], ['signup', 'Create account']].map(([id, label]) => (
                <button key={id} role="tab" aria-selected={mode === id} onClick={() => { setMode(id); setError(''); setNotice('') }}
                  className={`rounded-lg py-2 transition-colors ${mode === id ? 'bg-forest text-white' : 'text-moss'}`}>{label}</button>
              ))}
            </div>

            <form onSubmit={submit} className="space-y-3">
              {mode === 'signup' && (
                <input className={input} placeholder="Your name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required />
              )}
              <input className={input} type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
              <input className={input} type="password" placeholder="Password (6+ characters)" value={password} onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} minLength={6} required />
              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{error}</p>}
              {notice && <p className="rounded-lg bg-canvas px-3 py-2 text-sm text-forest" role="status">{notice}</p>}
              <button disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-xl bg-lime py-3 text-sm font-extrabold text-forest hover:bg-lime-hover disabled:opacity-60">
                {busy && <Loader2 size={16} className="animate-spin" />}
                {mode === 'signin' ? 'Sign in' : 'Create account'}
              </button>
            </form>
          </>
        )}
      </motion.div>
    </div>
  )
}

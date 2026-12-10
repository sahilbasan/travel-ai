import { useState } from 'react'
import { Calculator, Compass, LogIn, LogOut, MessageSquare, Plus, Trash2, X } from 'lucide-react'

export const GoogleG = ({ size = 18 }) => (
  <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
    <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.9 6.2C12.4 13.6 17.7 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4.1 7.1-10.1 7.1-17.5z" />
    <path fill="#FBBC05" d="M10.5 28.6c-.5-1.5-.8-3-.8-4.6s.3-3.1.8-4.6l-7.9-6.2C.9 16.4 0 20.1 0 24s.9 7.6 2.6 10.8l7.9-6.2z" />
    <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.5-5.8c-2.1 1.4-4.9 2.3-8.4 2.3-6.3 0-11.6-4.1-13.5-9.9l-7.9 6.2C6.5 42.6 14.6 48 24 48z" />
  </svg>
)

export function CompassMark({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <rect width="48" height="48" rx="13" fill="#76FA4E" />
      <circle cx="24" cy="24" r="12.5" fill="none" stroke="#112214" strokeWidth="2.6" />
      <path d="M31.5 16.5 22.5 22l-1.6 8.6 9.4-5.4z" fill="#112214" />
    </svg>
  )
}

export function Logo({ size = 36, full = false }) {
  const [broken, setBroken] = useState(false)
  if (full && !broken) {
    return <img src="/nomad-logo-full.png" alt="Nomad" height={size} style={{ height: size }} onError={() => setBroken(true)} />
  }
  if (!full && !broken) {
    return <img src="/nomad-icon.png" alt="Nomad" width={size} height={size} className="rounded-xl" onError={() => setBroken(true)} />
  }
  return <CompassMark size={size} />
}

export default function Sidebar({
  conversations, activeId, view, user, open,
  onNew, onSelect, onDelete, onExplore, onBudget, onSignIn, onGoogle, onSignOut, onClose,
}) {
  const name = user?.user_metadata?.full_name || user?.email || ''
  const initial = name.trim().charAt(0).toUpperCase()

  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-forest/50 md:hidden" onClick={onClose} aria-hidden="true" />}
      <aside
        className={`on-dark fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-forest text-white transition-transform duration-300 md:static md:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}
        aria-label="Sidebar"
      >
        <div className="flex items-center justify-between px-5 pb-3 pt-5">
          <div className="flex items-center gap-3">
            <Logo size={36} />
            <span className="wordmark text-2xl">Nomad.</span>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-white/70 hover:bg-white/10 md:hidden" aria-label="Close menu">
            <X size={18} />
          </button>
        </div>

        <div className="space-y-2 px-4 pb-3">
          <button
            onClick={onNew}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-lime px-4 py-3 text-sm font-extrabold text-forest transition-colors hover:bg-lime-hover"
          >
            <Plus size={18} strokeWidth={3} /> New trip
          </button>
          <button
            onClick={onExplore}
            aria-current={view === 'explore' ? 'page' : undefined}
            className={`flex w-full items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-bold transition-colors ${view === 'explore' ? 'border-lime bg-lime/15 text-lime' : 'border-white/15 text-white/85 hover:bg-white/10'}`}
          >
            <Compass size={18} /> Explore destinations
          </button>
          <button
            onClick={onBudget}
            aria-current={view === 'budget' ? 'page' : undefined}
            className={`flex w-full items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-bold transition-colors ${view === 'budget' ? 'border-lime bg-lime/15 text-lime' : 'border-white/15 text-white/85 hover:bg-white/10'}`}
          >
            <Calculator size={18} /> Budget calculator
          </button>
        </div>

        <p className="px-5 pb-2 pt-3 text-xs font-semibold text-white/50">Your trips</p>
        <nav className="scroll-dark flex-1 space-y-1 overflow-y-auto px-3 pb-3" aria-label="Trip history">
          {conversations.length === 0 && (
            <p className="px-3 py-2 text-sm leading-relaxed text-white/50">Trips you plan will show up here.</p>
          )}
          {conversations.map((c) => {
            const active = c.id === activeId && view === 'chat'
            return (
              <div key={c.id} className={`group flex items-center rounded-lg ${active ? 'bg-white/12' : 'hover:bg-white/8'}`}>
                <button onClick={() => onSelect(c.id)} className="flex min-w-0 flex-1 items-center gap-2.5 px-3 py-2.5 text-left text-sm">
                  <MessageSquare size={15} className={active ? 'text-lime' : 'text-white/45'} />
                  <span className={`truncate ${active ? 'font-bold text-white' : 'text-white/80'}`}>{c.title}</span>
                </button>
                <button
                  onClick={() => onDelete(c.id)}
                  className="mr-1 rounded-md p-1.5 text-white/40 opacity-0 hover:text-white focus-visible:opacity-100 group-hover:opacity-100"
                  aria-label={`Delete ${c.title}`}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            )
          })}
        </nav>

        <div className="border-t border-white/10 p-4">
          {user ? (
            <div className="flex items-center gap-3">
              {user.user_metadata?.avatar_url ? (
                <img src={user.user_metadata.avatar_url} alt="" referrerPolicy="no-referrer" className="h-9 w-9 shrink-0 rounded-full object-cover" />
              ) : (
                <div className="sage-badge flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-extrabold text-forest">{initial}</div>
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold">{user.user_metadata?.full_name || 'Traveller'}</p>
                <p className="truncate text-xs text-white/55">{user.email}</p>
              </div>
              <button onClick={onSignOut} className="rounded-lg p-2 text-white/60 hover:bg-white/10 hover:text-white" aria-label="Sign out">
                <LogOut size={16} />
              </button>
            </div>
          ) : (
            <div className="space-y-2">
              <button onClick={onGoogle} className="flex w-full items-center justify-center gap-2.5 rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-forest hover:bg-canvas">
                <GoogleG /> Continue with Google
              </button>
              <button onClick={onSignIn} className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/20 px-4 py-2.5 text-sm font-bold hover:bg-white/10">
                <LogIn size={16} /> Use email instead
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  )
}

import { useCallback, useEffect, useRef, useState } from 'react'

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
const canSpeak = typeof window !== 'undefined' && 'speechSynthesis' in window

/** Browser voice: speech-to-text for input and text-to-speech for replies. No API key needed. */
export default function useVoice({ onTranscript, lang = 'en-IN' }) {
  const recRef = useRef(null)
  const speakId = useRef(0)
  const cb = useRef(onTranscript)
  cb.current = onTranscript
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [speaking, setSpeaking] = useState(false)
  const [error, setError] = useState('')

  const stopListening = useCallback(() => {
    try { recRef.current?.stop() } catch { /* already stopped */ }
  }, [])

  const listen = useCallback(() => {
    if (!SR || recRef.current) return
    setError('')
    const rec = new SR()
    rec.lang = lang
    rec.interimResults = true
    rec.continuous = false
    let finalText = ''
    rec.onresult = (e) => {
      let partial = ''
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const r = e.results[i]
        if (r.isFinal) finalText += r[0].transcript
        else partial += r[0].transcript
      }
      setInterim(finalText || partial)
    }
    rec.onerror = (e) => {
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') setError('Microphone blocked. Allow microphone access in your browser.')
      else if (e.error === 'no-speech') setError('No speech detected. Tap the mic and try again.')
      else if (e.error !== 'aborted') setError('Voice input failed. Try again.')
    }
    rec.onend = () => {
      recRef.current = null
      setListening(false)
      setInterim('')
      if (finalText.trim()) cb.current?.(finalText.trim())
    }
    recRef.current = rec
    setListening(true)
    try { rec.start() } catch { recRef.current = null; setListening(false) }
  }, [lang])

  const stopSpeaking = useCallback(() => {
    speakId.current += 1
    if (canSpeak) window.speechSynthesis.cancel()
    setSpeaking(false)
  }, [])

  const speak = useCallback((text, onDone) => {
    if (!canSpeak || !text) { onDone?.(); return }
    window.speechSynthesis.cancel()
    speakId.current += 1
    const id = speakId.current
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang
    u.rate = 1.02
    u.pitch = 0.85
    const voices = window.speechSynthesis.getVoices()
    const voice = voices.find((v) => v.lang === lang) || voices.find((v) => v.lang.startsWith(lang.slice(0, 2)))
    if (voice) u.voice = voice
    u.onstart = () => { if (id === speakId.current) setSpeaking(true) }
    u.onend = () => { if (id === speakId.current) { setSpeaking(false); onDone?.() } }
    u.onerror = () => { if (id === speakId.current) setSpeaking(false) }
    window.speechSynthesis.speak(u)
  }, [lang])

  useEffect(() => () => {
    try { recRef.current?.abort() } catch { /* ignore */ }
    if (canSpeak) window.speechSynthesis.cancel()
  }, [])

  return { canListen: !!SR, canSpeak, listening, interim, speaking, error, listen, stopListening, speak, stopSpeaking }
}

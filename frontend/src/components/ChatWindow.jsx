import { useState, useRef, useEffect } from 'react'
import './ChatWindow.css'

const WELCOME = [
  'Hello! Here is what I can do:',
  '',
  '📄 Answer questions about your documents: upload a PDF or TXT in the sidebar, then ask me anything about it.',
  '🖼️ Find images by description: upload PNG, JPG or WEBP images, then ask things like "show me cats" or "city skyline at sunset". I show every matching image and describe what it shows.',
  '📎 Find similar images: click the paperclip, attach a picture, and press Send to get related images from your library (add a question if you like).',
  '🗂️ Everything already indexed is listed in the sidebar, with images shown as thumbnails.',
  '',
  'I only know what has been uploaded, so if something is not in your files, I will say so.',
].join('\n')

export default function ChatWindow() {
  const [messages, setMessages] = useState([{ role: 'assistant', text: WELCOME }])
  const [input,    setInput]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const [attached, setAttached] = useState(null)  // { file, url } image to search by
  const bottomRef = useRef()
  const fileRef   = useRef()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  function attach(file) {
    if (!file) return
    if (attached) URL.revokeObjectURL(attached.url)
    setAttached({ file, url: URL.createObjectURL(file) })
  }

  function clearAttached() {
    if (attached) URL.revokeObjectURL(attached.url)
    setAttached(null)
    if (fileRef.current) fileRef.current.value = ''
  }

  async function send() {
    const q = input.trim()
    if ((!q && !attached) || loading) return
    const sent = attached
    setInput('')
    setAttached(null)
    if (fileRef.current) fileRef.current.value = ''
    setMessages((prev) => [...prev, { role: 'user', text: q, attachedUrl: sent?.url }])
    setLoading(true)

    try {
      const base = import.meta.env.VITE_API_URL || ''
      let res
      if (sent) {
        const form = new FormData()
        form.append('image', sent.file)
        form.append('question', q)
        res = await fetch(`${base}/api/query-with-image`, { method: 'POST', body: form })
      } else {
        res = await fetch(`${base}/api/query`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q }),
        })
      }
      const text = await res.text()
      let data
      try { data = JSON.parse(text) } catch { data = { answer: text } }
      if (!res.ok) throw new Error(data.detail || 'Query failed')
      setMessages((prev) => [...prev, { role: 'assistant', text: data.answer, images: (data.sources || []).filter((s) => s.type === 'image') }])
    } catch {
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Error: could not reach the server.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-window">
      <div className="messages">
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="bubble">
              {m.attachedUrl && (
                <img src={m.attachedUrl} alt="attached"
                     style={{ display: 'block', maxWidth: 200, marginBottom: m.text ? 8 : 0, borderRadius: 8 }} />
              )}
              {m.text}
              {m.images?.map((im, k) => (
                <img key={k} src={`${import.meta.env.VITE_API_URL || ''}${im.image_url}`} alt={im.source}
                     style={{ display: 'block', maxWidth: 260, marginTop: 8, borderRadius: 8 }} />
              ))}
            </div>
          </div>
        ))}
        {loading && (
          <div className="msg assistant">
            <div className="bubble thinking">Thinking…</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {attached && (
        <div className="attach-preview">
          <img src={attached.url} alt="to search with" />
          <span>Searching by this image</span>
          <button type="button" onClick={clearAttached} aria-label="Remove image">✕</button>
        </div>
      )}
      <div className="input-bar">
        <input
          ref={fileRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          hidden
          onChange={(e) => attach(e.target.files[0])}
        />
        <button type="button" className="attach-btn" title="Attach an image to find related ones"
                onClick={() => fileRef.current.click()} disabled={loading}>
          📎
        </button>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send()}
          placeholder={attached ? 'Add a question, or just press Send for related images…' : 'Ask a question about your documents…'}
          disabled={loading}
        />
        <button onClick={send} disabled={loading || (!input.trim() && !attached)}>
          Send
        </button>
      </div>
    </div>
  )
}

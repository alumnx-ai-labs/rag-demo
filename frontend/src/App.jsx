import { useState, useEffect, useCallback } from 'react'
import FileUpload from './components/FileUpload'
import ChatWindow from './components/ChatWindow'
import './App.css'

const API = import.meta.env.VITE_API_URL || ''

// An image tile; falls back to the file name if the file can't be loaded
// (e.g. it was indexed by someone else and is not stored on this server).
function ImageTile({ doc }) {
  const [failed, setFailed] = useState(false)
  if (failed) return <div className="image-tile-missing" title={doc.name}>{doc.name}</div>
  return (
    <img
      src={`${API}${doc.image_url}`}
      alt={doc.name}
      title={doc.name}
      onError={() => setFailed(true)}
    />
  )
}

export default function App() {
  const [docs, setDocs] = useState([])

  // Everything already in the database, not just what was uploaded in this session.
  const loadDocs = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/documents`)
      if (!res.ok) return
      const data = await res.json()
      setDocs(data.documents || [])
    } catch {
      /* server not reachable: leave the list as it is */
    }
  }, [])

  useEffect(() => { loadDocs() }, [loadDocs])

  const images = docs.filter((d) => d.type === 'image')
  const others = docs.filter((d) => d.type !== 'image')

  return (
    <div className="app">
      <header className="header">
        <h1>RAG Demo</h1>
        <p>Upload documents and ask questions about them</p>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <FileUpload onUpload={loadDocs} />

          {docs.length > 0 && (
            <div className="file-list">
              <h3>Indexed Documents</h3>
              {others.length > 0 && (
                <ul>
                  {others.map((d) => (
                    <li key={`${d.type}:${d.name}`} title={d.name}>{d.name}</li>
                  ))}
                </ul>
              )}
              {images.length > 0 && (
                <div className="image-grid">
                  {images.map((d) => (
                    <ImageTile key={d.name} doc={d} />
                  ))}
                </div>
              )}
            </div>
          )}
        </aside>

        <main className="chat-area">
          <ChatWindow />
        </main>
      </div>
    </div>
  )
}

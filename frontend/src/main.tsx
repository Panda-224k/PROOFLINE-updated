import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import Dashboard from './Dashboard'
import Create from './Create'
import Order from './Order'

function App() {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const on = () => setHash(location.hash)
    addEventListener('hashchange', on)
    return () => removeEventListener('hashchange', on)
  }, [])
  const [path, query = ''] = hash.split('?')
  const [, page, id, tab] = path.split('/')
  const preselectReq = new URLSearchParams(query).get('req') || undefined
  return <>
    <header className="noprint border-b border-white/10">
      <a href="#/" className="mx-auto flex max-w-6xl items-baseline gap-3 px-4 py-4">
        <span className="text-lg font-black tracking-[0.2em] text-white">PROOF<span className="text-teal-400">LINE</span></span>
        <span className="text-xs text-slate-400">Evidence auditor for field operations</span>
      </a>
    </header>
    <main className="mx-auto max-w-6xl px-4 py-8">
      {page === 'new' ? <Create /> : page === 'order' ? <Order key={id} id={Number(id)} tab={tab ?? 'evidence'} preselectReq={preselectReq} /> : <Dashboard />}
    </main>
  </>
}
createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)

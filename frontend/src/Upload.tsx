import { useEffect, useState } from 'react'
import { api, upload, type Evidence, type WorkOrder } from './api'
import { ErrorBox } from './ui'

type Pending = { file: File; url: string; tags: string[] }

export default function Upload({ wo, evidence, done }: { wo: WorkOrder; evidence: Evidence[]; done: () => void }) {
  const [files, setFiles] = useState<Pending[]>([])
  const [notes, setNotes] = useState(wo.completion_notes)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState('')
  useEffect(() => () => files.forEach(f => URL.revokeObjectURL(f.url)), [])  // eslint-disable-line
  function pick(list: FileList | null) {
    const all = Array.from(list ?? [])
    const ok = all.filter(f => ['image/jpeg', 'image/png', 'image/webp'].includes(f.type) && f.size <= 8 * 1024 * 1024)
    setError(ok.length < all.length ? 'Some files were skipped: only JPEG, PNG or WebP up to 8 MB.' : '')
    setFiles(prev => [...prev, ...ok.map(file => ({ file, url: URL.createObjectURL(file), tags: [] }))])
  }
  const toggle = (i: number, t: string) => setFiles(files.map((f, n) => n !== i ? f : { ...f, tags: f.tags.includes(t) ? f.tags.filter(x => x !== t) : [...f.tags, t] }))
  async function send() {
    const form = new FormData()
    files.forEach(f => form.append('files', f.file))
    form.append('tags', JSON.stringify(files.map(f => f.tags)))
    form.append('notes', notes)
    setError(''); setProgress(0)
    try { await upload(wo.id, form, setProgress); setFiles([]); done() } catch (e) { setError((e as Error).message) }
    setProgress(null)
  }
  const gaps = wo.requirements
  return <div className="space-y-4">
    <div className="card space-y-3">
      <p className="label">Add photographs</p>
      <input type="file" multiple accept="image/jpeg,image/png,image/webp" onChange={e => { pick(e.target.files); e.target.value = '' }} className="text-sm file:btn file:ghost file:mr-3 file:text-slate-200" />
      <p className="text-xs text-slate-400">Tag each photo with the requirement it is meant to prove. A requirement with no tagged photo is MISSING unless an untagged photo could cover it.</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{files.map((f, i) => <div key={f.url} className="rounded-lg border border-white/10 p-2">
        <img src={f.url} alt={f.file.name} className="h-40 w-full rounded object-contain bg-black/30" />
        <p className="my-1 truncate text-xs">{f.file.name}</p>
        <div className="flex flex-wrap gap-1">{gaps.map(r => <button type="button" key={r.req_id} title={r.description} aria-pressed={f.tags.includes(r.req_id)} onClick={() => toggle(i, r.req_id)} className={`rounded border px-2 py-1 text-xs ${f.tags.includes(r.req_id) ? 'border-teal-400 bg-teal-400/20 text-teal-200' : 'border-white/10'}`}>{r.req_id}</button>)}
          <button type="button" className="ml-auto text-xs text-rose-300" onClick={() => setFiles(files.filter((_, n) => n !== i))}>Remove</button></div>
      </div>)}</div>
      <ul className="text-xs text-slate-400">{gaps.map(r => <li key={r.req_id}><b>{r.req_id}</b> {r.description}</li>)}</ul>
      <label className="block space-y-1"><span className="label">Completion notes (saved with the upload)</span>
        <textarea className="input" rows={2} value={notes} onChange={e => setNotes(e.target.value)} /></label>
      {progress !== null && <progress className="w-full accent-teal-400" value={progress} max={100} />}
      <ErrorBox text={error} />
      <button className="btn primary" disabled={!files.length || progress !== null} onClick={send}>Upload {files.length || ''} photo(s)</button>
    </div>
    <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4">{evidence.map(e => <figure key={e.image_id} className="card !p-2">
      <img src={e.url} alt={e.image_id} className="h-36 w-full object-contain" />
      <figcaption className="mt-1 flex justify-between text-xs"><span><b>{e.image_id}</b> {e.tags.join(', ') || 'untagged'}</span>
        <button className="text-rose-300" onClick={() => api(`/work-orders/${wo.id}/evidence/${e.image_id}`, undefined, 'DELETE').then(done, x => setError(x.message))}>Remove</button></figcaption>
    </figure>)}</div>
  </div>
}

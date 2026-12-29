import { useEffect, useState } from 'react'
import { api, apiUrl, upload, type Assessment, type Evidence, type WorkOrder } from './api'
import { ErrorBox, time } from './ui'

type Pending = { file: File; url: string; tags: string[] }

export default function Upload({
  wo, evidence, assessment, integrityNote, preselectReq, done, onAnalyze, running,
}: {
  wo: WorkOrder; evidence: Evidence[]; assessment: Assessment | null; integrityNote?: string
  preselectReq?: string; done: () => void; onAnalyze: () => void; running: boolean
}) {
  const [files, setFiles] = useState<Pending[]>([])
  const [notes, setNotes] = useState(wo.completion_notes)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [confirmed, setConfirmed] = useState<Evidence[] | null>(null)
  useEffect(() => () => files.forEach(f => URL.revokeObjectURL(f.url)), [])  // eslint-disable-line

  const validPreselect = preselectReq && wo.requirements.some(r => r.req_id === preselectReq) ? preselectReq : undefined
  const targetReq = validPreselect ? wo.requirements.find(r => r.req_id === validPreselect) : undefined
  const targetItem = validPreselect ? assessment?.requirements.find(r => r.requirement_id === validPreselect) : undefined
  const recapture = targetItem?.recapture ?? (targetReq ? {
    requirement_id: targetReq.req_id,
    description: targetReq.description,
    why_needed: targetItem ? `Current status is ${targetItem.status}.` : 'Upload supporting photographic evidence.',
    photo_instruction: targetReq.photo_instruction ? `Capture ${targetReq.photo_instruction}.` : `Capture a clear photograph for: ${targetReq.description}.`,
    framing_guidance: targetReq.expected_value
      ? `Move close and frame '${targetReq.expected_value}' straight-on in sharp focus without glare.`
      : 'Hold the camera steady in bright, even lighting with the full subject in frame.',
  } : undefined)

  function pick(list: FileList | null) {
    const all = Array.from(list ?? [])
    const ok = all.filter(f => ['image/jpeg', 'image/png', 'image/webp'].includes(f.type) && f.size <= 8 * 1024 * 1024)
    setError(ok.length < all.length ? 'Some files were skipped: only JPEG, PNG or WebP up to 8 MB.' : '')
    const defaultTags = validPreselect ? [validPreselect] : []
    setConfirmed(null)
    setFiles(prev => [...prev, ...ok.map(file => ({ file, url: URL.createObjectURL(file), tags: [...defaultTags] }))])
  }
  const toggle = (i: number, t: string) => setFiles(files.map((f, n) => n !== i ? f : { ...f, tags: f.tags.includes(t) ? f.tags.filter(x => x !== t) : [...f.tags, t] }))

  async function send() {
    const prevIds = new Set(evidence.map(e => e.image_id))
    const form = new FormData()
    files.forEach(f => form.append('files', f.file))
    form.append('tags', JSON.stringify(files.map(f => f.tags)))
    form.append('notes', notes)
    setError(''); setProgress(0); setConfirmed(null)
    try {
      const updated = await upload(wo.id, form, setProgress)
      const added = updated.filter(e => !prevIds.has(e.image_id))
      setFiles([])
      setConfirmed(added.length ? added : updated.slice(-files.length))
      done()
    } catch (e) { setError((e as Error).message) }
    setProgress(null)
  }

  const gaps = wo.requirements
  return <div className="space-y-4">
    {recapture && <div className="card space-y-2 border-teal-400/40 bg-teal-400/10">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="label !text-teal-300">Guided recapture · {recapture.requirement_id}</p>
        <a href={`#/order/${wo.id}/evidence`} className="text-xs text-slate-300 underline hover:text-white">Clear selection</a>
      </div>
      <p className="font-semibold text-white">{recapture.description}</p>
      <p className="text-sm text-slate-200"><span className="font-semibold text-teal-200">Why needed:</span> {recapture.why_needed}</p>
      <p className="text-sm text-slate-200"><span className="font-semibold text-teal-200">Photo instruction:</span> {recapture.photo_instruction}</p>
      <p className="text-sm text-slate-300"><span className="font-semibold text-teal-200">Framing guidance:</span> {recapture.framing_guidance}</p>
      <p className="text-xs text-teal-200/90">New photos selected below are automatically tagged as <b>{recapture.requirement_id}</b> (you can adjust tags anytime).</p>
    </div>}

    {confirmed && confirmed.length > 0 && <div className="card space-y-3 border-emerald-400/40 bg-emerald-400/10" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="label !text-emerald-300">Upload confirmed</p>
          <p className="mt-1 text-sm text-white">
            Saved {confirmed.map(e => e.image_id).join(', ')}
            {confirmed.some(e => e.tags.length) && ` · tagged ${confirmed.flatMap(e => e.tags).filter((v, i, a) => a.indexOf(v) === i).join(', ')}`}
          </p>
        </div>
        <button className="btn primary" disabled={running} onClick={onAnalyze}>{assessment ? 'Rerun analysis' : 'Analyze evidence'}</button>
      </div>
      {confirmed.some(e => e.duplicate_of.length > 0) && <p className="text-xs text-rose-200">
        Possible duplicate detected: {confirmed.filter(e => e.duplicate_of.length).map(e => `${e.image_id} matches ${e.duplicate_of.join(', ')}`).join('; ')}. Flagged for supervisor review.
      </p>}
      {confirmed.some(e => e.quality_warnings.length > 0) && <ul className="space-y-1 text-xs text-amber-200">
        {confirmed.flatMap(e => e.quality_warnings.map((w, idx) => <li key={`${e.image_id}-${idx}`}><b>{e.image_id}:</b> {w}</li>))}
      </ul>}
    </div>}

    <div className="card space-y-3">
      <p className="label">Add photographs</p>
      <div className="flex flex-wrap items-center gap-3">
        <label className="btn ghost inline-flex items-center gap-2">
          <span>Choose photo(s)</span>
          <input type="file" className="hidden" multiple accept="image/jpeg,image/png,image/webp" onChange={e => { pick(e.target.files); e.target.value = '' }} />
        </label>
        <label className="btn ghost inline-flex items-center gap-2 border-teal-400/40 text-teal-200">
          <span>Take photo (camera)</span>
          <input type="file" className="hidden" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={e => { pick(e.target.files); e.target.value = '' }} />
        </label>
      </div>
      <p className="text-xs text-slate-400">
        Tags are helpful hints — Gemma evaluates <b>every requirement against all uploaded photos</b> so a mis-tagged photo won't cause a false MISSING finding.
      </p>
      {files.length > 0 && <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{files.map((f, i) => <div key={f.url} className="rounded-lg border border-white/10 p-2">
        <img src={f.url} alt={f.file.name} className="h-40 w-full rounded bg-black/30 object-contain" />
        <p className="my-1 truncate text-xs">{f.file.name}</p>
        <div className="flex flex-wrap gap-1">{gaps.map(r => <button type="button" key={r.req_id} title={r.description} aria-pressed={f.tags.includes(r.req_id)} onClick={() => toggle(i, r.req_id)} className={`rounded border px-2 py-1 text-xs ${f.tags.includes(r.req_id) ? 'border-teal-400 bg-teal-400/20 text-teal-200' : 'border-white/10'}`}>{r.req_id}</button>)}
          <button type="button" className="ml-auto text-xs text-rose-300" onClick={() => setFiles(files.filter((_, n) => n !== i))}>Remove</button></div>
      </div>)}</div>}
      <ul className="space-y-0.5 text-xs text-slate-400">{gaps.map(r => <li key={r.req_id}><b className={r.req_id === validPreselect ? 'text-teal-300' : ''}>{r.req_id}</b> {r.description}</li>)}</ul>
      <label className="block space-y-1"><span className="label">Completion notes (saved with the upload)</span>
        <textarea className="input" rows={2} value={notes} onChange={e => setNotes(e.target.value)} /></label>
      {progress !== null && <progress className="w-full accent-teal-400" value={progress} max={100} />}
      <ErrorBox text={error} />
      <button className="btn primary" disabled={!files.length || progress !== null} onClick={send}>Upload {files.length || ''} photo(s)</button>
    </div>

    {evidence.length > 0 && <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{evidence.map(e => <figure key={e.image_id} className={`card !p-3 space-y-2 ${e.duplicate_of.length ? 'border-rose-400/40' : e.quality_warnings.length ? 'border-amber-400/30' : ''}`}>
        <img src={apiUrl(e.url)} alt={e.image_id} className="h-40 w-full rounded bg-black/30 object-contain" />
        <figcaption className="space-y-1 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-bold text-white">{e.image_id} <span className="font-normal text-slate-400">{e.tags.length ? `hint: ${e.tags.join(', ')}` : 'no tag hint'}</span></span>
            <button className="text-rose-300 hover:text-rose-200" onClick={() => api(`/work-orders/${wo.id}/evidence/${e.image_id}`, undefined, 'DELETE').then(done, x => setError(x.message))}>Remove</button>
          </div>
          <p className="text-slate-400">
            {time(e.uploaded_at)}{e.width && e.height ? ` · ${e.width}×${e.height}` : ''}
          </p>
          {e.sha256_short && <p className="font-mono text-[11px] text-slate-400" title={e.sha256}>SHA-256: <span className="text-teal-300">{e.sha256_short}</span></p>}
          {e.duplicate_of.length > 0 && <p className="rounded border border-rose-400/30 bg-rose-400/10 px-2 py-1 text-rose-200">
            Possible duplicate of <b>{e.duplicate_of.join(', ')}</b> (flagged for review)
          </p>}
          {e.quality_warnings.map((w, i) => <p key={i} className="rounded border border-amber-400/30 bg-amber-400/10 px-2 py-1 text-amber-200">{w}</p>)}
        </figcaption>
      </figure>)}</div>
      {integrityNote && <p className="text-xs text-slate-500">{integrityNote}</p>}
    </div>}
  </div>
}

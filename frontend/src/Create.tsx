import { useState, type FormEvent } from 'react'
import { api } from './api'
import { ErrorBox } from './ui'

const blank = { description: '', expected_value: '', photo_instruction: '' }
const demo = {
  job_id: 'PF-2041', title: 'Replace filter cartridge', equipment: 'Water Purifier', description: 'Replace filter cartridge.',
  requirements: [
    { description: 'Verify replacement model WF-204', expected_value: 'WF-204', photo_instruction: 'the model label on the replacement cartridge' },
    { description: 'Photograph the installed component', expected_value: '', photo_instruction: 'the cartridge installed in the purifier' },
    { description: 'Capture the final status indicator', expected_value: '', photo_instruction: "the equipment's final status indicator" },
  ],
}

export default function Create() {
  const [form, setForm] = useState({ job_id: '', title: '', equipment: '', description: '', requirements: [{ ...blank }] })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const req = (i: number, key: keyof typeof blank, value: string) =>
    setForm({ ...form, requirements: form.requirements.map((r, n) => n === i ? { ...r, [key]: value } : r) })
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { const { id } = await api<{ id: number }>('/work-orders', form); location.hash = `#/order/${id}` }
    catch (err) { setError((err as Error).message); setBusy(false) }
  }
  return <form onSubmit={submit} className="mx-auto max-w-3xl space-y-4">
    <div className="flex items-center justify-between"><h1 className="text-2xl font-bold text-white">New work order</h1>
      <button type="button" className="btn ghost" onClick={() => setForm(demo)}>Fill PF-2041 example</button></div>
    <div className="card grid gap-4 sm:grid-cols-2">
      {([['job_id', 'Job ID'], ['title', 'Job title'], ['equipment', 'Equipment'], ['description', 'Description']] as const).map(([k, l]) =>
        <label key={k} className="space-y-1"><span className="label">{l}</span>
          <input className="input" required={k !== 'description'} value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
    </div>
    {form.requirements.map((r, i) => <div key={i} className="card space-y-2">
      <div className="flex justify-between"><span className="label">REQ-{String(i + 1).padStart(2, '0')}</span>
        {form.requirements.length > 1 && <button type="button" className="text-xs text-rose-300" onClick={() => setForm({ ...form, requirements: form.requirements.filter((_, n) => n !== i) })}>Remove</button>}</div>
      <input className="input" required placeholder="Requirement" value={r.description} onChange={e => req(i, 'description', e.target.value)} />
      <input className="input" placeholder="Expected printed model / part number (optional)" value={r.expected_value} onChange={e => req(i, 'expected_value', e.target.value)} />
      <input className="input" placeholder="Required photograph, e.g. the model label on the cartridge" value={r.photo_instruction} onChange={e => req(i, 'photo_instruction', e.target.value)} />
    </div>)}
    <ErrorBox text={error} />
    <div className="flex justify-between">
      <button type="button" className="btn ghost" disabled={form.requirements.length >= 12} onClick={() => setForm({ ...form, requirements: [...form.requirements, { ...blank }] })}>Add requirement</button>
      <button className="btn primary" disabled={busy}>Create work order</button>
    </div>
  </form>
}

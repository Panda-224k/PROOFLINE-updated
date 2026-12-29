import type { Report } from './api'
import { Badge, tone, time } from './ui'

export default function Coverage({ report }: { report: Report }) {
  const a = report.assessment
  if (!a) return <p className="card text-sm text-slate-400">No analysis yet. Upload photos, then select Analyze evidence.</p>
  return <div className="space-y-4">
    <div className="card flex flex-wrap items-center justify-between gap-3">
      <p className="text-xl font-bold text-white">{a.coverage.supported} of {a.coverage.total} requirements supported</p>
      <p className="text-xs text-slate-400">{a.model} · {time(a.analyzed_at)}</p>
      <div className="flex w-full gap-1">{a.requirements.map(r => <span key={r.requirement_id} title={`${r.requirement_id} ${r.status}`} className={`h-2 flex-1 rounded border ${tone[r.status]}`} />)}</div>
    </div>
    {a.requirements.map(r => <article key={r.requirement_id} className="card grid gap-4 md:grid-cols-[1fr_18rem]">
      <div className="space-y-2">
        <div className="flex items-center gap-3"><Badge s={r.status} /><span className="label">{r.requirement_id} · {r.source === 'rule' ? 'backend rule' : 'Gemma'}</span></div>
        <h3 className="font-semibold text-white">{r.description}</h3>
        {r.expected_value && <p className="text-sm">Expected <b>{r.expected_value}</b> · Read <b>{r.observed_value ?? 'nothing'}</b></p>}
        <p className="text-sm"><span className="label">Observation </span>{r.observation}</p>
        <p className="text-sm"><span className="label">Explanation </span>{r.explanation}</p>
        {r.uncertainty_notes.map((n, i) => <p key={i} className="text-sm text-amber-300">Uncertainty: {n}</p>)}
        {r.suggested_action && <p className="text-sm text-slate-400">Next: {r.suggested_action}</p>}
        {r.gap_request && <div className="rounded-lg border border-teal-400/40 bg-teal-400/10 p-3">
          <p className="label !text-teal-300">Evidence gap request</p><p className="my-1 text-sm">{r.gap_request}</p>
          <a className="noprint btn primary inline-block" href={`#/order/${report.work_order.id}/evidence`}>Upload this photo</a></div>}
      </div>
      <div className="space-y-2">{r.evidence_image_ids.length ? r.evidence_image_ids.map(id => {
        const e = report.evidence.find(x => x.image_id === id)!
        return <a key={id} href={e.url} target="_blank" rel="noreferrer" className="block"><img src={e.url} alt={`${id} evidence`} className="max-h-52 w-full rounded-lg object-contain bg-black/30" />
          <p className="text-xs text-slate-400">{id}{e.removed && ' (removed since analysis)'}</p></a>
      }) : <div className="grid h-32 place-items-center rounded-lg border border-dashed border-white/15 text-sm text-slate-500">No supporting image</div>}</div>
    </article>)}
  </div>
}

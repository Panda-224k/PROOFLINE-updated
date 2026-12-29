import { apiUrl, type Report } from './api'
import Timeline from './Timeline'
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
    <Timeline timeline={report.timeline} history={report.history} />
    {a.requirements.map(r => <article key={r.requirement_id} className="card grid gap-4 md:grid-cols-[1fr_18rem]">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-3"><Badge s={r.status} /><span className="label">{r.requirement_id} · {r.source === 'rule' ? 'backend rule' : 'Gemma'}</span></div>
        <h3 className="font-semibold text-white">{r.description}</h3>
        {r.expected_value && <p className="text-sm">Expected <b>{r.expected_value}</b> · Read <b>{r.observed_value ?? 'nothing'}</b></p>}
        <p className="text-sm"><span className="label">Observation </span>{r.observation}</p>
        <p className="text-sm"><span className="label">Explanation </span>{r.explanation}</p>
        {r.uncertainty_notes.map((n, i) => <p key={i} className="text-sm text-amber-300">Uncertainty: {n}</p>)}
        {r.suggested_action && <p className="text-sm text-slate-400">Next: {r.suggested_action}</p>}
        {(r.recapture || r.gap_request) && <div className="space-y-1.5 rounded-lg border border-teal-400/40 bg-teal-400/10 p-3">
          <p className="label !text-teal-300">Guided recapture request · {r.requirement_id}</p>
          {r.recapture ? <>
            <p className="text-sm font-semibold text-white">{r.recapture.description}</p>
            <p className="text-xs text-slate-200"><b>Why needed:</b> {r.recapture.why_needed}</p>
            <p className="text-xs text-slate-200"><b>Photo instruction:</b> {r.recapture.photo_instruction}</p>
            <p className="text-xs text-slate-300"><b>Framing guidance:</b> {r.recapture.framing_guidance}</p>
          </> : <p className="text-sm">{r.gap_request}</p>}
          <div className="pt-1">
            <a className="noprint btn primary inline-block" href={`#/order/${report.work_order.id}/evidence?req=${encodeURIComponent(r.requirement_id)}`}>Upload this photo</a>
          </div>
        </div>}
      </div>
      <div className="space-y-2">{r.evidence_image_ids.length ? r.evidence_image_ids.map(id => {
        const e = report.evidence.find(x => x.image_id === id)
        if (!e) return <p key={id} className="text-xs text-slate-500">{id}</p>
        return <div key={id} className="space-y-1">
          <a href={apiUrl(e.url)} target="_blank" rel="noreferrer" className="block">
            <img src={apiUrl(e.url)} alt={`${id} evidence`} className="max-h-52 w-full rounded-lg bg-black/30 object-contain" />
          </a>
          <p className="text-xs text-slate-300">
            <b>{id}</b>{e.removed && ' (removed since analysis)'}
            {e.sha256_short && <span className="ml-2 font-mono text-[11px] text-slate-400" title={e.sha256}>{e.sha256_short}</span>}
          </p>
          {e.duplicate_of.length > 0 && <p className="text-[11px] text-rose-300">Possible duplicate of {e.duplicate_of.join(', ')}</p>}
          {e.quality_warnings.map((w, i) => <p key={i} className="text-[11px] text-amber-300">{w}</p>)}
        </div>
      }) : <div className="grid h-32 place-items-center rounded-lg border border-dashed border-white/15 text-sm text-slate-500">No supporting image</div>}</div>
    </article>)}
  </div>
}

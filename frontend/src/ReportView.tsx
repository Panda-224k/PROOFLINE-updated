import type { Report, Status } from './api'
import { Badge, State, time } from './ui'

export default function ReportView({ report }: { report: Report }) {
  const { work_order: wo, assessment: a } = report
  if (!a) return <p className="card text-sm text-slate-400">No analysis yet.</p>
  const of = (s: Status) => a.requirements.filter(r => r.status === s)
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }))
    Object.assign(document.createElement('a'), { href: url, download: `${wo.job_id}-evidence-report.json` }).click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <div className="space-y-4">
    <div className="noprint flex gap-2"><button className="btn ghost" onClick={download}>Export JSON</button><button className="btn ghost" onClick={() => print()}>Print</button></div>
    <div className="card space-y-1 text-sm">
      <p className="label">Evidence report</p><h2 className="text-lg font-bold">{wo.job_id} · {wo.title}</h2>
      <p>{wo.equipment}. {wo.description}</p><p>Completion notes: {wo.completion_notes || 'none'}</p>
      <p>Evidence: {a.overall_status.replaceAll('_', ' ')} · {a.coverage.supported}/{a.coverage.total} supported{a.stale && ' · OUT OF DATE'}</p>
      <p>Analyzed {time(a.analyzed_at)} with {a.model}</p><State s={wo.review_status} />
    </div>
    {a.requirements.map(r => <div key={r.requirement_id} className="card text-sm">
      <div className="flex justify-between gap-2"><b>{r.requirement_id} {r.description}</b><Badge s={r.status} /></div>
      <p>Evidence: {r.evidence_image_ids.join(', ') || 'none'}</p><p>{r.observation} {r.explanation}</p>
      {r.uncertainty_notes.length > 0 && <p>Uncertainty: {r.uncertainty_notes.join('; ')}</p>}
      {(r.gap_request || r.suggested_action) && <p>Next: {r.gap_request || r.suggested_action}</p>}
    </div>)}
    <div className="card grid gap-3 text-sm sm:grid-cols-3">{(['MISSING', 'MISMATCH', 'UNCLEAR'] as const).map(s =>
      <div key={s}><p className="label">{s}</p><p>{of(s).map(r => r.requirement_id).join(', ') || 'none'}</p></div>)}</div>
    <p className="text-xs text-slate-500">{report.disclaimer}</p>
  </div>
}

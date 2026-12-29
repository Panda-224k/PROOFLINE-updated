import type { Report, Status } from './api'
import Timeline from './Timeline'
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
      <p className="label">Evidence report</p><h2 className="text-lg font-bold text-white">{wo.job_id} · {wo.title}</h2>
      <p>{wo.equipment}. {wo.description}</p><p>Completion notes: {wo.completion_notes || 'none'}</p>
      <p>Evidence: {a.overall_status.replaceAll('_', ' ')} · {a.coverage.supported}/{a.coverage.total} supported{a.stale && ' · OUT OF DATE'}</p>
      <p>Analyzed {time(a.analyzed_at)} with {a.model}</p><State s={wo.review_status} />
    </div>
    <Timeline timeline={report.timeline} history={report.history} />
    {a.requirements.map(r => <div key={r.requirement_id} className="card text-sm space-y-1">
      <div className="flex justify-between gap-2"><b>{r.requirement_id} {r.description}</b><Badge s={r.status} /></div>
      <p>Evidence: {r.evidence_image_ids.join(', ') || 'none'}</p><p>{r.observation} {r.explanation}</p>
      {r.uncertainty_notes.length > 0 && <p>Uncertainty: {r.uncertainty_notes.join('; ')}</p>}
      {(r.gap_request || r.suggested_action) && <p>Next: {r.gap_request || r.suggested_action}</p>}
    </div>)}
    <div className="card grid gap-3 text-sm sm:grid-cols-3">{(['MISSING', 'MISMATCH', 'UNCLEAR'] as const).map(s =>
      <div key={s}><p className="label">{s}</p><p>{of(s).map(r => r.requirement_id).join(', ') || 'none'}</p></div>)}</div>
    <div className="card space-y-2 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="label">Evidence integrity &amp; quality</p>
        <p className="text-xs text-slate-400">
          {report.integrity.active_count} active · {report.integrity.duplicate_count} duplicate{report.integrity.duplicate_count !== 1 ? 's' : ''} · {report.integrity.quality_warning_count} quality warning{report.integrity.quality_warning_count !== 1 ? 's' : ''}
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead><tr className="border-b border-white/10 text-slate-400"><th className="py-1.5 pr-3">ID</th><th className="py-1.5 pr-3">Uploaded</th><th className="py-1.5 pr-3">SHA-256</th><th className="py-1.5 pr-3">Dimensions</th><th className="py-1.5">Flags</th></tr></thead>
          <tbody>{report.evidence.map(e => <tr key={e.image_id} className="border-b border-white/5">
            <td className="py-1.5 pr-3 font-semibold">{e.image_id}{e.removed ? ' (removed)' : ''}</td>
            <td className="py-1.5 pr-3 text-slate-400">{time(e.uploaded_at)}</td>
            <td className="py-1.5 pr-3 font-mono text-teal-300" title={e.sha256}>{e.sha256_short || '—'}</td>
            <td className="py-1.5 pr-3 text-slate-400">{e.width && e.height ? `${e.width}×${e.height}` : '—'}</td>
            <td className="py-1.5">
              {e.duplicate_of.length > 0 && <span className="mr-2 text-rose-300">Duplicate of {e.duplicate_of.join(', ')}</span>}
              {e.quality_warnings.length > 0 && <span className="text-amber-300">{e.quality_warnings.join('; ')}</span>}
              {!e.duplicate_of.length && !e.quality_warnings.length && <span className="text-slate-500">none</span>}
            </td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500">{report.integrity.note}</p>
    </div>
    <p className="text-xs text-slate-500">{report.disclaimer}</p>
  </div>
}

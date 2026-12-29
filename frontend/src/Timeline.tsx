import type { HistoryEntry, Timeline as TimelineData } from './api'
import { Badge, time } from './ui'

const outcomeTone = {
  resolved: 'text-emerald-300 border-emerald-400/30 bg-emerald-400/10',
  regressed: 'text-rose-300 border-rose-400/30 bg-rose-400/10',
  changed: 'text-teal-300 border-teal-400/30 bg-teal-400/10',
  unchanged: 'text-slate-400 border-white/10 bg-white/5',
}

export default function Timeline({ timeline, history }: { timeline: TimelineData | null; history: HistoryEntry[] }) {
  if (!history.length) return null
  return <section className="card space-y-4">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <div>
        <p className="label">Evidence resolution timeline</p>
        {timeline ? <p className="mt-1 text-sm text-slate-300">
          Run #{timeline.previous_assessment_id} ({timeline.previous_coverage.supported}/{timeline.previous_coverage.total})
          <span className="mx-2 text-slate-500">→</span>
          Run #{timeline.current_assessment_id} (<b className="text-white">{timeline.current_coverage.supported}/{timeline.current_coverage.total} supported</b>)
        </p> : <p className="mt-1 text-sm text-slate-400">Baseline assessment recorded. Upload new evidence and rerun analysis to compare changes.</p>}
      </div>
      {timeline && <div className="flex flex-wrap gap-2 text-xs">
        <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-0.5 text-emerald-300">{timeline.resolved.length} resolved</span>
        <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-0.5 text-slate-300">{timeline.unresolved.length} unresolved</span>
      </div>}
    </div>

    {timeline && <>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
        <span>Analyzed: {time(timeline.current_analyzed_at)}</span>
        <span>New images: <b className="text-teal-300">{timeline.new_image_ids.length ? timeline.new_image_ids.join(', ') : 'none'}</b></span>
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {timeline.changes.map(c => <div key={c.requirement_id} className="flex flex-col gap-1.5 rounded-lg border border-white/10 bg-[#0a1120] p-3 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-bold text-white">{c.requirement_id}</span>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${outcomeTone[c.outcome]}`}>{c.outcome}</span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {c.previous_status ? <Badge s={c.previous_status} /> : <span className="text-slate-500">NEW</span>}
            <span className="text-slate-500">→</span>
            <Badge s={c.current_status} />
          </div>
          {c.description && <p className="truncate text-slate-400" title={c.description}>{c.description}</p>}
        </div>)}
      </div>
    </>}

    {history.length > 0 && <details className="border-t border-white/10 pt-3 text-xs">
      <summary className="cursor-pointer font-semibold uppercase tracking-wider text-slate-400 hover:text-slate-200">
        Stored assessments ({history.length})
      </summary>
      <div className="mt-2 space-y-1.5">
        {history.map(h => <div key={h.assessment_id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-white/5 bg-[#0a1120]/60 px-3 py-2">
          <span><b className="text-white">Run #{h.assessment_id}</b> · {h.coverage.supported}/{h.coverage.total} supported{h.image_count !== null && ` · ${h.image_count} img`}</span>
          <span className="text-slate-400">{h.model} · {time(h.analyzed_at)}</span>
        </div>)}
      </div>
    </details>}
  </section>
}

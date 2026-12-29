import { useEffect, useState } from 'react'
import { api, type Dashboard as Data, type Status } from './api'
import { ErrorBox, State, time, tone } from './ui'

const ORDER_STATUSES: Status[] = ['SUPPORTED', 'MISMATCH', 'UNCLEAR', 'MISSING']

export default function Dashboard() {
  const [data, setData] = useState<Data>()
  const [error, setError] = useState('')
  useEffect(() => { api<Data>('/work-orders').then(setData, e => setError(e.message)) }, [])
  if (!data) return <><ErrorBox text={error} />{!error && <p>Loading…</p>}</>
  const s = data.stats
  const stats = [
    ['Work orders', s.total_orders, `${s.approved_orders} approved`],
    ['Pending reviews', s.pending_reviews, `${s.total_images} active photos`],
    ['Open evidence gaps', s.open_gaps, 'from current assessments'],
    ['Duplicate alerts', s.duplicate_alerts, 'exact SHA-256 matches'],
    ['Quality warnings', s.quality_warnings, 'informational only'],
  ] as const
  const totalAssessed = ORDER_STATUSES.reduce((n, k) => n + s.status_counts[k], 0)
  return <div className="space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="text-2xl font-bold text-white">Don't just report that the job is done.</h1>
        <p className="text-slate-400">Show what the evidence actually supports.</p></div>
      <a href="#/new" className="btn primary">Create Work Order</a>
    </div>

    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">{stats.map(([k, v, sub]) =>
      <div key={k} className="card space-y-1 !p-4">
        <p className="label">{k}</p>
        <p className="text-3xl font-bold text-white">{v}</p>
        <p className="text-xs text-slate-400">{sub}</p>
      </div>)}
    </div>

    {totalAssessed > 0 && <div className="card space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="label">Current assessment status breakdown</p>
        <p className="text-xs text-slate-400">{totalAssessed} assessed requirement{totalAssessed !== 1 ? 's' : ''} (excludes stale analyses)</p>
      </div>
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-white/5">
        {ORDER_STATUSES.map(st => {
          const count = s.status_counts[st]
          if (!count) return null
          return <div key={st} title={`${st}: ${count}`} className={`border-r border-[#111b2e] last:border-0 ${tone[st]}`} style={{ width: `${(count / totalAssessed) * 100}%` }} />
        })}
      </div>
      <div className="flex flex-wrap gap-3 text-xs">
        {ORDER_STATUSES.map(st => <span key={st} className={`rounded-full border px-2.5 py-0.5 font-semibold ${tone[st]}`}>{st}: {s.status_counts[st]}</span>)}
      </div>
    </div>}

    <div className="grid gap-4 lg:grid-cols-3">
      <section className="card lg:col-span-2">
        <div className="mb-3 flex items-center justify-between"><h2 className="label">Work orders</h2><span className="text-xs text-slate-400">{data.work_orders.length} total</span></div>
        {!data.work_orders.length && <p className="text-sm text-slate-400">No work orders yet. Create one to start.</p>}
        <div className="divide-y divide-white/5">
          {data.work_orders.map(w => <a key={w.id} href={`#/order/${w.id}`} className="flex flex-col gap-2 py-3 transition hover:bg-white/5 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <p className="font-semibold text-white">{w.job_id} · {w.title}</p>
              <p className="text-sm text-slate-400">
                {w.equipment} · {w.image_count} photo{w.image_count !== 1 ? 's' : ''}
                {w.coverage && ` · ${w.coverage.supported}/${w.coverage.total} supported`}
                {w.stale && <span className="text-amber-300"> · analysis out of date</span>}
              </p>
              <div className="flex flex-wrap gap-1.5 text-[11px]">
                {w.gaps > 0 && <span className="rounded border border-teal-400/30 bg-teal-400/10 px-2 py-0.5 text-teal-200">{w.gaps} gap{w.gaps !== 1 ? 's' : ''}</span>}
                {w.duplicate_count > 0 && <span className="rounded border border-rose-400/30 bg-rose-400/10 px-2 py-0.5 text-rose-200">{w.duplicate_count} duplicate{w.duplicate_count !== 1 ? 's' : ''}</span>}
                {w.quality_warning_count > 0 && <span className="rounded border border-amber-400/30 bg-amber-400/10 px-2 py-0.5 text-amber-200">{w.quality_warning_count} quality warning{w.quality_warning_count !== 1 ? 's' : ''}</span>}
              </div>
              {w.status_counts && <div className="flex max-w-xs gap-0.5 pt-0.5">
                {ORDER_STATUSES.map(st => Array.from({ length: w.status_counts![st] }).map((_, idx) =>
                  <span key={`${st}-${idx}`} title={st} className={`h-1.5 flex-1 rounded-sm border ${tone[st]}`} />))}
              </div>}
            </div>
            <State s={w.review_status} />
          </a>)}
        </div>
      </section>
      <section className="card">
        <h2 className="label mb-3">Recent activity</h2>
        {!data.recent.length && <p className="text-sm text-slate-400">No activity recorded yet.</p>}
        <div className="divide-y divide-white/5">
          {data.recent.map((r, i) => <div key={i} className="py-2.5 text-sm">
            <p className="text-slate-200">{r.event} <span className="font-semibold text-teal-300">{r.job_id}</span>
              {r.count > 1 && <span className="ml-1.5 rounded-full border border-teal-400/30 bg-teal-400/10 px-2 py-0.5 text-[10px] font-semibold text-teal-200">{r.count} items</span>}
            </p>
            {r.detail && <p className="truncate text-xs text-slate-400" title={r.detail}>{r.detail}</p>}
            <p className="text-[11px] text-slate-500">{time(r.created_at)}</p>
          </div>)}
        </div>
      </section>
    </div>
  </div>
}

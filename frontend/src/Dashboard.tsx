import { useEffect, useState } from 'react'
import { api, type Dashboard as Data } from './api'
import { ErrorBox, State, time } from './ui'

export default function Dashboard() {
  const [data, setData] = useState<Data>()
  const [error, setError] = useState('')
  useEffect(() => { api<Data>('/work-orders').then(setData, e => setError(e.message)) }, [])
  if (!data) return <><ErrorBox text={error} />{!error && <p>Loading…</p>}</>
  const stats = [['Total work orders', data.work_orders.length],
    ['Pending reviews', data.work_orders.filter(w => w.review_status === 'PENDING_REVIEW').length],
    ['Open evidence requests', data.work_orders.reduce((n, w) => n + w.gaps, 0)]] as const
  return <div className="space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="text-2xl font-bold text-white">Don't just report that the job is done.</h1>
        <p className="text-slate-400">Show what the evidence actually supports.</p></div>
      <a href="#/new" className="btn primary">Create Work Order</a>
    </div>
    <div className="grid gap-4 sm:grid-cols-3">{stats.map(([k, v]) =>
      <div key={k} className="card"><p className="label">{k}</p><p className="mt-2 text-3xl font-bold text-white">{v}</p></div>)}</div>
    <div className="grid gap-4 lg:grid-cols-3">
      <section className="card lg:col-span-2"><h2 className="label mb-3">Work orders</h2>
        {!data.work_orders.length && <p className="text-sm text-slate-400">No work orders yet. Create one to start.</p>}
        {data.work_orders.map(w => <a key={w.id} href={`#/order/${w.id}`} className="flex flex-wrap items-center justify-between gap-2 border-t border-white/5 py-3 hover:bg-white/5">
          <div><p className="font-semibold text-white">{w.job_id} · {w.title}</p><p className="text-sm text-slate-400">{w.equipment}
            {w.coverage && ` · ${w.coverage.supported}/${w.coverage.total} supported`}{w.stale && ' · analysis out of date'}</p></div>
          <State s={w.review_status} /></a>)}
      </section>
      <section className="card"><h2 className="label mb-3">Recent activity</h2>
        {data.recent.map((r, i) => <div key={i} className="border-t border-white/5 py-2 text-sm">
          <p>{r.event} <span className="text-teal-300">{r.job_id}</span></p><p className="text-xs text-slate-500">{time(r.created_at)}</p></div>)}
      </section>
    </div>
  </div>
}

import { useCallback, useEffect, useState } from 'react'
import { api, type Job, type Report } from './api'
import { ErrorBox, State } from './ui'
import Upload from './Upload'
import Coverage from './Coverage'
import ReportView from './ReportView'
import Review from './Review'

const STAGES = ['Understanding requirements', 'Analyzing images', 'Mapping evidence', 'Checking coverage', 'Generating report']

export default function Order({ id, tab, preselectReq }: { id: number; tab: string; preselectReq?: string }) {
  const [report, setReport] = useState<Report>()
  const [job, setJob] = useState<Job>({ state: 'idle' })
  const [error, setError] = useState('')
  const load = useCallback(() => api<Report>(`/work-orders/${id}/report`).then(setReport, e => setError(e.message)), [id])
  const poll = useCallback(() => api<Job>(`/work-orders/${id}/analysis`).then(setJob, e => setError(e.message)), [id])
  useEffect(() => { load(); poll() }, [load, poll])
  useEffect(() => {
    if (job.state !== 'running') return
    const t = setTimeout(async () => {
      const next = await api<Job>(`/work-orders/${id}/analysis`).catch(() => job)
      setJob({ ...next })
      if (next.state !== 'running') { await load(); if (next.state === 'done') location.hash = `#/order/${id}/coverage` }
    }, 700)
    return () => clearTimeout(t)
  }, [job, id, load])
  if (!report) return <><ErrorBox text={error} />{!error && <p>Loading…</p>}</>
  const wo = report.work_order
  const active = report.evidence.filter(e => !e.removed)
  const analyze = () => { setError(''); api<Job>(`/work-orders/${id}/analyze`, {}).then(j => setJob({ ...j }), e => setError(e.message)) }
  const dupCount = report.integrity?.duplicate_count ?? 0
  const warnCount = report.integrity?.quality_warning_count ?? 0
  return <div className="space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="label">{wo.job_id} · {wo.equipment}</p><h1 className="text-2xl font-bold text-white">{wo.title}</h1></div>
      <div className="noprint flex items-center gap-3"><State s={wo.review_status} />
        <button className="btn primary" disabled={job.state === 'running'} onClick={analyze}>{report.assessment ? 'Rerun analysis' : 'Analyze evidence'}</button></div>
    </div>
    {job.state === 'running' && <div className="card" aria-live="polite">
      <ol className="grid gap-2 sm:grid-cols-5">{STAGES.map((s, i) => <li key={s} className={`border-t-2 pt-2 text-xs font-semibold uppercase ${i < job.stage_index! ? 'border-teal-400 text-teal-300' : i === job.stage_index ? 'animate-pulse border-white text-white' : 'border-white/10 text-slate-500'}`}>{s}</li>)}</ol>
      {job.message && <p className="mt-3 text-sm text-amber-300">{job.message}</p>}
    </div>}
    <ErrorBox text={error} />
    {job.state === 'failed' && <div role="alert" className="noprint flex flex-wrap items-center justify-between gap-3 rounded-lg border border-rose-400/30 bg-rose-400/10 p-3 text-sm text-rose-200">
      <span>{job.error}</span>
      <button className="btn ghost border-rose-300/40 text-rose-100 hover:bg-rose-400/20" onClick={analyze}>Retry analysis</button>
    </div>}
    {report.assessment?.stale && <p className="rounded-lg border border-amber-400/30 bg-amber-400/5 p-3 text-sm text-amber-300">Evidence changed since the last analysis. Rerun analysis before approving.</p>}
    {(dupCount > 0 || warnCount > 0) && <div className="noprint flex flex-wrap gap-2 text-xs">
      {dupCount > 0 && <span className="rounded-full border border-rose-400/30 bg-rose-400/10 px-3 py-1 text-rose-200">{dupCount} possible duplicate photo{dupCount > 1 ? 's' : ''} flagged</span>}
      {warnCount > 0 && <span className="rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-amber-200">{warnCount} image quality warning{warnCount > 1 ? 's' : ''} (informational only)</span>}
    </div>}
    <nav className="noprint flex gap-1 overflow-x-auto border-b border-white/10">
      {[['evidence', 'Evidence'], ['coverage', 'Coverage board'], ['report', 'Report'], ['review', 'Supervisor review']].map(([k, l]) =>
        <a key={k} href={`#/order/${id}/${k}`} className={`whitespace-nowrap px-4 py-2 text-sm font-semibold ${tab === k ? 'border-b-2 border-teal-400 text-white' : 'text-slate-400 hover:text-slate-200'}`}>{l}</a>)}
    </nav>
    {tab === 'evidence' ? <Upload wo={wo} evidence={active} assessment={report.assessment} integrityNote={report.integrity?.note} preselectReq={preselectReq} done={load} onAnalyze={analyze} running={job.state === 'running'} />
      : tab === 'coverage' ? <Coverage report={report} />
      : tab === 'report' ? <ReportView report={report} />
      : <Review report={report} done={load} running={job.state === 'running'} />}
  </div>
}

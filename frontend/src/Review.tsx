import { useState } from 'react'
import { api, type Report } from './api'
import Coverage from './Coverage'
import { ErrorBox, State, time } from './ui'

export default function Review({ report, done, running }: { report: Report; done: () => void; running: boolean }) {
  const [reviewer, setReviewer] = useState('')
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const a = report.assessment
  const act = (decision: string) => { setError(''); api(`/work-orders/${report.work_order.id}/review`, { decision, reviewer, comment }).then(() => { setComment(''); done() }, e => setError(e.message)) }
  const off = running || reviewer.trim().length < 2
  return <div className="space-y-4">
    <div className="card space-y-3">
      <p className="label">Your decision</p>
      <p className="text-sm text-slate-400">Only a person can approve. Approving with unresolved items needs a comment.</p>
      <input className="input" placeholder="Supervisor name" value={reviewer} onChange={e => setReviewer(e.target.value)} />
      <textarea className="input" rows={3} placeholder="Comment" value={comment} onChange={e => setComment(e.target.value)} />
      <ErrorBox text={error} />
      <div className="flex flex-wrap gap-2">
        <button className="btn primary" disabled={off || !a || a.stale} onClick={() => act('APPROVED')}>Approve</button>
        <button className="btn ghost" disabled={off} onClick={() => act('RETURN_FOR_EVIDENCE')}>Return for evidence</button>
        <button className="btn ghost !text-rose-300" disabled={off} onClick={() => act('REJECTED')}>Reject</button>
      </div>
    </div>
    <Coverage report={report} />
    <div className="card text-sm"><p className="label mb-2">Decisions</p>
      {report.reviews.map((r, i) => <p key={i} className="mb-1"><State s={r.decision} /> {r.reviewer} · {time(r.created_at)} {r.comment}</p>)}
      <p className="label mb-2 mt-4">Audit trail</p>
      {report.audit.map((e, i) => <p key={i} className="text-xs text-slate-400">{time(e.created_at)} · {e.event} · {e.detail}</p>)}</div>
  </div>
}

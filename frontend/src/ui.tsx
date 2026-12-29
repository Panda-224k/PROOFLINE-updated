import type { Status } from './api'

export const tone: Record<Status, string> = {
  SUPPORTED: 'text-emerald-300 bg-emerald-400/10 border-emerald-400/30',
  MISMATCH: 'text-rose-300 bg-rose-400/10 border-rose-400/30',
  MISSING: 'text-slate-300 bg-slate-400/10 border-slate-400/30',
  UNCLEAR: 'text-amber-300 bg-amber-400/10 border-amber-400/30',
}
export const Badge = ({ s }: { s: Status }) => <span className={`rounded-full border px-3 py-1 text-xs font-bold ${tone[s]}`}>{s}</span>
export const State = ({ s }: { s: string }) => <span className="rounded-full border border-teal-400/30 px-3 py-1 text-xs font-semibold text-teal-300">{s.replaceAll('_', ' ')}</span>
export const ErrorBox = ({ text }: { text: string }) => text ? <p role="alert" className="rounded-lg border border-rose-400/30 bg-rose-400/10 p-3 text-sm text-rose-200">{text}</p> : null
export const time = (iso: string) => new Date(iso).toLocaleString()

export type Requirement = { req_id: string; description: string; expected_value: string; photo_instruction: string }
export type WorkOrder = { id: number; job_id: string; title: string; equipment: string; description: string
  completion_notes: string; review_status: string; requirements: Requirement[] }
export type Status = 'SUPPORTED' | 'MISMATCH' | 'MISSING' | 'UNCLEAR'
export type Recapture = { requirement_id: string; description: string; why_needed: string
  photo_instruction: string; framing_guidance: string }
export type Item = { requirement_id: string; description: string; expected_value: string; status: Status
  evidence_image_ids: string[]; observed_value: string | null; observation: string; explanation: string
  uncertainty_notes: string[]; suggested_action: string | null; gap_request: string | null
  recapture?: Recapture | null; source: 'gemma' | 'rule' }
export type Assessment = { assessment_id?: number; requirements: Item[]; coverage: { supported: number; total: number }
  overall_status: string; model: string; analyzed_at: string; stale: boolean; evidence_snapshot?: string[] }
export type HistoryEntry = { assessment_id: number; model: string; evidence_version: number; analyzed_at: string
  coverage: { supported: number; total: number }; overall_status: string; image_count: number | null
  statuses: Record<string, Status> }
export type TimelineChange = { requirement_id: string; description: string; previous_status: Status | null
  current_status: Status; outcome: 'resolved' | 'regressed' | 'changed' | 'unchanged' }
export type Timeline = { previous_assessment_id: number; current_assessment_id: number
  previous_analyzed_at: string; current_analyzed_at: string
  previous_coverage: { supported: number; total: number }; current_coverage: { supported: number; total: number }
  new_image_ids: string[]; changes: TimelineChange[]; resolved: string[]; unresolved: string[] }
export type Evidence = { image_id: string; original_name: string; tags: string[]; url: string; removed: boolean
  uploaded_at: string; sha256: string; sha256_short: string; width: number | null; height: number | null
  file_size: number | null; quality_warnings: string[]; duplicate_of: string[] }
export type Integrity = { active_count: number; duplicate_groups: string[][]; duplicate_count: number
  quality_warning_count: number; quality_flagged_ids: string[]; note: string }
export type Report = { work_order: WorkOrder; assessment: Assessment | null; history: HistoryEntry[]
  timeline: Timeline | null; evidence: Evidence[]; integrity: Integrity
  reviews: { decision: string; reviewer: string; comment: string; created_at: string }[]
  audit: { event: string; detail: string; created_at: string }[]; disclaimer: string }
export type Job = { state: 'idle' | 'running' | 'done' | 'failed'; stage_index?: number; message?: string; error?: string | null }
export type StatusCounts = Record<Status, number>
export type DashboardStats = { total_orders: number; pending_reviews: number; approved_orders: number
  open_gaps: number; total_images: number; duplicate_alerts: number; quality_warnings: number
  status_counts: StatusCounts }
export type Dashboard = { work_orders: { id: number; job_id: string; title: string; equipment: string; review_status: string
  coverage: { supported: number; total: number } | null; stale: boolean; gaps: number
  image_count: number; duplicate_count: number; quality_warning_count: number; status_counts: StatusCounts | null }[]
  recent: { job_id: string; event: string; detail: string; created_at: string; count: number; items: string[] }[]
  stats: DashboardStats }

const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
export const apiUrl = (path: string) => `${API_BASE}${path}`

export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const res = await fetch(apiUrl('/api' + path), body === undefined ? { method } : {
    method: method ?? 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } })
  if (!res.ok) throw new Error(await detail(res.text(), res.status))
  return res.json()
}
async function detail(text: Promise<string>, status: number) {
  try { const d = JSON.parse(await text).detail; return typeof d === 'string' ? d : d.map((x: { loc: string[]; msg: string }) => `${x.loc.at(-1)}: ${x.msg}`).join('; ') }
  catch { return `Request failed (${status}). Is the backend running?` }
}
// XMLHttpRequest because fetch cannot report upload progress.
export function upload(id: number, form: FormData, progress: (p: number) => void): Promise<Evidence[]> {
  return new Promise((ok, fail) => {
    const x = new XMLHttpRequest()
    x.open('POST', apiUrl(`/api/work-orders/${id}/evidence`))
    x.upload.onprogress = e => progress(Math.round((e.loaded / e.total) * 100))
    x.onload = async () => {
      if (x.status < 300) {
        try { ok(JSON.parse(x.responseText) as Evidence[]) } catch { ok([]) }
      } else {
        fail(new Error(await detail(Promise.resolve(x.responseText), x.status)))
      }
    }
    x.onerror = () => fail(new Error('Upload failed. Is the backend running?'))
    x.send(form)
  })
}

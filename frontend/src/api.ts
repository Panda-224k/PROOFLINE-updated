export type Requirement = { req_id: string; description: string; expected_value: string; photo_instruction: string }
export type WorkOrder = { id: number; job_id: string; title: string; equipment: string; description: string
  completion_notes: string; review_status: string; requirements: Requirement[] }
export type Status = 'SUPPORTED' | 'MISMATCH' | 'MISSING' | 'UNCLEAR'
export type Item = { requirement_id: string; description: string; expected_value: string; status: Status
  evidence_image_ids: string[]; observed_value: string | null; observation: string; explanation: string
  uncertainty_notes: string[]; suggested_action: string | null; gap_request: string | null; source: 'gemma' | 'rule' }
export type Assessment = { requirements: Item[]; coverage: { supported: number; total: number }; overall_status: string
  model: string; analyzed_at: string; stale: boolean }
export type Evidence = { image_id: string; original_name: string; tags: string[]; url: string; removed: boolean }
export type Report = { work_order: WorkOrder; assessment: Assessment | null; evidence: Evidence[]
  reviews: { decision: string; reviewer: string; comment: string; created_at: string }[]
  audit: { event: string; detail: string; created_at: string }[]; disclaimer: string }
export type Job = { state: 'idle' | 'running' | 'done' | 'failed'; stage_index?: number; message?: string; error?: string | null }
export type Dashboard = { work_orders: { id: number; job_id: string; title: string; equipment: string; review_status: string
  coverage: { supported: number; total: number } | null; stale: boolean; gaps: number }[]
  recent: { job_id: string; event: string; detail: string; created_at: string }[] }

export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const res = await fetch('/api' + path, body === undefined ? { method } : {
    method: method ?? 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } })
  if (!res.ok) throw new Error(await detail(res.text(), res.status))
  return res.json()
}
async function detail(text: Promise<string>, status: number) {
  try { const d = JSON.parse(await text).detail; return typeof d === 'string' ? d : d.map((x: { loc: string[]; msg: string }) => `${x.loc.at(-1)}: ${x.msg}`).join('; ') }
  catch { return `Request failed (${status}). Is the backend running?` }
}
// XMLHttpRequest because fetch cannot report upload progress.
export function upload(id: number, form: FormData, progress: (p: number) => void) {
  return new Promise<void>((ok, fail) => {
    const x = new XMLHttpRequest()
    x.open('POST', `/api/work-orders/${id}/evidence`)
    x.upload.onprogress = e => progress(Math.round((e.loaded / e.total) * 100))
    x.onload = async () => x.status < 300 ? ok() : fail(new Error(await detail(Promise.resolve(x.responseText), x.status)))
    x.onerror = () => fail(new Error('Upload failed. Is the backend running?'))
    x.send(form)
  })
}

import type { AuditEvent, Bidder, BidderDetail, DashboardSummary, Tender } from './types'

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`
    try {
      const data = await res.json()
      if (data.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return res.json()
}

export const api = {
  summary: () => req<DashboardSummary>('/api/dashboard/summary'),
  tenders: () => req<Tender[]>('/api/tenders'),
  uploadTender: (fd: FormData) => req<Tender>('/api/tenders/upload', { method: 'POST', body: fd }),
  updateRequirement: (tenderId: number, reqId: number, body: Record<string, unknown>) =>
    req(`/api/tenders/${tenderId}/requirements/${reqId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  confirmTender: (tenderId: number, officerName: string) =>
    req<Tender>(`/api/tenders/${tenderId}/confirm?officer_name=${encodeURIComponent(officerName)}`, { method: 'POST' }),
  reevaluateTender: (tenderId: number) =>
    req(`/api/tenders/${tenderId}/reevaluate-all`, { method: 'POST' }),
  bidders: (tenderId?: number) =>
    req<Bidder[]>(tenderId ? `/api/bidders?tender_id=${tenderId}` : '/api/bidders'),
  createBidder: (body: Record<string, unknown>) =>
    req<Bidder>('/api/bidders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  bidderDetail: (id: number) => req<BidderDetail>(`/api/bidders/${id}`),
  evaluateBidder: (id: number) => req(`/api/bidders/${id}/evaluate`, { method: 'POST' }),
  evaluateAgainstTender: (bidderId: number, tenderId: number) =>
    req(`/api/bidders/${bidderId}/evaluate-against-tender`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tender_id: tenderId }),
    }),
  uploadBidderDocs: (bidderId: number, files: FileList) => {
    const fd = new FormData()
    Array.from(files).forEach((f) => fd.append('files', f))
    return req(`/api/bidders/${bidderId}/documents/upload`, { method: 'POST', body: fd })
  },
  correctField: (fieldId: number, body: { corrected_value: string; officer_name: string; justification: string }) =>
    req(`/api/extracted-fields/${fieldId}/correct`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  submitDecision: (bidderId: number, body: Record<string, unknown>) =>
    req(`/api/bidders/${bidderId}/decisions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  queryPortal: (slug: string, identifier: string) =>
    req<Record<string, unknown>>(`/api/mock-portals/${slug}/${encodeURIComponent(identifier)}`),
  auditEvents: (eventType?: string, bidderId?: number) => {
    const params = new URLSearchParams()
    if (eventType) params.set('event_type', eventType)
    if (bidderId) params.set('bidder_id', String(bidderId))
    const qs = params.toString()
    return req<AuditEvent[]>(qs ? `/api/audit-events?${qs}` : '/api/audit-events')
  },
  verifyAudit: () => req<{ valid: boolean; total_events: number; broken_at_sequence: number | null; latest_hash: string; message: string }>('/api/audit-events/verify'),
  tamperDemo: () =>
    req<{
      dry_run_isolated_copy: boolean
      live_db_modified: boolean
      altered_sequence_no: number
      altered_event_type: string
      verification_result: { valid: boolean; message: string; broken_at_sequence: number | null }
      production_note: string
    }>('/api/audit-events/tamper-demo', { method: 'POST' }),
  fixtures: () => req<{ files: string[] }>('/api/fixtures'),
}

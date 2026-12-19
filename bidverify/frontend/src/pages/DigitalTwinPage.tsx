import React, { useEffect, useState } from 'react'
import { CheckCircle2, Send, Sparkles, XCircle } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import type { Bidder } from '../types'

export const DigitalTwinPage: React.FC<{
  bidders: Bidder[]
  selectedBidderId: number | null
  onSelectBidder: (id: number) => void
  onRefresh: () => void
  onToast: (msg: string) => void
}> = ({ bidders, selectedBidderId, onSelectBidder, onRefresh, onToast }) => {
  const [twin, setTwin] = useState<any>(null)
  const [officerName, setOfficerName] = useState('Dr. R. Venkatesh')
  const bidderId = selectedBidderId || bidders[0]?.id

  const load = async () => {
    if (!bidderId) return
    const res = await fetch(`/api/bidders/${bidderId}/digital-twin`).then((r) => r.json())
    setTwin(res)
  }

  useEffect(() => {
    load()
  }, [bidderId, bidders])

  const generateDrafts = async () => {
    if (!bidderId) return
    const res = await fetch(`/api/bidders/${bidderId}/clarifications/generate`, { method: 'POST' }).then((r) => r.json())
    await load()
    onRefresh()
    onToast(`Generated ${res.created_count} structured clarification draft(s) awaiting officer approval.`)
  }

  const updateClarification = async (cid: number, action: 'APPROVE' | 'SEND' | 'DISMISS') => {
    const r = await fetch(`/api/clarifications/${cid}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ officer_name: officerName, action }),
    })
    if (!r.ok) {
      const err = await r.json()
      onToast(`Blocked: ${err.detail}`)
      return
    }
    await load()
    onRefresh()
    onToast(`Clarification #${cid} marked ${action}.`)
  }

  const p = twin?.profile

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-navy-900 to-navy-700 text-white rounded-2xl p-6 shadow-md flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[11px] uppercase tracking-wider text-teal-300 font-bold">Compliance Digital Twin</div>
          <h2 className="text-xl font-extrabold mt-0.5">{p?.legal_name || 'Select a bidder'}</h2>
          <p className="text-xs text-slate-300 mt-1">
            {p?.bidder_code} · Tender {p?.tender_code} · {p?.state} · ₹{p?.bid_amount_lakhs}L · Memory Reuses: <strong>{twin?.verification_memory_reuses ?? 0}</strong>
          </p>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <select
            value={bidderId || ''}
            onChange={(e) => onSelectBidder(Number(e.target.value))}
            className="text-xs font-semibold text-navy-900 bg-white rounded-lg px-3 py-2"
          >
            {bidders.map((b) => (
              <option key={b.id} value={b.id}>{b.bidder_code} — {b.legal_name}</option>
            ))}
          </select>
          <div className="bg-white/10 rounded-xl px-4 py-2 text-center">
            <div className="text-[10px] text-slate-300 uppercase">Score</div>
            <div className="text-xl font-extrabold">{(p?.compliance_score ?? 0).toFixed(0)}%</div>
          </div>
          {p && <StatusBadge value={p.risk_level} />}
        </div>
      </div>

      {twin && (
        <>
          {/* 3-Column Snapshot */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="card p-5">
              <h3 className="text-xs font-bold text-emerald-700 uppercase mb-2.5">
                Verified Certificates ({twin.verified_certificates.length})
              </h3>
              <ul className="space-y-1.5 text-xs">
                {twin.verified_certificates.map((c: any, i: number) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                    <span><strong>{c.label}:</strong> {c.actual_value}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="card p-5">
              <h3 className="text-xs font-bold text-red-700 uppercase mb-2.5">
                Missing & Unresolved ({twin.missing_evidence.length + twin.unresolved_issues.length})
              </h3>
              {twin.missing_evidence.length + twin.unresolved_issues.length === 0 ? (
                <p className="text-xs text-slate-500">All statutory requirements verified cleanly.</p>
              ) : (
                <ul className="space-y-1.5 text-xs">
                  {twin.missing_evidence.map((m: any, i: number) => (
                    <li key={`m${i}`} className="text-amber-800">• <strong>[MISSING]</strong> {m.label}</li>
                  ))}
                  {twin.unresolved_issues.map((u: any, i: number) => (
                    <li key={`u${i}`} className="text-red-800">• <strong>[{u.status}]</strong> {u.label}: {u.explanation}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card p-5">
              <h3 className="text-xs font-bold text-amber-700 uppercase mb-2.5">
                Expiry Alerts ({twin.expiry_alerts.length})
              </h3>
              {twin.expiry_alerts.length === 0 ? (
                <p className="text-xs text-slate-500">No upcoming expiry risks in the next 180 days.</p>
              ) : (
                <ul className="space-y-1.5 text-xs">
                  {twin.expiry_alerts.map((a: any, i: number) => (
                    <li key={i} className="text-slate-700">
                      • <strong>{a.certificate}</strong> ({a.status}): {a.expiry_date}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* AI Clarification Generator (Officer Approval Required!) */}
          <div className="card overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-navy-900">AI Clarification Generator (Officer Approval Required)</h3>
                <p className="text-xs text-slate-500">Auto-drafts structured requests citing tender clause, issue, required evidence, and explanation. Cannot be sent without officer approval.</p>
              </div>
              <div className="flex items-center gap-2">
                <input
                  value={officerName}
                  onChange={(e) => setOfficerName(e.target.value)}
                  className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 w-40"
                  placeholder="Approving Officer"
                />
                <button onClick={generateDrafts} className="btn-teal">
                  <Sparkles className="w-3.5 h-3.5" /> Generate Drafts
                </button>
              </div>
            </div>

            <div className="p-5 space-y-3">
              {twin.clarifications.length === 0 ? (
                <p className="text-xs text-slate-500 text-center py-4">No clarification requests yet. Click <strong>Generate Drafts</strong> to auto-draft from current compliance gaps.</p>
              ) : twin.clarifications.map((c: any) => (
                <div key={c.id} className="border border-slate-200 rounded-xl p-4 text-xs bg-slate-50/60 space-y-1.5">
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <div className="font-bold text-navy-900">{c.requirement_label}</div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={c.status === 'SENT' || c.status === 'APPROVED' ? 'PASS' : c.status === 'DISMISSED' ? 'NOT_APPLICABLE' : 'MISSING'} />
                      <span className="mono text-[10.5px] font-bold">{c.status}</span>
                    </div>
                  </div>
                  <div className="text-slate-600"><strong>Tender Clause:</strong> {c.tender_clause}</div>
                  <div className="text-red-800"><strong>Issue:</strong> {c.identified_issue}</div>
                  <div className="text-teal-800"><strong>Required Evidence:</strong> {c.required_evidence}</div>
                  <div className="text-slate-700">{c.explanation}</div>
                  {c.approved_by && <div className="text-[11px] text-emerald-700 font-semibold">Approved by {c.approved_by}</div>}
                  <div className="flex items-center gap-2 pt-2">
                    {c.status === 'DRAFT' && (
                      <>
                        <button onClick={() => updateClarification(c.id, 'APPROVE')} className="btn-teal py-1 text-[11px]">
                          <CheckCircle2 className="w-3 h-3" /> Officer Approve
                        </button>
                        <button onClick={() => updateClarification(c.id, 'DISMISS')} className="btn-ghost py-1 text-[11px]">
                          <XCircle className="w-3 h-3" /> Dismiss
                        </button>
                      </>
                    )}
                    {c.status === 'APPROVED' && (
                      <button onClick={() => updateClarification(c.id, 'SEND')} className="btn-primary py-1 text-[11px]">
                        <Send className="w-3 h-3" /> Send Approved Clarification
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Evaluation History Timeline */}
          <div className="card p-5">
            <h3 className="text-sm font-bold text-navy-900 mb-3">Digital Twin Evaluation History</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {twin.evaluation_history.map((h: any, idx: number) => (
                <div key={idx} className="border border-slate-200 rounded-xl p-3 text-xs flex items-center justify-between">
                  <div>
                    <div className="font-bold text-navy-900">{h.score}% <span className="text-[10.5px] font-normal text-slate-500">({h.trigger})</span></div>
                    <div className="mono text-[10px] text-slate-400">{new Date(h.evaluated_at).toLocaleString()}</div>
                  </div>
                  <StatusBadge value={h.risk} />
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

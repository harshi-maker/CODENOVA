import React, { useEffect, useState } from 'react'
import { ShieldCheck, Sparkles } from 'lucide-react'
import { api } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import type { Bidder, BidderDetail } from '../types'

export const DecisionPage: React.FC<{
  bidders: Bidder[]
  selectedBidderId: number | null
  onSelectBidder: (id: number) => void
  onRefresh: () => void
  onToast: (msg: string) => void
}> = ({ bidders, selectedBidderId, onSelectBidder, onRefresh, onToast }) => {
  const [detail, setDetail] = useState<BidderDetail | null>(null)
  const [decisionType, setDecisionType] = useState('REQUEST_CLARIFICATION')
  const [officerName, setOfficerName] = useState('Dr. R. Venkatesh')
  const [officerRole, setOfficerRole] = useState('Deputy Director (Procurement)')
  const [targetReq, setTargetReq] = useState('')
  const [justification, setJustification] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!selectedBidderId) return
    api.bidderDetail(selectedBidderId).then(setDetail).catch(() => {})
  }, [selectedBidderId, bidders])

  const handleAutoDraft = () => {
    if (!detail) return
    const issues = detail.verifications.filter((v) => ['FAIL', 'MISSING', 'REVIEW'].includes(v.status))
    if (issues.length === 0) {
      setJustification(`All applicable statutory checks passed (${detail.bidder.compliance_score}%). Confirmed ready for qualification sign-off.`)
    } else {
      const list = issues.map((i) => `${i.label} (${i.status})`).join('; ')
      setJustification(`Requesting formal clarification / supporting certificates for: ${list}.`)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedBidderId) return
    setSubmitting(true)
    try {
      await api.submitDecision(selectedBidderId, {
        decision_type: decisionType,
        officer_name: officerName,
        officer_role: officerRole,
        justification,
        target_req_key: targetReq || null,
      })
      setJustification('')
      const fresh = await api.bidderDetail(selectedBidderId)
      setDetail(fresh)
      onRefresh()
      onToast(`Recorded officer decision (${decisionType}) in immutable audit trail.`)
    } catch (err) {
      onToast(`Error: ${(err as Error).message}`)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-sky-50 border border-sky-200 rounded-2xl p-4 text-xs text-sky-900">
        <strong>Human-in-the-Loop Governance:</strong> AI never independently qualifies, disqualifies, or awards contracts.
        Every officer sign-off, clarification request, applicability confirmation, and override requires identity and written justification.
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <form onSubmit={handleSubmit} className="card p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-navy-900 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-teal-600" /> Record Officer Decision
            </h3>
            <select
              value={selectedBidderId || ''}
              onChange={(e) => onSelectBidder(Number(e.target.value))}
              className="text-xs font-semibold border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            >
              {bidders.map((b) => (
                <option key={b.id} value={b.id}>{b.bidder_code} — {b.legal_name}</option>
              ))}
            </select>
          </div>

          {detail && (
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span>Score: <strong className="text-sm">{(detail.bidder.compliance_score ?? 0).toFixed(0)}%</strong></span>
                <StatusBadge value={detail.bidder.risk_level} />
                <StatusBadge value={detail.bidder.human_decision_status} />
              </div>
              <p className="text-slate-600 leading-relaxed"><strong>AI Advisory:</strong> {detail.bidder.ai_recommendation}</p>
            </div>
          )}

          <label className="block text-xs font-semibold text-slate-700">
            Decision Action
            <select
              value={decisionType}
              onChange={(e) => setDecisionType(e.target.value)}
              className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs bg-white"
            >
              <option value="QUALIFY">Qualify Bidder</option>
              <option value="REQUEST_CLARIFICATION">Request Clarification</option>
              <option value="DISQUALIFY">Disqualify Bidder</option>
              <option value="OVERRIDE">Override Automated Finding</option>
              <option value="APPLICABILITY_UPDATE">Confirm Requirement Applicability</option>
            </select>
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="block text-xs font-semibold text-slate-700">
              Officer Name
              <input required value={officerName} onChange={(e) => setOfficerName(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
            </label>
            <label className="block text-xs font-semibold text-slate-700">
              Role / Designation
              <input required value={officerRole} onChange={(e) => setOfficerRole(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
            </label>
          </div>

          <label className="block text-xs font-semibold text-slate-700">
            Target Requirement (optional)
            <select value={targetReq} onChange={(e) => setTargetReq(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs bg-white">
              <option value="">Overall Bidder Decision</option>
              {(detail?.verifications || []).map((v) => (
                <option key={v.req_key} value={v.req_key}>{v.label}</option>
              ))}
            </select>
          </label>

          <label className="block text-xs font-semibold text-slate-700">
            <div className="flex items-center justify-between mb-1">
              <span>Written Justification (required)</span>
              <button type="button" onClick={handleAutoDraft} className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700 hover:underline">
                <Sparkles className="w-3 h-3" /> Draft from findings
              </button>
            </div>
            <textarea
              required
              minLength={5}
              rows={4}
              value={justification}
              onChange={(e) => setJustification(e.target.value)}
              placeholder="Provide objective procurement reasoning and supporting references…"
              className="w-full border border-slate-300 rounded-lg p-2.5 text-xs"
            />
          </label>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            {submitting ? 'Recording…' : 'Sign & Record Decision in Audit Trail'}
          </button>
        </form>

        <div className="space-y-5">
          <div className="card p-5">
            <h3 className="text-sm font-bold text-navy-900 mb-3">Decision History</h3>
            {(detail?.decisions || []).length === 0 ? (
              <p className="text-xs text-slate-500">No officer decisions recorded yet for this bidder.</p>
            ) : (
              <div className="space-y-2.5 max-h-64 overflow-y-auto">
                {detail?.decisions.map((d) => (
                  <div key={d.id} className="border border-slate-200 rounded-xl p-3.5 text-xs bg-slate-50/60">
                    <div className="flex items-center justify-between">
                      <StatusBadge value={d.decision_type} />
                      <span className="mono text-[10px] text-slate-500">{new Date(d.created_at).toLocaleString()}</span>
                    </div>
                    <div className="font-semibold text-navy-900 mt-1.5">{d.officer_name} · <span className="font-normal text-slate-500">{d.officer_role}</span></div>
                    <p className="text-slate-700 mt-1">{d.justification}</p>
                    <div className="text-[10.5px] text-slate-500 mt-1.5">At decision: Score {d.score_at_decision}% · Risk {d.risk_at_decision}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card p-5">
            <h3 className="text-sm font-bold text-navy-900 mb-3">Historical Evaluation Snapshots</h3>
            <div className="space-y-1.5 max-h-56 overflow-y-auto">
              {(detail?.evaluations || []).map((ev) => (
                <div key={ev.id} className="flex items-center justify-between text-xs border-b border-slate-100 py-2">
                  <div>
                    <strong className="mono">{ev.compliance_score.toFixed(0)}%</strong>{' '}
                    <span className="text-slate-500">({ev.trigger})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={ev.risk_level} />
                    <span className="mono text-[10px] text-slate-400">{new Date(ev.evaluated_at).toLocaleTimeString()}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

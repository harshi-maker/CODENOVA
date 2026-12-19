import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  FileWarning,
  Mail,
  RefreshCw,
  Scale,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api'
import { EvidenceModal } from '../components/EvidenceModal'
import { ScoreCircle } from '../components/ScoreCircle'
import { StatusBadge } from '../components/StatusBadge'
import type { Bidder, BidderDetail, DashboardSummary, VerificationResult } from '../types'

const FILTERS = ['ALL', 'PASS', 'FAIL', 'MISSING', 'REVIEW', 'NOT_APPLICABLE'] as const
const PORTAL_KEYS = [
  { key: 'GST', label: 'GSTN' },
  { key: 'PAN_MCA21', label: 'PAN / MCA21' },
  { key: 'UDYAM', label: 'Udyam / MSME' },
  { key: 'EPFO', label: 'EPFO' },
  { key: 'ESIC', label: 'ESIC' },
  { key: 'DIGILOCKER', label: 'DigiLocker' },
  { key: 'DEBARMENT', label: 'Debarment' },
]

export const DashboardPage: React.FC<{
  bidders: Bidder[]
  summary: DashboardSummary | null
  selectedBidderId: number | null
  onSelectBidder: (id: number) => void
  onNavigate: (page: string) => void
  onRefresh: () => void
}> = ({ bidders, summary, selectedBidderId, onSelectBidder, onNavigate, onRefresh }) => {
  const [detail, setDetail] = useState<BidderDetail | null>(null)
  const [allDetails, setAllDetails] = useState<Record<number, BidderDetail>>({})
  const [statusFilter, setStatusFilter] = useState<string>('ALL')
  const [searchTerm, setSearchTerm] = useState('')
  const [evidenceItem, setEvidenceItem] = useState<VerificationResult | null>(null)
  const [clarifyOpen, setClarifyOpen] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!selectedBidderId) return
    api.bidderDetail(selectedBidderId).then(setDetail).catch(() => {})
  }, [selectedBidderId, bidders])

  useEffect(() => {
    if (!bidders.length) return
    Promise.all(bidders.map((x) => api.bidderDetail(x.id).then((d) => [x.id, d] as const)))
      .then((pairs) => {
        const map: Record<number, BidderDetail> = {}
        pairs.forEach(([id, d]) => { map[id] = d })
        setAllDetails(map)
      })
      .catch(() => {})
  }, [bidders])

  const filteredBidders = bidders.filter((x) => {
    const q = searchTerm.toLowerCase().trim()
    if (!q) return true
    return x.legal_name.toLowerCase().includes(q) || x.bidder_code.toLowerCase().includes(q)
  })

  const filteredChecks = (detail?.verifications || []).filter((v) =>
    statusFilter === 'ALL' ? true : v.status === statusFilter
  )

  const missingItems = (detail?.verifications || []).filter((v) => v.status === 'MISSING')
  const failedItems = (detail?.verifications || []).filter((v) => v.status === 'FAIL')
  const reviewItems = (detail?.verifications || []).filter((v) => v.status === 'REVIEW')

  const handleReevaluate = async () => {
    if (!selectedBidderId) return
    setBusy(true)
    try {
      await api.evaluateBidder(selectedBidderId)
      const fresh = await api.bidderDetail(selectedBidderId)
      setDetail(fresh)
      onRefresh()
    } finally {
      setBusy(false)
    }
  }

  const exportCsv = () => {
    const header = ['Code', 'Legal Name', 'Bid Amount (Lakhs)', 'Score %', 'Risk', 'Passed', 'Failed', 'Missing', 'Review', 'Human Decision']
    const rows = bidders.map((x) => [
      x.bidder_code,
      `"${x.legal_name}"`,
      x.bid_amount_lakhs,
      x.compliance_score ?? 0,
      x.risk_level,
      x.passed_count,
      x.failed_count,
      x.missing_count,
      x.review_count,
      x.human_decision_status,
    ])
    const csv = [header.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'BidVerify_Comparison_Matrix.csv'
    a.click()
  }

  const buildClarificationText = () => {
    if (!detail) return ''
    const issues = [...failedItems, ...missingItems, ...reviewItems]
      .map((i, idx) => `  ${idx + 1}. [${i.status}] ${i.label}: ${i.explanation}`)
      .join('\n')
    return `GOVERNMENT E-MARKETPLACE (GeM) — CLARIFICATION NOTICE
Tender: ${detail.tender.tender_code} — ${detail.tender.title}
To: ${detail.bidder.legal_name} (${detail.bidder.bidder_code})

During BidVerify automated statutory compliance scrutiny, the following items require clarification or supporting documentation:

${issues || '  (No discrepancies found.)'}

Please upload verifiable supporting documents within 3 working days.
(Drafted by BidVerify AI Assistant — requires Procurement Officer review before dispatch.)`
  }

  const barData = bidders.map((x) => ({
    name: `${x.bidder_code}`,
    fullName: x.legal_name,
    score: x.compliance_score ?? 0,
    risk: x.risk_level,
  }))

  const pieData = [
    { name: 'Low Risk', value: summary?.low_risk ?? 0, color: '#0d9488' },
    { name: 'High Risk', value: summary?.high_risk ?? 0, color: '#dc2626' },
    { name: 'Review', value: summary?.review_risk ?? 0, color: '#0284c7' },
  ].filter((d) => d.value > 0)

  const b = detail?.bidder

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="card p-4 border-l-4 border-l-navy-900">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">Tenders / Bidders</div>
          <div className="text-2xl font-extrabold text-navy-900 mt-1">{summary?.total_tenders ?? 0} / {summary?.total_bidders ?? 0}</div>
          <div className="text-xs text-slate-500 mt-0.5">Avg score: <strong>{summary?.avg_score ?? 0}%</strong></div>
        </div>
        <div className="card p-4 border-l-4 border-l-teal-600">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">Low Risk</div>
          <div className="text-2xl font-extrabold text-teal-600 mt-1">{summary?.low_risk ?? 0}</div>
          <div className="text-xs text-slate-500 mt-0.5">All checks passed</div>
        </div>
        <div className="card p-4 border-l-4 border-l-red-600">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">High Risk</div>
          <div className="text-2xl font-extrabold text-red-600 mt-1">{summary?.high_risk ?? 0}</div>
          <div className="text-xs text-slate-500 mt-0.5">Mandatory fail/missing</div>
        </div>
        <div className="card p-4 border-l-4 border-l-amber-500">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">Pending Sign-Off</div>
          <div className="text-2xl font-extrabold text-amber-600 mt-1">{summary?.pending_signoff ?? 0}</div>
          <div className="text-xs text-slate-500 mt-0.5">Awaiting officer</div>
        </div>
        <div className="card p-4 border-l-4 border-l-emerald-600">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">Audit Chain</div>
          <div className={`text-2xl font-extrabold mt-1 flex items-center gap-1.5 ${summary?.audit_valid ? 'text-emerald-600' : 'text-red-600'}`}>
            <ShieldCheck className="w-5 h-5" />
            {summary?.audit_valid ? 'Intact' : 'Broken'}
          </div>
          <div className="text-xs text-slate-500 mt-0.5">{summary?.audit_events ?? 0} SHA-256 events</div>
        </div>
      </div>

      {/* Comparison Matrix + Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 card overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-navy-900">Bidder Comparison Matrix</h3>
              <p className="text-xs text-slate-500">Click any bidder row to inspect full evidence & verification details.</p>
            </div>
            <div className="flex items-center gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search bidder…"
                  className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500/30"
                />
              </div>
              <button onClick={exportCsv} className="btn-ghost py-1.5">
                <Download className="w-3.5 h-3.5" /> CSV
              </button>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px] tracking-wide">
                <tr>
                  <th className="text-left px-5 py-3">Bidder</th>
                  <th className="text-left px-3 py-3">Score</th>
                  <th className="text-left px-3 py-3">Risk</th>
                  <th className="text-left px-3 py-3">Checks (P/F/M/R)</th>
                  <th className="text-left px-4 py-3">Decision</th>
                </tr>
              </thead>
              <tbody>
                {filteredBidders.map((row) => (
                  <tr
                    key={row.id}
                    onClick={() => onSelectBidder(row.id)}
                    className={`border-t border-slate-100 cursor-pointer transition ${
                      selectedBidderId === row.id
                        ? 'bg-tealx-50/90 shadow-[inset_4px_0_0_#0d9488]'
                        : 'hover:bg-slate-50'
                    }`}
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-bold text-navy-900 text-[13.5px]">{row.legal_name}</div>
                      <div className="mono text-[11px] text-slate-500">{row.bidder_code} · ₹{row.bid_amount_lakhs}L · {row.state}</div>
                    </td>
                    <td className="px-3 py-3.5 font-extrabold text-base">{(row.compliance_score ?? 0).toFixed(0)}%</td>
                    <td className="px-3 py-3.5"><StatusBadge value={row.risk_level} /></td>
                    <td className="px-3 py-3.5 mono text-xs">
                      <span className="text-emerald-700 font-bold">{row.passed_count}</span>
                      <span className="text-slate-300 mx-1">/</span>
                      <span className="text-red-700 font-bold">{row.failed_count}</span>
                      <span className="text-slate-300 mx-1">/</span>
                      <span className="text-amber-700 font-bold">{row.missing_count}</span>
                      <span className="text-slate-300 mx-1">/</span>
                      <span className="text-sky-700 font-bold">{row.review_count}</span>
                    </td>
                    <td className="px-4 py-3.5"><StatusBadge value={row.human_decision_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-5 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-2 gap-4">
          <div className="card p-4">
            <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wide mb-2">Score Comparison</h3>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={barData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="score" radius={[6, 6, 0, 0]}>
                    {barData.map((d, i) => (
                      <Cell key={i} fill={d.risk === 'LOW' ? '#0d9488' : d.risk === 'HIGH' ? '#dc2626' : '#0284c7'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card p-4">
            <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wide mb-2">Risk Distribution</h3>
            <div className="h-48 flex flex-col items-center justify-center">
              <ResponsiveContainer width="100%" height="80%">
                <PieChart>
                  <Pie data={pieData} dataKey="value" innerRadius={34} outerRadius={54} paddingAngle={3}>
                    {pieData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div className="flex items-center gap-3 text-[11px] font-medium text-slate-600">
                {pieData.map((d) => (
                  <span key={d.name} className="inline-flex items-center gap-1">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                    {d.name}: {d.value}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Selected Bidder Executive View */}
      {b && detail && (
        <div className="card overflow-hidden">
          <div className="p-6 border-b border-slate-200 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
            <div className="flex items-center gap-5">
              <ScoreCircle score={b.compliance_score ?? 0} risk={b.risk_level} />
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-xl font-extrabold text-navy-900">{b.legal_name}</h2>
                  <span className="mono text-xs bg-slate-100 px-2.5 py-0.5 rounded-md text-slate-600 font-semibold">{b.bidder_code}</span>
                  <StatusBadge value={b.risk_level} />
                  <StatusBadge value={b.human_decision_status} />
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Tender: <strong className="text-slate-700">{detail.tender.tender_code}</strong> · Min Local Content: <strong>{detail.tender.min_local_content_pct}%</strong>
                </p>
                <p className="text-xs text-slate-700 mt-2.5 max-w-2xl bg-slate-50 border border-slate-200 rounded-xl p-3 leading-relaxed">
                  <strong className="text-navy-900">AI-Assisted Advisory (Non-Binding):</strong> {b.ai_recommendation}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <button onClick={handleReevaluate} disabled={busy} className="btn-ghost">
                <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
                Re-Evaluate
              </button>
              <button onClick={() => setClarifyOpen(true)} className="btn-ghost">
                <Mail className="w-3.5 h-3.5" /> Draft Notice
              </button>
              <button onClick={() => onNavigate('decisions')} className="btn-teal">
                <Scale className="w-3.5 h-3.5" /> Officer Sign-Off
              </button>
              <a href={`/api/bidders/${b.id}/report.pdf`} className="btn-primary">
                <Download className="w-3.5 h-3.5" /> PDF Report
              </a>
            </div>
          </div>

          {/* Portal-Wise Verification Status Strip */}
          <div className="px-6 py-4 bg-slate-50/80 border-b border-slate-200">
            <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wide mb-2.5">
              Portal-Wise Verification Status (MOCK Government APIs)
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
              {PORTAL_KEYS.map((pk) => {
                const match = detail.verifications.find((v) => v.req_key === pk.key)
                const st = match?.status || 'MISSING'
                const borderCls =
                  st === 'PASS' ? 'border-emerald-200 bg-emerald-50/60'
                    : st === 'FAIL' ? 'border-red-200 bg-red-50/60'
                      : st === 'REVIEW' ? 'border-sky-200 bg-sky-50/60'
                        : 'border-amber-200 bg-amber-50/60'
                return (
                  <button
                    key={pk.key}
                    onClick={() => match && setEvidenceItem(match)}
                    className={`rounded-xl border p-2.5 text-left transition hover:shadow-sm ${borderCls}`}
                  >
                    <div className="text-[11px] font-bold text-navy-900 truncate">{pk.label}</div>
                    <div className="mt-1"><StatusBadge value={st} /></div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Callouts for Missing Certificates & Failed Mandatory Checks */}
          {(failedItems.length > 0 || missingItems.length > 0) && (
            <div className="px-6 py-4 grid grid-cols-1 md:grid-cols-2 gap-4 border-b border-slate-200 bg-white">
              <div className="rounded-xl border border-red-200 bg-red-50/50 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-bold text-red-800 mb-1.5">
                  <AlertTriangle className="w-4 h-4" /> Failed Mandatory Requirements ({failedItems.length})
                </div>
                {failedItems.length === 0 ? (
                  <p className="text-xs text-slate-600 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> None failed.</p>
                ) : (
                  <ul className="space-y-1 text-xs text-red-900">
                    {failedItems.map((i) => <li key={i.id}>• <strong>{i.label}:</strong> {i.explanation}</li>)}
                  </ul>
                )}
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5">
                <div className="flex items-center gap-1.5 text-xs font-bold text-amber-800 mb-1.5">
                  <FileWarning className="w-4 h-4" /> Missing Statutory Certificates ({missingItems.length})
                </div>
                {missingItems.length === 0 ? (
                  <p className="text-xs text-slate-600 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> All required documents present.</p>
                ) : (
                  <ul className="space-y-1 text-xs text-amber-900">
                    {missingItems.map((i) => <li key={i.id}>• <strong>{i.label}:</strong> {i.explanation}</li>)}
                  </ul>
                )}
              </div>
            </div>
          )}

          {/* Filter Bar */}
          <div className="px-6 py-3.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between flex-wrap gap-2">
            <div className="text-xs font-bold text-navy-900">Detailed Verification Table</div>
            <div className="flex items-center gap-1.5 flex-wrap">
              {FILTERS.map((f) => (
                <button
                  key={f}
                  onClick={() => setStatusFilter(f)}
                  className={`px-3 py-1 rounded-full text-[11px] font-semibold transition ${
                    statusFilter === f
                      ? 'bg-navy-900 text-white shadow-sm'
                      : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {f.replaceAll('_', ' ')}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px] tracking-wide">
                <tr>
                  <th className="text-left px-5 py-3">Requirement</th>
                  <th className="text-left px-3 py-3">Wt</th>
                  <th className="text-left px-3 py-3">Expected</th>
                  <th className="text-left px-3 py-3">Actual</th>
                  <th className="text-left px-3 py-3">Status</th>
                  <th className="text-left px-3 py-3">Source</th>
                  <th className="text-left px-3 py-3">Explanation</th>
                  <th className="text-right px-5 py-3">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {filteredChecks.map((v) => (
                  <tr key={v.id} className="border-t border-slate-100 hover:bg-slate-50/80">
                    <td className="px-5 py-3 font-semibold text-navy-900">
                      {v.label}
                      <div className="text-[10px] font-normal text-slate-400">{v.mandatory_status}</div>
                    </td>
                    <td className="px-3 py-3 mono font-semibold">{v.weight}</td>
                    <td className="px-3 py-3 text-slate-600">{v.expected_value || '—'}</td>
                    <td className="px-3 py-3 mono text-[11px] text-slate-800">{v.actual_value || '—'}</td>
                    <td className="px-3 py-3"><StatusBadge value={v.status} /></td>
                    <td className="px-3 py-3 text-[11px] text-slate-600">{v.evidence_source}</td>
                    <td className="px-3 py-3 text-slate-700 max-w-xs leading-relaxed">{v.explanation}</td>
                    <td className="px-5 py-3 text-right">
                      <button
                        onClick={() => setEvidenceItem(v)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-tealx-50 text-teal-700 border border-teal-200 hover:bg-teal-100"
                      >
                        <Eye className="w-3.5 h-3.5" /> View
                      </button>
                    </td>
                  </tr>
                ))}
                {filteredChecks.length === 0 && (
                  <tr>
                    <td colSpan={8} className="text-center py-8 text-slate-400">
                      No checks match filter "{statusFilter}".
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <EvidenceModal item={evidenceItem} onClose={() => setEvidenceItem(null)} />

      {/* Side-by-Side Cross-Bidder Comparison Grid */}
      {bidders.length > 0 && Object.keys(allDetails).length > 0 && (
        <div className="card overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-navy-900">Side-by-Side Requirement Comparison Grid</h3>
              <p className="text-xs text-slate-500">Compare all bidders across every statutory requirement at a glance. Click any cell to inspect evidence.</p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px] tracking-wide">
                <tr>
                  <th className="text-left px-5 py-3">Requirement</th>
                  <th className="text-left px-3 py-3">Wt</th>
                  {bidders.map((bx) => (
                    <th key={bx.id} className="text-center px-3 py-3">
                      <div className="text-navy-900 font-bold normal-case text-xs">{bx.bidder_code}</div>
                      <div className="text-[10px] font-normal text-slate-400 normal-case truncate max-w-[140px] mx-auto">{bx.legal_name}</div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(detail?.verifications || allDetails[bidders[0].id]?.verifications || []).map((rowReq) => (
                  <tr key={rowReq.req_key} className="border-t border-slate-100 hover:bg-slate-50/60">
                    <td className="px-5 py-2.5 font-semibold text-navy-900">{rowReq.label}</td>
                    <td className="px-3 py-2.5 mono text-slate-500">{rowReq.weight}</td>
                    {bidders.map((bx) => {
                      const vr = allDetails[bx.id]?.verifications.find((v) => v.req_key === rowReq.req_key)
                      return (
                        <td key={bx.id} className="px-3 py-2.5 text-center">
                          {vr ? (
                            <button
                              type="button"
                              onClick={() => setEvidenceItem(vr)}
                              className="hover:scale-105 transition"
                              title={vr.explanation}
                            >
                              <StatusBadge value={vr.status} />
                            </button>
                          ) : (
                            <span className="text-slate-300">—</span>
                          )}
                        </td>
                      )
                    })}
                  </tr>
                ))}
                <tr className="border-t-2 border-slate-200 bg-slate-50 font-bold">
                  <td className="px-5 py-3 text-navy-900">Overall Compliance Score</td>
                  <td className="px-3 py-3 mono text-slate-500">100</td>
                  {bidders.map((bx) => (
                    <td key={bx.id} className="px-3 py-3 text-center">
                      <span className="text-sm font-extrabold text-navy-900 mr-1.5">{(bx.compliance_score ?? 0).toFixed(0)}%</span>
                      <StatusBadge value={bx.risk_level} />
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Clarification Draft Modal */}
      {clarifyOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 bg-navy-900 text-white flex items-center justify-between">
              <h3 className="text-sm font-bold">AI-Drafted Clarification Notice</h3>
              <button onClick={() => setClarifyOpen(false)} className="p-1 hover:bg-white/10 rounded"><X className="w-4 h-4" /></button>
            </div>
            <div className="p-5 space-y-3">
              <textarea
                rows={12}
                readOnly
                value={buildClarificationText()}
                className="w-full mono text-xs bg-slate-50 border border-slate-200 rounded-xl p-3 leading-relaxed"
              />
              <div className="flex justify-end gap-2">
                <button
                  onClick={() => navigator.clipboard.writeText(buildClarificationText())}
                  className="btn-ghost"
                >
                  Copy Notice
                </button>
                <button onClick={() => setClarifyOpen(false)} className="btn-primary">Done</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

import React, { useEffect, useState } from 'react'
import { Download, ShieldAlert, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import type { AuditEvent, Bidder } from '../types'

export const AuditPage: React.FC<{
  bidders: Bidder[]
  onRefreshSummary: () => void
}> = ({ bidders, onRefreshSummary }) => {
  const [events, setEvents] = useState<AuditEvent[]>([])
  const [filter, setFilter] = useState('')
  const [bidderFilter, setBidderFilter] = useState<string>('')
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const [banner, setBanner] = useState<{ kind: 'ok' | 'bad'; title: string; body: string } | null>(null)

  const load = async (q = filter, bId = bidderFilter) => {
    const data = await api.auditEvents(q || undefined, bId ? Number(bId) : undefined)
    setEvents(data)
  }

  useEffect(() => {
    load()
  }, [])

  const handleVerify = async () => {
    const res = await api.verifyAudit()
    setBanner({
      kind: res.valid ? 'ok' : 'bad',
      title: res.valid ? 'Hash Chain Integrity Verified' : 'Integrity Violation Detected',
      body: `${res.message} Latest hash: ${res.latest_hash.slice(0, 24)}…`,
    })
    onRefreshSummary()
  }

  const handleTamperDemo = async () => {
    const res = await api.tamperDemo()
    setBanner({
      kind: 'bad',
      title: 'Safe Tamper-Detection Demonstration (Isolated Copy Only)',
      body: `Altered sequence #${res.altered_sequence_no} (${res.altered_event_type}) in memory only (live DB modified: ${String(res.live_db_modified)}). Result: ${res.verification_result.message} ${res.production_note}`,
    })
  }

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(events, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'BidVerify_Audit_Ledger.json'
    a.click()
  }

  return (
    <div className="space-y-5">
      <div className="card p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold text-navy-900">Tamper-Evident SHA-256 Audit Ledger</h3>
          <p className="text-xs text-slate-500">Click any event row to inspect its canonical input/result payloads and full SHA-256 hash chain link.</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <select
            value={bidderFilter}
            onChange={(e) => { setBidderFilter(e.target.value); load(filter, e.target.value) }}
            className="text-xs font-medium border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
          >
            <option value="">All Bidders</option>
            {bidders.map((b) => (
              <option key={b.id} value={String(b.id)}>{b.bidder_code} — {b.legal_name}</option>
            ))}
          </select>
          <input
            value={filter}
            onChange={(e) => { setFilter(e.target.value); load(e.target.value, bidderFilter) }}
            placeholder="Filter event type…"
            className="text-xs border border-slate-300 rounded-lg px-3 py-1.5"
          />
          <button onClick={handleExportJson} className="btn-ghost py-1.5">
            <Download className="w-3.5 h-3.5" /> JSON
          </button>
          <button
            onClick={handleTamperDemo}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-red-600 text-white hover:bg-red-700"
          >
            <ShieldAlert className="w-3.5 h-3.5" /> Test Tamper Detection
          </button>
          <button onClick={handleVerify} className="btn-teal py-1.5">
            <ShieldCheck className="w-3.5 h-3.5" /> Verify Chain Integrity
          </button>
        </div>
      </div>

      {banner && (
        <div className={`rounded-2xl p-4 text-xs border ${banner.kind === 'ok' ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-red-50 border-red-200 text-red-900'}`}>
          <div className="font-bold mb-1">{banner.title}</div>
          <p className="leading-relaxed">{banner.body}</p>
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px]">
              <tr>
                <th className="text-left px-4 py-3">#</th>
                <th className="text-left px-3 py-3">Timestamp (UTC)</th>
                <th className="text-left px-3 py-3">Actor</th>
                <th className="text-left px-3 py-3">Event Type</th>
                <th className="text-left px-4 py-3">Prev → Current Hash (SHA-256)</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <React.Fragment key={e.id}>
                  <tr
                    onClick={() => setExpandedId(expandedId === e.id ? null : e.id)}
                    className={`border-t border-slate-100 cursor-pointer transition ${expandedId === e.id ? 'bg-tealx-50/70' : 'hover:bg-slate-50'}`}
                  >
                    <td className="px-4 py-2.5 mono font-bold">#{e.sequence_no}</td>
                    <td className="px-3 py-2.5 mono text-[11px]">{new Date(e.timestamp).toISOString().replace('T', ' ').slice(0, 19)}</td>
                    <td className="px-3 py-2.5">{e.actor}</td>
                    <td className="px-3 py-2.5 mono text-[11px] text-navy-900 font-semibold">{e.event_type}</td>
                    <td className="px-4 py-2.5 mono text-[10.5px]">
                      <span className="text-slate-400">{e.prev_hash.slice(0, 8)}</span> → <strong className="text-teal-700">{e.event_hash.slice(0, 12)}</strong>
                    </td>
                  </tr>
                  {expandedId === e.id && (
                    <tr className="bg-slate-900 text-slate-200">
                      <td colSpan={5} className="p-4">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px] mono">
                          <div>
                            <div className="text-teal-400 font-bold mb-1">input_data</div>
                            <pre className="overflow-x-auto">{JSON.stringify(e.input_data, null, 2)}</pre>
                          </div>
                          <div>
                            <div className="text-teal-400 font-bold mb-1">result_data</div>
                            <pre className="overflow-x-auto">{JSON.stringify(e.result_data, null, 2)}</pre>
                          </div>
                        </div>
                        <div className="mt-3 pt-2 border-t border-white/10 text-[10.5px] mono text-slate-400 break-all">
                          prev_hash: {e.prev_hash}<br />
                          event_hash: {e.event_hash}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="text-[11px] text-slate-500 bg-slate-100 border border-slate-200 rounded-xl p-3.5">
        <strong>Production Immutability Note:</strong> While this prototype demonstrates SHA-256 hash chaining and append-only application logic,
        production-level immutability additionally requires protected WORM storage, trusted external checkpoints/anchoring, database-level permission revocation, and strict IAM access controls.
      </div>
    </div>
  )
}

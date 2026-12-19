import React, { useState } from 'react'
import { Plus, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import type { Bidder, Tender } from '../types'

export const BiddersPage: React.FC<{
  bidders: Bidder[]
  tenders: Tender[]
  onSelectBidder: (id: number) => void
  onRefresh: () => void
  onToast: (msg: string) => void
}> = ({ bidders, tenders, onSelectBidder, onRefresh, onToast }) => {
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [amount, setAmount] = useState('210')
  const [state, setState] = useState('Karnataka')
  const [tenderId, setTenderId] = useState<number>(tenders[0]?.id || 1)
  const [retargetTender, setRetargetTender] = useState<Record<number, number>>({})

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api.createBidder({
        bidder_code: code,
        legal_name: name,
        bid_amount_lakhs: Number(amount),
        state,
        tender_id: tenderId,
      })
      setCode('')
      setName('')
      onRefresh()
      onToast(`Created bidder ${code}.`)
    } catch (err) {
      onToast(`Error: ${(err as Error).message}`)
    }
  }

  const handleSwitchTender = async (bidder: Bidder) => {
    const target = retargetTender[bidder.id] || tenders[0]?.id
    if (!target) return
    await api.evaluateAgainstTender(bidder.id, target)
    onRefresh()
    onToast(`Re-evaluated ${bidder.legal_name} against selected tender.`)
  }

  return (
    <div className="space-y-5">
      <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded-xl shadow-sm p-5">
        <h2 className="text-sm font-bold text-navy-900 mb-3">Register New Bidder</h2>
        <div className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
          <label className="text-xs font-medium">
            Code
            <input required value={code} onChange={(e) => setCode(e.target.value)} placeholder="B-004" className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs mono" />
          </label>
          <label className="text-xs font-medium md:col-span-2">
            Legal Company Name
            <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Delta Tech Pvt. Ltd." className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
          </label>
          <label className="text-xs font-medium">
            Tender
            <select value={tenderId} onChange={(e) => setTenderId(Number(e.target.value))} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs">
              {tenders.map((t) => <option key={t.id} value={t.id}>{t.tender_code}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium">
            Bid (₹ Lakhs)
            <input type="number" step="0.1" value={amount} onChange={(e) => setAmount(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
          </label>
          <button type="submit" className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-navy-900 text-white hover:bg-navy-800">
            <Plus className="w-3.5 h-3.5" /> Add Bidder
          </button>
        </div>
        <input type="hidden" value={state} onChange={(e) => setState(e.target.value)} />
      </form>

      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200">
          <h2 className="text-sm font-bold text-navy-900">All Bidders & Re-Evaluate Against Another Tender</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px]">
              <tr>
                <th className="text-left px-4 py-2.5">Code</th>
                <th className="text-left px-3 py-2.5">Legal Name</th>
                <th className="text-left px-3 py-2.5">Score</th>
                <th className="text-left px-3 py-2.5">Risk</th>
                <th className="text-left px-3 py-2.5">Officer Decision</th>
                <th className="text-left px-3 py-2.5">Re-Evaluate Against Tender</th>
              </tr>
            </thead>
            <tbody>
              {bidders.map((b) => (
                <tr key={b.id} className="border-t border-slate-100 hover:bg-slate-50">
                  <td className="px-4 py-2.5 mono font-semibold">{b.bidder_code}</td>
                  <td className="px-3 py-2.5 font-semibold text-navy-900 cursor-pointer underline-offset-2 hover:underline" onClick={() => onSelectBidder(b.id)}>
                    {b.legal_name}
                  </td>
                  <td className="px-3 py-2.5 font-extrabold">{(b.compliance_score ?? 0).toFixed(0)}%</td>
                  <td className="px-3 py-2.5"><StatusBadge value={b.risk_level} /></td>
                  <td className="px-3 py-2.5"><StatusBadge value={b.human_decision_status} /></td>
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      <select
                        value={retargetTender[b.id] ?? b.tender_id}
                        onChange={(e) => setRetargetTender({ ...retargetTender, [b.id]: Number(e.target.value) })}
                        className="text-[11px] border border-slate-300 rounded px-2 py-1"
                      >
                        {tenders.map((t) => (
                          <option key={t.id} value={t.id}>{t.tender_code} ({t.min_local_content_pct}% MII)</option>
                        ))}
                      </select>
                      <button
                        onClick={() => handleSwitchTender(b)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-semibold bg-tealx-50 text-teal-700 border border-teal-200 hover:bg-teal-100"
                      >
                        <RefreshCw className="w-3 h-3" /> Apply
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

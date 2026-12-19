import React, { useState } from 'react'
import { CheckCircle2, FileUp, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import type { Tender, TenderRequirement } from '../types'

export const TendersPage: React.FC<{
  tenders: Tender[]
  onRefresh: () => void
  onToast: (msg: string) => void
}> = ({ tenders, onRefresh, onToast }) => {
  const [selectedId, setSelectedId] = useState<number>(tenders[0]?.id || 0)
  const [file, setFile] = useState<File | null>(null)
  const [code, setCode] = useState('')
  const [title, setTitle] = useState('')
  const [dept, setDept] = useState('Ministry of Electronics & IT')
  const [officerName, setOfficerName] = useState('Dr. R. Venkatesh')
  const [uploading, setUploading] = useState(false)

  const activeTender = tenders.find((t) => t.id === selectedId) || tenders[0]
  const totalWeight = (activeTender?.requirements || [])
    .filter((r) => r.mandatory_status !== 'NOT_APPLICABLE')
    .reduce((acc, r) => acc + Number(r.weight || 0), 0)

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) return
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      if (code) fd.append('tender_code', code)
      if (title) fd.append('title', title)
      fd.append('department', dept)
      const created = await api.uploadTender(fd)
      setSelectedId(created.id)
      setFile(null)
      setCode('')
      setTitle('')
      onRefresh()
      onToast(`Extracted ${created.requirements.length} requirements from ${created.tender_code}.`)
    } catch (err) {
      onToast(`Upload error: ${(err as Error).message}`)
    } finally {
      setUploading(false)
    }
  }

  const handleUpdateReq = async (req: TenderRequirement, patch: Record<string, unknown>) => {
    if (!activeTender) return
    await api.updateRequirement(activeTender.id, req.id, { ...patch, officer_name: officerName })
    onRefresh()
    onToast(`Updated requirement ${req.req_key}.`)
  }

  const handleConfirm = async () => {
    if (!activeTender) return
    await api.confirmTender(activeTender.id, officerName)
    onRefresh()
    onToast(`Confirmed eligibility requirements for ${activeTender.tender_code}.`)
  }

  const handleReevalAll = async () => {
    if (!activeTender) return
    await api.reevaluateTender(activeTender.id)
    onRefresh()
    onToast(`Re-evaluated all bidders assigned to ${activeTender.tender_code}.`)
  }

  const handleNormalizeWeights = async () => {
    if (!activeTender) return
    const applicable = activeTender.requirements.filter((r) => r.mandatory_status !== 'NOT_APPLICABLE')
    const sum = applicable.reduce((acc, r) => acc + Number(r.weight || 0), 0)
    if (applicable.length === 0 || sum <= 0) return

    let running = 0
    for (let i = 0; i < applicable.length; i++) {
      const r = applicable[i]
      const newW =
        i === applicable.length - 1
          ? Math.max(0, Number((100 - running).toFixed(1)))
          : Number(((Number(r.weight) / sum) * 100).toFixed(1))
      running += newW
      await api.updateRequirement(activeTender.id, r.id, {
        weight: newW,
        officer_name: officerName,
      })
    }
    onRefresh()
    onToast(`Normalized ${applicable.length} applicable requirements to sum exactly 100.`)
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleUpload} className="card p-6">
        <div className="flex items-center justify-between flex-wrap gap-2 mb-4">
          <div>
            <h3 className="text-sm font-bold text-navy-900">Upload Tender PDF & Extract Eligibility Clauses</h3>
            <p className="text-xs text-slate-500">
              Test fixture available:{' '}
              <a href="/api/fixtures/tender_revised_60pct_local_content.pdf" className="text-teal-700 font-semibold underline">
                tender_revised_60pct_local_content.pdf
              </a>{' '}
              (60% local-content threshold).
            </p>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <label className="text-xs font-semibold text-slate-700">
            Tender PDF
            <input
              type="file"
              accept=".pdf"
              required
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="mt-1.5 block w-full text-xs border border-slate-300 rounded-lg p-1.5 bg-slate-50"
            />
          </label>
          <label className="text-xs font-semibold text-slate-700">
            Tender Code (optional)
            <input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="GEM/2026/B/..."
              className="mt-1.5 block w-full text-xs border border-slate-300 rounded-lg p-2"
            />
          </label>
          <label className="text-xs font-semibold text-slate-700">
            Department
            <input
              value={dept}
              onChange={(e) => setDept(e.target.value)}
              className="mt-1.5 block w-full text-xs border border-slate-300 rounded-lg p-2"
            />
          </label>
          <button type="submit" disabled={uploading} className="btn-primary h-[38px]">
            <FileUp className="w-4 h-4" />
            {uploading ? 'Extracting…' : 'Upload & Extract'}
          </button>
        </div>
      </form>

      {activeTender && (
        <div className="card overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 flex-wrap">
              <select
                value={activeTender.id}
                onChange={(e) => setSelectedId(Number(e.target.value))}
                className="text-xs font-semibold border border-slate-300 rounded-lg px-3 py-2 bg-white"
              >
                {tenders.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.tender_code} — {t.title} ({t.min_local_content_pct}% MII)
                  </option>
                ))}
              </select>
              <StatusBadge value={activeTender.confirmed ? 'ACTIVE' : 'REVIEW'} />
              <span className={`px-2.5 py-1 rounded-full text-[11px] font-bold border ${
                Math.abs(totalWeight - 100) < 0.01
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}>
                Applicable Weight: {totalWeight.toFixed(1).replace(/\.0$/, '')} / 100
              </span>
              {Math.abs(totalWeight - 100) >= 0.01 && (
                <button type="button" onClick={handleNormalizeWeights} className="btn-ghost py-1 text-[11px]">
                  Normalize to 100
                </button>
              )}
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <input
                value={officerName}
                onChange={(e) => setOfficerName(e.target.value)}
                placeholder="Officer Name"
                className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 w-40"
              />
              <button onClick={handleConfirm} className="btn-teal">
                <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Requirements
              </button>
              <button onClick={handleReevalAll} className="btn-ghost">
                <RefreshCw className="w-3.5 h-3.5" /> Re-Evaluate All
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px] tracking-wide">
                <tr>
                  <th className="text-left px-5 py-3">Requirement</th>
                  <th className="text-left px-3 py-3">Pg</th>
                  <th className="text-left px-3 py-3">Original Extracted Clause</th>
                  <th className="text-left px-3 py-3">Applicability</th>
                  <th className="text-left px-3 py-3">Threshold</th>
                  <th className="text-left px-3 py-3">Weight</th>
                </tr>
              </thead>
              <tbody>
                {activeTender.requirements.map((r) => (
                  <tr key={r.id} className="border-t border-slate-100 hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-semibold text-navy-900">{r.label}</td>
                    <td className="px-3 py-3 mono text-slate-500">p.{r.page_number}</td>
                    <td className="px-3 py-3 text-slate-700 max-w-md leading-relaxed">{r.original_clause}</td>
                    <td className="px-3 py-3">
                      <select
                        value={r.mandatory_status}
                        onChange={(e) => handleUpdateReq(r, { mandatory_status: e.target.value, officer_confirmed: true })}
                        className="text-[11px] font-semibold border border-slate-300 rounded-lg px-2 py-1 bg-white"
                      >
                        <option value="MANDATORY">MANDATORY</option>
                        <option value="CONDITIONAL">CONDITIONAL</option>
                        <option value="NOT_APPLICABLE">NOT APPLICABLE</option>
                      </select>
                    </td>
                    <td className="px-3 py-3">
                      <input
                        defaultValue={r.threshold_value || ''}
                        onBlur={(e) => {
                          if (e.target.value !== (r.threshold_value || '')) {
                            handleUpdateReq(r, { threshold_value: e.target.value })
                          }
                        }}
                        className="w-24 text-[11px] border border-slate-300 rounded-lg px-2 py-1 mono"
                      />
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        defaultValue={r.weight}
                        onBlur={(e) => {
                          const w = Number(e.target.value)
                          if (w !== r.weight) handleUpdateReq(r, { weight: w })
                        }}
                        className="w-16 text-[11px] border border-slate-300 rounded-lg px-2 py-1 mono"
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

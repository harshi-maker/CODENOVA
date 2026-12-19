import React, { useEffect, useState } from 'react'
import { CheckCircle2, Download, Edit3, FileUp, XCircle } from 'lucide-react'
import { api } from '../api'
import type { Bidder, BidderDetail, ExtractedField } from '../types'

const EXPECTED_FIELDS = [
  'company_name',
  'gstin',
  'pan',
  'udyam_number',
  'epfo_number',
  'esic_number',
  'digilocker_ref',
  'local_content_pct',
  'oem_auth_status',
  'product_scope',
  'oem_expiry_date',
  'debarment_declaration',
]

export const DocumentsPage: React.FC<{
  bidders: Bidder[]
  selectedBidderId: number | null
  onSelectBidder: (id: number) => void
  onRefresh: () => void
  onToast: (msg: string) => void
}> = ({ bidders, selectedBidderId, onSelectBidder, onRefresh, onToast }) => {
  const [detail, setDetail] = useState<BidderDetail | null>(null)
  const [fixtures, setFixtures] = useState<string[]>([])
  const [files, setFiles] = useState<FileList | null>(null)
  const [uploading, setUploading] = useState(false)
  const [editing, setEditing] = useState<ExtractedField | null>(null)
  const [corrVal, setCorrVal] = useState('')
  const [corrName, setCorrName] = useState('Dr. R. Venkatesh')
  const [corrJust, setCorrJust] = useState('')

  useEffect(() => {
    api.fixtures().then((r) => setFixtures(r.files)).catch(() => {})
  }, [])

  useEffect(() => {
    if (!selectedBidderId) return
    api.bidderDetail(selectedBidderId).then(setDetail).catch(() => {})
  }, [selectedBidderId, bidders])

  const foundKeys = new Set(
    (detail?.documents || []).flatMap((d) => d.fields.map((f) => f.field_key))
  )

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedBidderId || !files || files.length === 0) return
    setUploading(true)
    try {
      await api.uploadBidderDocs(selectedBidderId, files)
      const fresh = await api.bidderDetail(selectedBidderId)
      setDetail(fresh)
      onRefresh()
      onToast(`Uploaded & extracted ${files.length} document(s).`)
      setFiles(null)
    } catch (err) {
      onToast(`Upload failed: ${(err as Error).message}`)
    } finally {
      setUploading(false)
    }
  }

  const handleSaveCorrection = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editing || !selectedBidderId) return
    await api.correctField(editing.id, {
      corrected_value: corrVal,
      officer_name: corrName,
      justification: corrJust,
    })
    setEditing(null)
    setCorrJust('')
    const fresh = await api.bidderDetail(selectedBidderId)
    setDetail(fresh)
    onRefresh()
    onToast(`Corrected ${editing.field_key} and re-evaluated compliance.`)
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={handleUpload} className="lg:col-span-2 card p-6">
          <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
            <h3 className="text-sm font-bold text-navy-900">Upload Bidder Documents (PDF / PNG / JPG)</h3>
            <select
              value={selectedBidderId || ''}
              onChange={(e) => onSelectBidder(Number(e.target.value))}
              className="text-xs font-semibold border border-slate-300 rounded-lg px-3 py-1.5 bg-white"
            >
              {bidders.map((b) => (
                <option key={b.id} value={b.id}>{b.bidder_code} — {b.legal_name}</option>
              ))}
            </select>
          </div>
          <p className="text-xs text-slate-500 mb-4">
            Attempts native <strong>PyMuPDF</strong> extraction first; falls back to <strong>Tesseract OCR</strong> for scanned PDFs/images. All extracted text is treated as untrusted data.
          </p>
          <div className="border-2 border-dashed border-slate-300 rounded-xl p-4 bg-slate-50 flex flex-wrap items-center justify-between gap-3">
            <input
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg"
              required
              onChange={(e) => setFiles(e.target.files)}
              className="text-xs"
            />
            <button type="submit" disabled={uploading} className="btn-teal">
              <FileUp className="w-4 h-4" />
              {uploading ? 'Extracting…' : 'Upload & Extract'}
            </button>
          </div>
        </form>

        <div className="card p-5">
          <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wide mb-2.5">Test Fixtures (Download)</h3>
          <div className="space-y-1.5 max-h-44 overflow-y-auto">
            {fixtures.map((f) => (
              <a
                key={f}
                href={`/api/fixtures/${encodeURIComponent(f)}`}
                className="flex items-center justify-between text-[11px] px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-tealx-50 transition"
              >
                <span className="mono truncate pr-2">{f}</span>
                <Download className="w-3.5 h-3.5 shrink-0 text-teal-700" />
              </a>
            ))}
          </div>
        </div>
      </div>

      {/* Expected Fields Checklist */}
      {detail && (
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wide">
              Statutory Field Extraction Checklist ({foundKeys.size} / {EXPECTED_FIELDS.length})
            </h3>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2">
            {EXPECTED_FIELDS.map((fk) => {
              const found = foundKeys.has(fk)
              return (
                <div
                  key={fk}
                  className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-[11px] mono ${
                    found
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : 'bg-amber-50 border-amber-200 text-amber-800'
                  }`}
                >
                  {found ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : <XCircle className="w-3.5 h-3.5 shrink-0" />}
                  <span className="truncate">{fk}</span>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Documents */}
      {detail?.documents.map((doc) => (
        <div key={doc.id} className="card overflow-hidden">
          <div className="px-5 py-3.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong className="text-sm text-navy-900">{doc.filename}</strong>
              <span className="ml-2 mono text-[10.5px] text-slate-500">
                SHA-256: {doc.sha256_hash.slice(0, 20)}… · {doc.page_count} pg
              </span>
            </div>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-sky-50 text-sky-800 border border-sky-200">
              {doc.extraction_method}
            </span>
          </div>
          {doc.warnings.length > 0 && (
            <div className="px-5 py-2.5 bg-amber-50 border-b border-amber-200 text-xs text-amber-900">
              {doc.warnings.join(' ')}
            </div>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px]">
                <tr>
                  <th className="text-left px-5 py-2.5">Field</th>
                  <th className="text-left px-3 py-2.5">Extracted Value</th>
                  <th className="text-left px-3 py-2.5">Pg</th>
                  <th className="text-left px-3 py-2.5 w-32">Confidence</th>
                  <th className="text-left px-3 py-2.5">Source Snippet</th>
                  <th className="text-right px-5 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody>
                {doc.fields.map((ef) => (
                  <tr key={ef.id} className="border-t border-slate-100 hover:bg-slate-50/70">
                    <td className="px-5 py-2.5 mono font-semibold text-navy-900">{ef.field_key}</td>
                    <td className="px-3 py-2.5">
                      {ef.officer_corrected_value ? (
                        <div>
                          <span className="line-through text-slate-400 mr-1.5">{ef.field_value}</span>
                          <span className="font-bold text-teal-700">{ef.officer_corrected_value}</span>
                        </div>
                      ) : (
                        <span className="font-medium">{ef.field_value}</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 mono text-slate-500">p.{ef.page_number}</td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-1.5 bg-slate-200 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${ef.confidence >= 0.85 ? 'bg-teal-500' : 'bg-amber-500'}`}
                            style={{ width: `${Math.round(ef.confidence * 100)}%` }}
                          />
                        </div>
                        <span className="mono text-[10.5px]">{(ef.confidence * 100).toFixed(0)}%</span>
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 max-w-sm truncate" title={ef.snippet || ''}>{ef.snippet}</td>
                    <td className="px-5 py-2.5 text-right">
                      <button
                        onClick={() => { setEditing(ef); setCorrVal(ef.officer_corrected_value || ef.field_value || '') }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold border border-slate-200 hover:bg-slate-100"
                      >
                        <Edit3 className="w-3 h-3" /> Correct
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <form onSubmit={handleSaveCorrection} className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-5 space-y-3 border border-slate-200">
            <h3 className="font-bold text-navy-900">Officer Correction: {editing.field_key}</h3>
            <label className="block text-xs font-medium">
              Corrected Value
              <input required value={corrVal} onChange={(e) => setCorrVal(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
            </label>
            <label className="block text-xs font-medium">
              Officer Name
              <input required value={corrName} onChange={(e) => setCorrName(e.target.value)} className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
            </label>
            <label className="block text-xs font-medium">
              Justification
              <textarea required rows={3} value={corrJust} onChange={(e) => setCorrJust(e.target.value)} placeholder="Explain source of correction…" className="mt-1 w-full border border-slate-300 rounded-lg p-2 text-xs" />
            </label>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditing(null)} className="btn-ghost">Cancel</button>
              <button type="submit" className="btn-primary">Save & Re-Evaluate</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}

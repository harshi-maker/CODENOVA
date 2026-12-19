import React from 'react'
import { X } from 'lucide-react'
import type { VerificationResult } from '../types'
import { StatusBadge } from './StatusBadge'

export const EvidenceModal: React.FC<{
  item: VerificationResult | null
  onClose: () => void
}> = ({ item, onClose }) => {
  if (!item) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto border border-slate-200">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 bg-navy-900 text-white rounded-t-xl">
          <div>
            <h3 className="text-base font-bold">{item.label}</h3>
            <p className="text-xs text-slate-300">Evidence Source: {item.evidence_source}</p>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-sm">
          <div className="flex items-center gap-3 flex-wrap">
            <StatusBadge value={item.status} />
            <span className="text-xs text-slate-500">Weight: <strong>{item.weight}</strong></span>
            <span className="text-xs text-slate-500">Expected: <strong>{item.expected_value || '—'}</strong></span>
            <span className="text-xs text-slate-500">Actual: <strong>{item.actual_value || '—'}</strong></span>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
            <div className="text-xs font-semibold text-slate-600 uppercase mb-1">Explanation</div>
            <p className="text-slate-800">{item.explanation}</p>
          </div>

          <div className="bg-tealx-50 border border-teal-200 rounded-lg p-3">
            <div className="text-xs font-semibold text-teal-800 uppercase mb-1">Tender Requirement Clause</div>
            <p className="text-slate-800">{item.tender_clause || '—'}</p>
          </div>

          <div className="bg-amber-50 border border-amber-200 rounded-lg p-3">
            <div className="text-xs font-semibold text-amber-800 uppercase mb-1">
              Extracted Document Snippet {item.doc_filename ? `(${item.doc_filename}, p.${item.doc_page || 1})` : ''}
            </div>
            <p className="text-slate-800 mono text-xs">{item.doc_snippet || 'No document snippet extracted for this requirement.'}</p>
          </div>

          {item.portal_response && Object.keys(item.portal_response).length > 0 && (
            <div>
              <div className="text-xs font-semibold text-slate-600 uppercase mb-1">
                Mock Government Portal API Response (MOCK)
              </div>
              <pre className="bg-slate-900 text-teal-200 rounded-lg p-3 text-xs overflow-x-auto mono">
                {JSON.stringify(item.portal_response, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

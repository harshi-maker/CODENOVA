import React from 'react'

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const v = (value || '').toUpperCase()
  const styles: Record<string, string> = {
    PASS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    ACTIVE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    QUALIFY: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    FAIL: 'bg-red-50 text-red-700 border-red-200',
    HIGH: 'bg-red-50 text-red-700 border-red-200',
    DISQUALIFY: 'bg-red-50 text-red-700 border-red-200',
    MISSING: 'bg-amber-50 text-amber-800 border-amber-200',
    REVIEW: 'bg-sky-50 text-sky-800 border-sky-200',
    REQUEST_CLARIFICATION: 'bg-amber-50 text-amber-800 border-amber-200',
    PORTAL_UNAVAILABLE: 'bg-orange-50 text-orange-800 border-orange-200',
    NOT_APPLICABLE: 'bg-slate-100 text-slate-600 border-slate-200',
    PENDING_SIGN_OFF: 'bg-slate-100 text-slate-700 border-slate-200',
  }
  const cls = styles[v] || 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${cls}`}>
      {v.replaceAll('_', ' ')}
    </span>
  )
}

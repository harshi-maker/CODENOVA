import React, { useState } from 'react'
import { Search } from 'lucide-react'
import { api } from '../api'
import { StatusBadge } from '../components/StatusBadge'

const PORTALS = [
  { slug: 'gstn', label: 'GSTN Verification', samplePrefix: 'DEMO-GST-' },
  { slug: 'udyam', label: 'Udyam / MSME Verification', samplePrefix: 'DEMO-UDYAM-' },
  { slug: 'pan-mca21', label: 'PAN & MCA21 Verification', samplePrefix: 'DEMO-PAN-' },
  { slug: 'epfo', label: 'EPFO Verification', samplePrefix: 'DEMO-EPFO-' },
  { slug: 'esic', label: 'ESIC Verification', samplePrefix: 'DEMO-ESIC-' },
  { slug: 'digilocker', label: 'DigiLocker Verification', samplePrefix: 'DEMO-DL-' },
  { slug: 'debarment', label: 'Debarment Screening', samplePrefix: 'DEMO-PAN-' },
]

export const PortalsPage: React.FC = () => {
  const [slug, setSlug] = useState('gstn')
  const [identifier, setIdentifier] = useState('DEMO-GST-B-003')
  const [response, setResponse] = useState<Record<string, unknown> | null>(null)
  const [loading, setLoading] = useState(false)

  const handleQuery = async (targetSlug = slug, targetId = identifier) => {
    setLoading(true)
    try {
      const res = await api.queryPortal(targetSlug, targetId)
      setResponse(res)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-3.5 text-xs text-amber-900">
        <strong>MOCK REGISTRY NOTICE:</strong> All endpoints below simulate government portal APIs using seeded fictional <span className="mono">DEMO-*</span> records.
        BidVerify does <strong>not</strong> connect to live government systems in this prototype.
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-2">
          <h2 className="text-sm font-bold text-navy-900 mb-2">7 Separate Mock REST Connectors</h2>
          {PORTALS.map((p) => (
            <button
              key={p.slug}
              onClick={() => {
                setSlug(p.slug)
                const nextId = `${p.samplePrefix}B-001`
                setIdentifier(nextId)
                handleQuery(p.slug, nextId)
              }}
              className={`w-full text-left px-3 py-2.5 rounded-lg border text-xs font-semibold transition flex items-center justify-between ${
                slug === p.slug
                  ? 'bg-navy-900 text-white border-navy-900'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <span>{p.label}</span>
              <span className="mono text-[10px] opacity-75">MOCK</span>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl shadow-sm p-5 space-y-4">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="mono text-xs bg-slate-100 px-2.5 py-1.5 rounded text-slate-600">
              GET /api/mock-portals/{slug}/
            </span>
            <input
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              className="flex-1 min-w-[180px] border border-slate-300 rounded-lg px-3 py-1.5 text-xs mono"
            />
            <button
              onClick={() => handleQuery()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold bg-teal-600 text-white hover:bg-teal-700"
            >
              <Search className="w-3.5 h-3.5" /> Query
            </button>
          </div>

          <div className="flex items-center gap-2 flex-wrap text-[11px]">
            <span className="text-slate-500 font-semibold">Quick Test:</span>
            {['B-001', 'B-002', 'B-003'].map((code) => {
              const p = PORTALS.find((x) => x.slug === slug)!
              const idVal = `${p.samplePrefix}${code}`
              return (
                <button
                  key={code}
                  onClick={() => {
                    setIdentifier(idVal)
                    handleQuery(slug, idVal)
                  }}
                  className="px-2.5 py-1 rounded-full bg-tealx-50 text-teal-700 border border-teal-200 hover:bg-teal-100 mono"
                >
                  {code}
                </button>
              )
            })}
            <button
              onClick={() => {
                setSlug('epfo')
                setIdentifier('DEMO-EPFO-B-003')
                handleQuery('epfo', 'DEMO-EPFO-B-003')
              }}
              className="px-2.5 py-1 rounded-full bg-orange-50 text-orange-700 border border-orange-200"
            >
              Simulate EPFO Outage (B-003)
            </button>
            <button
              onClick={() => {
                setSlug('gstn')
                setIdentifier('DEMO-GST-B-003')
                handleQuery('gstn', 'DEMO-GST-B-003')
              }}
              className="px-2.5 py-1 rounded-full bg-red-50 text-red-700 border border-red-200"
            >
              GST Name Mismatch (B-003)
            </button>
          </div>

          {response && (
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <StatusBadge value={String(response.status || '')} />
                <span className="text-xs text-slate-600">{String(response.reason || '')}</span>
              </div>
              <pre className="bg-slate-900 text-teal-200 rounded-lg p-4 text-xs overflow-x-auto mono">
                {JSON.stringify(response, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

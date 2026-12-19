import React, { useCallback, useEffect, useState } from 'react'
import {
  BookOpen,
  Building2,
  Cpu,
  FileSearch,
  FileText,
  Layers,
  LayoutDashboard,
  Link2,
  RefreshCw,
  Scale,
  ShieldCheck,
} from 'lucide-react'
import { api } from './api'
import { AuditPage } from './pages/AuditPage'
import { BiddersPage } from './pages/BiddersPage'
import { DashboardPage } from './pages/DashboardPage'
import { DecisionPage } from './pages/DecisionPage'
import { DigitalTwinPage } from './pages/DigitalTwinPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { IntelligenceHubPage } from './pages/IntelligenceHubPage'
import { JuryPage } from './pages/JuryPage'
import { PortalsPage } from './pages/PortalsPage'
import { TendersPage } from './pages/TendersPage'
import type { Bidder, DashboardSummary, Tender } from './types'

type PageKey = 'dashboard' | 'tenders' | 'bidders' | 'documents' | 'portals' | 'intelligence' | 'twin' | 'decisions' | 'audit' | 'jury'

const NAV_ITEMS: { key: PageKey; label: string; icon: React.ReactNode; group: string }[] = [
  { key: 'dashboard', label: 'Compliance Dashboard', icon: <LayoutDashboard className="w-4 h-4" />, group: 'Evaluate' },
  { key: 'tenders', label: 'Tender Management', icon: <FileText className="w-4 h-4" />, group: 'Evaluate' },
  { key: 'bidders', label: 'Bidder Management', icon: <Building2 className="w-4 h-4" />, group: 'Evaluate' },
  { key: 'documents', label: 'Document Intelligence', icon: <FileSearch className="w-4 h-4" />, group: 'Verify' },
  { key: 'portals', label: 'Portal Verification', icon: <Link2 className="w-4 h-4" />, group: 'Verify' },
  { key: 'intelligence', label: 'AI Intelligence Lab', icon: <Cpu className="w-4 h-4" />, group: 'Verify' },
  { key: 'twin', label: 'Digital Twin', icon: <Layers className="w-4 h-4" />, group: 'Govern' },
  { key: 'decisions', label: 'Officer Decision', icon: <Scale className="w-4 h-4" />, group: 'Govern' },
  { key: 'audit', label: 'Audit Trail', icon: <ShieldCheck className="w-4 h-4" />, group: 'Govern' },
  { key: 'jury', label: 'Jury Walkthrough', icon: <BookOpen className="w-4 h-4" />, group: 'Docs' },
]

export default function App() {
  const [page, setPage] = useState<PageKey>('dashboard')
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [tenders, setTenders] = useState<Tender[]>([])
  const [bidders, setBidders] = useState<Bidder[]>([])
  const [selectedBidderId, setSelectedBidderId] = useState<number | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const showToast = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 3500)
  }

  const refreshAll = useCallback(async () => {
    setRefreshing(true)
    try {
      const [s, t, b] = await Promise.all([api.summary(), api.tenders(), api.bidders()])
      setSummary(s)
      setTenders(t)
      setBidders(b)
      if (!selectedBidderId && b.length > 0) setSelectedBidderId(b[0].id)
    } finally {
      setRefreshing(false)
    }
  }, [selectedBidderId])

  useEffect(() => {
    refreshAll().catch((err) => showToast(`API Error: ${err.message}`))
  }, [refreshAll])

  const badgeFor = (key: PageKey) => {
    if (!summary) return null
    if (key === 'dashboard' && summary.high_risk > 0) {
      return <span className="ml-auto px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-red-500/20 text-red-200">{summary.high_risk}</span>
    }
    if (key === 'decisions' && summary.pending_signoff > 0) {
      return <span className="ml-auto px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-amber-500/20 text-amber-200">{summary.pending_signoff}</span>
    }
    if (key === 'audit') {
      return <span className="ml-auto px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-white/10 text-slate-200">{summary.audit_events}</span>
    }
    return null
  }

  const groups = ['Evaluate', 'Verify', 'Govern', 'Docs']

  return (
    <div className="min-h-screen flex bg-slate-100/70">
      {/* Sidebar */}
      <aside className="w-[260px] shrink-0 bg-navy-900 text-slate-200 hidden md:flex flex-col border-r border-slate-800 shadow-lg">
        <div className="px-5 py-5 border-b border-white/10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-400 to-teal-700 flex items-center justify-center font-extrabold text-white text-sm shadow">
              BV
            </div>
            <div>
              <h1 className="text-base font-extrabold text-white leading-tight tracking-tight">BidVerify</h1>
              <p className="text-[11px] text-teal-300 font-medium">GeM Compliance Engine</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-4 overflow-y-auto">
          {groups.map((grp) => (
            <div key={grp}>
              <div className="px-3 mb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">{grp}</div>
              <div className="space-y-0.5">
                {NAV_ITEMS.filter((i) => i.group === grp).map((item) => (
                  <button
                    key={item.key}
                    onClick={() => setPage(item.key)}
                    className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] font-medium transition ${
                      page === item.key
                        ? 'bg-teal-600 text-white shadow-sm font-semibold'
                        : 'text-slate-300 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    {item.icon}
                    <span className="truncate">{item.label}</span>
                    {badgeFor(item.key)}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-white/10 bg-navy-800/40 text-[11px] text-slate-300 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Database</span>
            <span className="font-semibold text-white">{summary?.database_backend?.split(' ')[0] || '…'}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Portals</span>
            <span className="font-semibold text-amber-300">MOCK APIs</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Audit Chain</span>
            <span className={`font-semibold ${summary?.audit_valid ? 'text-emerald-300' : 'text-red-300'}`}>
              {summary?.audit_valid ? 'Verified' : 'Check!'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between gap-4 sticky top-0 z-30 shadow-sm">
          <div>
            <h2 className="text-lg font-extrabold text-navy-900 tracking-tight">
              {NAV_ITEMS.find((n) => n.key === page)?.label}
            </h2>
            <p className="text-xs text-slate-500">
              AI-assisted verification · Preserving final human Procurement Officer authority
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <select
              value={page}
              onChange={(e) => setPage(e.target.value as PageKey)}
              className="md:hidden text-xs border border-slate-300 rounded-lg px-2 py-1.5"
            >
              {NAV_ITEMS.map((n) => (
                <option key={n.key} value={n.key}>{n.label}</option>
              ))}
            </select>
            <button onClick={() => refreshAll()} className="btn-ghost" title="Refresh all data">
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
            <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
              MOCK Government APIs
            </span>
          </div>
        </header>

        <main className="p-5 lg:p-7 max-w-[1440px] w-full mx-auto">
          {page === 'dashboard' && (
            <DashboardPage
              bidders={bidders}
              summary={summary}
              selectedBidderId={selectedBidderId}
              onSelectBidder={setSelectedBidderId}
              onNavigate={(p) => setPage(p as PageKey)}
              onRefresh={refreshAll}
            />
          )}
          {page === 'tenders' && (
            <TendersPage tenders={tenders} onRefresh={refreshAll} onToast={showToast} />
          )}
          {page === 'bidders' && (
            <BiddersPage
              bidders={bidders}
              tenders={tenders}
              onSelectBidder={(id) => { setSelectedBidderId(id); setPage('dashboard') }}
              onRefresh={refreshAll}
              onToast={showToast}
            />
          )}
          {page === 'documents' && (
            <DocumentsPage
              bidders={bidders}
              selectedBidderId={selectedBidderId}
              onSelectBidder={setSelectedBidderId}
              onRefresh={refreshAll}
              onToast={showToast}
            />
          )}
          {page === 'portals' && <PortalsPage />}
          {page === 'intelligence' && (
            <IntelligenceHubPage
              bidders={bidders}
              selectedBidderId={selectedBidderId}
              onSelectBidder={setSelectedBidderId}
              onToast={showToast}
            />
          )}
          {page === 'twin' && (
            <DigitalTwinPage
              bidders={bidders}
              selectedBidderId={selectedBidderId}
              onSelectBidder={setSelectedBidderId}
              onRefresh={refreshAll}
              onToast={showToast}
            />
          )}
          {page === 'decisions' && (
            <DecisionPage
              bidders={bidders}
              selectedBidderId={selectedBidderId}
              onSelectBidder={setSelectedBidderId}
              onRefresh={refreshAll}
              onToast={showToast}
            />
          )}
          {page === 'audit' && <AuditPage bidders={bidders} onRefreshSummary={refreshAll} />}
          {page === 'jury' && <JuryPage />}
        </main>
      </div>

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 bg-navy-900 text-white text-xs font-semibold px-4 py-3 rounded-xl shadow-2xl border border-white/10">
          {toast}
        </div>
      )}
    </div>
  )
}

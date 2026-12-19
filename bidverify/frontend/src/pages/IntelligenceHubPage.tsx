import React, { useEffect, useState } from 'react'
import { CalendarClock, Cpu, DatabaseZap, GitFork, SlidersHorizontal } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { StatusBadge } from '../components/StatusBadge'
import type { Bidder } from '../types'

type Tab = 'whatif' | 'graph' | 'expiry' | 'confidence' | 'memory'

export const IntelligenceHubPage: React.FC<{
  bidders: Bidder[]
  selectedBidderId: number | null
  onSelectBidder: (id: number) => void
  onToast: (msg: string) => void
}> = ({ bidders, selectedBidderId, onSelectBidder, onToast }) => {
  const [tab, setTab] = useState<Tab>('whatif')
  const [resolvedKeys, setResolvedKeys] = useState<string[]>([])
  const [whatIf, setWhatIf] = useState<any>(null)
  const [graphData, setGraphData] = useState<any>(null)
  const [selectedNode, setSelectedNode] = useState<any>(null)
  const [validityDays, setValidityDays] = useState(180)
  const [expiryData, setExpiryData] = useState<any>(null)
  const [confData, setConfData] = useState<any>(null)
  const [memoryRows, setMemoryRows] = useState<any[]>([])
  const [lastMemRun, setLastMemRun] = useState<any>(null)

  const bidderId = selectedBidderId || bidders[0]?.id

  useEffect(() => {
    setResolvedKeys([])
    setSelectedNode(null)
  }, [bidderId])

  useEffect(() => {
    if (!bidderId) return
    if (tab === 'whatif') {
      fetch(`/api/bidders/${bidderId}/simulate-what-if`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resolve_req_keys: resolvedKeys }),
      })
        .then((r) => r.json())
        .then(setWhatIf)
    } else if (tab === 'graph') {
      fetch(`/api/bidders/${bidderId}/discrepancy-graph`).then((r) => r.json()).then(setGraphData)
    } else if (tab === 'expiry') {
      fetch(`/api/bidders/${bidderId}/expiry-intelligence?validity_days=${validityDays}`).then((r) => r.json()).then(setExpiryData)
    } else if (tab === 'confidence') {
      fetch(`/api/bidders/${bidderId}/confidence-breakdown`).then((r) => r.json()).then(setConfData)
    } else if (tab === 'memory') {
      fetch('/api/verification-memory').then((r) => r.json()).then(setMemoryRows)
    }
  }, [bidderId, tab, resolvedKeys, validityDays])

  const toggleKey = (key: string) => {
    setResolvedKeys((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]))
  }

  const runMemoryVerify = async () => {
    if (!bidderId) return
    const res = await fetch(`/api/bidders/${bidderId}/verify-with-memory`, { method: 'POST' }).then((r) => r.json())
    setLastMemRun(res)
    const rows = await fetch('/api/verification-memory').then((r) => r.json())
    setMemoryRows(rows)
    onToast(`Verification Memory: ${res.reused_count} reused, ${res.fresh_queries} fresh API checks.`)
  }

  const renderGraphSvg = () => {
    const nodes: any[] = graphData?.graph?.nodes || []
    const edges: any[] = graphData?.graph?.edges || []
    if (!nodes.length) return <p className="text-xs text-slate-400">No graph data.</p>

    const W = 720, H = 430, cx = W / 2, cy = H / 2
    const pos: Record<string, { x: number; y: number }> = {}
    const center = nodes.filter((n) => n.type === 'BIDDER')
    const reqs = nodes.filter((n) => n.type === 'REQUIREMENT')
    const outer = nodes.filter((n) => n.type === 'PORTAL' || n.type === 'DOCUMENT')

    center.forEach((n) => { pos[n.id] = { x: cx, y: cy } })
    reqs.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(1, reqs.length) - Math.PI / 2
      pos[n.id] = { x: cx + Math.cos(a) * 125, y: cy + Math.sin(a) * 110 }
    })
    outer.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(1, outer.length)
      pos[n.id] = { x: cx + Math.cos(a) * 275, y: cy + Math.sin(a) * 175 }
    })

    const edgeColor = (st: string) =>
      st === 'MISMATCH' ? '#dc2626' : st === 'MISSING' ? '#d97706' : st === 'OUTAGE' ? '#0284c7' : '#10b981'

    const nodeFill = (n: any) => {
      if (n.type === 'BIDDER') return '#0b1c36'
      if (n.status === 'FAIL') return '#dc2626'
      if (n.status === 'MISSING') return '#d97706'
      if (n.status === 'REVIEW') return '#0284c7'
      if (n.type === 'DOCUMENT') return '#6d28d9'
      return '#0d9488'
    }

    return (
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-[760px] mx-auto">
        {edges.map((e, idx) => {
          const p1 = pos[e.source], p2 = pos[e.target]
          if (!p1 || !p2) return null
          return (
            <line
              key={idx}
              x1={p1.x} y1={p1.y} x2={p2.x} y2={p2.y}
              stroke={edgeColor(e.status)}
              strokeWidth={e.status === 'MATCH' ? 1.5 : 2.5}
              strokeDasharray={e.status === 'MISSING' || e.status === 'OUTAGE' ? '5,3' : undefined}
            />
          )
        })}
        {nodes.map((n) => {
          const p = pos[n.id]
          if (!p) return null
          const r = n.type === 'BIDDER' ? 22 : n.type === 'REQUIREMENT' ? 14 : 11
          const label = String(n.label).length > 18 ? String(n.label).slice(0, 16) + '…' : n.label
          return (
            <g key={n.id} onClick={() => setSelectedNode(n)} className="cursor-pointer">
              <circle cx={p.x} cy={p.y} r={r} fill={nodeFill(n)} stroke={selectedNode?.id === n.id ? '#f59e0b' : '#fff'} strokeWidth={selectedNode?.id === n.id ? 4 : 2.5} />
              <text x={p.x} y={p.y + r + 13} textAnchor="middle" fontSize="10" fontWeight="600" fill="#1e293b">
                {label}
              </text>
            </g>
          )
        })}
      </svg>
    )
  }

  return (
    <div className="space-y-5">
      {/* Header + Bidder Selector + Tabs */}
      <div className="card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1.5 flex-wrap">
          {([
            ['whatif', 'What-If Simulator', <SlidersHorizontal className="w-3.5 h-3.5" />],
            ['graph', 'Discrepancy Map', <GitFork className="w-3.5 h-3.5" />],
            ['expiry', 'Expiry Intelligence', <CalendarClock className="w-3.5 h-3.5" />],
            ['confidence', 'Confidence-Aware', <Cpu className="w-3.5 h-3.5" />],
            ['memory', 'Verification Memory', <DatabaseZap className="w-3.5 h-3.5" />],
          ] as [Tab, string, React.ReactNode][]).map(([k, lbl, icon]) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition ${
                tab === k ? 'bg-navy-900 text-white shadow' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {icon} {lbl}
            </button>
          ))}
        </div>

        <select
          value={bidderId || ''}
          onChange={(e) => onSelectBidder(Number(e.target.value))}
          className="text-xs font-semibold border border-slate-300 rounded-lg px-3 py-2 bg-white"
        >
          {bidders.map((b) => (
            <option key={b.id} value={b.id}>{b.bidder_code} — {b.legal_name} ({(b.compliance_score ?? 0).toFixed(0)}%)</option>
          ))}
        </select>
      </div>

      {/* TAB 1: WHAT-IF SIMULATOR */}
      {tab === 'whatif' && whatIf && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-900">
            <strong>Read-Only Simulation:</strong> {whatIf.disclaimer}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-6 card p-5 space-y-2.5">
              <div className="flex items-center justify-between mb-1">
                <h3 className="text-sm font-bold text-navy-900">Select Gaps to Simulate Resolving</h3>
                <button onClick={() => setResolvedKeys([])} className="text-[11px] font-semibold text-teal-700 hover:underline">Reset</button>
              </div>
              {whatIf.items.map((item: any) => (
                <label
                  key={item.req_key}
                  className={`flex items-center justify-between p-3 rounded-xl border text-xs transition ${
                    item.selectable ? 'cursor-pointer hover:bg-tealx-50 border-slate-200' : 'bg-slate-50 border-slate-100 opacity-70'
                  } ${item.selected ? 'bg-tealx-50 border-teal-400' : ''}`}
                >
                  <div className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      disabled={!item.selectable}
                      checked={item.selected || item.current_status === 'PASS'}
                      onChange={() => toggleKey(item.req_key)}
                      className="rounded text-teal-600"
                    />
                    <div>
                      <div className="font-semibold text-navy-900">{item.label}</div>
                      <div className="text-[10.5px] text-slate-500">Weight: {item.weight} pts · {item.mandatory_status}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {item.selectable && <span className="mono text-[11px] font-bold text-teal-700">+{item.weight} pts</span>}
                    <StatusBadge value={item.selected ? 'PASS' : item.current_status} />
                  </div>
                </label>
              ))}
            </div>

            <div className="lg:col-span-6 space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="card p-5 text-center border-t-4 border-t-slate-400">
                  <div className="text-[11px] font-bold text-slate-500 uppercase">Current Score</div>
                  <div className="text-4xl font-extrabold text-navy-900 my-1">{whatIf.current_score}%</div>
                  <StatusBadge value={whatIf.current_risk} />
                </div>
                <div className="card p-5 text-center border-t-4 border-t-teal-600 bg-tealx-50/40">
                  <div className="text-[11px] font-bold text-teal-700 uppercase">Simulated Potential</div>
                  <div className="text-4xl font-extrabold text-teal-700 my-1">
                    {whatIf.simulated_score}%
                    {whatIf.score_delta > 0 && <span className="text-base ml-1.5 text-emerald-600">(+{whatIf.score_delta})</span>}
                  </div>
                  <StatusBadge value={whatIf.simulated_risk} />
                </div>
              </div>

              <div className="card p-5">
                <h3 className="text-xs font-bold text-navy-900 uppercase mb-2">Current vs Simulated Comparison</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={[{ name: whatIf.bidder_code, Current: whatIf.current_score, Simulated: whatIf.simulated_score }]}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" />
                      <YAxis domain={[0, 100]} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="Current" fill="#64748b" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="Simulated" fill="#0d9488" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: DISCREPANCY MAP */}
      {tab === 'graph' && graphData && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-8 card p-4">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-bold text-navy-900">Relationship Graph ({graphData.discrepancy_count} discrepancy/review nodes)</h3>
              <span className="text-[11px] text-slate-500">Click any node to inspect evidence</span>
            </div>
            {renderGraphSvg()}
          </div>
          <div className="lg:col-span-4 card p-5 space-y-3">
            <h3 className="text-sm font-bold text-navy-900">Original Evidence Inspector</h3>
            {selectedNode ? (
              <div className="space-y-2 text-xs">
                <div className="font-bold text-navy-900">{selectedNode.label}</div>
                <StatusBadge value={selectedNode.status} />
                <pre className="bg-slate-900 text-teal-200 rounded-lg p-3 text-[11px] mono overflow-x-auto max-h-80">
                  {JSON.stringify(selectedNode.evidence, null, 2)}
                </pre>
              </div>
            ) : (
              <div className="space-y-2 text-xs text-slate-600">
                <p>Click a node on the left to inspect its raw evidence, or review detected discrepancies below:</p>
                {graphData.discrepancies.map((d: any) => (
                  <div key={d.req_key} className="p-2.5 rounded-lg border border-red-200 bg-red-50/50">
                    <strong className="text-red-900">{d.label}</strong> ({d.status})
                    <p className="text-[11px] text-slate-700 mt-0.5">{d.explanation}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: EXPIRY INTELLIGENCE */}
      {tab === 'expiry' && expiryData && (
        <div className="card overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-bold text-navy-900">Certificate Expiry Intelligence</h3>
              <p className="text-xs text-slate-500">Horizon date: <strong>{expiryData.horizon_date}</strong> ({expiryData.alert_count} alert(s))</p>
            </div>
            <label className="text-xs font-semibold flex items-center gap-3">
              Tender Validity Window: <span className="mono badge">{validityDays} days</span>
              <input type="range" min={30} max={365} step={15} value={validityDays} onChange={(e) => setValidityDays(Number(e.target.value))} className="accent-teal-600" />
            </label>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px]">
                <tr>
                  <th className="text-left px-5 py-3">Certificate</th>
                  <th className="text-left px-3 py-3">Expiry Date</th>
                  <th className="text-left px-3 py-3">Days Remaining</th>
                  <th className="text-left px-3 py-3">Status</th>
                  <th className="text-left px-5 py-3">Recommendation</th>
                </tr>
              </thead>
              <tbody>
                {expiryData.certificates.map((c: any) => (
                  <tr key={c.certificate} className="border-t border-slate-100">
                    <td className="px-5 py-3 font-semibold text-navy-900">{c.certificate}</td>
                    <td className="px-3 py-3 mono">{c.expiry_date}</td>
                    <td className="px-3 py-3 mono font-bold">{c.days_remaining ?? '—'}</td>
                    <td className="px-3 py-3"><StatusBadge value={c.status === 'VALID' ? 'PASS' : c.status === 'EXPIRED' ? 'FAIL' : 'REVIEW'} /> <span className="ml-1 text-[10px] text-slate-500">{c.status}</span></td>
                    <td className="px-5 py-3 text-slate-700">{c.recommendation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: CONFIDENCE-AWARE VERIFICATION */}
      {tab === 'confidence' && confData && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
            {Object.entries(confData.buckets).map(([k, v]: [string, any]) => (
              <div key={k} className="card p-3.5 text-center">
                <div className="text-[10px] font-bold text-slate-500 uppercase">{k.replaceAll('_', ' ')}</div>
                <div className="text-2xl font-extrabold text-navy-900 mt-1">{v}</div>
              </div>
            ))}
          </div>
          <div className="card overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px]">
                <tr>
                  <th className="text-left px-5 py-3">Requirement</th>
                  <th className="text-left px-3 py-3">Classification</th>
                  <th className="text-left px-3 py-3 w-36">Extraction Confidence</th>
                  <th className="text-left px-5 py-3">Why Review / Outcome</th>
                </tr>
              </thead>
              <tbody>
                {confData.items.map((it: any) => (
                  <tr key={it.req_key} className="border-t border-slate-100">
                    <td className="px-5 py-3 font-semibold text-navy-900">{it.label}</td>
                    <td className="px-3 py-3"><StatusBadge value={it.status} /> <span className="ml-1 mono text-[10px] text-slate-500">{it.category}</span></td>
                    <td className="px-3 py-3">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-1.5 bg-slate-200 rounded-full overflow-hidden">
                          <div className={`h-full ${it.confidence >= 0.85 ? 'bg-teal-600' : 'bg-amber-500'}`} style={{ width: `${Math.round(it.confidence * 100)}%` }} />
                        </div>
                        <span className="mono text-[10.5px]">{Math.round(it.confidence * 100)}%</span>
                      </div>
                    </td>
                    <td className="px-5 py-3 text-slate-700">{it.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 5: VERIFICATION MEMORY */}
      {tab === 'memory' && (
        <div className="space-y-4">
          <div className="card p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-navy-900">Reusable Verification Memory</h3>
              <p className="text-xs text-slate-500">Validates SHA-256 document hash, freshness (≤30 days), and ACTIVE validity before reusing prior portal checks.</p>
            </div>
            <button onClick={runMemoryVerify} className="btn-teal">
              <DatabaseZap className="w-4 h-4" /> Run Memory-Aware Verify
            </button>
          </div>
          {lastMemRun && (
            <div className="bg-tealx-50 border border-teal-200 rounded-xl p-4 text-xs text-teal-900">
              <strong>Last Run ({lastMemRun.bidder_code}):</strong> Reused <strong>{lastMemRun.reused_count}</strong> verified record(s) from memory; executed <strong>{lastMemRun.fresh_queries}</strong> fresh MOCK API query(ies). Click again to see cache reuse increment!
            </div>
          )}
          <div className="card overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10.5px]">
                <tr>
                  <th className="text-left px-5 py-3">Portal</th>
                  <th className="text-left px-3 py-3">Identifier</th>
                  <th className="text-left px-3 py-3">Bidder</th>
                  <th className="text-left px-3 py-3">Status</th>
                  <th className="text-left px-3 py-3">Doc SHA-256</th>
                  <th className="text-left px-3 py-3">Valid Until</th>
                  <th className="text-left px-5 py-3">Reuses</th>
                </tr>
              </thead>
              <tbody>
                {memoryRows.length === 0 ? (
                  <tr><td colSpan={7} className="text-center py-8 text-slate-400">No cached records yet — click <strong>Run Memory-Aware Verify</strong> above.</td></tr>
                ) : memoryRows.map((m) => (
                  <tr key={m.id} className="border-t border-slate-100">
                    <td className="px-5 py-2.5 font-semibold text-navy-900">{m.portal}</td>
                    <td className="px-3 py-2.5 mono">{m.identifier}</td>
                    <td className="px-3 py-2.5 mono">{m.bidder_code}</td>
                    <td className="px-3 py-2.5"><StatusBadge value={m.verified_status} /></td>
                    <td className="px-3 py-2.5 mono text-[10.5px] text-slate-500">{String(m.document_sha256).slice(0, 14)}…</td>
                    <td className="px-3 py-2.5 mono">{m.valid_until}</td>
                    <td className="px-5 py-2.5 font-bold text-teal-700">{m.reuse_count}×</td>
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

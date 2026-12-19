const state = {
  tenders: [],
  activeTenderId: null,
  bidders: [],
  selectedBidder: null,
  detailTab: 'overview',
};

const PORTAL_ORDER = [
  ['UDYAM', 'U', 'Udyam / MSME Portal'],
  ['GSTN', 'G', 'GSTN Taxpayer & Filing API'],
  ['PAN_MCA21', 'M', 'PAN / MCA21 Corporate Registry'],
  ['EPFO_ESIC', 'E', 'EPFO / ESIC Statutory Portal'],
  ['DIGILOCKER', 'D', 'DigiLocker Certificate Vault'],
  ['DEBARMENT', 'B', 'CPPP / GeM Debarment Watchlist'],
];

function esc(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add('hidden'), 3400);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    let errText = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      if (data.detail) errText = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {}
    throw new Error(errText);
  }
  return res.json();
}

function badgeClassForRisk(risk) {
  if (risk === 'LOW') return 'badge-success';
  if (risk === 'MEDIUM') return 'badge-warn';
  if (risk === 'HIGH' || risk === 'CRITICAL') return 'badge-danger';
  return 'badge-neutral';
}

function badgeClassForRec(rec) {
  if (rec === 'RECOMMEND_QUALIFY') return 'badge-success';
  if (rec === 'CLARIFICATION_REQUIRED') return 'badge-warn';
  if (rec === 'RECOMMEND_DISQUALIFY') return 'badge-danger';
  return 'badge-neutral';
}

function labelForRec(rec) {
  return {
    RECOMMEND_QUALIFY: 'Advise Qualify',
    CLARIFICATION_REQUIRED: 'Clarify',
    RECOMMEND_DISQUALIFY: 'Advise Disqualify',
    PENDING_EVALUATION: 'Pending',
  }[rec] || rec;
}

function badgeClassForDecision(dec) {
  if (dec === 'QUALIFIED') return 'badge-success';
  if (dec === 'CLARIFICATION_SOUGHT') return 'badge-warn';
  if (dec === 'DISQUALIFIED') return 'badge-danger';
  return 'badge-neutral';
}

function scoreColor(score) {
  if (score >= 84) return '#059669';
  if (score >= 65) return '#d97706';
  return '#dc2626';
}

function buildScoreGaugeSvg(score) {
  const val = Math.max(0, Math.min(100, Number(score) || 0));
  const r = 30;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - val / 100);
  const color = scoreColor(val);
  return `
    <svg class="gauge-wrap" viewBox="0 0 76 76">
      <circle cx="38" cy="38" r="${r}" fill="none" stroke="#e2e8f0" stroke-width="8"/>
      <circle cx="38" cy="38" r="${r}" fill="none" stroke="${color}" stroke-width="8"
        stroke-dasharray="${circ}" stroke-dashoffset="${offset}"
        stroke-linecap="round" transform="rotate(-90 38 38)"/>
      <text x="38" y="42" text-anchor="middle" font-size="16" font-weight="800" fill="${color}">${val.toFixed(0)}</text>
    </svg>
  `;
}

async function loadSummary() {
  const s = await api('/api/dashboard/summary');
  document.getElementById('kpiTenders').textContent = s.total_tenders;
  document.getElementById('kpiBidders').textContent = `${s.evaluated_bidders} / ${s.total_bidders} evaluated`;
  document.getElementById('kpiAvgScore').textContent = `${s.avg_compliance_score}`;
  document.getElementById('kpiPortalChecks').textContent = `${s.total_portal_checks} automated checks`;
  document.getElementById('kpiHighRisk').textContent = s.high_risk_bidders;
  const rd = s.risk_distribution || {};
  document.getElementById('kpiRiskDist').textContent = `L:${rd.LOW || 0} · M:${rd.MEDIUM || 0} · H:${rd.HIGH || 0} · C:${rd.CRITICAL || 0}`;
  document.getElementById('kpiHoursSaved').textContent = `${s.hours_saved_estimate}h`;
  document.getElementById('kpiCycleRed').textContent = `~${s.cycle_reduction_pct}% cycle reduction`;
  document.getElementById('kpiPending').textContent = s.pending_signoff;
  document.getElementById('kpiOverrides').textContent = `${s.human_overrides} human override(s)`;
  document.getElementById('kpiChainStatus').textContent = s.audit_chain_valid ? 'Verified' : 'Tampered!';
  document.getElementById('kpiChainStatus').className = `kpi-value ${s.audit_chain_valid ? 'text-success' : 'text-danger'}`;
  document.getElementById('kpiAuditCount').textContent = `${s.audit_events} SHA-256 events`;
  document.getElementById('dbBadge').textContent = `DB: ${s.database_backend}`;
  document.getElementById('chainDot').className = `dot ${s.audit_chain_valid ? 'dot-green' : 'dot-red'}`;
}

async function loadTenders() {
  state.tenders = await api('/api/tenders');
  const optsHtml = state.tenders.map(t =>
    `<option value="${t.id}">${esc(t.gem_bid_number)} — ${esc(t.title.slice(0, 38))}…</option>`
  ).join('');
  ['tenderSelect', 'collusionTenderSelect', 'simTenderSelect'].forEach(id => {
    const sel = document.getElementById(id);
    if (sel) sel.innerHTML = optsHtml;
  });
  if (!state.activeTenderId && state.tenders.length) {
    state.activeTenderId = state.tenders[0].id;
  }
  ['tenderSelect', 'collusionTenderSelect', 'simTenderSelect'].forEach(id => {
    const sel = document.getElementById(id);
    if (sel) sel.value = state.activeTenderId;
  });
  renderTenderMeta();
  await loadBidders(state.activeTenderId);
}

function renderTenderMeta() {
  const t = state.tenders.find(x => x.id === Number(state.activeTenderId));
  const el = document.getElementById('tenderMeta');
  if (!t) { el.innerHTML = ''; return; }
  document.getElementById('exportCsvBtn').href = `/api/tenders/${t.id}/export.csv`;
  el.innerHTML = `
    <span><strong>Ministry:</strong> ${esc(t.ministry)}</span>
    <span><strong>Est. Value:</strong> ₹${t.estimated_value_lakhs}L</span>
    <span><strong>Min MII:</strong> ${t.min_local_content_pct}%</span>
    <span><strong>Min Employees:</strong> ${t.min_employees}</span>
    <span><strong>Deadline:</strong> ${esc(t.submission_deadline)}</span>
  `;
}

function renderComparisonChart() {
  const box = document.getElementById('comparisonChart');
  if (!state.bidders.length) {
    box.innerHTML = '<p class="muted">No bidders to compare.</p>';
    return;
  }
  box.innerHTML = state.bidders.map(b => {
    const score = b.compliance_score ?? 0;
    const color = scoreColor(score);
    return `
      <div class="bar-chart-row">
        <div style="font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${esc(b.company_name)}">${esc(b.company_name)}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${score}%; background:${color};"></div></div>
        <div class="mono" style="font-weight:700; color:${color}; text-align:right;">${score.toFixed(1)}</div>
      </div>
    `;
  }).join('');
}

async function loadBidders(tenderId) {
  state.bidders = await api(`/api/tenders/${tenderId}/bidders`);
  const tbody = document.getElementById('biddersTableBody');
  if (!state.bidders.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">No bidders registered for this tender.</td></tr>`;
    renderComparisonChart();
    return;
  }

  tbody.innerHTML = state.bidders.map(b => {
    const dots = PORTAL_ORDER.map(([key, letter, title]) => {
      const st = b.portal_checks_summary[key] || 'NOT_FOUND';
      return `<span class="pdot-wrap ${st}" title="${title}: ${st}">${letter}</span>`;
    }).join('');
    const selected = state.selectedBidder && state.selectedBidder.id === b.id ? 'selected' : '';
    const decLabel = b.officer_decision === 'PENDING' ? 'Pending' : b.officer_decision.replace('_', ' ');
    return `
      <tr class="${selected}" data-bidder-id="${b.id}">
        <td class="company-cell">
          <strong>${esc(b.company_name)}</strong>
          <span>${esc(b.pan)} · ${esc(b.state)}</span>
        </td>
        <td class="mono">₹${b.bid_amount_lakhs.toFixed(1)}</td>
        <td><div class="portal-dots">${dots}</div></td>
        <td><span class="score-pill" style="color:${scoreColor(b.compliance_score ?? 0)}">${b.compliance_score ?? '—'}</span></td>
        <td><span class="badge ${badgeClassForRisk(b.risk_level)}">${esc(b.risk_level)}</span></td>
        <td><span class="badge ${badgeClassForRec(b.ai_recommendation)}">${esc(labelForRec(b.ai_recommendation))}</span></td>
        <td>
          <span class="badge ${badgeClassForDecision(b.officer_decision)}">${esc(decLabel)}</span>
          ${b.decision_override ? '<span class="badge badge-warn">Override</span>' : ''}
        </td>
      </tr>
    `;
  }).join('');

  tbody.querySelectorAll('tr[data-bidder-id]').forEach(row => {
    row.addEventListener('click', () => selectBidder(Number(row.dataset.bidderId)));
  });

  renderComparisonChart();

  if (!state.selectedBidder && state.bidders.length) {
    await selectBidder(state.bidders[0].id);
  }
}

async function selectBidder(bidderId) {
  state.selectedBidder = await api(`/api/bidders/${bidderId}`);
  document.querySelectorAll('#biddersTableBody tr').forEach(tr => {
    tr.classList.toggle('selected', Number(tr.dataset.bidderId) === bidderId);
  });
  renderBidderDetail();
}

async function runAnimatedPipeline(bidderId, companyName) {
  const modal = document.getElementById('pipelineModal');
  const list = document.getElementById('pipelineSteps');
  document.getElementById('pipelineSubtitle').textContent = `Verifying ${companyName} across 6 statutory portals…`;
  list.innerHTML = PORTAL_ORDER.map(([k, _, label]) =>
    `<div class="pipe-step" id="pipe-${k}"><span>${esc(label)}</span><span class="mono muted">Queued</span></div>`
  ).join('');
  modal.classList.remove('hidden');

  // Fire actual backend verification in parallel with visual progression
  const apiPromise = api(`/api/bidders/${bidderId}/verify`, { method: 'POST' });

  for (const [key] of PORTAL_ORDER) {
    const el = document.getElementById(`pipe-${key}`);
    el.classList.add('running');
    el.lastElementChild.textContent = 'Checking…';
    await new Promise(r => setTimeout(r, 220));
  }

  const updated = await apiPromise;
  const checkMap = Object.fromEntries(updated.portal_checks.map(p => [p.portal_name, p]));
  for (const [key] of PORTAL_ORDER) {
    const pv = checkMap[key];
    const el = document.getElementById(`pipe-${key}`);
    const cls = pv.status === 'VERIFIED' ? 'done-ok' : pv.status === 'WARNING' ? 'done-warn' : 'done-fail';
    el.className = `pipe-step ${cls}`;
    el.lastElementChild.textContent = `${pv.status} (${pv.latency_ms}ms)`;
  }

  await new Promise(r => setTimeout(r, 420));
  modal.classList.add('hidden');
  state.selectedBidder = updated;
  await Promise.all([loadSummary(), loadBidders(state.activeTenderId)]);
  renderBidderDetail();
  showToast(`Verified ${companyName} & recorded 6 portal checks in audit ledger.`);
}

async function openClarificationModal(bidder) {
  const data = await api(`/api/bidders/${bidder.id}/clarification-draft`);
  document.getElementById('clarifyText').value = data.body;
  window.__currentClarifyName = `GeM_Clarification_${bidder.pan}.txt`;
  document.getElementById('clarifyModal').classList.remove('hidden');
}

function renderBidderDetail() {
  const b = state.selectedBidder;
  const panel = document.getElementById('bidderDetailPanel');
  if (!b) return;

  panel.innerHTML = `
    <div class="detail-header">
      <div>
        <h3>${esc(b.company_name)}</h3>
        <div class="detail-meta">PAN: ${esc(b.pan)} · GSTIN: ${esc(b.gstin)}${b.udyam_number ? ' · ' + esc(b.udyam_number) : ''}</div>
        <div class="detail-actions">
          <button class="btn btn-primary btn-sm" id="rerunVerifyBtn">Re-Verify APIs</button>
          <a class="btn btn-light btn-sm" href="/api/bidders/${b.id}/report.pdf" target="_blank">PDF Dossier</a>
          <button class="btn btn-light btn-sm" id="draftClarifyBtn">Draft Clarification</button>
        </div>
      </div>
    </div>
    <div class="subtabs">
      <button class="subtab ${state.detailTab === 'overview' ? 'active' : ''}" data-subtab="overview">Score & Advisory</button>
      <button class="subtab ${state.detailTab === 'portals' ? 'active' : ''}" data-subtab="portals">Portal Checks (${b.portal_checks.length})</button>
      <button class="subtab ${state.detailTab === 'docs' ? 'active' : ''}" data-subtab="docs">AI Doc Parser (${b.documents.length})</button>
      <button class="subtab ${state.detailTab === 'signoff' ? 'active' : ''}" data-subtab="signoff">Officer Sign-Off</button>
    </div>
    <div class="detail-body" id="detailBody"></div>
  `;

  panel.querySelector('#rerunVerifyBtn').addEventListener('click', () => runAnimatedPipeline(b.id, b.company_name));
  panel.querySelector('#draftClarifyBtn').addEventListener('click', () => openClarificationModal(b));

  panel.querySelectorAll('.subtab').forEach(btn => {
    btn.addEventListener('click', () => {
      state.detailTab = btn.dataset.subtab;
      renderBidderDetail();
    });
  });

  const body = panel.querySelector('#detailBody');
  if (state.detailTab === 'overview') renderOverviewTab(body, b);
  if (state.detailTab === 'portals') renderPortalsTab(body, b);
  if (state.detailTab === 'docs') renderDocsTab(body, b);
  if (state.detailTab === 'signoff') renderSignoffTab(body, b);
}

function renderOverviewTab(body, b) {
  const breakdownHtml = Object.entries(b.score_breakdown || {}).map(([_, item]) => `
    <div class="score-row">
      <div>
        <strong>${esc(item.label)}</strong> <span class="muted">(wt ${item.weight}%)</span>
        <div class="progress-bar">
          <div class="progress-fill" style="width:${item.score}%; background:${scoreColor(item.score)}"></div>
        </div>
        <div class="muted" style="margin-top:2px;">${esc(item.note)}</div>
      </div>
      <div style="text-align:right; white-space:nowrap;">
        <strong style="color:${scoreColor(item.score)}">${item.weighted_points} / ${item.weight}</strong>
        <div class="muted">${item.score}%</div>
      </div>
    </div>
  `).join('');

  const incHtml = (b.inconsistencies || []).length
    ? b.inconsistencies.map(i => `
        <div class="flag-item ${esc(i.severity)}">
          <strong>[${esc(i.severity)}] ${esc(i.category)}</strong><br/>
          ${esc(i.message)} ${i.source_document ? `<span class="muted">(${esc(i.source_document)})</span>` : ''}
        </div>`).join('')
    : '<p class="muted">No cross-document or portal inconsistencies detected.</p>';

  const flagsHtml = (b.missing_flags || []).length
    ? b.missing_flags.map(f => `
        <div class="flag-item ${esc(f.severity)}">
          <strong>[${esc(f.severity)}] ${esc(f.item)}</strong>: ${esc(f.message)}
        </div>`).join('')
    : '<p class="muted">Zero missing or warning compliance items.</p>';

  body.innerHTML = `
    <div class="advisory-box ${esc(b.risk_level)}">
      ${buildScoreGaugeSvg(b.compliance_score)}
      <div>
        <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap; margin-bottom:4px;">
          <span class="badge ${badgeClassForRec(b.ai_recommendation)}">${esc(labelForRec(b.ai_recommendation))}</span>
          <span class="badge ${badgeClassForRisk(b.risk_level)}">Risk: ${esc(b.risk_level)}</span>
        </div>
        <p style="margin:0; font-size:12.2px;">${esc(b.ai_summary || '')}</p>
        <div class="muted" style="margin-top:5px;"><em>Advisory only — final authority remains with the Procurement Officer.</em></div>
      </div>
    </div>

    <h4 style="margin:10px 0 8px;">Weighted Compliance Breakdown</h4>
    ${breakdownHtml}

    <h4 style="margin:14px 0 7px;">Cross-Check Inconsistencies (${(b.inconsistencies || []).length})</h4>
    ${incHtml}

    <h4 style="margin:14px 0 7px;">Missing / Flagged Statutory Items (${(b.missing_flags || []).length})</h4>
    ${flagsHtml}
  `;
}

function renderPortalsTab(body, b) {
  body.innerHTML = b.portal_checks.map(p => `
    <div class="portal-card">
      <div class="portal-card-head">
        <div>
          <strong>${esc(p.portal_name)}</strong>
          <span class="muted mono" style="margin-left:6px;">${esc(p.reference_id || '')}</span>
        </div>
        <div style="display:flex; gap:6px; align-items:center;">
          <span class="muted mono">${p.latency_ms}ms</span>
          <span class="badge ${p.status === 'VERIFIED' ? 'badge-success' : p.status === 'WARNING' ? 'badge-warn' : 'badge-danger'}">${esc(p.status)}</span>
        </div>
      </div>
      <p style="margin:5px 0 3px; font-size:12.2px;">${esc(p.summary)}</p>
      <div class="muted mono">SHA-256: ${esc(p.response_hash.slice(0, 26))}…</div>
      <details style="margin-top:5px;">
        <summary style="cursor:pointer; font-size:11.5px; color:#1e3a8a; font-weight:600;">Inspect Mock Portal JSON</summary>
        <pre class="portal-json">${esc(JSON.stringify(p.raw_response, null, 2))}</pre>
      </details>
    </div>
  `).join('');
}

function renderDocsTab(body, b) {
  const docsHtml = b.documents.length
    ? b.documents.map(d => {
        const c = d.extracted_clauses || {};
        return `
          <div class="doc-item">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <strong>${esc(d.filename)}</strong>
              <span class="badge badge-info">${esc(d.extraction_method)}</span>
            </div>
            <div class="muted mono" style="margin-top:2px;">SHA-256: ${esc(d.file_sha256.slice(0, 22))}…</div>
            <div class="clauses-grid">
              <div><strong>MII Local Content:</strong> ${c.mii_local_content_pct ?? '—'}% ${c.mii_supplier_class ? `(${esc(c.mii_supplier_class)})` : ''}</div>
              <div><strong>BOM MII Check:</strong> ${c.bom_verified_local_content_pct ?? '—'}%</div>
              <div><strong>OEM MAF Ref:</strong> ${esc(c.oem_maf_reference || '—')}</div>
              <div><strong>MAF Valid Until:</strong> ${esc(c.oem_maf_valid_until || '—')}</div>
              <div><strong>Turnover Decl:</strong> ${c.declared_turnover_lakhs ? `₹${c.declared_turnover_lakhs}L` : '—'}</div>
              <div><strong>CA/UDIN Cert:</strong> ${c.ca_certified_mii ? 'Yes' : 'No'}</div>
              <div><strong>EMD Exemption:</strong> ${c.claims_emd_exemption ? 'Claimed' : 'No'}</div>
              <div><strong>Non-Debarment:</strong> ${c.non_debarment_declared ? 'Yes' : 'No'}</div>
            </div>
            ${(d.inconsistencies || []).length ? d.inconsistencies.map(i => `
              <div class="flag-item ${esc(i.severity)}" style="margin-top:8px;">
                <strong>[${esc(i.severity)}]</strong> ${esc(i.message)}
              </div>`).join('') : '<div class="muted" style="margin-top:6px;">No inconsistencies detected in this document.</div>'}
          </div>
        `;
      }).join('')
    : '<p class="muted">No documents parsed for this bidder yet.</p>';

  body.innerHTML = `
    <div class="doc-box">
      <h4 style="margin:0 0 6px;">Upload Bid Document (PDF / TXT / Image)</h4>
      <form id="uploadDocForm" style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
        <input type="file" id="docFileInput" required accept=".pdf,.txt,.md,.csv,.png,.jpg,.jpeg" />
        <button type="submit" class="btn btn-primary btn-sm">Upload & Parse</button>
      </form>
      <details style="margin-top:9px;">
        <summary style="cursor:pointer; font-size:12px; color:#1e3a8a; font-weight:600;">Or paste declaration text directly</summary>
        <form id="pasteTextForm" style="margin-top:8px; display:flex; flex-direction:column; gap:8px;">
          <textarea id="pasteTextarea" rows="4" placeholder="Paste Make-in-India declaration, OEM MAF text, turnover statement…"></textarea>
          <button type="submit" class="btn btn-light btn-sm" style="align-self:flex-start;">Parse Text & Cross-Check</button>
        </form>
      </details>
    </div>
    ${docsHtml}
  `;

  body.querySelector('#uploadDocForm').addEventListener('submit', async e => {
    e.preventDefault();
    const file = body.querySelector('#docFileInput').files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    showToast('Parsing document & cross-checking portals…');
    await api(`/api/bidders/${b.id}/documents/upload`, { method: 'POST', body: fd });
    await Promise.all([selectBidder(b.id), loadSummary(), loadBidders(state.activeTenderId)]);
    showToast('Document parsed and compliance score updated.');
  });

  body.querySelector('#pasteTextForm').addEventListener('submit', async e => {
    e.preventDefault();
    const text = body.querySelector('#pasteTextarea').value.trim();
    if (text.length < 20) return showToast('Please paste at least 20 characters.');
    await api(`/api/bidders/${b.id}/documents/parse-text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: 'officer_pasted_declaration.txt', text }),
    });
    await Promise.all([selectBidder(b.id), loadSummary(), loadBidders(state.activeTenderId)]);
    showToast('Text parsed and inconsistencies checked.');
  });
}

function renderSignoffTab(body, b) {
  const currentDec = b.officer_decision !== 'PENDING'
    ? `<div class="advisory-box ${b.decision_override ? 'MEDIUM' : 'LOW'}" style="display:block; margin-bottom:12px;">
         <strong>Recorded Decision: ${esc(b.officer_decision.replace('_', ' '))}</strong>
         ${b.decision_override ? '<span class="badge badge-warn" style="margin-left:6px;">Human Override</span>' : ''}
         <div class="muted" style="margin-top:4px;">Signed by <strong>${esc(b.officer_name)}</strong> (${esc(b.officer_designation)})</div>
         <p style="margin:6px 0 0; font-size:12.5px;">"${esc(b.officer_remarks)}"</p>
       </div>`
    : '';

  body.innerHTML = `
    ${currentDec}
    <div class="override-warn" style="margin-bottom:12px;">
      <strong>Human Decision Authority Notice:</strong> AI recommends <strong>${esc(labelForRec(b.ai_recommendation))}</strong> (score ${b.compliance_score ?? '—'}/100).
      Your final sign-off is permanently recorded in the SHA-256 immutable audit trail. Overriding AI advice is permitted with documented justification.
    </div>
    <form id="signoffForm" class="signoff-form">
      <label>Final Qualification Decision
        <select name="decision" required>
          <option value="QUALIFIED" ${b.ai_recommendation === 'RECOMMEND_QUALIFY' ? 'selected' : ''}>QUALIFIED — Approve for Financial Bid Opening</option>
          <option value="CLARIFICATION_SOUGHT" ${b.ai_recommendation === 'CLARIFICATION_REQUIRED' ? 'selected' : ''}>CLARIFICATION SOUGHT — Request Missing Docs</option>
          <option value="DISQUALIFIED" ${b.ai_recommendation === 'RECOMMEND_DISQUALIFY' ? 'selected' : ''}>DISQUALIFIED — Reject Technical Bid</option>
        </select>
      </label>
      <label>Procurement Officer Name
        <input name="officer_name" required placeholder="e.g., Dr. R. Venkatesh" value="${esc(b.officer_name || '')}" />
      </label>
      <label>Designation / Role
        <input name="officer_designation" required placeholder="e.g., Deputy Director (Procurement)" value="${esc(b.officer_designation || '')}" />
      </label>
      <label>Official Remarks & Justification (min 5 chars)
        <textarea name="remarks" rows="3" required placeholder="Document basis for qualification, clarification, or override…">${esc(b.officer_remarks || '')}</textarea>
      </label>
      <button type="submit" class="btn btn-primary">Sign & Record in Immutable Audit Trail</button>
    </form>
  `;

  body.querySelector('#signoffForm').addEventListener('submit', async e => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    state.selectedBidder = await api(`/api/bidders/${b.id}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    await Promise.all([loadSummary(), loadBidders(state.activeTenderId)]);
    renderBidderDetail();
    showToast('Final officer sign-off recorded in immutable audit chain.');
  });
}

// VIEW 2: Collusion Graph
async function loadCollusion(tenderId) {
  const data = await api(`/api/tenders/${tenderId}/collusion`);
  const badge = document.getElementById('collusionRiskBadge');
  badge.textContent = `COLLUSION RISK: ${data.overall_collusion_risk}`;
  badge.className = `badge ${data.overall_collusion_risk === 'HIGH' ? 'badge-danger' : data.overall_collusion_risk === 'MEDIUM' ? 'badge-warn' : 'badge-success'}`;

  const sigList = document.getElementById('collusionSignalsList');
  sigList.innerHTML = data.signals.length
    ? data.signals.map(s => `
        <div class="flag-item ${esc(s.severity)}">
          <strong>[${esc(s.severity)}] ${esc(s.type.replaceAll('_', ' '))}</strong><br/>
          ${esc(s.message)}
        </div>`).join('')
    : '<p class="muted">No collusion, price-clustering, or shared-entity anomalies detected for this tender.</p>';

  renderEntityGraph(data.graph);
}

function renderEntityGraph(graph) {
  const wrap = document.getElementById('collusionGraphWrap');
  const nodes = graph.nodes || [];
  const edges = graph.edges || [];
  if (!nodes.length) {
    wrap.innerHTML = '<p class="muted">No graph data.</p>';
    return;
  }

  const W = 680, H = 420;
  const cx = W / 2, cy = H / 2;
  const bidders = nodes.filter(n => n.type === 'BIDDER');
  const others = nodes.filter(n => n.type !== 'BIDDER');
  const pos = {};

  bidders.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / Math.max(1, bidders.length) - Math.PI / 2;
    pos[n.id] = { x: cx + Math.cos(angle) * 95, y: cy + Math.sin(angle) * 85 };
  });
  others.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / Math.max(1, others.length);
    pos[n.id] = { x: cx + Math.cos(angle) * 245, y: cy + Math.sin(angle) * 165 };
  });

  const colorMap = { BIDDER: '#1e3a8a', DIRECTOR: '#0284c7', OEM: '#7c3aed', WATCHLIST: '#dc2626' };

  const edgeSvg = edges.map(e => {
    const p1 = pos[e.source], p2 = pos[e.target];
    if (!p1 || !p2) return '';
    const isCrit = e.risk === 'CRITICAL';
    return `<line x1="${p1.x}" y1="${p1.y}" x2="${p2.x}" y2="${p2.y}"
      stroke="${isCrit ? '#dc2626' : '#94a3b8'}" stroke-width="${isCrit ? 2.5 : 1.4}"
      ${isCrit ? 'stroke-dasharray="5,3"' : ''} />`;
  }).join('');

  const nodeSvg = nodes.map(n => {
    const p = pos[n.id];
    const fill = n.risk === 'CRITICAL' ? '#dc2626' : (colorMap[n.type] || '#475569');
    const r = n.type === 'BIDDER' ? 18 : 13;
    const shortLabel = n.label.length > 22 ? n.label.slice(0, 20) + '…' : n.label;
    return `
      <g>
        <circle cx="${p.x}" cy="${p.y}" r="${r}" fill="${fill}" stroke="#fff" stroke-width="2.5"/>
        <text x="${p.x}" y="${p.y + r + 13}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#1e293b">${esc(shortLabel)}</text>
      </g>
    `;
  }).join('');

  wrap.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="max-width:680px;">${edgeSvg}${nodeSvg}</svg>`;
}

// VIEW 3: Policy Simulator
async function runPolicySim() {
  const tid = Number(document.getElementById('simTenderSelect').value || state.activeTenderId);
  const mii = Number(document.getElementById('simMiiSlider').value);
  const emp = Number(document.getElementById('simEmpSlider').value);
  document.getElementById('simMiiVal').textContent = `${mii}%`;
  document.getElementById('simEmpVal').textContent = `${emp}`;

  const data = await api(`/api/tenders/${tid}/simulate-policy`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ min_local_content_pct: mii, min_employees: emp }),
  });

  const tbody = document.getElementById('simTableBody');
  tbody.innerHTML = data.results.map(r => {
    const deltaCls = r.delta > 0 ? 'text-success' : r.delta < 0 ? 'text-danger' : 'muted';
    const deltaStr = r.delta > 0 ? `+${r.delta}` : `${r.delta}`;
    return `
      <tr style="${r.changed ? 'background:#fffbeb;' : ''}">
        <td><strong>${esc(r.company_name)}</strong></td>
        <td class="mono">${r.current_score}</td>
        <td class="mono" style="font-weight:800; color:${scoreColor(r.simulated_score)}">${r.simulated_score}</td>
        <td class="mono ${deltaCls}" style="font-weight:700;">${deltaStr}</td>
        <td><span class="badge ${badgeClassForRisk(r.current_risk)}">${esc(r.current_risk)}</span></td>
        <td><span class="badge ${badgeClassForRisk(r.simulated_risk)}">${esc(r.simulated_risk)}</span></td>
        <td><span class="badge ${badgeClassForRec(r.simulated_recommendation)}">${esc(labelForRec(r.simulated_recommendation))}</span></td>
      </tr>
    `;
  }).join('');
}

// VIEW 4: Audit Logs
async function loadAuditLogs() {
  const actor = document.getElementById('auditActorFilter').value;
  const url = actor ? `/api/audit-logs?actor_type=${encodeURIComponent(actor)}` : '/api/audit-logs';
  const logs = await api(url);
  document.getElementById('auditTableBody').innerHTML = logs.map(ev => {
    const dt = new Date(ev.created_at).toISOString().replace('T', ' ').slice(0, 19);
    const detailsSummary = Object.entries(ev.details || {})
      .slice(0, 3)
      .map(([k, v]) => `<strong>${esc(k)}:</strong> ${esc(v)}`)
      .join(' · ');
    const badgeCls = ev.actor_type === 'HUMAN_OFFICER' ? 'badge-info'
      : ev.actor_type === 'AI_PARSER' ? 'badge-warn' : 'badge-neutral';
    return `
      <tr>
        <td class="mono">#${ev.sequence_no}</td>
        <td class="mono">${dt}</td>
        <td><span class="badge ${badgeCls}">${esc(ev.actor_type)}</span><br/><span class="muted">${esc(ev.actor_name)}</span></td>
        <td class="mono">${esc(ev.action)}</td>
        <td><span class="badge ${ev.outcome.includes('FAIL') || ev.outcome.includes('DISQUAL') ? 'badge-danger' : ev.outcome.includes('WARN') || ev.outcome.includes('CLARIF') || ev.outcome.includes('FLAG') ? 'badge-warn' : 'badge-success'}">${esc(ev.outcome)}</span></td>
        <td style="font-size:11.5px; max-width:280px;">${detailsSummary}</td>
        <td class="mono" title="Prev: ${ev.prev_hash}\nHash: ${ev.event_hash}">
          <span class="muted">${esc(ev.prev_hash.slice(0, 8))}</span> → <strong>${esc(ev.event_hash.slice(0, 10))}</strong>
        </td>
      </tr>
    `;
  }).join('');
}

async function runVerifyChain(showBanner = true) {
  const res = await api('/api/audit-logs/verify');
  const banner = document.getElementById('auditVerifyBanner');
  if (showBanner && banner) {
    banner.className = `banner ${res.valid ? 'banner-success' : 'banner-danger'}`;
    banner.textContent = `${res.message} Latest hash: ${res.latest_hash.slice(0, 22)}…`;
    banner.classList.remove('hidden');
  }
  await loadSummary();
  showToast(res.valid ? 'Live SHA-256 audit chain verified intact!' : 'ALERT: Tampering detected!');
}

async function runTamperDemo() {
  const res = await api('/api/audit-logs/simulate-tamper-check', { method: 'POST' });
  const banner = document.getElementById('auditVerifyBanner');
  banner.className = 'banner banner-danger';
  banner.innerHTML = `<strong>SIMULATED TAMPER CHECK (Read-Only Dry Run):</strong> ${esc(res.message)}<br/>` +
    `<span class="mono">Stored Hash: ${esc(res.stored_hash.slice(0, 20))}… ≠ Recomputed Hash: ${esc(res.recomputed_hash.slice(0, 20))}…</span>`;
  banner.classList.remove('hidden');
  showToast('Tamper simulation proved instant SHA-256 detection!');
}

async function loadSampleDocs() {
  const data = await api('/api/sample-docs');
  const descriptions = {
    'bharatedge_mii_maf.pdf': 'Compliant Class-I Local Supplier (68.5% MII, CA/UDIN certified, valid OEM MAF).',
    'vanguard_bid_declaration.pdf': 'Borderline bid (52% MII, MSME EMD exemption claim, valid MAF).',
    'novagrid_contradiction.pdf': 'Contradictions: claims 64% MII vs 34.5% BOM, expired MAF, inflated turnover.',
    'zenith_affidavit.pdf': 'False non-debarment affidavit from a blacklisted vendor.',
    'shakti_medtech_declaration.pdf': 'Strong MoHFW medical equipment dossier (74.2% MII, CA verified).',
  };
  document.getElementById('sampleDocsGrid').innerHTML = data.files.map(f => `
    <div class="sample-doc-card">
      <div>
        <strong class="mono">${esc(f)}</strong>
        <p class="muted" style="margin-top:6px;">${esc(descriptions[f] || 'Sample GeM bid PDF for parser testing.')}</p>
      </div>
      <a class="btn btn-light btn-sm" href="/api/sample-docs/${encodeURIComponent(f)}" download>Download PDF</a>
    </div>
  `).join('');
}

// Event Bindings
document.querySelectorAll('.nav-tab').forEach(btn => {
  btn.addEventListener('click', async () => {
    document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`view-${btn.dataset.view}`).classList.add('active');
    if (btn.dataset.view === 'collusion') await loadCollusion(document.getElementById('collusionTenderSelect').value || state.activeTenderId);
    if (btn.dataset.view === 'simulator') await runPolicySim();
    if (btn.dataset.view === 'audit') await loadAuditLogs();
    if (btn.dataset.view === 'docs') await loadSampleDocs();
  });
});

document.getElementById('tenderSelect').addEventListener('change', async e => {
  state.activeTenderId = Number(e.target.value);
  state.selectedBidder = null;
  renderTenderMeta();
  await loadBidders(state.activeTenderId);
});

document.getElementById('collusionTenderSelect').addEventListener('change', e => loadCollusion(e.target.value));
document.getElementById('simTenderSelect').addEventListener('change', runPolicySim);
document.getElementById('simMiiSlider').addEventListener('input', runPolicySim);
document.getElementById('simEmpSlider').addEventListener('input', runPolicySim);

document.getElementById('auditActorFilter').addEventListener('change', loadAuditLogs);
document.getElementById('verifyAuditBtn').addEventListener('click', () => runVerifyChain(true));
document.getElementById('verifyChainTopBtn').addEventListener('click', () => runVerifyChain(true));
document.getElementById('simulateTamperBtn').addEventListener('click', runTamperDemo);

// Clarification Modal
const cModal = document.getElementById('clarifyModal');
document.getElementById('closeClarifyBtn').addEventListener('click', () => cModal.classList.add('hidden'));
document.getElementById('copyClarifyBtn').addEventListener('click', () => {
  navigator.clipboard.writeText(document.getElementById('clarifyText').value);
  showToast('Clarification notice copied to clipboard.');
});
document.getElementById('downloadClarifyBtn').addEventListener('click', () => {
  const blob = new Blob([document.getElementById('clarifyText').value], { type: 'text/plain' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = window.__currentClarifyName || 'GeM_Clarification.txt';
  a.click();
});

// Add Bidder Modal
const modal = document.getElementById('addBidderModal');
document.getElementById('openAddBidderBtn').addEventListener('click', () => modal.classList.remove('hidden'));
document.getElementById('closeAddBidderBtn').addEventListener('click', () => modal.classList.add('hidden'));
document.getElementById('cancelAddBidderBtn').addEventListener('click', () => modal.classList.add('hidden'));

document.getElementById('addBidderForm').addEventListener('submit', async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = {
    company_name: fd.get('company_name'),
    pan: fd.get('pan'),
    gstin: fd.get('gstin'),
    udyam_number: fd.get('udyam_number') || null,
    cin: fd.get('cin') || null,
    oem_name: fd.get('oem_name') || null,
    bid_amount_lakhs: Number(fd.get('bid_amount_lakhs')),
    claimed_mii_pct: Number(fd.get('claimed_mii_pct')),
    state: fd.get('state'),
    claimed_msme_exemption: fd.get('claimed_msme_exemption') === 'on',
  };
  const created = await api(`/api/tenders/${state.activeTenderId}/bidders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  modal.classList.add('hidden');
  e.target.reset();
  state.selectedBidder = created;
  await Promise.all([loadSummary(), loadBidders(state.activeTenderId)]);
  renderBidderDetail();
  showToast(`Registered & verified ${created.company_name}.`);
});

// Init
(async () => {
  try {
    await loadSummary();
    await loadTenders();
  } catch (err) {
    showToast(`Startup error: ${err.message}`);
  }
})();

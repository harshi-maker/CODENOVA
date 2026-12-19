import React from 'react'

const SECTIONS = [
  {
    title: '1. Why Manual Procurement Verification Is Inefficient',
    body: 'GeM procurement officers manually cross-check dozens of PDFs and scanned certificates across separate portals (GSTN, Udyam, PAN/MCA21, EPFO, ESIC, DigiLocker, Debarment lists). This creates multi-day evaluation bottlenecks, repetitive data entry, and risks of overlooking subtle name mismatches or expired authorizations.',
  },
  {
    title: '2. Document Extraction vs. Document Verification',
    body: 'Extraction reads unstructured PDF/PNG/JPG files using PyMuPDF (native text) or Tesseract OCR (scanned images) to surface claims with page numbers, snippets, and confidence scores. Verification independently cross-checks those extracted identifiers against authoritative government registry APIs (MOCK in this prototype) to confirm whether a claim is actually active and consistent.',
  },
  {
    title: '3. How Each Government Connector Works',
    body: 'BidVerify exposes 7 separate REST endpoints (/api/mock-portals/gstn, udyam, pan-mca21, epfo, esic, digilocker, debarment). Each returns structured JSON with status, registered company name, source label (MOCK), timestamp, and reason—supporting matching, mismatched, expired, not-found, and simulated HTTP 503 outage states.',
  },
  {
    title: '4. How Compliance Scores Are Calculated',
    body: 'Compliance Score = (Passed applicable weights / Total applicable weights) × 100 using illustrative prototype weights (GST 15, PAN/MCA21 15, Udyam 10, EPFO 5, ESIC 5, Local Content 20, OEM Auth 15, DigiLocker 5, Debarment 10 = 100). A requirement is excluded from the denominator only after explicit officer confirmation. A high numeric score never overrides a failed mandatory check.',
  },
  {
    title: '5. How Inconsistencies & Missing Documents Are Detected',
    body: 'BidVerify normalizes harmless formatting differences (e.g., Pvt. Ltd. vs Private Limited) while flagging meaningful discrepancies such as Gamma Supply vs Gamma Trading on GSTN, insufficient Make-in-India local content (Beta: 35% vs 50%), missing OEM authorization, expired dates, or portal outages. Inconsistencies are never automatically labeled as fraud.',
  },
  {
    title: '6. Why AI Assists Rather Than Replaces the Procurement Officer',
    body: 'Public procurement carries legal, financial, and constitutional accountability. BidVerify automates evidence gathering, cross-checking, and report drafting while reserving qualification, disqualification, clarification, applicability confirmation, and overrides exclusively for the human Procurement Officer with recorded identity and justification.',
  },
  {
    title: '7. How Audit Integrity Is Verified',
    body: 'Every upload, extraction, portal check, evaluation, correction, and sign-off is canonically serialized and linked via SHA-256 hash chaining (prev_hash → event_hash). The Audit Ledger page verifies the entire chain and includes a safe isolated-copy tamper demonstration showing instant mismatch detection without altering live data.',
  },
  {
    title: '8. Prototype Limitations & Production Deployment Requirements',
    body: 'All portal connectors use fictional MOCK DEMO-* records; production requires authorized API Gateway access (API Setu, GSTN GSP, DigiLocker requester credentials, MCA21/EPFO/ESIC feeds), PostgreSQL with REVOKE UPDATE/DELETE permissions, WORM object storage, external hash anchoring, SSO/RBAC, malware scanning on uploads, and Tesseract OCR / enterprise Document AI.',
  },
]

export const JuryPage: React.FC = () => {
  return (
    <div className="space-y-4">
      <div className="bg-navy-900 text-white rounded-xl p-6 shadow-sm">
        <h2 className="text-xl font-extrabold">BidVerify – Jury Walkthrough & Architecture Guide</h2>
        <p className="text-sm text-slate-300 mt-1">
          Transparent overview of how BidVerify automates GeM statutory scrutiny while preserving full human accountability.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {SECTIONS.map((s) => (
          <div key={s.title} className="bg-white border border-slate-200 rounded-xl shadow-sm p-5">
            <h3 className="text-sm font-bold text-navy-900 mb-2">{s.title}</h3>
            <p className="text-xs text-slate-700 leading-relaxed">{s.body}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

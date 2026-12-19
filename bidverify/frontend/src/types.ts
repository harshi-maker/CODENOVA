export interface TenderRequirement {
  id: number
  tender_id: number
  req_key: string
  label: string
  mandatory_status: 'MANDATORY' | 'CONDITIONAL' | 'NOT_APPLICABLE'
  threshold_value: string | null
  weight: number
  original_clause: string
  page_number: number
  officer_confirmed: boolean
  applicability_note: string | null
}

export interface Tender {
  id: number
  tender_code: string
  title: string
  department: string
  category: string
  min_local_content_pct: number
  source_filename: string | null
  source_sha256: string | null
  confirmed: boolean
  created_at: string
  requirements: TenderRequirement[]
}

export interface Bidder {
  id: number
  bidder_code: string
  tender_id: number
  legal_name: string
  contact_email: string | null
  bid_amount_lakhs: number
  state: string
  compliance_score: number | null
  risk_level: 'LOW' | 'HIGH' | 'REVIEW'
  passed_count: number
  failed_count: number
  missing_count: number
  review_count: number
  na_count: number
  ai_recommendation: string | null
  human_decision_status: string
  last_evaluated_at: string | null
}

export interface ExtractedField {
  id: number
  bidder_id: number
  document_id: number
  field_key: string
  field_value: string | null
  confidence: number
  source_filename: string
  page_number: number
  snippet: string | null
  officer_corrected_value: string | null
  needs_review: boolean
}

export interface BidderDocument {
  id: number
  bidder_id: number
  filename: string
  file_ext: string
  file_size_bytes: number
  sha256_hash: string
  extraction_method: string
  page_count: number
  warnings: string[]
  uploaded_at: string
  fields: ExtractedField[]
}

export interface VerificationResult {
  id: number
  bidder_id: number
  tender_id: number
  req_key: string
  label: string
  weight: number
  mandatory_status: string
  expected_value: string | null
  actual_value: string | null
  status: 'PASS' | 'FAIL' | 'MISSING' | 'REVIEW' | 'NOT_APPLICABLE'
  evidence_source: string
  explanation: string
  doc_snippet: string | null
  doc_filename: string | null
  doc_page: number | null
  tender_clause: string | null
  portal_response: Record<string, unknown>
  checked_at: string
}

export interface OfficerDecision {
  id: number
  bidder_id: number
  tender_id: number
  decision_type: string
  target_req_key: string | null
  officer_name: string
  officer_role: string
  justification: string
  score_at_decision: number | null
  risk_at_decision: string | null
  created_at: string
}

export interface EvaluationSnapshot {
  id: number
  compliance_score: number
  risk_level: string
  passed_count: number
  failed_count: number
  missing_count: number
  review_count: number
  na_count: number
  trigger: string
  evaluated_at: string
}

export interface BidderDetail {
  bidder: Bidder
  tender: Tender
  documents: BidderDocument[]
  verifications: VerificationResult[]
  decisions: OfficerDecision[]
  evaluations: EvaluationSnapshot[]
}

export interface AuditEvent {
  id: number
  sequence_no: number
  timestamp: string
  actor: string
  bidder_id: number | null
  tender_id: number | null
  event_type: string
  input_data: Record<string, unknown>
  result_data: Record<string, unknown>
  prev_hash: string
  event_hash: string
}

export interface DashboardSummary {
  total_tenders: number
  total_bidders: number
  avg_score: number
  low_risk: number
  high_risk: number
  review_risk: number
  pending_signoff: number
  audit_events: number
  audit_valid: boolean
  tesseract_ocr_available: boolean
  database_backend: string
}

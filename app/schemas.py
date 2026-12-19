from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PortalCheckOut(BaseModel):
    id: int
    portal_name: str
    reference_id: Optional[str] = None
    status: str
    score: float
    summary: str
    raw_response: Dict[str, Any]
    response_hash: str
    latency_ms: int
    checked_at: datetime

    model_config = {"from_attributes": True}


class BidDocumentOut(BaseModel):
    id: int
    filename: str
    doc_type: str
    extraction_method: str
    file_sha256: str
    raw_text_preview: Optional[str] = None
    extracted_clauses: Dict[str, Any]
    inconsistencies: List[Dict[str, Any]]
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class BidderSummaryOut(BaseModel):
    id: int
    tender_id: int
    company_name: str
    pan: str
    gstin: str
    udyam_number: Optional[str] = None
    cin: Optional[str] = None
    oem_name: Optional[str] = None
    bid_amount_lakhs: float
    claimed_mii_pct: float
    claimed_msme_exemption: bool
    state: str
    compliance_score: Optional[float] = None
    risk_level: str
    ai_recommendation: str
    officer_decision: str
    officer_name: Optional[str] = None
    decision_override: bool
    decided_at: Optional[datetime] = None
    missing_flags_count: int = 0
    inconsistencies_count: int = 0
    portal_checks_summary: Dict[str, str] = {}

    model_config = {"from_attributes": True}


class BidderDetailOut(BaseModel):
    id: int
    tender_id: int
    company_name: str
    pan: str
    gstin: str
    udyam_number: Optional[str] = None
    cin: Optional[str] = None
    epfo_code: Optional[str] = None
    esic_code: Optional[str] = None
    oem_name: Optional[str] = None
    bid_amount_lakhs: float
    claimed_mii_pct: float
    claimed_msme_exemption: bool
    state: str
    compliance_score: Optional[float] = None
    risk_level: str
    ai_recommendation: str
    ai_summary: Optional[str] = None
    missing_flags: List[Dict[str, Any]] = []
    inconsistencies: List[Dict[str, Any]] = []
    score_breakdown: Dict[str, Any] = {}
    last_evaluated_at: Optional[datetime] = None
    officer_decision: str
    officer_name: Optional[str] = None
    officer_designation: Optional[str] = None
    officer_remarks: Optional[str] = None
    decision_override: bool
    decided_at: Optional[datetime] = None
    portal_checks: List[PortalCheckOut] = []
    documents: List[BidDocumentOut] = []

    model_config = {"from_attributes": True}


class TenderOut(BaseModel):
    id: int
    gem_bid_number: str
    title: str
    ministry: str
    category: str
    estimated_value_lakhs: float
    min_local_content_pct: float
    requires_msme_exemption_check: bool
    requires_oem_auth: bool
    min_employees: int
    min_turnover_lakhs: float
    submission_deadline: str
    status: str
    bidder_count: int = 0
    evaluated_count: int = 0
    decided_count: int = 0

    model_config = {"from_attributes": True}


class OfficerDecisionIn(BaseModel):
    decision: str = Field(..., pattern="^(QUALIFIED|DISQUALIFIED|CLARIFICATION_SOUGHT)$")
    officer_name: str = Field(..., min_length=2, max_length=120)
    officer_designation: str = Field(..., min_length=2, max_length=120)
    remarks: str = Field(..., min_length=5, max_length=2000)


class BidderCreateIn(BaseModel):
    company_name: str
    pan: str
    gstin: str
    udyam_number: Optional[str] = None
    cin: Optional[str] = None
    epfo_code: Optional[str] = None
    esic_code: Optional[str] = None
    oem_name: Optional[str] = None
    bid_amount_lakhs: float = Field(..., gt=0)
    claimed_mii_pct: float = Field(default=50.0, ge=0, le=100)
    claimed_msme_exemption: bool = False
    state: str = "Karnataka"


class ParseTextIn(BaseModel):
    filename: str = "pasted_bid_declaration.txt"
    doc_type: str = "AUTO_DETECTED"
    text: str = Field(..., min_length=20)


class AuditLogOut(BaseModel):
    id: int
    sequence_no: int
    tender_id: Optional[int] = None
    bidder_id: Optional[int] = None
    actor_type: str
    actor_name: str
    action: str
    outcome: str
    details: Dict[str, Any]
    prev_hash: str
    event_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditVerifyOut(BaseModel):
    valid: bool
    total_events: int
    checked_events: int
    broken_at_sequence: Optional[int] = None
    latest_hash: Optional[str] = None
    message: str

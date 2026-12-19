from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RequirementUpdateIn(BaseModel):
    mandatory_status: Optional[str] = Field(default=None, pattern="^(MANDATORY|CONDITIONAL|NOT_APPLICABLE)$")
    threshold_value: Optional[str] = None
    weight: Optional[float] = Field(default=None, ge=0, le=100)
    officer_confirmed: Optional[bool] = None
    applicability_note: Optional[str] = None
    officer_name: str = "Procurement Officer"


class RequirementOut(BaseModel):
    id: int
    tender_id: int
    req_key: str
    label: str
    mandatory_status: str
    threshold_value: Optional[str] = None
    weight: float
    original_clause: str
    page_number: int
    officer_confirmed: bool
    applicability_note: Optional[str] = None

    model_config = {"from_attributes": True}


class TenderOut(BaseModel):
    id: int
    tender_code: str
    title: str
    department: str
    category: str
    min_local_content_pct: float
    source_filename: Optional[str] = None
    source_sha256: Optional[str] = None
    confirmed: bool
    created_at: datetime
    requirements: List[RequirementOut] = []

    model_config = {"from_attributes": True}


class BidderCreateIn(BaseModel):
    bidder_code: str = Field(..., min_length=2, max_length=32)
    tender_id: int
    legal_name: str = Field(..., min_length=2, max_length=255)
    contact_email: Optional[str] = None
    bid_amount_lakhs: float = Field(default=100.0, gt=0)
    state: str = "Karnataka"


class ExtractedFieldOut(BaseModel):
    id: int
    bidder_id: int
    document_id: int
    field_key: str
    field_value: Optional[str] = None
    confidence: float
    source_filename: str
    page_number: int
    snippet: Optional[str] = None
    officer_corrected_value: Optional[str] = None
    needs_review: bool

    model_config = {"from_attributes": True}


class FieldCorrectionIn(BaseModel):
    corrected_value: str
    officer_name: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)


class DocumentOut(BaseModel):
    id: int
    bidder_id: int
    filename: str
    file_ext: str
    file_size_bytes: int
    sha256_hash: str
    extraction_method: str
    page_count: int
    warnings: List[str] = []
    uploaded_at: datetime
    fields: List[ExtractedFieldOut] = []

    model_config = {"from_attributes": True}


class VerificationResultOut(BaseModel):
    id: int
    bidder_id: int
    tender_id: int
    req_key: str
    label: str
    weight: float
    mandatory_status: str
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    status: str
    evidence_source: str
    explanation: str
    doc_snippet: Optional[str] = None
    doc_filename: Optional[str] = None
    doc_page: Optional[int] = None
    tender_clause: Optional[str] = None
    portal_response: Dict[str, Any] = {}
    checked_at: datetime

    model_config = {"from_attributes": True}


class OfficerDecisionIn(BaseModel):
    decision_type: str = Field(..., pattern="^(QUALIFY|DISQUALIFY|REQUEST_CLARIFICATION|OVERRIDE|APPLICABILITY_UPDATE)$")
    officer_name: str = Field(..., min_length=2, max_length=160)
    officer_role: str = Field(default="Procurement Officer", min_length=2, max_length=160)
    justification: str = Field(..., min_length=5, max_length=3000)
    target_req_key: Optional[str] = None


class OfficerDecisionOut(BaseModel):
    id: int
    bidder_id: int
    tender_id: int
    decision_type: str
    target_req_key: Optional[str] = None
    officer_name: str
    officer_role: str
    justification: str
    score_at_decision: Optional[float] = None
    risk_at_decision: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class EvaluationSnapshotOut(BaseModel):
    id: int
    compliance_score: float
    risk_level: str
    passed_count: int
    failed_count: int
    missing_count: int
    review_count: int
    na_count: int
    trigger: str
    evaluated_at: datetime

    model_config = {"from_attributes": True}


class BidderOut(BaseModel):
    id: int
    bidder_code: str
    tender_id: int
    legal_name: str
    contact_email: Optional[str] = None
    bid_amount_lakhs: float
    state: str
    compliance_score: Optional[float] = None
    risk_level: str
    passed_count: int
    failed_count: int
    missing_count: int
    review_count: int
    na_count: int
    ai_recommendation: Optional[str] = None
    human_decision_status: str
    last_evaluated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditEventOut(BaseModel):
    id: int
    sequence_no: int
    timestamp: datetime
    actor: str
    bidder_id: Optional[int] = None
    tender_id: Optional[int] = None
    event_type: str
    input_data: Dict[str, Any]
    result_data: Dict[str, Any]
    prev_hash: str
    event_hash: str

    model_config = {"from_attributes": True}

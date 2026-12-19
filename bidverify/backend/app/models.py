from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(Integer, primary_key=True, index=True)
    tender_code = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    department = Column(String(200), nullable=False)
    category = Column(String(120), nullable=False, default="IT & Electronics")
    min_local_content_pct = Column(Float, default=50.0, nullable=False)
    source_filename = Column(String(255), nullable=True)
    source_sha256 = Column(String(64), nullable=True)
    raw_text_preview = Column(Text, nullable=True)
    confirmed = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    requirements = relationship("TenderRequirement", back_populates="tender", cascade="all, delete-orphan")
    bidders = relationship("Bidder", back_populates="tender", cascade="all, delete-orphan")


class TenderRequirement(Base):
    __tablename__ = "tender_requirements"

    id = Column(Integer, primary_key=True, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    req_key = Column(String(48), nullable=False)  # GST, PAN_MCA21, UDYAM, EPFO, ESIC, LOCAL_CONTENT, OEM_AUTH, DIGILOCKER, DEBARMENT
    label = Column(String(160), nullable=False)
    mandatory_status = Column(String(24), default="MANDATORY", nullable=False)  # MANDATORY, CONDITIONAL, NOT_APPLICABLE
    threshold_value = Column(String(80), nullable=True)  # e.g., "50%", "Active", "Not Debarred"
    weight = Column(Float, nullable=False)
    original_clause = Column(Text, nullable=False)
    page_number = Column(Integer, default=1, nullable=False)
    officer_confirmed = Column(Boolean, default=False, nullable=False)
    applicability_note = Column(Text, nullable=True)

    tender = relationship("Tender", back_populates="requirements")


class Bidder(Base):
    __tablename__ = "bidders"

    id = Column(Integer, primary_key=True, index=True)
    bidder_code = Column(String(32), unique=True, index=True, nullable=False)  # B-001, B-002, B-003
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    legal_name = Column(String(255), nullable=False)
    contact_email = Column(String(160), nullable=True)
    bid_amount_lakhs = Column(Float, default=0.0, nullable=False)
    state = Column(String(80), default="Karnataka", nullable=False)

    # Latest computed evaluation snapshot
    compliance_score = Column(Float, nullable=True)
    risk_level = Column(String(24), default="REVIEW", nullable=False)  # LOW, HIGH, REVIEW
    passed_count = Column(Integer, default=0, nullable=False)
    failed_count = Column(Integer, default=0, nullable=False)
    missing_count = Column(Integer, default=0, nullable=False)
    review_count = Column(Integer, default=0, nullable=False)
    na_count = Column(Integer, default=0, nullable=False)
    ai_recommendation = Column(Text, nullable=True)
    last_evaluated_at = Column(DateTime(timezone=True), nullable=True)

    # Latest human officer decision status
    human_decision_status = Column(String(40), default="PENDING_SIGN_OFF", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    tender = relationship("Tender", back_populates="bidders")
    documents = relationship("BidderDocument", back_populates="bidder", cascade="all, delete-orphan")
    extracted_fields = relationship("ExtractedField", back_populates="bidder", cascade="all, delete-orphan")
    verifications = relationship("VerificationResult", back_populates="bidder", cascade="all, delete-orphan")
    decisions = relationship("OfficerDecision", back_populates="bidder", cascade="all, delete-orphan")
    evaluations = relationship("EvaluationSnapshot", back_populates="bidder", cascade="all, delete-orphan")


class BidderDocument(Base):
    __tablename__ = "bidder_documents"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_ext = Column(String(16), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    extraction_method = Column(String(48), nullable=False)  # PYMUPDF_TEXT, TESSERACT_OCR, OCR_UNAVAILABLE, OCR_FALLBACK_DEMO
    page_count = Column(Integer, default=1, nullable=False)
    extracted_text = Column(Text, nullable=True)
    warnings = Column(JSON, default=list, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="documents")
    fields = relationship("ExtractedField", back_populates="document", cascade="all, delete-orphan")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("bidder_documents.id"), nullable=False, index=True)
    field_key = Column(String(64), nullable=False, index=True)
    field_value = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0, nullable=False)
    source_filename = Column(String(255), nullable=False)
    page_number = Column(Integer, default=1, nullable=False)
    snippet = Column(Text, nullable=True)
    officer_corrected_value = Column(Text, nullable=True)
    needs_review = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="extracted_fields")
    document = relationship("BidderDocument", back_populates="fields")


class PortalRegistryRecord(Base):
    """Seeded fictional mock government portal registry records (clearly labeled MOCK)."""
    __tablename__ = "portal_registry_records"

    id = Column(Integer, primary_key=True, index=True)
    portal = Column(String(32), nullable=False, index=True)  # GSTN, UDYAM, PAN_MCA21, EPFO, ESIC, DIGILOCKER, DEBARMENT
    identifier = Column(String(80), nullable=False, index=True)
    bidder_code = Column(String(32), nullable=True, index=True)
    status = Column(String(32), nullable=False)  # ACTIVE, EXPIRED, MISMATCH, DEBARRED, OUTAGE
    registered_company_name = Column(String(255), nullable=True)
    details = Column(JSON, default=dict, nullable=False)
    reason = Column(Text, nullable=True)


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    req_key = Column(String(48), nullable=False)
    label = Column(String(160), nullable=False)
    weight = Column(Float, nullable=False)
    mandatory_status = Column(String(24), nullable=False)
    expected_value = Column(Text, nullable=True)
    actual_value = Column(Text, nullable=True)
    status = Column(String(24), nullable=False)  # PASS, FAIL, MISSING, REVIEW, NOT_APPLICABLE
    evidence_source = Column(String(120), nullable=False)
    explanation = Column(Text, nullable=False)
    doc_snippet = Column(Text, nullable=True)
    doc_filename = Column(String(255), nullable=True)
    doc_page = Column(Integer, nullable=True)
    tender_clause = Column(Text, nullable=True)
    portal_response = Column(JSON, default=dict, nullable=False)
    checked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="verifications")


class EvaluationSnapshot(Base):
    """Preserves historical evaluation runs whenever a bidder is re-evaluated."""
    __tablename__ = "evaluation_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    compliance_score = Column(Float, nullable=False)
    risk_level = Column(String(24), nullable=False)
    passed_count = Column(Integer, nullable=False)
    failed_count = Column(Integer, nullable=False)
    missing_count = Column(Integer, nullable=False)
    review_count = Column(Integer, nullable=False)
    na_count = Column(Integer, nullable=False)
    trigger = Column(String(80), nullable=False)
    summary = Column(JSON, default=dict, nullable=False)
    evaluated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="evaluations")


class OfficerDecision(Base):
    __tablename__ = "officer_decisions"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    decision_type = Column(String(48), nullable=False)  # QUALIFY, DISQUALIFY, REQUEST_CLARIFICATION, OVERRIDE, APPLICABILITY_UPDATE
    target_req_key = Column(String(48), nullable=True)
    officer_name = Column(String(160), nullable=False)
    officer_role = Column(String(160), nullable=False)
    justification = Column(Text, nullable=False)
    score_at_decision = Column(Float, nullable=True)
    risk_at_decision = Column(String(24), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="decisions")


class AuditEvent(Base):
    """Append-only SHA-256 hash-chained audit ledger."""
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    sequence_no = Column(Integer, unique=True, index=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    actor = Column(String(160), nullable=False)
    bidder_id = Column(Integer, nullable=True, index=True)
    tender_id = Column(Integer, nullable=True, index=True)
    event_type = Column(String(80), nullable=False)
    input_data = Column(JSON, default=dict, nullable=False)
    result_data = Column(JSON, default=dict, nullable=False)
    prev_hash = Column(String(64), nullable=False)
    event_hash = Column(String(64), unique=True, index=True, nullable=False)


class VerificationMemoryRecord(Base):
    """Reusable verification records keyed by document hash + portal + identifier."""
    __tablename__ = "verification_memory"

    id = Column(Integer, primary_key=True, index=True)
    document_sha256 = Column(String(64), index=True, nullable=False)
    portal = Column(String(32), index=True, nullable=False)
    identifier = Column(String(80), index=True, nullable=False)
    bidder_code = Column(String(32), nullable=True)
    verified_status = Column(String(32), nullable=False)
    registered_company_name = Column(String(255), nullable=True)
    valid_until = Column(String(32), nullable=True)
    source_tender_id = Column(Integer, nullable=True)
    reuse_count = Column(Integer, default=0, nullable=False)
    verified_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ClarificationRequest(Base):
    """Structured AI-drafted clarification requests requiring officer approval before dispatch."""
    __tablename__ = "clarification_requests"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    req_key = Column(String(48), nullable=False)
    requirement_label = Column(String(160), nullable=False)
    tender_clause = Column(Text, nullable=True)
    identified_issue = Column(Text, nullable=False)
    required_evidence = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)
    status = Column(String(24), default="DRAFT", nullable=False)  # DRAFT, APPROVED, SENT, DISMISSED
    approved_by = Column(String(160), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

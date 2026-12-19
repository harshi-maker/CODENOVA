from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(Integer, primary_key=True, index=True)
    gem_bid_number = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    ministry = Column(String(160), nullable=False)
    category = Column(String(120), nullable=False)
    estimated_value_lakhs = Column(Float, nullable=False)
    min_local_content_pct = Column(Float, default=50.0, nullable=False)
    requires_msme_exemption_check = Column(Boolean, default=True, nullable=False)
    requires_oem_auth = Column(Boolean, default=True, nullable=False)
    min_employees = Column(Integer, default=15, nullable=False)
    min_turnover_lakhs = Column(Float, default=100.0, nullable=False)
    submission_deadline = Column(String(32), nullable=False)
    status = Column(String(32), default="Under Evaluation", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidders = relationship("Bidder", back_populates="tender", cascade="all, delete-orphan")


class Bidder(Base):
    __tablename__ = "bidders"

    id = Column(Integer, primary_key=True, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"), nullable=False, index=True)
    company_name = Column(String(255), nullable=False)
    pan = Column(String(16), index=True, nullable=False)
    gstin = Column(String(20), nullable=False)
    udyam_number = Column(String(32), nullable=True)
    cin = Column(String(32), nullable=True)
    epfo_code = Column(String(32), nullable=True)
    esic_code = Column(String(32), nullable=True)
    oem_name = Column(String(160), nullable=True)
    bid_amount_lakhs = Column(Float, nullable=False)
    claimed_mii_pct = Column(Float, default=0.0, nullable=False)
    claimed_msme_exemption = Column(Boolean, default=False, nullable=False)
    state = Column(String(64), nullable=False)

    # Computed compliance outputs
    compliance_score = Column(Float, nullable=True)
    risk_level = Column(String(24), default="PENDING", nullable=False)
    ai_recommendation = Column(String(48), default="PENDING_EVALUATION", nullable=False)
    ai_summary = Column(Text, nullable=True)
    missing_flags = Column(JSON, default=list)
    inconsistencies = Column(JSON, default=list)
    score_breakdown = Column(JSON, default=dict)
    last_evaluated_at = Column(DateTime(timezone=True), nullable=True)

    # Human Procurement Officer final decision authority
    officer_decision = Column(String(32), default="PENDING", nullable=False)
    officer_name = Column(String(120), nullable=True)
    officer_designation = Column(String(120), nullable=True)
    officer_remarks = Column(Text, nullable=True)
    decision_override = Column(Boolean, default=False, nullable=False)
    decided_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    tender = relationship("Tender", back_populates="bidders")
    portal_checks = relationship("PortalVerification", back_populates="bidder", cascade="all, delete-orphan")
    documents = relationship("BidDocument", back_populates="bidder", cascade="all, delete-orphan")


class PortalVerification(Base):
    __tablename__ = "portal_verifications"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    portal_name = Column(String(48), nullable=False)  # UDYAM, GSTN, PAN_MCA21, EPFO_ESIC, DIGILOCKER, DEBARMENT
    reference_id = Column(String(64), nullable=True)
    status = Column(String(24), nullable=False)  # VERIFIED, WARNING, FAILED, NOT_FOUND
    score = Column(Float, default=0.0, nullable=False)
    summary = Column(Text, nullable=False)
    raw_response = Column(JSON, default=dict, nullable=False)
    response_hash = Column(String(64), nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    checked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="portal_checks")


class BidDocument(Base):
    __tablename__ = "bid_documents"

    id = Column(Integer, primary_key=True, index=True)
    bidder_id = Column(Integer, ForeignKey("bidders.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    doc_type = Column(String(64), default="AUTO_DETECTED", nullable=False)
    extraction_method = Column(String(48), nullable=False)  # PDF_TEXT, TEXT_DIRECT, OCR_SIMULATED
    file_sha256 = Column(String(64), nullable=False)
    raw_text_preview = Column(Text, nullable=True)
    extracted_clauses = Column(JSON, default=dict, nullable=False)
    inconsistencies = Column(JSON, default=list, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    bidder = relationship("Bidder", back_populates="documents")


class AuditLog(Base):
    """
    Append-only immutable audit trail with SHA-256 hash chaining.
    Every automated verification, document parse, scoring run, and
    Procurement Officer sign-off links cryptographically to the previous event.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    sequence_no = Column(Integer, unique=True, nullable=False, index=True)
    tender_id = Column(Integer, nullable=True, index=True)
    bidder_id = Column(Integer, nullable=True, index=True)
    actor_type = Column(String(32), nullable=False)  # SYSTEM_API, AI_PARSER, SCORING_ENGINE, HUMAN_OFFICER
    actor_name = Column(String(120), nullable=False)
    action = Column(String(80), nullable=False)
    outcome = Column(String(32), nullable=False)
    details = Column(JSON, default=dict, nullable=False)
    prev_hash = Column(String(64), nullable=False)
    event_hash = Column(String(64), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import ALLOWED_EXTENSIONS, APP_NAME, DATABASE_URL, FIXTURES_DIR, MAX_UPLOAD_BYTES, UPLOAD_DIR
from app.database import Base, SessionLocal, engine, get_db
from datetime import datetime, timezone
from app.models import (
    AuditEvent,
    Bidder,
    BidderDocument,
    ClarificationRequest,
    EvaluationSnapshot,
    ExtractedField,
    OfficerDecision,
    Tender,
    TenderRequirement,
    VerificationMemoryRecord,
    VerificationResult,
)
from app.schemas import (
    AuditEventOut,
    BidderCreateIn,
    BidderOut,
    DocumentOut,
    EvaluationSnapshotOut,
    FieldCorrectionIn,
    OfficerDecisionIn,
    OfficerDecisionOut,
    RequirementOut,
    RequirementUpdateIn,
    TenderOut,
    VerificationResultOut,
)
from app.seed import ensure_fixtures, seed_database
from app.services.audit import record_audit_event, simulate_tamper_in_copy, verify_audit_chain
from app.services.compliance_engine import evaluate_bidder_compliance
from app.services.doc_extractor import (
    TESSERACT_AVAILABLE,
    extract_bidder_fields,
    extract_pages_from_upload,
    extract_tender_requirements,
    sha256_bytes,
)
from app.services.intelligence import (
    analyze_certificate_expiry,
    build_digital_twin,
    build_confidence_breakdown,
    build_discrepancy_graph,
    generate_clarifications_for_bidder,
    simulate_what_if,
    verify_and_store_memory,
)
from app.services.mock_portals import query_mock_portal
from app.services.reports import build_bidder_pdf_report


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(title=APP_NAME, version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _validate_upload(filename: str, content: bytes) -> str:
    safe_name = Path(filename or "upload.bin").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail=f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.")
    return safe_name


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": APP_NAME,
        "database": "PostgreSQL" if "postgres" in DATABASE_URL.lower() else "SQLite (PostgreSQL-ready)",
        "tesseract_ocr_available": TESSERACT_AVAILABLE,
        "mock_portals": True,
    }


@app.get("/api/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    tenders = db.query(Tender).count()
    bidders = db.query(Bidder).all()
    chain = verify_audit_chain(db)
    return {
        "total_tenders": tenders,
        "total_bidders": len(bidders),
        "avg_score": round(sum((b.compliance_score or 0) for b in bidders) / len(bidders), 1) if bidders else 0.0,
        "low_risk": sum(1 for b in bidders if b.risk_level == "LOW"),
        "high_risk": sum(1 for b in bidders if b.risk_level == "HIGH"),
        "review_risk": sum(1 for b in bidders if b.risk_level == "REVIEW"),
        "pending_signoff": sum(1 for b in bidders if b.human_decision_status == "PENDING_SIGN_OFF"),
        "audit_events": chain["total_events"],
        "audit_valid": chain["valid"],
        "tesseract_ocr_available": TESSERACT_AVAILABLE,
        "database_backend": "PostgreSQL" if "postgres" in DATABASE_URL.lower() else "SQLite (PostgreSQL-ready)",
    }


# ---------------- TENDER MANAGEMENT ----------------
@app.get("/api/tenders", response_model=List[TenderOut])
def list_tenders(db: Session = Depends(get_db)):
    return db.query(Tender).order_by(Tender.id.desc()).all()


@app.post("/api/tenders/upload", response_model=TenderOut)
async def upload_tender_pdf(
    file: UploadFile = File(...),
    tender_code: Optional[str] = Form(default=None),
    title: Optional[str] = Form(default=None),
    department: str = Form(default="Government Procurement Department"),
    category: str = Form(default="IT & Electronics"),
    min_local_content_override: Optional[float] = Form(default=None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    safe_name = _validate_upload(file.filename or "tender.pdf", content)
    fhash = sha256_bytes(content)
    (UPLOAD_DIR / f"tender_{fhash[:8]}_{safe_name}").write_bytes(content)

    pages, method, _ = extract_pages_from_upload(safe_name, content)
    min_lc, reqs = extract_tender_requirements(pages)
    if min_local_content_override is not None:
        min_lc = float(min_local_content_override)
        for r in reqs:
            if r["req_key"] == "LOCAL_CONTENT":
                r["threshold_value"] = f"{min_lc:.0f}%"

    code = (tender_code or f"GEM/2026/B/{fhash[:7].upper()}").strip()
    if db.query(Tender).filter(Tender.tender_code == code).first():
        code = f"{code}-{fhash[:4].upper()}"

    tender = Tender(
        tender_code=code,
        title=(title or Path(safe_name).stem.replace("_", " ").title()).strip(),
        department=department.strip(),
        category=category.strip(),
        min_local_content_pct=min_lc,
        source_filename=safe_name,
        source_sha256=fhash,
        raw_text_preview="\n".join(p["text"] for p in pages)[:2500],
        confirmed=False,
    )
    db.add(tender)
    db.flush()

    for r in reqs:
        db.add(TenderRequirement(tender_id=tender.id, officer_confirmed=False, **r))
    db.flush()

    record_audit_event(
        db,
        actor="Procurement Officer",
        event_type="TENDER_PDF_UPLOADED",
        tender_id=tender.id,
        input_data={"filename": safe_name, "sha256": fhash, "extraction_method": method},
        result_data={"tender_code": tender.tender_code, "min_local_content_pct": min_lc, "requirements": len(reqs)},
    )
    db.commit()
    db.refresh(tender)
    return tender


@app.put("/api/tenders/{tender_id}/requirements/{req_id}", response_model=RequirementOut)
def update_requirement(tender_id: int, req_id: int, payload: RequirementUpdateIn, db: Session = Depends(get_db)):
    req = (
        db.query(TenderRequirement)
        .filter(TenderRequirement.id == req_id, TenderRequirement.tender_id == tender_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Requirement not found")

    before = {
        "mandatory_status": req.mandatory_status,
        "threshold_value": req.threshold_value,
        "weight": req.weight,
        "officer_confirmed": req.officer_confirmed,
    }
    if payload.mandatory_status is not None:
        req.mandatory_status = payload.mandatory_status
    if payload.threshold_value is not None:
        req.threshold_value = payload.threshold_value
    if payload.weight is not None:
        req.weight = payload.weight
    if payload.officer_confirmed is not None:
        req.officer_confirmed = payload.officer_confirmed
    if payload.applicability_note is not None:
        req.applicability_note = payload.applicability_note

    if req.req_key == "LOCAL_CONTENT" and payload.threshold_value:
        import re
        m = re.search(r"(\d+(?:\.\d+)?)", payload.threshold_value)
        if m:
            tender = db.query(Tender).filter(Tender.id == tender_id).first()
            if tender:
                tender.min_local_content_pct = float(m.group(1))

    db.flush()
    record_audit_event(
        db,
        actor=payload.officer_name,
        event_type="REQUIREMENT_UPDATED",
        tender_id=tender_id,
        input_data={"req_key": req.req_key, "before": before},
        result_data={
            "mandatory_status": req.mandatory_status,
            "threshold_value": req.threshold_value,
            "weight": req.weight,
            "officer_confirmed": req.officer_confirmed,
        },
    )
    db.commit()
    db.refresh(req)
    return req


@app.post("/api/tenders/{tender_id}/confirm", response_model=TenderOut)
def confirm_tender(tender_id: int, officer_name: str = Query(default="Procurement Officer"), db: Session = Depends(get_db)):
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    tender.confirmed = True
    for r in tender.requirements:
        r.officer_confirmed = True
    db.flush()
    record_audit_event(
        db,
        actor=officer_name,
        event_type="TENDER_REQUIREMENTS_CONFIRMED",
        tender_id=tender.id,
        input_data={"tender_code": tender.tender_code},
        result_data={"confirmed": True},
    )
    db.commit()
    db.refresh(tender)
    return tender


@app.post("/api/tenders/{tender_id}/reevaluate-all")
def reevaluate_tender_bidders(tender_id: int, db: Session = Depends(get_db)):
    tender = db.query(Tender).filter(Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    bidders = db.query(Bidder).filter(Bidder.tender_id == tender_id).all()
    summary = []
    for b in bidders:
        res = evaluate_bidder_compliance(db, b, tender, trigger="TENDER_POLICY_UPDATED")
        summary.append({"bidder_code": b.bidder_code, "legal_name": b.legal_name, **res})
    db.commit()
    return {"tender_id": tender_id, "evaluated_count": len(summary), "results": summary}


# ---------------- BIDDER MANAGEMENT ----------------
@app.get("/api/bidders", response_model=List[BidderOut])
def list_bidders(tender_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(Bidder)
    if tender_id is not None:
        q = q.filter(Bidder.tender_id == tender_id)
    return q.order_by(Bidder.bidder_code.asc()).all()


@app.post("/api/bidders", response_model=BidderOut)
def create_bidder(payload: BidderCreateIn, db: Session = Depends(get_db)):
    tender = db.query(Tender).filter(Tender.id == payload.tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    if db.query(Bidder).filter(Bidder.bidder_code == payload.bidder_code.strip().upper()).first():
        raise HTTPException(status_code=409, detail="Bidder code already exists.")

    bidder = Bidder(
        bidder_code=payload.bidder_code.strip().upper(),
        tender_id=tender.id,
        legal_name=payload.legal_name.strip(),
        contact_email=payload.contact_email,
        bid_amount_lakhs=payload.bid_amount_lakhs,
        state=payload.state.strip(),
    )
    db.add(bidder)
    db.flush()
    record_audit_event(
        db,
        actor="Procurement Officer",
        event_type="BIDDER_CREATED",
        bidder_id=bidder.id,
        tender_id=tender.id,
        input_data={"bidder_code": bidder.bidder_code, "legal_name": bidder.legal_name},
        result_data={"status": "CREATED"},
    )
    db.commit()
    db.refresh(bidder)
    return bidder


@app.get("/api/bidders/{bidder_id}")
def get_bidder_detail(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    docs = db.query(BidderDocument).filter(BidderDocument.bidder_id == bidder.id).order_by(desc(BidderDocument.uploaded_at)).all()
    verifications = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).order_by(VerificationResult.id.asc()).all()
    decisions = db.query(OfficerDecision).filter(OfficerDecision.bidder_id == bidder.id).order_by(desc(OfficerDecision.created_at)).all()
    snapshots = db.query(EvaluationSnapshot).filter(EvaluationSnapshot.bidder_id == bidder.id).order_by(desc(EvaluationSnapshot.evaluated_at)).all()
    return {
        "bidder": BidderOut.model_validate(bidder),
        "tender": TenderOut.model_validate(tender),
        "documents": [DocumentOut.model_validate(d) for d in docs],
        "verifications": [VerificationResultOut.model_validate(v) for v in verifications],
        "decisions": [OfficerDecisionOut.model_validate(x) for x in decisions],
        "evaluations": [EvaluationSnapshotOut.model_validate(s) for s in snapshots],
    }


class ApplyTenderIn(BaseModel):
    tender_id: int


@app.post("/api/bidders/{bidder_id}/evaluate-against-tender")
def evaluate_bidder_against_tender(bidder_id: int, payload: ApplyTenderIn, db: Session = Depends(get_db)):
    """Recompute compliance of an existing bidder against another (e.g. revised) tender."""
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    tender = db.query(Tender).filter(Tender.id == payload.tender_id).first()
    if not bidder or not tender:
        raise HTTPException(status_code=404, detail="Bidder or Tender not found")
    bidder.tender_id = tender.id
    res = evaluate_bidder_compliance(db, bidder, tender, trigger=f"REEVAL_TENDER_{tender.tender_code}")
    db.commit()
    return {"bidder_id": bidder.id, "tender_code": tender.tender_code, **res}


# ---------------- DOCUMENT INTELLIGENCE ----------------
@app.post("/api/bidders/{bidder_id}/documents/upload", response_model=List[DocumentOut])
async def upload_bidder_documents(
    bidder_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()

    created_docs: List[BidderDocument] = []
    for f in files:
        content = await f.read()
        safe_name = _validate_upload(f.filename or "doc.pdf", content)
        fhash = sha256_bytes(content)
        (UPLOAD_DIR / f"b{bidder.id}_{fhash[:8]}_{safe_name}").write_bytes(content)

        pages, method, warnings = extract_pages_from_upload(safe_name, content)
        doc = BidderDocument(
            bidder_id=bidder.id,
            filename=safe_name,
            file_ext=Path(safe_name).suffix.lower(),
            file_size_bytes=len(content),
            sha256_hash=fhash,
            extraction_method=method,
            page_count=len(pages),
            extracted_text="\n\n".join(p["text"] for p in pages),
            warnings=warnings,
        )
        db.add(doc)
        db.flush()

        fields = extract_bidder_fields(safe_name, pages, method)
        for fd in fields:
            db.add(ExtractedField(bidder_id=bidder.id, document_id=doc.id, **fd))
        db.flush()

        record_audit_event(
            db,
            actor="Document Intelligence Engine",
            event_type="DOCUMENT_UPLOADED_AND_EXTRACTED",
            bidder_id=bidder.id,
            tender_id=tender.id,
            input_data={"filename": safe_name, "sha256": fhash, "extraction_method": method},
            result_data={"extracted_fields": len(fields), "warnings": warnings},
        )
        created_docs.append(doc)

    evaluate_bidder_compliance(db, bidder, tender, trigger="DOCUMENT_UPLOAD")
    db.commit()
    for d in created_docs:
        db.refresh(d)
    return created_docs


@app.put("/api/extracted-fields/{field_id}/correct")
def correct_extracted_field(field_id: int, payload: FieldCorrectionIn, db: Session = Depends(get_db)):
    ef = db.query(ExtractedField).filter(ExtractedField.id == field_id).first()
    if not ef:
        raise HTTPException(status_code=404, detail="Extracted field not found")
    old_val = ef.officer_corrected_value or ef.field_value
    ef.officer_corrected_value = payload.corrected_value.strip()
    ef.needs_review = False

    bidder = db.query(Bidder).filter(Bidder.id == ef.bidder_id).first()
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    record_audit_event(
        db,
        actor=payload.officer_name,
        event_type="EXTRACTED_FIELD_CORRECTED",
        bidder_id=bidder.id,
        tender_id=tender.id,
        input_data={"field_key": ef.field_key, "old_value": old_val},
        result_data={"new_value": ef.officer_corrected_value, "justification": payload.justification},
    )
    eval_res = evaluate_bidder_compliance(db, bidder, tender, actor=payload.officer_name, trigger="FIELD_CORRECTION")
    db.commit()
    return {"field_id": ef.id, "corrected_value": ef.officer_corrected_value, "reevaluation": eval_res}


@app.post("/api/bidders/{bidder_id}/evaluate")
def run_bidder_evaluation(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    res = evaluate_bidder_compliance(db, bidder, tender, trigger="MANUAL_REEVALUATE")
    db.commit()
    return res


# ---------------- SEPARATE MOCK GOVERNMENT PORTAL API CONNECTORS ----------------
@app.get("/api/mock-portals/gstn/{identifier}")
def mock_gstn(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "GSTN", identifier)


@app.get("/api/mock-portals/udyam/{identifier}")
def mock_udyam(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "UDYAM", identifier)


@app.get("/api/mock-portals/pan-mca21/{identifier}")
def mock_pan_mca21(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "PAN_MCA21", identifier)


@app.get("/api/mock-portals/epfo/{identifier}")
def mock_epfo(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "EPFO", identifier)


@app.get("/api/mock-portals/esic/{identifier}")
def mock_esic(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "ESIC", identifier)


@app.get("/api/mock-portals/digilocker/{identifier}")
def mock_digilocker(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "DIGILOCKER", identifier)


@app.get("/api/mock-portals/debarment/{identifier}")
def mock_debarment(identifier: str, db: Session = Depends(get_db)):
    return query_mock_portal(db, "DEBARMENT", identifier)


# ---------------- HUMAN-IN-THE-LOOP OFFICER DECISIONS ----------------
@app.post("/api/bidders/{bidder_id}/decisions", response_model=OfficerDecisionOut)
def record_officer_decision(bidder_id: int, payload: OfficerDecisionIn, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()

    decision = OfficerDecision(
        bidder_id=bidder.id,
        tender_id=tender.id,
        decision_type=payload.decision_type,
        target_req_key=payload.target_req_key,
        officer_name=payload.officer_name.strip(),
        officer_role=payload.officer_role.strip(),
        justification=payload.justification.strip(),
        score_at_decision=bidder.compliance_score,
        risk_at_decision=bidder.risk_level,
    )
    db.add(decision)
    if payload.decision_type in ("QUALIFY", "DISQUALIFY", "REQUEST_CLARIFICATION"):
        bidder.human_decision_status = payload.decision_type

    db.flush()
    record_audit_event(
        db,
        actor=f"{decision.officer_name} ({decision.officer_role})",
        event_type=f"OFFICER_{payload.decision_type}",
        bidder_id=bidder.id,
        tender_id=tender.id,
        input_data={"target_req_key": payload.target_req_key, "score_at_decision": bidder.compliance_score},
        result_data={"decision_type": payload.decision_type, "justification": decision.justification},
    )
    db.commit()
    db.refresh(decision)
    return decision


@app.get("/api/bidders/{bidder_id}/report.pdf")
def download_bidder_report(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    results = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).all()
    latest_dec = db.query(OfficerDecision).filter(OfficerDecision.bidder_id == bidder.id).order_by(desc(OfficerDecision.created_at)).first()
    latest_aud = db.query(AuditEvent).filter(AuditEvent.bidder_id == bidder.id).order_by(desc(AuditEvent.sequence_no)).first()
    pdf = build_bidder_pdf_report(bidder, tender, results, latest_dec, latest_aud)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="BidVerify_Report_{bidder.bidder_code}.pdf"'},
    )


# ---------------- AUDIT TRAIL ----------------
@app.get("/api/audit-events", response_model=List[AuditEventOut])
def list_audit_events(
    bidder_id: Optional[int] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(AuditEvent)
    if bidder_id is not None:
        q = q.filter(AuditEvent.bidder_id == bidder_id)
    if event_type:
        q = q.filter(AuditEvent.event_type.ilike(f"%{event_type}%"))
    return q.order_by(desc(AuditEvent.sequence_no)).limit(limit).all()


@app.get("/api/audit-events/verify")
def verify_audit(db: Session = Depends(get_db)):
    return verify_audit_chain(db)


@app.post("/api/audit-events/tamper-demo")
def tamper_demo(db: Session = Depends(get_db)):
    return simulate_tamper_in_copy(db)


# ---------------- FIXTURES ----------------
@app.get("/api/fixtures")
def list_fixtures():
    ensure_fixtures()
    files = sorted(p.name for p in FIXTURES_DIR.iterdir() if p.is_file())
    return {"files": files}


@app.get("/api/fixtures/{filename}")
def get_fixture(filename: str):
    safe = Path(filename).name
    path = FIXTURES_DIR / safe
    if not path.exists():
        raise HTTPException(status_code=404, detail="Fixture not found")
    return FileResponse(path, filename=safe)


# ---------------- DIFFERENTIATING INTELLIGENCE FEATURES ----------------
class WhatIfIn(BaseModel):
    resolve_req_keys: List[str] = []


@app.post("/api/bidders/{bidder_id}/simulate-what-if")
def api_simulate_what_if(bidder_id: int, payload: WhatIfIn, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return simulate_what_if(db, bidder, payload.resolve_req_keys)


@app.get("/api/bidders/{bidder_id}/discrepancy-graph")
def api_discrepancy_graph(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return build_discrepancy_graph(db, bidder)


@app.get("/api/bidders/{bidder_id}/expiry-intelligence")
def api_expiry_intelligence(
    bidder_id: int,
    validity_days: int = Query(default=180, ge=30, le=730),
    db: Session = Depends(get_db),
):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return analyze_certificate_expiry(db, bidder, validity_days)


@app.get("/api/verification-memory")
def api_list_verification_memory(db: Session = Depends(get_db)):
    rows = db.query(VerificationMemoryRecord).order_by(desc(VerificationMemoryRecord.verified_at)).all()
    return [
        {
            "id": r.id,
            "document_sha256": r.document_sha256,
            "portal": r.portal,
            "identifier": r.identifier,
            "bidder_code": r.bidder_code,
            "verified_status": r.verified_status,
            "registered_company_name": r.registered_company_name,
            "valid_until": r.valid_until,
            "source_tender_id": r.source_tender_id,
            "reuse_count": r.reuse_count,
            "verified_at": r.verified_at.isoformat(),
        }
        for r in rows
    ]


@app.post("/api/bidders/{bidder_id}/verify-with-memory")
def api_verify_with_memory(
    bidder_id: int,
    max_age_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return verify_and_store_memory(db, bidder, max_age_days)


@app.get("/api/bidders/{bidder_id}/clarifications")
def api_list_clarifications(bidder_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(ClarificationRequest)
        .filter(ClarificationRequest.bidder_id == bidder_id)
        .order_by(desc(ClarificationRequest.created_at))
        .all()
    )
    return [
        {
            "id": c.id,
            "req_key": c.req_key,
            "requirement_label": c.requirement_label,
            "tender_clause": c.tender_clause,
            "identified_issue": c.identified_issue,
            "required_evidence": c.required_evidence,
            "explanation": c.explanation,
            "status": c.status,
            "approved_by": c.approved_by,
            "approved_at": c.approved_at.isoformat() if c.approved_at else None,
            "created_at": c.created_at.isoformat(),
        }
        for c in rows
    ]


@app.post("/api/bidders/{bidder_id}/clarifications/generate")
def api_generate_clarifications(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    created = generate_clarifications_for_bidder(db, bidder)
    return {
        "created_count": len(created),
        "items": [
            {
                "id": c.id,
                "req_key": c.req_key,
                "requirement_label": c.requirement_label,
                "status": c.status,
            }
            for c in created
        ],
    }


class ClarificationApproveIn(BaseModel):
    officer_name: str
    action: str = "APPROVE"  # APPROVE, SEND, DISMISS


@app.post("/api/clarifications/{cid}/approve")
def api_approve_clarification(cid: int, payload: ClarificationApproveIn, db: Session = Depends(get_db)):
    cr = db.query(ClarificationRequest).filter(ClarificationRequest.id == cid).first()
    if not cr:
        raise HTTPException(status_code=404, detail="Clarification request not found")

    if payload.action.upper() == "DISMISS":
        cr.status = "DISMISSED"
    elif payload.action.upper() == "SEND":
        if cr.status != "APPROVED":
            raise HTTPException(status_code=400, detail="Officer approval is required before sending any clarification request.")
        cr.status = "SENT"
    else:
        cr.status = "APPROVED"
        cr.approved_by = payload.officer_name.strip()
        cr.approved_at = datetime.now(timezone.utc)

    db.flush()
    record_audit_event(
        db,
        actor=payload.officer_name.strip(),
        event_type=f"CLARIFICATION_{cr.status}",
        bidder_id=cr.bidder_id,
        tender_id=cr.tender_id,
        input_data={"clarification_id": cr.id, "req_key": cr.req_key},
        result_data={"status": cr.status, "approved_by": cr.approved_by},
    )
    db.commit()
    return {"id": cr.id, "status": cr.status, "approved_by": cr.approved_by}


@app.get("/api/bidders/{bidder_id}/confidence-breakdown")
def api_confidence_breakdown(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return build_confidence_breakdown(db, bidder)


@app.get("/api/bidders/{bidder_id}/digital-twin")
def api_digital_twin(bidder_id: int, db: Session = Depends(get_db)):
    bidder = db.query(Bidder).filter(Bidder.id == bidder_id).first()
    if not bidder:
        raise HTTPException(status_code=404, detail="Bidder not found")
    return build_digital_twin(db, bidder)

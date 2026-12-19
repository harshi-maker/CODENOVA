from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import BidDocument, Bidder, PortalVerification, Tender
from app.services.audit import record_audit_event
from app.services.connectors import run_all_portal_checks
from app.services.doc_parser import (
    cross_check_document_inconsistencies,
    extract_text_from_bytes,
    parse_document_clauses,
    sha256_bytes,
)
from app.services.sample_docs import ensure_sample_pdfs
from app.services.scoring import compute_compliance


def evaluate_bidder(db: Session, bidder: Bidder, tender: Tender, actor_name: str = "Automated Compliance Pipeline") -> Bidder:
    """Run all portal checks, re-check docs, compute compliance score, and audit everything."""
    # Remove prior snapshots for clean re-run while preserving immutable audit trail history
    db.query(PortalVerification).filter(PortalVerification.bidder_id == bidder.id).delete()
    db.flush()

    portal_results = run_all_portal_checks(bidder, tender)
    saved_checks = []
    for res in portal_results:
        pv = PortalVerification(
            bidder_id=bidder.id,
            portal_name=res["portal_name"],
            reference_id=res["reference_id"],
            status=res["status"],
            score=res["score"],
            summary=res["summary"],
            raw_response=res["raw_response"],
            response_hash=res["response_hash"],
            latency_ms=res["latency_ms"],
        )
        db.add(pv)
        saved_checks.append(pv)
        record_audit_event(
            db,
            actor_type="SYSTEM_API",
            actor_name=f"{res['portal_name']}_CONNECTOR",
            action=f"VERIFY_{res['portal_name']}",
            outcome=res["status"],
            tender_id=tender.id,
            bidder_id=bidder.id,
            details={
                "reference_id": res["reference_id"],
                "score": res["score"],
                "response_hash": res["response_hash"],
                "latency_ms": res["latency_ms"],
                "summary": res["summary"],
            },
        )
    db.flush()

    # Re-run document inconsistency cross-checks against fresh portal results
    docs = db.query(BidDocument).filter(BidDocument.bidder_id == bidder.id).all()
    for doc in docs:
        doc.inconsistencies = cross_check_document_inconsistencies(
            doc.extracted_clauses or {}, bidder, tender, portal_results
        )
    db.flush()

    result = compute_compliance(bidder, tender, saved_checks, docs)
    bidder.compliance_score = result["compliance_score"]
    bidder.risk_level = result["risk_level"]
    bidder.ai_recommendation = result["ai_recommendation"]
    bidder.ai_summary = result["ai_summary"]
    bidder.missing_flags = result["missing_flags"]
    bidder.inconsistencies = result["inconsistencies"]
    bidder.score_breakdown = result["score_breakdown"]
    bidder.last_evaluated_at = datetime.now(timezone.utc)
    db.flush()

    record_audit_event(
        db,
        actor_type="SCORING_ENGINE",
        actor_name=actor_name,
        action="COMPUTE_COMPLIANCE_SCORE",
        outcome=result["ai_recommendation"],
        tender_id=tender.id,
        bidder_id=bidder.id,
        details={
            "compliance_score": result["compliance_score"],
            "risk_level": result["risk_level"],
            "missing_flags_count": len(result["missing_flags"]),
            "inconsistencies_count": len(result["inconsistencies"]),
        },
    )
    return bidder


def _attach_sample_pdf(db: Session, bidder: Bidder, tender: Tender, pdf_path):
    content = pdf_path.read_bytes()
    text, method = extract_text_from_bytes(pdf_path.name, content)
    clauses = parse_document_clauses(text)
    file_hash = sha256_bytes(content)

    doc = BidDocument(
        bidder_id=bidder.id,
        filename=pdf_path.name,
        doc_type="BID_DECLARATION_PDF",
        extraction_method=method,
        file_sha256=file_hash,
        raw_text_preview=text[:1800],
        extracted_clauses=clauses,
        inconsistencies=[],
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        actor_type="AI_PARSER",
        actor_name="DOC_NLP_PARSER",
        action="PARSE_BID_DOCUMENT",
        outcome="EXTRACTED",
        tender_id=tender.id,
        bidder_id=bidder.id,
        details={
            "filename": pdf_path.name,
            "extraction_method": method,
            "file_sha256": file_hash,
            "mii_pct": clauses.get("mii_local_content_pct"),
            "oem_maf_reference": clauses.get("oem_maf_reference"),
        },
    )


def seed_initial_data(db: Session) -> None:
    if db.query(Tender).count() > 0:
        return

    sample_pdfs = ensure_sample_pdfs()

    t1 = Tender(
        gem_bid_number="GEM/2026/B/8841203",
        title="Supply & Commissioning of Enterprise Workstations & Edge Servers",
        ministry="Ministry of Electronics & Information Technology (MeitY)",
        category="IT Hardware & Networking",
        estimated_value_lakhs=485.0,
        min_local_content_pct=50.0,
        requires_msme_exemption_check=True,
        requires_oem_auth=True,
        min_employees=15,
        min_turnover_lakhs=150.0,
        submission_deadline="2026-12-30",
        status="Under Evaluation",
    )
    t2 = Tender(
        gem_bid_number="GEM/2026/B/9014572",
        title="Procurement of Digital Radiography & Diagnostic Imaging Units",
        ministry="Ministry of Health & Family Welfare (MoHFW)",
        category="Medical Equipment & Devices",
        estimated_value_lakhs=920.0,
        min_local_content_pct=50.0,
        requires_msme_exemption_check=True,
        requires_oem_auth=True,
        min_employees=25,
        min_turnover_lakhs=300.0,
        submission_deadline="2027-01-15",
        status="Under Evaluation",
    )
    db.add_all([t1, t2])
    db.flush()

    bidders_t1 = [
        (
            Bidder(
                tender_id=t1.id,
                company_name="BharatEdge Systems Pvt Ltd",
                pan="AABCB1234F",
                gstin="29AABCB1234F1Z5",
                udyam_number="UDYAM-KR-03-0041289",
                cin="U72200KA2016PTC091234",
                epfo_code="BGBNG0045123000",
                esic_code="53000451230001001",
                oem_name="BharatEdge Hardware India",
                bid_amount_lakhs=442.5,
                claimed_mii_pct=68.5,
                claimed_msme_exemption=True,
                state="Karnataka",
            ),
            "bharatedge_mii_maf.pdf",
        ),
        (
            Bidder(
                tender_id=t1.id,
                company_name="Vanguard Tech Solutions LLP",
                pan="AADCV5678K",
                gstin="27AADCV5678K1Z2",
                udyam_number="UDYAM-MH-19-0089412",
                cin="AAO-4412",
                epfo_code="MHPUN0078912000",
                esic_code="33000789120001002",
                oem_name="Apex Compute Corp",
                bid_amount_lakhs=438.0,
                claimed_mii_pct=52.0,
                claimed_msme_exemption=True,
                state="Maharashtra",
            ),
            "vanguard_bid_declaration.pdf",
        ),
        (
            Bidder(
                tender_id=t1.id,
                company_name="NovaGrid Enterprises Pvt Ltd",
                pan="AAECN9012M",
                gstin="07AAECN9012M1Z9",
                udyam_number="UDYAM-DL-01-0023199",
                cin="U51909DL2023PTC412001",
                epfo_code="DLCPM0098112000",
                esic_code="11000981120001009",
                oem_name="Generic Import Tech",
                bid_amount_lakhs=419.0,
                claimed_mii_pct=64.0,
                claimed_msme_exemption=True,
                state="Delhi",
            ),
            "novagrid_contradiction.pdf",
        ),
        (
            Bidder(
                tender_id=t1.id,
                company_name="Zenith Infra & Comms Ltd",
                pan="AAFCZ3456P",
                gstin="24AAFCZ3456P1Z1",
                udyam_number=None,
                cin="U45200GJ2018PLC104422",
                epfo_code="GJAHM0033122000",
                esic_code="37000331220001004",
                oem_name=None,
                bid_amount_lakhs=412.0,
                claimed_mii_pct=41.0,
                claimed_msme_exemption=False,
                state="Gujarat",
            ),
            "zenith_affidavit.pdf",
        ),
    ]

    bidders_t2 = [
        (
            Bidder(
                tender_id=t2.id,
                company_name="Shakti MedTech Diagnostics Ltd",
                pan="AABCS7890R",
                gstin="33AABCS7890R1Z8",
                udyam_number=None,
                cin="U33110TN2012PLC085511",
                epfo_code="TNCHN0012988000",
                esic_code="51000129880001003",
                oem_name="Shakti MedTech Diagnostics Ltd",
                bid_amount_lakhs=876.0,
                claimed_mii_pct=74.2,
                claimed_msme_exemption=False,
                state="Tamil Nadu",
            ),
            "shakti_medtech_declaration.pdf",
        ),
        (
            Bidder(
                tender_id=t2.id,
                company_name="MedLine Precision Pvt Ltd",
                pan="AAECM4411Q",
                gstin="36AAECM4411Q1Z4",
                udyam_number="UDYAM-TS-09-0055123",
                cin="U33112TG2017PTC118902",
                epfo_code="APHYD0066421000",
                esic_code="52000664210001005",
                oem_name="MedLine Precision Pvt Ltd",
                bid_amount_lakhs=892.0,
                claimed_mii_pct=61.0,
                claimed_msme_exemption=True,
                state="Telangana",
            ),
            None,
        ),
    ]

    for b, pdf_key in bidders_t1:
        db.add(b)
        db.flush()
        if pdf_key:
            _attach_sample_pdf(db, b, t1, sample_pdfs[pdf_key])
        evaluate_bidder(db, b, t1)

    for b, pdf_key in bidders_t2:
        db.add(b)
        db.flush()
        if pdf_key:
            _attach_sample_pdf(db, b, t2, sample_pdfs[pdf_key])
        evaluate_bidder(db, b, t2)

    db.commit()

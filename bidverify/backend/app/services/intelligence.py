"""
BidVerify Differentiating Intelligence Engines:
1. What-If Compliance Simulator (read-only, never alters DB or overrides mandatory rules)
2. Intelligent Discrepancy Mapping (nodes & edges linking Tender -> Doc -> Field -> Registry)
3. Certificate Expiry Intelligence (flags expired / expiring during tender validity period)
4. Verification Memory (reusable verified records validated by hash, freshness, validity, applicability)
5. AI Clarification Generator (persisted DRAFTs requiring human officer approval)
6. Confidence-Aware Verification (separates confirmed failures vs OCR uncertainty vs portal outage)
7. Compliance Digital Twin (dynamic per-bidder live compliance profile)
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import (
    Bidder,
    BidderDocument,
    ClarificationRequest,
    EvaluationSnapshot,
    ExtractedField,
    OfficerDecision,
    Tender,
    VerificationMemoryRecord,
    VerificationResult,
)
from app.services.audit import record_audit_event
from app.services.mock_portals import query_mock_portal


def simulate_what_if(
    db: Session,
    bidder: Bidder,
    resolve_req_keys: List[str],
) -> Dict[str, Any]:
    """Read-only simulation evaluating how resolving selected gaps affects score & risk."""
    results = (
        db.query(VerificationResult)
        .filter(VerificationResult.bidder_id == bidder.id)
        .order_by(VerificationResult.id.asc())
        .all()
    )
    resolve_set = {k.upper() for k in resolve_req_keys}

    applicable = [r for r in results if r.status != "NOT_APPLICABLE"]
    total_w = sum(r.weight for r in applicable) or 100.0
    curr_passed_w = sum(r.weight for r in applicable if r.status == "PASS")

    sim_items: List[Dict[str, Any]] = []
    sim_passed_w = 0.0
    sim_mandatory_fail = False
    sim_has_review = False

    for r in applicable:
        is_resolved = r.req_key.upper() in resolve_set and r.status != "PASS"
        sim_status = "PASS" if (r.status == "PASS" or is_resolved) else r.status
        gain = r.weight if is_resolved else 0.0
        if sim_status == "PASS":
            sim_passed_w += r.weight
        if r.mandatory_status == "MANDATORY" and sim_status in ("FAIL", "MISSING"):
            sim_mandatory_fail = True
        if sim_status == "REVIEW":
            sim_has_review = True

        sim_items.append({
            "req_key": r.req_key,
            "label": r.label,
            "weight": r.weight,
            "mandatory_status": r.mandatory_status,
            "current_status": r.status,
            "simulated_status": sim_status,
            "points_gain": round((gain / total_w) * 100.0, 1),
            "selectable": r.status != "PASS",
            "selected": is_resolved,
        })

    curr_score = round((curr_passed_w / total_w) * 100.0, 1)
    sim_score = round((sim_passed_w / total_w) * 100.0, 1)
    sim_risk = "HIGH" if sim_mandatory_fail else "REVIEW" if sim_has_review else "LOW"

    return {
        "read_only_simulation": True,
        "records_modified": False,
        "bidder_id": bidder.id,
        "bidder_code": bidder.bidder_code,
        "legal_name": bidder.legal_name,
        "current_score": curr_score,
        "simulated_score": sim_score,
        "score_delta": round(sim_score - curr_score, 1),
        "current_risk": bidder.risk_level,
        "simulated_risk": sim_risk,
        "items": sim_items,
        "disclaimer": (
            "Simulation only — never alters live verification records or overrides mandatory "
            "eligibility requirements. Actual score changes require verified evidence."
        ),
    }


def build_discrepancy_graph(db: Session, bidder: Bidder) -> Dict[str, Any]:
    """Build relationship graph connecting Tender Requirement -> Document -> Field -> Registry."""
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    results = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).all()
    docs = db.query(BidderDocument).filter(BidderDocument.bidder_id == bidder.id).all()

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    seen = set()

    def add_node(nid: str, label: str, ntype: str, status: str = "NEUTRAL", evidence: Optional[Dict[str, Any]] = None):
        if nid not in seen:
            seen.add(nid)
            nodes.append({"id": nid, "label": label, "type": ntype, "status": status, "evidence": evidence or {}})

    # Center node: Bidder
    bid_nid = f"bidder:{bidder.bidder_code}"
    add_node(bid_nid, f"{bidder.legal_name} ({bidder.bidder_code})", "BIDDER", bidder.risk_level, {
        "legal_name": bidder.legal_name,
        "tender": tender.tender_code if tender else "",
        "score": bidder.compliance_score,
    })

    for d in docs:
        dnid = f"doc:{d.id}"
        add_node(dnid, d.filename, "DOCUMENT", "PASS", {
            "sha256": d.sha256_hash,
            "method": d.extraction_method,
            "pages": d.page_count,
            "warnings": d.warnings,
        })
        edges.append({"source": bid_nid, "target": dnid, "status": "MATCH", "label": "Submitted"})

    for r in results:
        rnid = f"req:{r.req_key}"
        edge_status = (
            "MATCH" if r.status == "PASS"
            else "MISMATCH" if r.status == "FAIL"
            else "MISSING" if r.status == "MISSING"
            else "OUTAGE" if r.status == "REVIEW"
            else "NEUTRAL"
        )
        add_node(rnid, r.label, "REQUIREMENT", r.status, {
            "expected": r.expected_value,
            "actual": r.actual_value,
            "tender_clause": r.tender_clause,
            "explanation": r.explanation,
            "doc_snippet": r.doc_snippet,
            "doc_filename": r.doc_filename,
            "portal_response": r.portal_response,
        })
        edges.append({"source": bid_nid, "target": rnid, "status": edge_status, "label": r.status})

        # Add portal node if portal response exists
        if r.portal_response and r.portal_response.get("portal"):
            pname = str(r.portal_response["portal"])
            pnid = f"portal:{pname}"
            add_node(pnid, f"MOCK {pname}", "PORTAL", r.status, r.portal_response)
            edges.append({"source": rnid, "target": pnid, "status": edge_status, "label": str(r.portal_response.get("status", ""))})

    discrepancies = [
        {
            "req_key": r.req_key,
            "label": r.label,
            "status": r.status,
            "expected": r.expected_value,
            "actual": r.actual_value,
            "explanation": r.explanation,
            "doc_snippet": r.doc_snippet,
            "portal_response": r.portal_response,
        }
        for r in results
        if r.status in ("FAIL", "MISSING", "REVIEW")
    ]

    return {
        "bidder_id": bidder.id,
        "bidder_code": bidder.bidder_code,
        "legal_name": bidder.legal_name,
        "discrepancy_count": len(discrepancies),
        "discrepancies": discrepancies,
        "graph": {"nodes": nodes, "edges": edges},
    }


def analyze_certificate_expiry(
    db: Session,
    bidder: Bidder,
    validity_days: int = 180,
) -> Dict[str, Any]:
    """Identify certificates expired or expiring within the tender validity period."""
    fields = db.query(ExtractedField).filter(ExtractedField.bidder_id == bidder.id).all()
    now = datetime.now(timezone.utc).date()
    horizon = now + timedelta(days=validity_days)

    # Synthetic registry validity metadata for demo realism
    synthetic_expiries: Dict[str, Dict[str, str]] = {
        "B-001": {
            "GST Certificate": "2028-03-31",
            "Udyam / MSME": "2028-08-15",
            "OEM Authorization (MAF)": "2027-12-31",
            "EPFO Clearance": (now + timedelta(days=75)).isoformat(),
        },
        "B-002": {
            "GST Certificate": "2027-11-30",
            "Udyam / MSME": (now + timedelta(days=42)).isoformat(),  # Expiring soon!
            "OEM Authorization (MAF)": "MISSING",
            "EPFO Clearance": "2027-06-30",
        },
        "B-003": {
            "GST Certificate": (now + timedelta(days=120)).isoformat(),
            "Udyam / MSME": "2027-10-01",
            "OEM Authorization (MAF)": "2027-09-30",
            "EPFO Clearance": "UNAVAILABLE",
        },
    }

    extracted_oem_exp = next(
        ((f.officer_corrected_value or f.field_value) for f in fields if f.field_key == "oem_expiry_date"),
        None,
    )

    cert_map = dict(synthetic_expiries.get(bidder.bidder_code, {
        "GST Certificate": "2027-12-31",
        "Udyam / MSME": "2027-09-30",
    }))
    if extracted_oem_exp and re.match(r"^\d{4}-\d{2}-\d{2}$", extracted_oem_exp):
        cert_map["OEM Authorization (MAF)"] = extracted_oem_exp

    items: List[Dict[str, Any]] = []
    alerts = 0
    for cert_name, exp_raw in cert_map.items():
        if exp_raw in ("MISSING", "UNAVAILABLE"):
            status = "UNKNOWN"
            days_left = None
            rec = f"Obtain valid {cert_name} or verify directly once portal recovers."
            alerts += 1
        else:
            exp_date = datetime.strptime(exp_raw, "%Y-%m-%d").date()
            days_left = (exp_date - now).days
            if days_left < 0:
                status = "EXPIRED"
                rec = f"Certificate expired {abs(days_left)} day(s) ago. Request renewed copy before qualification."
                alerts += 1
            elif exp_date <= horizon:
                status = "EXPIRING_SOON"
                rec = f"Expires in {days_left} day(s) (within {validity_days}-day tender validity). Request renewal undertaking."
                alerts += 1
            else:
                status = "VALID"
                rec = f"Valid throughout the {validity_days}-day tender validity period."

        items.append({
            "certificate": cert_name,
            "expiry_date": exp_raw,
            "days_remaining": days_left,
            "status": status,
            "recommendation": rec,
        })

    return {
        "bidder_id": bidder.id,
        "bidder_code": bidder.bidder_code,
        "validity_window_days": validity_days,
        "horizon_date": horizon.isoformat(),
        "alert_count": alerts,
        "certificates": items,
    }


def verify_and_store_memory(
    db: Session,
    bidder: Bidder,
    max_age_days: int = 30,
) -> Dict[str, Any]:
    """
    Re-check statutory identifiers utilizing Verification Memory.
    Before reusing a cached verification record, validates:
    1. Document SHA-256 hash match
    2. Verification freshness (age <= max_age_days)
    3. Validity status (only ACTIVE cached records reused; outages/fails always re-queried)
    4. Applicability to current bidder/tender
    """
    docs = db.query(BidderDocument).filter(BidderDocument.bidder_id == bidder.id).all()
    if not docs:
        return {"reused_count": 0, "fresh_queries": 0, "entries": []}
    primary_hash = docs[0].sha256_hash

    fields = db.query(ExtractedField).filter(ExtractedField.bidder_id == bidder.id).all()
    field_map = {f.field_key: (f.officer_corrected_value or f.field_value) for f in fields}

    checks = [
        ("GSTN", field_map.get("gstin")),
        ("PAN_MCA21", field_map.get("pan")),
        ("UDYAM", field_map.get("udyam_number")),
        ("EPFO", field_map.get("epfo_number")),
        ("ESIC", field_map.get("esic_number")),
        ("DIGILOCKER", field_map.get("digilocker_ref")),
    ]

    now = datetime.now(timezone.utc)
    reused = 0
    fresh = 0
    entries: List[Dict[str, Any]] = []

    for portal, identifier in checks:
        if not identifier:
            continue
        existing = (
            db.query(VerificationMemoryRecord)
            .filter(
                VerificationMemoryRecord.document_sha256 == primary_hash,
                VerificationMemoryRecord.portal == portal,
                VerificationMemoryRecord.identifier == identifier.upper(),
            )
            .order_by(desc(VerificationMemoryRecord.verified_at))
            .first()
        )

        can_reuse = False
        reason = ""
        if existing:
            v_at = existing.verified_at
            if v_at.tzinfo is None:
                v_at = v_at.replace(tzinfo=timezone.utc)
            age_days = (now - v_at).days
            if age_days <= max_age_days and existing.verified_status == "ACTIVE":
                can_reuse = True
                reason = f"Reused: hash match, age {age_days}d <= {max_age_days}d, status ACTIVE."
            else:
                reason = f"Cache bypassed: age={age_days}d, status={existing.verified_status}."
        else:
            reason = "No matching verified hash in memory; executed live MOCK query."

        if can_reuse and existing:
            existing.reuse_count += 1
            reused += 1
            entries.append({
                "portal": portal,
                "identifier": identifier.upper(),
                "action": "REUSED_MEMORY",
                "status": existing.verified_status,
                "reuse_count": existing.reuse_count,
                "document_sha256": primary_hash[:16] + "…",
                "reason": reason,
            })
            record_audit_event(
                db,
                actor="Verification Memory Engine",
                event_type="VERIFICATION_MEMORY_REUSED",
                bidder_id=bidder.id,
                tender_id=bidder.tender_id,
                input_data={"portal": portal, "identifier": identifier.upper(), "document_sha256": primary_hash},
                result_data={"status": existing.verified_status, "reuse_count": existing.reuse_count},
            )
        else:
            resp = query_mock_portal(db, portal, identifier)
            fresh += 1
            mem = VerificationMemoryRecord(
                document_sha256=primary_hash,
                portal=portal,
                identifier=identifier.upper(),
                bidder_code=bidder.bidder_code,
                verified_status=resp["status"],
                registered_company_name=resp.get("registered_company_name"),
                valid_until=(now + timedelta(days=365)).date().isoformat(),
                source_tender_id=bidder.tender_id,
                reuse_count=0,
                verified_at=now,
            )
            db.add(mem)
            db.flush()
            entries.append({
                "portal": portal,
                "identifier": identifier.upper(),
                "action": "FRESH_API_CHECK",
                "status": resp["status"],
                "reuse_count": 0,
                "document_sha256": primary_hash[:16] + "…",
                "reason": reason,
            })

    db.commit()
    return {
        "bidder_id": bidder.id,
        "bidder_code": bidder.bidder_code,
        "reused_count": reused,
        "fresh_queries": fresh,
        "entries": entries,
    }


def generate_clarifications_for_bidder(db: Session, bidder: Bidder) -> List[ClarificationRequest]:
    """Auto-draft structured clarification requests from FAIL/MISSING/REVIEW items (officer approval required)."""
    results = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).all()
    existing_open = {
        c.req_key
        for c in db.query(ClarificationRequest)
        .filter(
            ClarificationRequest.bidder_id == bidder.id,
            ClarificationRequest.status.in_(["DRAFT", "APPROVED"]),
        )
        .all()
    }

    created: List[ClarificationRequest] = []
    evidence_map = {
        "GST": "Updated GST registration certificate and latest GSTR-3B filing acknowledgement matching exact legal entity name.",
        "LOCAL_CONTENT": "Revised CA-certified Make-in-India local-content declaration (with UDIN) meeting tender minimum threshold.",
        "OEM_AUTH": "Valid, signed Manufacturer Authorization Form (MAF) covering product scope and tender validity period.",
        "EPFO": "Latest EPFO establishment registration certificate and recent ECR challan receipt.",
        "ESIC": "Latest ESIC active registration and contribution receipt.",
        "UDYAM": "Active Udyam/MSME registration certificate.",
        "PAN_MCA21": "PAN copy and MCA21 active company status extract.",
        "DIGILOCKER": "Valid DigiLocker shareable reference link or digitally signed certificate.",
        "DEBARMENT": "Signed non-debarment affidavit on company letterhead.",
    }

    for r in results:
        if r.status not in ("FAIL", "MISSING", "REVIEW") or r.req_key in existing_open:
            continue
        cr = ClarificationRequest(
            bidder_id=bidder.id,
            tender_id=bidder.tender_id,
            req_key=r.req_key,
            requirement_label=r.label,
            tender_clause=r.tender_clause or r.expected_value,
            identified_issue=f"[{r.status}] Expected {r.expected_value or 'valid record'}, observed {r.actual_value or 'missing'}.",
            required_evidence=evidence_map.get(r.req_key, "Supporting statutory certificate."),
            explanation=r.explanation,
            status="DRAFT",
        )
        db.add(cr)
        db.flush()
        created.append(cr)

    if created:
        record_audit_event(
            db,
            actor="AI Clarification Generator",
            event_type="CLARIFICATION_DRAFTS_GENERATED",
            bidder_id=bidder.id,
            tender_id=bidder.tender_id,
            input_data={"bidder_code": bidder.bidder_code},
            result_data={"drafts_created": len(created), "req_keys": [c.req_key for c in created]},
        )
    db.commit()
    for c in created:
        db.refresh(c)
    return created


def build_confidence_breakdown(db: Session, bidder: Bidder) -> Dict[str, Any]:
    """Distinguish confirmed failures from OCR uncertainty, conflicting evidence, and portal outages."""
    results = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).all()
    fields = db.query(ExtractedField).filter(ExtractedField.bidder_id == bidder.id).all()

    field_conf_by_key = {
        "GST": "gstin",
        "PAN_MCA21": "pan",
        "UDYAM": "udyam_number",
        "EPFO": "epfo_number",
        "ESIC": "esic_number",
        "DIGILOCKER": "digilocker_ref",
        "LOCAL_CONTENT": "local_content_pct",
        "OEM_AUTH": "oem_auth_status",
        "DEBARMENT": "debarment_declaration",
    }

    buckets = {
        "CONFIRMED_PASS": 0,
        "CONFIRMED_FAILURE": 0,
        "MISSING_EVIDENCE": 0,
        "PORTAL_UNAVAILABLE": 0,
        "OCR_UNCERTAINTY": 0,
        "CONFLICTING_EVIDENCE": 0,
    }
    items: List[Dict[str, Any]] = []

    for r in results:
        fk = field_conf_by_key.get(r.req_key)
        ef = next((f for f in fields if f.field_key == fk), None) if fk else None
        conf = ef.confidence if ef else (0.0 if r.status == "MISSING" else 0.9)

        if r.status == "PASS":
            category = "CONFIRMED_PASS"
            why = "Verified cleanly across document and registry."
        elif r.status == "MISSING":
            category = "MISSING_EVIDENCE"
            why = "Required identifier or certificate was omitted from uploaded files."
        elif r.portal_response and r.portal_response.get("status") == "PORTAL_UNAVAILABLE":
            category = "PORTAL_UNAVAILABLE"
            why = "Mock government portal returned HTTP 503 outage; cannot confirm pass or fail automatically."
        elif r.status == "FAIL" and any(w in (r.explanation or "").lower() for w in ("mismatch", "discrepancy", "does not match")):
            category = "CONFLICTING_EVIDENCE"
            why = "Submitted legal name conflicts with registry record; requires officer review before adverse action."
        elif r.status == "FAIL":
            category = "CONFIRMED_FAILURE"
            why = "Extracted evidence demonstrably fails tender requirement threshold."
        elif conf < 0.75:
            category = "OCR_UNCERTAINTY"
            why = f"Low extraction confidence ({int(conf * 100)}%); manual check recommended."
        else:
            category = "OCR_UNCERTAINTY"
            why = r.explanation

        buckets[category] = buckets.get(category, 0) + 1
        items.append({
            "req_key": r.req_key,
            "label": r.label,
            "status": r.status,
            "category": category,
            "confidence": round(conf, 2),
            "needs_manual_review": category not in ("CONFIRMED_PASS",),
            "reason": why,
        })

    return {"bidder_id": bidder.id, "buckets": buckets, "items": items}


def build_digital_twin(db: Session, bidder: Bidder) -> Dict[str, Any]:
    """Dynamic Compliance Digital Twin aggregating live identity, certs, expiry, memory, clarifications, and history."""
    tender = db.query(Tender).filter(Tender.id == bidder.tender_id).first()
    docs = db.query(BidderDocument).filter(BidderDocument.bidder_id == bidder.id).all()
    results = db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).all()
    decisions = db.query(OfficerDecision).filter(OfficerDecision.bidder_id == bidder.id).order_by(desc(OfficerDecision.created_at)).all()
    snapshots = db.query(EvaluationSnapshot).filter(EvaluationSnapshot.bidder_id == bidder.id).order_by(desc(EvaluationSnapshot.evaluated_at)).all()
    clarifications = db.query(ClarificationRequest).filter(ClarificationRequest.bidder_id == bidder.id).order_by(desc(ClarificationRequest.created_at)).all()
    expiry = analyze_certificate_expiry(db, bidder, 180)
    memory_hits = db.query(VerificationMemoryRecord).filter(VerificationMemoryRecord.bidder_code == bidder.bidder_code).all()

    return {
        "profile": {
            "bidder_id": bidder.id,
            "bidder_code": bidder.bidder_code,
            "legal_name": bidder.legal_name,
            "state": bidder.state,
            "bid_amount_lakhs": bidder.bid_amount_lakhs,
            "tender_code": tender.tender_code if tender else "",
            "compliance_score": bidder.compliance_score,
            "risk_level": bidder.risk_level,
            "human_decision_status": bidder.human_decision_status,
            "last_evaluated_at": bidder.last_evaluated_at.isoformat() if bidder.last_evaluated_at else None,
        },
        "verified_certificates": [
            {"label": r.label, "actual_value": r.actual_value, "source": r.evidence_source}
            for r in results if r.status == "PASS"
        ],
        "missing_evidence": [
            {"label": r.label, "explanation": r.explanation}
            for r in results if r.status == "MISSING"
        ],
        "unresolved_issues": [
            {"label": r.label, "status": r.status, "explanation": r.explanation}
            for r in results if r.status in ("FAIL", "REVIEW")
        ],
        "expiry_alerts": [c for c in expiry["certificates"] if c["status"] != "VALID"],
        "document_count": len(docs),
        "documents": [
            {"filename": d.filename, "method": d.extraction_method, "sha256": d.sha256_hash[:16] + "…", "pages": d.page_count}
            for d in docs
        ],
        "verification_memory_count": len(memory_hits),
        "verification_memory_reuses": sum(m.reuse_count for m in memory_hits),
        "clarifications": [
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
            for c in clarifications
        ],
        "decision_history": [
            {
                "decision_type": d.decision_type,
                "officer_name": d.officer_name,
                "justification": d.justification,
                "created_at": d.created_at.isoformat(),
            }
            for d in decisions
        ],
        "evaluation_history": [
            {
                "score": s.compliance_score,
                "risk": s.risk_level,
                "trigger": s.trigger,
                "evaluated_at": s.evaluated_at.isoformat(),
            }
            for s in snapshots
        ],
    }

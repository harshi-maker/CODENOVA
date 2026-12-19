"""
Explainable Compliance Engine for BidVerify.

Illustrative prototype weights (configurable per tender):
- GST: 15, PAN/MCA21: 15, Udyam: 10, EPFO: 5, ESIC: 5,
- Local Content: 20, OEM Auth: 15, DigiLocker: 5, Debarment: 10 (Total: 100)

Formula:
Compliance Score = (Passed applicable weights / Total applicable weights) * 100

Risk rules (a high score NEVER overrides a failed mandatory check):
- LOW: All applicable checks pass.
- HIGH: One or more mandatory checks fail or required documents are missing.
- REVIEW: Unresolved verification, OCR uncertainty, portal failure, or uncertain applicability.
"""
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import (
    Bidder,
    EvaluationSnapshot,
    ExtractedField,
    Tender,
    TenderRequirement,
    VerificationResult,
)
from app.services.audit import record_audit_event
from app.services.mock_portals import query_mock_portal


def normalize_company_name(name: Optional[str]) -> str:
    """Normalize harmless formatting differences (punctuation, spacing, Pvt. Ltd. vs Private Limited)."""
    if not name:
        return ""
    s = name.lower().strip()
    s = re.sub(r"[.,]", " ", s)
    s = re.sub(r"\bpvt\b", "private", s)
    s = re.sub(r"\bltd\b", "limited", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _best_field(fields: List[ExtractedField], key: str) -> Optional[ExtractedField]:
    matches = [f for f in fields if f.field_key == key]
    if not matches:
        return None
    # Prefer officer-corrected value, otherwise highest confidence newest
    corrected = [f for f in matches if f.officer_corrected_value]
    if corrected:
        return corrected[-1]
    return sorted(matches, key=lambda x: (x.confidence, x.id))[-1]


def _field_value(f: Optional[ExtractedField]) -> Optional[str]:
    if not f:
        return None
    return (f.officer_corrected_value if f.officer_corrected_value is not None else f.field_value)


def evaluate_bidder_compliance(
    db: Session,
    bidder: Bidder,
    tender: Tender,
    actor: str = "BidVerify Compliance Engine",
    trigger: str = "MANUAL_EVALUATION",
) -> Dict[str, Any]:
    fields = db.query(ExtractedField).filter(ExtractedField.bidder_id == bidder.id).all()
    reqs = (
        db.query(TenderRequirement)
        .filter(TenderRequirement.tender_id == tender.id)
        .order_by(TenderRequirement.id.asc())
        .all()
    )

    # Clear previous current results (EvaluationSnapshot preserves historical runs!)
    db.query(VerificationResult).filter(VerificationResult.bidder_id == bidder.id).delete()
    db.flush()

    def parse_pct(val: Optional[str], fallback: float) -> float:
        if not val:
            return fallback
        m = re.search(r"(\d+(?:\.\d+)?)", val)
        return float(m.group(1)) if m else fallback

    results: List[VerificationResult] = []
    expected_norm_name = normalize_company_name(bidder.legal_name)

    for req in reqs:
        status = "REVIEW"
        actual_val = None
        explanation = ""
        source = "Document Intelligence + MOCK Portal"
        portal_resp: Dict[str, Any] = {}
        doc_snip = None
        doc_fname = None
        doc_page = None

        # Only exclude from denominator when officer explicitly marked & confirmed NOT_APPLICABLE
        if req.mandatory_status == "NOT_APPLICABLE" and req.officer_confirmed:
            status = "NOT_APPLICABLE"
            actual_val = "Excluded by Officer"
            explanation = req.applicability_note or "Confirmed not applicable to this bidder by the procurement officer."
            source = "Officer Applicability Decision"

        elif req.req_key in ("GST", "PAN_MCA21", "UDYAM", "EPFO", "ESIC", "DIGILOCKER"):
            field_map = {
                "GST": ("gstin", "GSTN"),
                "PAN_MCA21": ("pan", "PAN_MCA21"),
                "UDYAM": ("udyam_number", "UDYAM"),
                "EPFO": ("epfo_number", "EPFO"),
                "ESIC": ("esic_number", "ESIC"),
                "DIGILOCKER": ("digilocker_ref", "DIGILOCKER"),
            }
            fkey, portal_name = field_map[req.req_key]
            ef = _best_field(fields, fkey)
            id_val = _field_value(ef)
            if ef:
                doc_snip = ef.snippet
                doc_fname = ef.source_filename
                doc_page = ef.page_number

            if not id_val:
                status = "MISSING"
                actual_val = "Not Submitted"
                explanation = f"Required {req.label} identifier was not found in submitted documents."
                source = "Document Intelligence"
            else:
                portal_resp = query_mock_portal(db, portal_name, id_val)
                source = portal_resp["source"]
                record_audit_event(
                    db,
                    actor=source,
                    event_type=f"PORTAL_CHECK_{portal_name}",
                    bidder_id=bidder.id,
                    tender_id=tender.id,
                    input_data={"identifier": id_val, "mock": True},
                    result_data={"status": portal_resp["status"], "registered_name": portal_resp.get("registered_company_name"), "reason": portal_resp.get("reason")},
                )

                pstatus = portal_resp["status"]
                reg_name = portal_resp.get("registered_company_name")
                reg_norm = normalize_company_name(reg_name)

                if pstatus == "PORTAL_UNAVAILABLE":
                    status = "REVIEW"
                    actual_val = f"{id_val} (Portal Outage)"
                    explanation = f"{portal_resp['reason']} Requires manual verification or retry once portal recovers."
                elif pstatus == "NOT_FOUND":
                    status = "FAIL"
                    actual_val = f"{id_val} (Not Found)"
                    explanation = portal_resp["reason"]
                elif pstatus == "EXPIRED":
                    status = "FAIL"
                    actual_val = f"{id_val} (Expired)"
                    explanation = portal_resp["reason"]
                elif pstatus == "MISMATCH":
                    status = "FAIL"
                    actual_val = f"{reg_name or id_val} (Mismatch)"
                    explanation = f"Company-name mismatch: submitted '{bidder.legal_name}' vs registry '{reg_name}'. {portal_resp['reason']}"
                elif reg_name and reg_norm != expected_norm_name:
                    status = "FAIL"
                    actual_val = f"{id_val} / Registry: {reg_name}"
                    explanation = (
                        f"Meaningful legal name discrepancy detected: bidder record '{bidder.legal_name}' "
                        f"does not match registry name '{reg_name}'. This is flagged for review, not assumed as fraud."
                    )
                elif pstatus == "ACTIVE":
                    if ef and ef.needs_review and not ef.officer_corrected_value:
                        status = "REVIEW"
                        actual_val = f"{id_val} (Low OCR Conf.)"
                        explanation = f"Registry matched, but document extraction confidence ({ef.confidence}) is below threshold."
                    else:
                        status = "PASS"
                        actual_val = f"{id_val} (Active)"
                        explanation = f"Verified active in {source}; legal name matches '{reg_name}'."
                else:
                    status = "REVIEW"
                    actual_val = f"{id_val} ({pstatus})"
                    explanation = portal_resp.get("reason", "Requires officer review.")

        elif req.req_key == "LOCAL_CONTENT":
            ef = _best_field(fields, "local_content_pct")
            raw_lc = _field_value(ef)
            min_pct = parse_pct(req.threshold_value, tender.min_local_content_pct)
            if ef:
                doc_snip = ef.snippet
                doc_fname = ef.source_filename
                doc_page = ef.page_number
            if not raw_lc:
                status = "MISSING"
                actual_val = "Not Declared"
                explanation = f"Make-in-India local-content declaration is missing (required ≥ {min_pct:.0f}%)."
                source = "Document Intelligence"
            else:
                m = re.search(r"(\d+(?:\.\d+)?)", raw_lc)
                if not m:
                    status = "REVIEW"
                    actual_val = raw_lc
                    explanation = "Could not parse numeric local-content percentage reliably."
                else:
                    actual_pct = float(m.group(1))
                    actual_val = f"{actual_pct:.1f}%"
                    if actual_pct >= min_pct:
                        status = "PASS"
                        explanation = f"Declared local content ({actual_pct:.1f}%) meets tender minimum ({min_pct:.0f}%)."
                    else:
                        status = "FAIL"
                        explanation = f"Insufficient local content: declared {actual_pct:.1f}% is below tender requirement of {min_pct:.0f}%."
                source = f"Document ({doc_fname or 'uploaded'})"

        elif req.req_key == "OEM_AUTH":
            ef_status = _best_field(fields, "oem_auth_status")
            ef_exp = _best_field(fields, "oem_expiry_date")
            oem_val = _field_value(ef_status)
            exp_val = _field_value(ef_exp)
            if ef_status:
                doc_snip = ef_status.snippet
                doc_fname = ef_status.source_filename
                doc_page = ef_status.page_number
            if not oem_val:
                status = "MISSING"
                actual_val = "Omitted / Missing"
                explanation = "OEM Authorization certificate / declaration was omitted from the submitted bid documents."
                source = "Document Intelligence"
            elif re.search(r"expired|invalid|revoked", oem_val, re.IGNORECASE):
                status = "FAIL"
                actual_val = oem_val
                explanation = f"OEM authorization marked as '{oem_val}'."
            elif exp_val and re.match(r"^\d{4}-\d{2}-\d{2}$", exp_val) and exp_val < datetime.now(timezone.utc).strftime("%Y-%m-%d"):
                status = "FAIL"
                actual_val = f"{oem_val} (Expired {exp_val})"
                explanation = f"OEM authorization expired on {exp_val}."
            else:
                status = "PASS"
                actual_val = f"{oem_val}" + (f" (Valid till {exp_val})" if exp_val else "")
                explanation = "Valid OEM authorization confirmed from submitted document."
                source = f"Document ({doc_fname or 'uploaded'})"

        elif req.req_key == "DEBARMENT":
            ef_pan = _best_field(fields, "pan")
            ef_decl = _best_field(fields, "debarment_declaration")
            pan_val = _field_value(ef_pan)
            decl_val = _field_value(ef_decl)
            if ef_decl:
                doc_snip = ef_decl.snippet
                doc_fname = ef_decl.source_filename
                doc_page = ef_decl.page_number

            portal_resp = query_mock_portal(db, "DEBARMENT", pan_val or f"DEMO-PAN-{bidder.bidder_code}")
            source = portal_resp["source"]
            record_audit_event(
                db,
                actor=source,
                event_type="PORTAL_CHECK_DEBARMENT",
                bidder_id=bidder.id,
                tender_id=tender.id,
                input_data={"identifier": pan_val or bidder.bidder_code, "mock": True},
                result_data={"status": portal_resp["status"], "reason": portal_resp.get("reason")},
            )
            if portal_resp["status"] == "DEBARRED":
                status = "FAIL"
                actual_val = "DEBARRED"
                explanation = portal_resp["reason"]
            elif portal_resp["status"] == "PORTAL_UNAVAILABLE":
                status = "REVIEW"
                actual_val = "Portal Outage"
                explanation = portal_resp["reason"]
            elif not decl_val:
                status = "REVIEW"
                actual_val = "Registry Clear (No Affidavit)"
                explanation = "Clear on mock debarment registry, but signed non-debarment affidavit snippet not found."
            else:
                status = "PASS"
                actual_val = "Clear / Not Debarred"
                explanation = "Clear on MOCK CPPP/GeM debarment registry and non-debarment declaration present."

        vr = VerificationResult(
            bidder_id=bidder.id,
            tender_id=tender.id,
            req_key=req.req_key,
            label=req.label,
            weight=req.weight,
            mandatory_status=req.mandatory_status,
            expected_value=req.threshold_value,
            actual_value=actual_val,
            status=status,
            evidence_source=source,
            explanation=explanation,
            doc_snippet=doc_snip,
            doc_filename=doc_fname,
            doc_page=doc_page,
            tender_clause=req.original_clause,
            portal_response=portal_resp,
        )
        db.add(vr)
        results.append(vr)

    db.flush()

    # Calculate explainable compliance score
    applicable = [r for r in results if r.status != "NOT_APPLICABLE"]
    total_applicable_w = sum(r.weight for r in applicable)
    passed_w = sum(r.weight for r in applicable if r.status == "PASS")
    score = round((passed_w / total_applicable_w) * 100.0, 1) if total_applicable_w > 0 else 0.0

    passed_c = sum(1 for r in results if r.status == "PASS")
    failed_c = sum(1 for r in results if r.status == "FAIL")
    missing_c = sum(1 for r in results if r.status == "MISSING")
    review_c = sum(1 for r in results if r.status == "REVIEW")
    na_c = sum(1 for r in results if r.status == "NOT_APPLICABLE")

    # Risk rules: high numerical score NEVER overrides a failed mandatory requirement
    mandatory_failed_or_missing = any(
        r.mandatory_status == "MANDATORY" and r.status in ("FAIL", "MISSING")
        for r in results
    )
    has_review = any(r.status == "REVIEW" for r in results)

    if mandatory_failed_or_missing:
        risk_level = "HIGH"
    elif has_review:
        risk_level = "REVIEW"
    elif failed_c == 0 and missing_c == 0 and review_c == 0:
        risk_level = "LOW"
    else:
        risk_level = "REVIEW"

    # AI-assisted advisory recommendation (never final decision)
    if risk_level == "LOW":
        ai_rec = (
            f"All {passed_c} applicable statutory checks passed ({score:.0f}%). "
            "AI recommends readiness for officer qualification review. Final sign-off rests with the Procurement Officer."
        )
    elif risk_level == "HIGH":
        flagged = [r.label for r in results if r.status in ("FAIL", "MISSING")]
        ai_rec = (
            f"HIGH risk ({score:.0f}%) due to failed/missing requirement(s): {', '.join(flagged)}. "
            + ("Also has unresolved REVIEW item(s). " if has_review else "")
            + "AI advises requesting clarification or reviewing mandatory non-compliance before any decision."
        )
    else:
        rev_items = [r.label for r in results if r.status == "REVIEW"]
        ai_rec = (
            f"Manual review required ({score:.0f}%): unresolved check(s) in {', '.join(rev_items)}. "
            "Officer verification recommended before final sign-off."
        )

    now = datetime.now(timezone.utc)
    bidder.compliance_score = score
    bidder.risk_level = risk_level
    bidder.passed_count = passed_c
    bidder.failed_count = failed_c
    bidder.missing_count = missing_c
    bidder.review_count = review_c
    bidder.na_count = na_c
    bidder.ai_recommendation = ai_rec
    bidder.last_evaluated_at = now

    snap = EvaluationSnapshot(
        bidder_id=bidder.id,
        tender_id=tender.id,
        compliance_score=score,
        risk_level=risk_level,
        passed_count=passed_c,
        failed_count=failed_c,
        missing_count=missing_c,
        review_count=review_c,
        na_count=na_c,
        trigger=trigger,
        summary={"passed_weight": passed_w, "total_applicable_weight": total_applicable_w},
        evaluated_at=now,
    )
    db.add(snap)
    db.flush()

    record_audit_event(
        db,
        actor=actor,
        event_type="COMPLIANCE_EVALUATION_COMPLETED",
        bidder_id=bidder.id,
        tender_id=tender.id,
        input_data={"trigger": trigger, "tender_code": tender.tender_code},
        result_data={
            "compliance_score": score,
            "risk_level": risk_level,
            "passed": passed_c,
            "failed": failed_c,
            "missing": missing_c,
            "review": review_c,
            "not_applicable": na_c,
        },
    )
    return {
        "compliance_score": score,
        "risk_level": risk_level,
        "passed_count": passed_c,
        "failed_count": failed_c,
        "missing_count": missing_c,
        "review_count": review_c,
        "na_count": na_c,
    }

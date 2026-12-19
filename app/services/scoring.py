"""
Transparent Compliance Scoring & Risk Assessment Engine.

Preserves final human decision authority:
All outputs are framed strictly as advisory recommendations with full
explainability (weights, per-category score, missing items, inconsistencies).
"""
from typing import Any, Dict, List

from app.models import BidDocument, Bidder, PortalVerification, Tender

WEIGHTS = {
    "GSTN": 20.0,
    "UDYAM": 15.0,
    "PAN_MCA21": 15.0,
    "EPFO_ESIC": 10.0,
    "DIGILOCKER": 10.0,
    "MII_LOCAL_CONTENT": 15.0,
    "OEM_AUTH": 10.0,
    "DEBARMENT": 5.0,  # Critical pass/fail gate in addition to weight
}


def compute_compliance(
    bidder: Bidder,
    tender: Tender,
    portal_checks: List[PortalVerification],
    documents: List[BidDocument],
) -> Dict[str, Any]:
    portal_map = {p.portal_name: p for p in portal_checks}
    missing_flags: List[Dict[str, Any]] = []
    inconsistencies: List[Dict[str, Any]] = []
    breakdown: Dict[str, Any] = {}

    # Aggregate document clauses and inconsistencies
    merged_clauses: Dict[str, Any] = {}
    for doc in documents:
        for k, v in (doc.extracted_clauses or {}).items():
            if v is not None and v is not False:
                merged_clauses[k] = v
        for issue in (doc.inconsistencies or []):
            inconsistencies.append({**issue, "source_document": doc.filename})

    # 1. Portal-backed categories
    for key in ["GSTN", "UDYAM", "PAN_MCA21", "EPFO_ESIC", "DIGILOCKER", "DEBARMENT"]:
        pv = portal_map.get(key)
        if not pv:
            cat_score = 0.0
            status = "NOT_CHECKED"
            note = "Automated verification has not been executed yet."
            missing_flags.append({
                "severity": "HIGH",
                "item": key,
                "message": f"{key} portal verification pending.",
            })
        else:
            cat_score = float(pv.score)
            status = pv.status
            note = pv.summary
            if status in ("FAILED", "NOT_FOUND"):
                missing_flags.append({
                    "severity": "CRITICAL" if key == "DEBARMENT" else "HIGH",
                    "item": key,
                    "message": pv.summary,
                })
            elif status == "WARNING":
                missing_flags.append({
                    "severity": "MEDIUM",
                    "item": key,
                    "message": pv.summary,
                })

        weight = WEIGHTS[key]
        breakdown[key] = {
            "label": {
                "GSTN": "GSTN Filings & Status",
                "UDYAM": "Udyam / MSME Verification",
                "PAN_MCA21": "PAN / MCA21 Corporate",
                "EPFO_ESIC": "EPFO / ESIC Statutory",
                "DIGILOCKER": "DigiLocker Vault Docs",
                "DEBARMENT": "Debarment / Watchlist",
            }[key],
            "weight": weight,
            "score": round(cat_score, 1),
            "weighted_points": round(cat_score * weight / 100.0, 2),
            "status": status,
            "note": note,
        }

    # 2. Make-in-India (MII) Local Content evaluation
    doc_mii = merged_clauses.get("mii_local_content_pct")
    effective_mii = doc_mii if doc_mii is not None else bidder.claimed_mii_pct
    if effective_mii >= tender.min_local_content_pct:
        if merged_clauses.get("ca_certified_mii"):
            mii_score = 100.0
            mii_status = "VERIFIED"
            mii_note = f"Local content {effective_mii}% meets tender minimum ({tender.min_local_content_pct}%); CA/UDIN certified."
        else:
            mii_score = 82.0
            mii_status = "WARNING"
            mii_note = f"Local content {effective_mii}% meets minimum ({tender.min_local_content_pct}%), but CA certificate not detected."
            missing_flags.append({
                "severity": "LOW",
                "item": "MII_CA_CERT",
                "message": "Chartered Accountant / UDIN certification for local content not attached.",
            })
    elif effective_mii >= 20.0:
        mii_score = 40.0
        mii_status = "WARNING"
        mii_note = f"Class-II ({effective_mii}%) is below tender minimum ({tender.min_local_content_pct}%)."
        missing_flags.append({
            "severity": "HIGH",
            "item": "MII_THRESHOLD",
            "message": mii_note,
        })
    else:
        mii_score = 0.0
        mii_status = "FAILED"
        mii_note = f"Non-local supplier ({effective_mii}%) fails minimum requirement ({tender.min_local_content_pct}%)."
        missing_flags.append({
            "severity": "HIGH",
            "item": "MII_THRESHOLD",
            "message": mii_note,
        })

    # Penalize internal MII contradiction
    if any(i.get("category") == "MII_INTERNAL_CONTRADICTION" for i in inconsistencies):
        mii_score = min(mii_score, 25.0)
        mii_status = "FAILED"
        mii_note += " Internal contradiction found between declaration and BOM."

    breakdown["MII_LOCAL_CONTENT"] = {
        "label": "Make-in-India Local Content",
        "weight": WEIGHTS["MII_LOCAL_CONTENT"],
        "score": round(mii_score, 1),
        "weighted_points": round(mii_score * WEIGHTS["MII_LOCAL_CONTENT"] / 100.0, 2),
        "status": mii_status,
        "note": mii_note,
    }

    # 3. OEM Authorization (MAF)
    if not tender.requires_oem_auth:
        oem_score = 100.0
        oem_status = "VERIFIED"
        oem_note = "OEM authorization not required for this tender."
    else:
        has_maf_ref = bool(merged_clauses.get("oem_maf_reference"))
        maf_expired = any(i.get("category") == "EXPIRED_OEM_MAF" for i in inconsistencies)
        if maf_expired:
            oem_score = 15.0
            oem_status = "FAILED"
            oem_note = "Submitted OEM Authorization (MAF) expired before tender deadline."
        elif has_maf_ref:
            oem_score = 100.0
            oem_status = "VERIFIED"
            oem_note = f"OEM Authorization verified (Ref: {merged_clauses['oem_maf_reference']})."
        elif bidder.oem_name:
            oem_score = 65.0
            oem_status = "WARNING"
            oem_note = f"OEM '{bidder.oem_name}' declared, but signed MAF letter not uploaded/parsed yet."
            missing_flags.append({
                "severity": "MEDIUM",
                "item": "OEM_MAF",
                "message": "Signed OEM Authorization (MAF) letter missing from parsed bid documents.",
            })
        else:
            oem_score = 0.0
            oem_status = "FAILED"
            oem_note = "Missing OEM name and Manufacturer Authorization Form (MAF)."
            missing_flags.append({
                "severity": "HIGH",
                "item": "OEM_MAF",
                "message": oem_note,
            })

    breakdown["OEM_AUTH"] = {
        "label": "OEM Authorization (MAF)",
        "weight": WEIGHTS["OEM_AUTH"],
        "score": round(oem_score, 1),
        "weighted_points": round(oem_score * WEIGHTS["OEM_AUTH"] / 100.0, 2),
        "status": oem_status,
        "note": oem_note,
    }

    total_score = sum(cat["weighted_points"] for cat in breakdown.values())

    # Apply small inconsistency penalty so contradictions visibly lower the score
    critical_inc = sum(1 for i in inconsistencies if i.get("severity") == "CRITICAL")
    high_inc = sum(1 for i in inconsistencies if i.get("severity") == "HIGH")
    penalty = min(20.0, critical_inc * 10.0 + high_inc * 5.0)
    final_score = max(0.0, min(100.0, round(total_score - penalty, 1)))

    # Debarment critical fail-safe gate
    debar_pv = portal_map.get("DEBARMENT")
    is_debarred = bool(debar_pv and debar_pv.raw_response.get("debarred"))
    if is_debarred:
        final_score = min(final_score, 18.0)

    # Risk Level & Advisory AI Recommendation
    if is_debarred or final_score < 45.0:
        risk_level = "CRITICAL" if is_debarred else "HIGH"
        recommendation = "RECOMMEND_DISQUALIFY"
    elif final_score < 68.0 or critical_inc > 0:
        risk_level = "HIGH"
        recommendation = "CLARIFICATION_REQUIRED"
    elif final_score < 84.0 or high_inc > 0:
        risk_level = "MEDIUM"
        recommendation = "CLARIFICATION_REQUIRED"
    else:
        risk_level = "LOW"
        recommendation = "RECOMMEND_QUALIFY"

    # Build concise, plain-language AI advisory summary
    if is_debarred:
        summary = (
            "CRITICAL GATE TRIGGERED: Entity matches active CPPP/GeM debarment registry. "
            "AI recommends DISQUALIFICATION. Final sign-off authority remains with the Procurement Officer."
        )
    elif recommendation == "RECOMMEND_QUALIFY":
        summary = (
            f"Strong statutory compliance ({final_score}/100, {risk_level} risk). "
            "Core portal checks (GSTN, MCA21, EPFO/ESIC, Debarment) and Make-in-India thresholds pass. "
            "AI advises recommending qualification, subject to Procurement Officer review."
        )
    elif recommendation == "CLARIFICATION_REQUIRED":
        flag_count = len(missing_flags)
        inc_count = len(inconsistencies)
        summary = (
            f"Conditional compliance ({final_score}/100, {risk_level} risk) with {flag_count} flag(s) "
            f"and {inc_count} document/portal inconsistency(ies). AI advises seeking formal clarification "
            "before final technical qualification."
        )
    else:
        summary = (
            f"Multiple critical statutory failures ({final_score}/100, {risk_level} risk). "
            "AI advises disqualification unless verifiable documentary remediation is permitted under GFR rules. "
            "Final decision rests solely with the Procurement Officer."
        )

    return {
        "compliance_score": final_score,
        "risk_level": risk_level,
        "ai_recommendation": recommendation,
        "ai_summary": summary,
        "missing_flags": missing_flags,
        "inconsistencies": inconsistencies,
        "score_breakdown": breakdown,
    }

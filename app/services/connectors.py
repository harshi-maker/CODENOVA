"""
Multi-portal Mock API Verification Connectors for GeM Bid Evaluation.

Simulates structured, deterministic checks against:
- Udyam / MSME Registration Portal
- GSTN (GST Taxpayer & Filing API)
- PAN / MCA21 Corporate Registry
- EPFO / ESIC Compliance Portal
- DigiLocker Cryptographic Certificate Vault
- CPPP / GeM Debarment & Holiday-Listing Registry

All mock responses include a SHA-256 digest and realistic latency metadata.
"""
import hashlib
import json
import time
from typing import Any, Dict, List

from app.models import Bidder, Tender


def _response_hash(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# Deterministic registry keyed by PAN so demo scenarios stay realistic and repeatable
MOCK_REGISTRY: Dict[str, Dict[str, Any]] = {
    # Bidder 1: Clean, compliant Indian MSME manufacturer
    "AABCB1234F": {
        "udyam": {
            "status": "VERIFIED",
            "enterprise_type": "Medium",
            "active": True,
            "nic_code": "26201 - Manufacture of computers and peripheral equipment",
            "registration_date": "2021-04-12",
            "verified_name": "BharatEdge Systems Pvt Ltd",
            "state": "Karnataka",
            "annual_turnover_lakhs": 1480.0,
        },
        "gstn": {
            "status": "VERIFIED",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": 12,
            "last_12_gstr1_filed": 12,
            "filing_delay_count": 0,
            "state_code": "29",
            "state_name": "Karnataka",
            "legal_name": "BharatEdge Systems Pvt Ltd",
            "address_match_score": 0.98,
        },
        "mca": {
            "status": "VERIFIED",
            "company_status": "Active",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2016,
            "directors": [
                {"name": "Ananya Deshmukh", "din": "07124891", "disqualified": False},
                {"name": "Raghavendra Kulkarni", "din": "07124892", "disqualified": False},
            ],
            "paid_up_capital_lakhs": 250.0,
        },
        "epfo_esic": {
            "status": "VERIFIED",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": 84,
            "last_ecr_month": "2026-11",
            "pending_dues_inr": 0,
        },
        "digilocker": {
            "status": "VERIFIED",
            "verified_docs": ["PAN_CARD", "GST_CERT", "UDYAM_CERT", "COI_MCA21", "OEM_MAF"],
            "missing_docs": [],
            "signature_valid": True,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
    # Bidder 2: Clarification needed (late GST filings, borderline MII, slight employee gap)
    "AADCV5678K": {
        "udyam": {
            "status": "VERIFIED",
            "enterprise_type": "Small",
            "active": True,
            "nic_code": "46511 - Wholesale of computers and computer peripheral equipment",
            "registration_date": "2022-08-19",
            "verified_name": "Vanguard Tech Solutions LLP",
            "state": "Maharashtra",
            "annual_turnover_lakhs": 420.0,
        },
        "gstn": {
            "status": "WARNING",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": 10,
            "last_12_gstr1_filed": 11,
            "filing_delay_count": 3,
            "state_code": "27",
            "state_name": "Maharashtra",
            "legal_name": "Vanguard Tech Solutions LLP",
            "address_match_score": 0.89,
            "note": "2 recent GSTR-3B filings pending for Sep-Oct 2026.",
        },
        "mca": {
            "status": "VERIFIED",
            "company_status": "Active",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2019,
            "directors": [
                {"name": "Vikramaditya Joshi", "din": "08445102", "disqualified": False},
                {"name": "Sneha Patil", "din": "08445103", "disqualified": False},
            ],
            "paid_up_capital_lakhs": 85.0,
        },
        "epfo_esic": {
            "status": "WARNING",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": 19,
            "last_ecr_month": "2026-09",
            "pending_dues_inr": 18400,
            "note": "Minor ECR payment delay detected for Oct-Nov 2026.",
        },
        "digilocker": {
            "status": "WARNING",
            "verified_docs": ["PAN_CARD", "GST_CERT", "UDYAM_CERT"],
            "missing_docs": ["OEM_MAF_DIGITALLY_SIGNED"],
            "signature_valid": True,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
    # Bidder 3: High risk (cancelled Udyam, suspended GST, director/turnover discrepancy)
    "AAECN9012M": {
        "udyam": {
            "status": "FAILED",
            "enterprise_type": "Micro",
            "active": False,
            "nic_code": "46909 - Other non-specialized wholesale trade",
            "registration_date": "2020-02-11",
            "verified_name": "NovaGrid Enterprises Pvt Ltd",
            "state": "Delhi",
            "annual_turnover_lakhs": 68.0,
            "note": "Udyam registration marked CANCELLED on 2026-05-14 due to non-updation.",
        },
        "gstn": {
            "status": "FAILED",
            "taxpayer_status": "Suspended",
            "last_12_gstr3b_filed": 5,
            "last_12_gstr1_filed": 6,
            "filing_delay_count": 7,
            "state_code": "07",
            "state_name": "Delhi",
            "legal_name": "NovaGrid Enterprises Pvt Ltd",
            "address_match_score": 0.61,
            "note": "GSTIN suspended under Rule 21A for continuous non-filing (6+ months).",
        },
        "mca": {
            "status": "WARNING",
            "company_status": "Active - Under Alert",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2023,
            "directors": [
                {"name": "Manish Malhotra", "din": "09512004", "disqualified": False},
                {"name": "Rajesh Khanna", "din": "09512005", "disqualified": False},
            ],
            "paid_up_capital_lakhs": 10.0,
            "note": "Annual return AOC-4 overdue for FY 2025-26.",
        },
        "epfo_esic": {
            "status": "FAILED",
            "epfo_active": True,
            "esic_active": False,
            "active_employees": 7,
            "last_ecr_month": "2026-04",
            "pending_dues_inr": 142500,
            "note": "ESIC coverage lapsed; headcount below tender threshold of 15.",
        },
        "digilocker": {
            "status": "WARNING",
            "verified_docs": ["PAN_CARD"],
            "missing_docs": ["UDYAM_ACTIVE_CERT", "GST_CLEARANCE", "CA_LOCAL_CONTENT_CERT"],
            "signature_valid": False,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
    # Bidder 4: Critical — Debarred vendor + Director cross-link hit
    "AAFCZ3456P": {
        "udyam": {
            "status": "NOT_FOUND",
            "enterprise_type": "N/A",
            "active": False,
            "note": "No Udyam registration found matching PAN/number.",
        },
        "gstn": {
            "status": "WARNING",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": 9,
            "last_12_gstr1_filed": 10,
            "filing_delay_count": 3,
            "state_code": "24",
            "state_name": "Gujarat",
            "legal_name": "Zenith Infra & Comms Ltd",
            "address_match_score": 0.82,
        },
        "mca": {
            "status": "FAILED",
            "company_status": "Under Strike-Off Proceeding",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2018,
            "directors": [
                {"name": "Suresh Nair", "din": "06223810", "disqualified": True},
            ],
            "paid_up_capital_lakhs": 50.0,
            "note": "Director DIN 06223810 flagged under Section 164(2) disqualification.",
        },
        "epfo_esic": {
            "status": "VERIFIED",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": 32,
            "last_ecr_month": "2026-10",
            "pending_dues_inr": 0,
        },
        "digilocker": {
            "status": "FAILED",
            "verified_docs": ["PAN_CARD"],
            "missing_docs": ["OEM_MAF", "MII_SELF_CERT", "NON_DEBARMENT_AFFIDAVIT"],
            "signature_valid": False,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "FAILED",
            "debarred": True,
            "watchlist_hits": 1,
            "director_cross_hits": 1,
            "debarment_reason": "Blacklisted by Ministry of Electronics & IT vide order MeitY/PROC/2025/412 for submitting forged OEM authorization.",
            "debarment_until": "2028-03-31",
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
    # Bidder 5 (Tender 2): Strong large OEM partner
    "AABCS7890R": {
        "udyam": {
            "status": "NOT_FOUND",
            "enterprise_type": "Large Enterprise (Non-MSME)",
            "active": False,
            "note": "Non-MSME large enterprise; EMD exemption not applicable.",
        },
        "gstn": {
            "status": "VERIFIED",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": 12,
            "last_12_gstr1_filed": 12,
            "filing_delay_count": 0,
            "state_code": "33",
            "state_name": "Tamil Nadu",
            "legal_name": "Shakti MedTech Diagnostics Ltd",
            "address_match_score": 0.99,
        },
        "mca": {
            "status": "VERIFIED",
            "company_status": "Active",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2012,
            "directors": [
                {"name": "Dr. Kavitha Subramanian", "din": "05192011", "disqualified": False},
                {"name": "Arjun Menon", "din": "05192012", "disqualified": False},
            ],
            "paid_up_capital_lakhs": 1200.0,
        },
        "epfo_esic": {
            "status": "VERIFIED",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": 215,
            "last_ecr_month": "2026-11",
            "pending_dues_inr": 0,
        },
        "digilocker": {
            "status": "VERIFIED",
            "verified_docs": ["PAN_CARD", "GST_CERT", "COI_MCA21", "ISO_13485", "OEM_MAF", "MII_CA_CERT"],
            "missing_docs": [],
            "signature_valid": True,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
    # Bidder 6 (Tender 2): Good MSME with DigiLocker doc missing
    "AAECM4411Q": {
        "udyam": {
            "status": "VERIFIED",
            "enterprise_type": "Small",
            "active": True,
            "nic_code": "26600 - Manufacture of irradiation, electromedical and electrotherapeutic equipment",
            "registration_date": "2021-11-03",
            "verified_name": "MedLine Precision Pvt Ltd",
            "state": "Telangana",
            "annual_turnover_lakhs": 540.0,
        },
        "gstn": {
            "status": "VERIFIED",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": 12,
            "last_12_gstr1_filed": 12,
            "filing_delay_count": 0,
            "state_code": "36",
            "state_name": "Telangana",
            "legal_name": "MedLine Precision Pvt Ltd",
            "address_match_score": 0.94,
        },
        "mca": {
            "status": "VERIFIED",
            "company_status": "Active",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2017,
            "directors": [
                {"name": "Prashanth Reddy", "din": "07823411", "disqualified": False},
            ],
            "paid_up_capital_lakhs": 110.0,
        },
        "epfo_esic": {
            "status": "VERIFIED",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": 46,
            "last_ecr_month": "2026-11",
            "pending_dues_inr": 0,
        },
        "digilocker": {
            "status": "WARNING",
            "verified_docs": ["PAN_CARD", "GST_CERT", "UDYAM_CERT", "COI_MCA21"],
            "missing_docs": ["MII_CA_CERT"],
            "signature_valid": True,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    },
}


def _synthesize_profile(bidder: Bidder) -> Dict[str, Any]:
    """Deterministic fallback generator for any newly created bidder not in MOCK_REGISTRY."""
    digest = int(hashlib.md5(bidder.pan.upper().encode()).hexdigest()[:6], 16)
    has_udyam = bool(bidder.udyam_number)
    gstr_count = 12 if digest % 3 != 0 else 10
    employees = 25 + (digest % 70)
    return {
        "udyam": {
            "status": "VERIFIED" if has_udyam else "NOT_FOUND",
            "enterprise_type": "Small" if has_udyam else "Non-MSME",
            "active": has_udyam,
            "verified_name": bidder.company_name,
            "state": bidder.state,
            "annual_turnover_lakhs": round(bidder.bid_amount_lakhs * 2.4, 1),
            "note": "Active Udyam registration verified." if has_udyam else "No Udyam ID submitted.",
        },
        "gstn": {
            "status": "VERIFIED" if gstr_count == 12 else "WARNING",
            "taxpayer_status": "Active",
            "last_12_gstr3b_filed": gstr_count,
            "last_12_gstr1_filed": 12,
            "filing_delay_count": 12 - gstr_count,
            "state_name": bidder.state,
            "legal_name": bidder.company_name,
            "address_match_score": 0.93,
        },
        "mca": {
            "status": "VERIFIED",
            "company_status": "Active",
            "pan_verified": True,
            "pan_gst_linked": True,
            "incorporation_year": 2018,
            "directors": [{"name": "Authorized Signatory", "din": "08900123", "disqualified": False}],
            "paid_up_capital_lakhs": 120.0,
        },
        "epfo_esic": {
            "status": "VERIFIED",
            "epfo_active": True,
            "esic_active": True,
            "active_employees": employees,
            "last_ecr_month": "2026-11",
            "pending_dues_inr": 0,
        },
        "digilocker": {
            "status": "VERIFIED",
            "verified_docs": ["PAN_CARD", "GST_CERT", "COI_MCA21"] + (["UDYAM_CERT"] if has_udyam else []),
            "missing_docs": [] if has_udyam else ["MII_CA_CERT"],
            "signature_valid": True,
            "issuer": "DigiLocker National Vault (Mock)",
        },
        "debarment": {
            "status": "VERIFIED",
            "debarred": False,
            "watchlist_hits": 0,
            "director_cross_hits": 0,
            "checked_lists": ["GeM Watchlist", "CPPP Debarred Vendors", "DoE Holiday List"],
        },
    }


def _score_portal(portal: str, data: Dict[str, Any], bidder: Bidder, tender: Tender) -> tuple[str, float, str]:
    if portal == "UDYAM":
        if data["status"] == "VERIFIED":
            return "VERIFIED", 100.0, f"Active {data['enterprise_type']} enterprise verified ({bidder.udyam_number})."
        if data["status"] == "NOT_FOUND":
            if bidder.claimed_msme_exemption:
                return "FAILED", 0.0, "Bidder claimed MSME exemption but no valid Udyam registration was found."
            return "WARNING", 70.0, "Non-MSME enterprise; no exemption claimed."
        return "FAILED", 15.0, data.get("note", "Udyam registration inactive or cancelled.")

    if portal == "GSTN":
        status = data["status"]
        filed = data.get("last_12_gstr3b_filed", 0)
        if data.get("taxpayer_status") == "Suspended":
            return "FAILED", 10.0, data.get("note", "GSTIN is suspended.")
        if status == "VERIFIED" and filed >= 12:
            return "VERIFIED", 100.0, f"Active GSTIN; 12/12 GSTR-3B filings on time ({data.get('state_name')})."
        return "WARNING", max(45.0, filed * 7.0), data.get("note", f"{filed}/12 GSTR-3B returns filed in last 12 months.")

    if portal == "PAN_MCA21":
        if data["status"] == "FAILED":
            return "FAILED", 15.0, data.get("note", "Company/Director flagged on MCA21.")
        if data["status"] == "WARNING":
            return "WARNING", 60.0, data.get("note", "MCA21 filing alert detected.")
        return "VERIFIED", 100.0, f"PAN-GST linked; company status Active (Inc. {data.get('incorporation_year')})."

    if portal == "EPFO_ESIC":
        emp = data.get("active_employees", 0)
        if data["status"] == "FAILED":
            return "FAILED", 20.0, data.get("note", f"EPFO/ESIC non-compliant ({emp} employees).")
        if emp < tender.min_employees:
            return "WARNING", 55.0, f"Active headcount ({emp}) is below tender requirement ({tender.min_employees})."
        if data["status"] == "WARNING":
            return "WARNING", 72.0, data.get("note", "Minor statutory challan delay detected.")
        return "VERIFIED", 100.0, f"EPFO & ESIC active with {emp} employees and zero pending dues."

    if portal == "DIGILOCKER":
        missing = data.get("missing_docs", [])
        if data["status"] == "FAILED":
            return "FAILED", 20.0, f"Digital signature invalid; missing {len(missing)} required certificates."
        if missing:
            return "WARNING", max(50.0, 90.0 - len(missing) * 15.0), f"Verified core docs; missing: {', '.join(missing)}."
        return "VERIFIED", 100.0, f"All {len(data.get('verified_docs', []))} certificates verified with valid digital signatures."

    if portal == "DEBARMENT":
        if data.get("debarred"):
            return "FAILED", 0.0, data.get("debarment_reason", "Entity found on CPPP/GeM debarment list.")
        return "VERIFIED", 100.0, "Clear across GeM Watchlist, CPPP Debarred Vendors & DoE Holiday List."

    return "WARNING", 50.0, "Unknown portal check."


def run_all_portal_checks(bidder: Bidder, tender: Tender) -> List[Dict[str, Any]]:
    """Run all 6 simulated statutory portal API connectors and return structured results."""
    profile = MOCK_REGISTRY.get(bidder.pan.upper()) or _synthesize_profile(bidder)

    portal_map = [
        ("UDYAM", bidder.udyam_number or "N/A", profile["udyam"]),
        ("GSTN", bidder.gstin, profile["gstn"]),
        ("PAN_MCA21", bidder.cin or bidder.pan, profile["mca"]),
        ("EPFO_ESIC", bidder.epfo_code or "N/A", profile["epfo_esic"]),
        ("DIGILOCKER", f"DL-{bidder.pan}", profile["digilocker"]),
        ("DEBARMENT", bidder.pan, profile["debarment"]),
    ]

    results: List[Dict[str, Any]] = []
    for portal_name, ref_id, payload in portal_map:
        start = time.perf_counter()
        status, score, summary = _score_portal(portal_name, payload, bidder, tender)
        # Small deterministic pseudo-latency representing realistic external API round-trips
        base_ms = 85 + (int(hashlib.sha1(f"{bidder.pan}:{portal_name}".encode()).hexdigest()[:3], 16) % 210)
        elapsed_ms = max(base_ms, int((time.perf_counter() - start) * 1000))
        results.append({
            "portal_name": portal_name,
            "reference_id": ref_id,
            "status": status,
            "score": round(score, 1),
            "summary": summary,
            "raw_response": payload,
            "response_hash": _response_hash(payload),
            "latency_ms": elapsed_ms,
        })
    return results

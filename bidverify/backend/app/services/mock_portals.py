"""
Mock Government Portal API Connectors.
Clearly labeled MOCK — simulates GSTN, Udyam/MSME, PAN/MCA21, EPFO, ESIC,
DigiLocker, and Debarment registry screening using fictional DEMO-* records.
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models import PortalRegistryRecord

PORTAL_LABELS = {
    "GSTN": "MOCK GSTN Portal API",
    "UDYAM": "MOCK Udyam/MSME Portal API",
    "PAN_MCA21": "MOCK PAN & MCA21 Registry API",
    "EPFO": "MOCK EPFO Portal API",
    "ESIC": "MOCK ESIC Portal API",
    "DIGILOCKER": "MOCK DigiLocker Vault API",
    "DEBARMENT": "MOCK CPPP/GeM Debarment Registry API",
}


def query_mock_portal(
    db: Session,
    portal: str,
    identifier: Optional[str],
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    portal_key = portal.upper()
    source = PORTAL_LABELS.get(portal_key, f"MOCK {portal_key} API")

    if not identifier or not identifier.strip():
        return {
            "mock": True,
            "portal": portal_key,
            "identifier": identifier,
            "status": "NOT_FOUND",
            "registered_company_name": None,
            "source": source,
            "timestamp": now_iso,
            "reason": f"No identifier provided for {portal_key} verification.",
            "details": {},
        }

    norm_id = identifier.strip().upper()
    rec = (
        db.query(PortalRegistryRecord)
        .filter(PortalRegistryRecord.portal == portal_key, PortalRegistryRecord.identifier == norm_id)
        .first()
    )
    if not rec:
        return {
            "mock": True,
            "portal": portal_key,
            "identifier": norm_id,
            "status": "NOT_FOUND",
            "registered_company_name": None,
            "source": source,
            "timestamp": now_iso,
            "reason": f"No matching record found in {source} for '{norm_id}'.",
            "details": {},
        }

    if rec.status == "OUTAGE":
        return {
            "mock": True,
            "portal": portal_key,
            "identifier": norm_id,
            "status": "PORTAL_UNAVAILABLE",
            "registered_company_name": None,
            "source": source,
            "timestamp": now_iso,
            "reason": rec.reason or f"Simulated outage: {source} timed out (HTTP 503).",
            "details": {"http_status": 503, "retry_recommended": True},
        }

    return {
        "mock": True,
        "portal": portal_key,
        "identifier": norm_id,
        "status": rec.status,
        "registered_company_name": rec.registered_company_name,
        "source": source,
        "timestamp": now_iso,
        "reason": rec.reason or "Record retrieved from seeded fictional mock registry.",
        "details": rec.details or {},
    }

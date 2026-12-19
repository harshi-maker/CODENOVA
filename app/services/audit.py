import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models import AuditLog

GENESIS_HASH = "0" * 64


def _canonical_hash(
    sequence_no: int,
    actor_type: str,
    actor_name: str,
    action: str,
    outcome: str,
    tender_id: Optional[int],
    bidder_id: Optional[int],
    details: Dict[str, Any],
    prev_hash: str,
    timestamp_iso: str,
) -> str:
    payload = {
        "sequence_no": sequence_no,
        "actor_type": actor_type,
        "actor_name": actor_name,
        "action": action,
        "outcome": outcome,
        "tender_id": tender_id,
        "bidder_id": bidder_id,
        "details": details,
        "prev_hash": prev_hash,
        "created_at": timestamp_iso,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_audit_event(
    db: Session,
    actor_type: str,
    actor_name: str,
    action: str,
    outcome: str,
    details: Optional[Dict[str, Any]] = None,
    tender_id: Optional[int] = None,
    bidder_id: Optional[int] = None,
) -> AuditLog:
    """Append an immutable, SHA-256 hash-chained event to the audit trail."""
    last_event = db.query(AuditLog).order_by(desc(AuditLog.sequence_no)).first()
    next_seq = (last_event.sequence_no + 1) if last_event else 1
    prev_hash = last_event.event_hash if last_event else GENESIS_HASH
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    safe_details = details or {}

    event_hash = _canonical_hash(
        sequence_no=next_seq,
        actor_type=actor_type,
        actor_name=actor_name,
        action=action,
        outcome=outcome,
        tender_id=tender_id,
        bidder_id=bidder_id,
        details=safe_details,
        prev_hash=prev_hash,
        timestamp_iso=now_iso,
    )

    entry = AuditLog(
        sequence_no=next_seq,
        tender_id=tender_id,
        bidder_id=bidder_id,
        actor_type=actor_type,
        actor_name=actor_name,
        action=action,
        outcome=outcome,
        details=safe_details,
        prev_hash=prev_hash,
        event_hash=event_hash,
        created_at=now,
    )
    db.add(entry)
    db.flush()
    return entry


def verify_audit_chain(db: Session) -> Dict[str, Any]:
    """Recompute the entire SHA-256 hash chain to verify tamper-evidence."""
    events = db.query(AuditLog).order_by(AuditLog.sequence_no.asc()).all()
    if not events:
        return {
            "valid": True,
            "total_events": 0,
            "checked_events": 0,
            "broken_at_sequence": None,
            "latest_hash": GENESIS_HASH,
            "message": "Audit ledger is empty and intact.",
        }

    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(events, start=1):
        if ev.sequence_no != idx or ev.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_events": len(events),
                "checked_events": idx,
                "broken_at_sequence": ev.sequence_no,
                "latest_hash": expected_prev,
                "message": f"Chain break detected at sequence #{ev.sequence_no}: prev_hash mismatch.",
            }
        # Normalize timezone representation for deterministic recomputation
        created_at = ev.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        recomputed = _canonical_hash(
            sequence_no=ev.sequence_no,
            actor_type=ev.actor_type,
            actor_name=ev.actor_name,
            action=ev.action,
            outcome=ev.outcome,
            tender_id=ev.tender_id,
            bidder_id=ev.bidder_id,
            details=ev.details or {},
            prev_hash=ev.prev_hash,
            timestamp_iso=created_at.isoformat(),
        )
        if recomputed != ev.event_hash:
            return {
                "valid": False,
                "total_events": len(events),
                "checked_events": idx,
                "broken_at_sequence": ev.sequence_no,
                "latest_hash": ev.event_hash,
                "message": f"Payload tampering detected at sequence #{ev.sequence_no}: hash mismatch.",
            }
        expected_prev = ev.event_hash

    return {
        "valid": True,
        "total_events": len(events),
        "checked_events": len(events),
        "broken_at_sequence": None,
        "latest_hash": expected_prev,
        "message": f"All {len(events)} audit events cryptographically verified (SHA-256 chain intact).",
    }

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import AuditEvent

GENESIS_HASH = "0" * 64


def canonical_event_hash(
    sequence_no: int,
    timestamp_iso: str,
    actor: str,
    bidder_id: Optional[int],
    tender_id: Optional[int],
    event_type: str,
    input_data: Dict[str, Any],
    result_data: Dict[str, Any],
    prev_hash: str,
) -> str:
    payload = {
        "sequence_no": sequence_no,
        "timestamp": timestamp_iso,
        "actor": actor,
        "bidder_id": bidder_id,
        "tender_id": tender_id,
        "event_type": event_type,
        "input_data": input_data,
        "result_data": result_data,
        "prev_hash": prev_hash,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_audit_event(
    db: Session,
    actor: str,
    event_type: str,
    input_data: Optional[Dict[str, Any]] = None,
    result_data: Optional[Dict[str, Any]] = None,
    bidder_id: Optional[int] = None,
    tender_id: Optional[int] = None,
) -> AuditEvent:
    last = db.query(AuditEvent).order_by(desc(AuditEvent.sequence_no)).first()
    seq = (last.sequence_no + 1) if last else 1
    prev_hash = last.event_hash if last else GENESIS_HASH
    now = datetime.now(timezone.utc)
    safe_in = input_data or {}
    safe_out = result_data or {}

    event_hash = canonical_event_hash(
        sequence_no=seq,
        timestamp_iso=now.isoformat(),
        actor=actor,
        bidder_id=bidder_id,
        tender_id=tender_id,
        event_type=event_type,
        input_data=safe_in,
        result_data=safe_out,
        prev_hash=prev_hash,
    )
    ev = AuditEvent(
        sequence_no=seq,
        timestamp=now,
        actor=actor,
        bidder_id=bidder_id,
        tender_id=tender_id,
        event_type=event_type,
        input_data=safe_in,
        result_data=safe_out,
        prev_hash=prev_hash,
        event_hash=event_hash,
    )
    db.add(ev)
    db.flush()
    return ev


def verify_chain_records(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not records:
        return {
            "valid": True,
            "total_events": 0,
            "broken_at_sequence": None,
            "latest_hash": GENESIS_HASH,
            "message": "Audit ledger is empty and intact.",
        }

    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(records, start=1):
        if ev["sequence_no"] != idx or ev["prev_hash"] != expected_prev:
            return {
                "valid": False,
                "total_events": len(records),
                "broken_at_sequence": ev["sequence_no"],
                "latest_hash": expected_prev,
                "message": f"Hash chain break at sequence #{ev['sequence_no']} (prev_hash mismatch).",
            }
        recomputed = canonical_event_hash(
            sequence_no=ev["sequence_no"],
            timestamp_iso=ev["timestamp_iso"],
            actor=ev["actor"],
            bidder_id=ev["bidder_id"],
            tender_id=ev["tender_id"],
            event_type=ev["event_type"],
            input_data=ev["input_data"],
            result_data=ev["result_data"],
            prev_hash=ev["prev_hash"],
        )
        if recomputed != ev["event_hash"]:
            return {
                "valid": False,
                "total_events": len(records),
                "broken_at_sequence": ev["sequence_no"],
                "latest_hash": ev["event_hash"],
                "message": f"SHA-256 tamper detected at sequence #{ev['sequence_no']} ({ev['event_type']}).",
            }
        expected_prev = ev["event_hash"]

    return {
        "valid": True,
        "total_events": len(records),
        "broken_at_sequence": None,
        "latest_hash": expected_prev,
        "message": f"All {len(records)} audit events cryptographically verified (SHA-256 chain intact).",
    }


def serialize_event_for_verify(ev: AuditEvent) -> Dict[str, Any]:
    ts = ev.timestamp
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return {
        "sequence_no": ev.sequence_no,
        "timestamp_iso": ts.isoformat(),
        "actor": ev.actor,
        "bidder_id": ev.bidder_id,
        "tender_id": ev.tender_id,
        "event_type": ev.event_type,
        "input_data": ev.input_data or {},
        "result_data": ev.result_data or {},
        "prev_hash": ev.prev_hash,
        "event_hash": ev.event_hash,
    }


def verify_audit_chain(db: Session) -> Dict[str, Any]:
    events = db.query(AuditEvent).order_by(AuditEvent.sequence_no.asc()).all()
    return verify_chain_records([serialize_event_for_verify(e) for e in events])


def simulate_tamper_in_copy(db: Session) -> Dict[str, Any]:
    """
    Copies the live ledger into memory, alters one event inside the isolated copy,
    and runs chain verification to demonstrate tamper detection safely.
    """
    events = db.query(AuditEvent).order_by(AuditEvent.sequence_no.asc()).all()
    if not events:
        return {"valid": False, "message": "No audit events available to test.", "live_db_modified": False}

    copy_records = [serialize_event_for_verify(e) for e in events]
    target_idx = min(len(copy_records) - 1, max(0, len(copy_records) // 2))
    original_event_type = copy_records[target_idx]["event_type"]
    copy_records[target_idx]["result_data"] = {
        **copy_records[target_idx]["result_data"],
        "tampered_field": "ALTERED_IN_ISOLATED_TEST_COPY",
    }

    verification = verify_chain_records(copy_records)
    return {
        "dry_run_isolated_copy": True,
        "live_db_modified": False,
        "altered_sequence_no": copy_records[target_idx]["sequence_no"],
        "altered_event_type": original_event_type,
        "verification_result": verification,
        "production_note": (
            "Prototype demonstrates SHA-256 hash chaining in SQL. Production-level immutability "
            "requires append-only WORM storage, trusted external checkpoints/anchoring, strict IAM/RBAC, "
            "and database-level REVOKE UPDATE/DELETE permissions."
        ),
    }

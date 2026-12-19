"""End-to-end API verification tests for the GeM Compliance Engine."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def run_tests():
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "ok"

        # 2. Dashboard summary
        r = client.get("/api/dashboard/summary")
        assert r.status_code == 200
        summary = r.json()
        assert summary["total_tenders"] >= 2
        assert summary["total_bidders"] >= 6
        assert summary["audit_chain_valid"] is True

        # 3. Tenders & Bidders
        tenders = client.get("/api/tenders").json()
        t1_id = tenders[0]["id"]
        bidders = client.get(f"/api/tenders/{t1_id}/bidders").json()
        assert len(bidders) >= 4
        by_name = {b["company_name"]: b for b in bidders}

        assert by_name["BharatEdge Systems Pvt Ltd"]["risk_level"] == "LOW"
        assert by_name["NovaGrid Enterprises Pvt Ltd"]["inconsistencies_count"] >= 2
        assert by_name["Zenith Infra & Comms Ltd"]["risk_level"] == "CRITICAL"

        # 4. Verify multi-portal checks for a bidder
        be_id = by_name["BharatEdge Systems Pvt Ltd"]["id"]
        detail = client.get(f"/api/bidders/{be_id}").json()
        portals = {p["portal_name"] for p in detail["portal_checks"]}
        assert portals == {"UDYAM", "GSTN", "PAN_MCA21", "EPFO_ESIC", "DIGILOCKER", "DEBARMENT"}

        # 5. Parse text document with MII contradiction
        doc_resp = client.post(
            f"/api/bidders/{be_id}/documents/parse-text",
            json={
                "filename": "test_contradiction.txt",
                "text": (
                    "Bid Number: GEM/2026/B/8841203. "
                    "Local content is 65%. BOM local content: 32%. "
                    "PAN: AABCB1234F."
                ),
            },
        )
        assert doc_resp.status_code == 200, doc_resp.text
        parsed = doc_resp.json()
        assert any(i["category"] == "MII_INTERNAL_CONTRADICTION" for i in parsed["inconsistencies"])

        # 6. Procurement Officer final sign-off (with human override check)
        signoff = client.post(
            f"/api/bidders/{be_id}/decision",
            json={
                "decision": "CLARIFICATION_SOUGHT",
                "officer_name": "Dr. R. Venkatesh",
                "officer_designation": "Deputy Director (Procurement)",
                "remarks": "Requesting revised CA-certified BOM sheet to resolve local content discrepancy.",
            },
        )
        assert signoff.status_code == 200, signoff.text
        s_data = signoff.json()
        assert s_data["officer_decision"] == "CLARIFICATION_SOUGHT"
        assert s_data["officer_name"] == "Dr. R. Venkatesh"

        # 7. Sample PDF download
        sample_list = client.get("/api/sample-docs").json()["files"]
        assert "bharatedge_mii_maf.pdf" in sample_list
        pdf_r = client.get("/api/sample-docs/bharatedge_mii_maf.pdf")
        assert pdf_r.status_code == 200 and pdf_r.content[:4] == b"%PDF"

        # 8. Verify SHA-256 immutable audit chain integrity
        verify = client.get("/api/audit-logs/verify").json()
        assert verify["valid"] is True, verify
        assert verify["total_events"] >= 30

        print(f"ALL TESTS PASSED! Audit chain verified ({verify['total_events']} SHA-256 events).")


if __name__ == "__main__":
    run_tests()

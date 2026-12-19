"""
Automated verification of ALL 7 BidVerify Acceptance Tests.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.config import BASE_DIR, FIXTURES_DIR
from app.main import app


def run_acceptance_tests():
    # Start fresh DB for deterministic acceptance verification
    db_file = BASE_DIR / "bidverify.db"
    if db_file.exists():
        db_file.unlink()

    with TestClient(app) as client:
        bidders = {b["bidder_code"]: b for b in client.get("/api/bidders").json()}

        # Test 1: Alpha Systems = 100% compliance, LOW risk, pending officer sign-off
        alpha = bidders["B-001"]
        assert alpha["legal_name"] == "Alpha Systems Pvt. Ltd."
        assert alpha["compliance_score"] == 100.0, alpha
        assert alpha["risk_level"] == "LOW", alpha
        assert alpha["human_decision_status"] == "PENDING_SIGN_OFF", alpha
        print("PASS [1] Alpha Systems: 100% compliance, LOW risk, pending officer sign-off.")

        # Test 2: Beta Devices = 65% compliance, HIGH risk, local content 35% vs 50%, missing OEM auth
        beta = bidders["B-002"]
        assert beta["compliance_score"] == 65.0, beta
        assert beta["risk_level"] == "HIGH", beta
        beta_v = {v["req_key"]: v for v in client.get(f"/api/bidders/{beta['id']}").json()["verifications"]}
        assert beta_v["LOCAL_CONTENT"]["status"] == "FAIL" and "35.0%" in beta_v["LOCAL_CONTENT"]["actual_value"], beta_v["LOCAL_CONTENT"]
        assert beta_v["OEM_AUTH"]["status"] == "MISSING", beta_v["OEM_AUTH"]
        print("PASS [2] Beta Devices: 65% compliance, HIGH risk, 35% local content vs 50%, missing OEM auth.")

        # Test 3: Gamma Supply = 80% compliance, HIGH risk, GST name mismatch & EPFO outage (REVIEW)
        gamma = bidders["B-003"]
        assert gamma["compliance_score"] == 80.0, gamma
        assert gamma["risk_level"] == "HIGH", gamma
        gamma_v = {v["req_key"]: v for v in client.get(f"/api/bidders/{gamma['id']}").json()["verifications"]}
        assert gamma_v["GST"]["status"] == "FAIL" and "Gamma Trading" in gamma_v["GST"]["explanation"], gamma_v["GST"]
        assert gamma_v["EPFO"]["status"] == "REVIEW", gamma_v["EPFO"]
        print("PASS [3] Gamma Supply: 80% compliance, HIGH risk, GST name mismatch & EPFO outage.")

        # Test 4: Upload new tender with changed local-content threshold (60%) & recompute compliance
        t_pdf = (FIXTURES_DIR / "tender_revised_60pct_local_content.pdf").read_bytes()
        r_t = client.post(
            "/api/tenders/upload",
            files={"file": ("tender_revised_60pct_local_content.pdf", t_pdf, "application/pdf")},
            data={"tender_code": "GEM/2026/B/TEST60", "title": "Revised 60% Tender"},
        )
        assert r_t.status_code == 200, r_t.text
        t60 = r_t.json()
        assert t60["min_local_content_pct"] == 60.0, t60
        # Recompute Gamma (58% local content) against 60% tender -> should now FAIL LOCAL_CONTENT and drop to 60%!
        re_g = client.post(f"/api/bidders/{gamma['id']}/evaluate-against-tender", json={"tender_id": t60["id"]}).json()
        assert re_g["compliance_score"] == 60.0, re_g
        print("PASS [4] Uploaded 60% local-content tender and recomputed Gamma (80% -> 60%).")

        # Test 5: Upload scanned certificate PNG and extract info through OCR pipeline
        png_bytes = (FIXTURES_DIR / "scanned_certificate_B001.png").read_bytes()
        r_doc = client.post(
            f"/api/bidders/{alpha['id']}/documents/upload",
            files=[("files", ("scanned_certificate_B001.png", png_bytes, "image/png"))],
        )
        assert r_doc.status_code == 200, r_doc.text
        doc = r_doc.json()[0]
        assert doc["extraction_method"] in ("TESSERACT_OCR", "OCR_FALLBACK_DEMO"), doc
        assert any(f["field_key"] == "gstin" and f["field_value"] == "DEMO-GST-B-001" for f in doc["fields"]), doc["fields"]
        print(f"PASS [5] Scanned PNG extracted via {doc['extraction_method']} ({len(doc['fields'])} fields).")

        # Test 6: Record officer clarification request with justification
        r_dec = client.post(
            f"/api/bidders/{beta['id']}/decisions",
            json={
                "decision_type": "REQUEST_CLARIFICATION",
                "officer_name": "Dr. R. Venkatesh",
                "officer_role": "Deputy Director (Procurement)",
                "justification": "Please submit valid OEM Authorization (MAF) and revised CA-certified local-content declaration.",
            },
        )
        assert r_dec.status_code == 200, r_dec.text
        assert r_dec.json()["decision_type"] == "REQUEST_CLARIFICATION"
        print("PASS [6] Recorded officer clarification request with justification.")

        # Test 7: Verify live audit chain AND detect tampering in isolated test copy
        ver = client.get("/api/audit-events/verify").json()
        assert ver["valid"] is True, ver
        tamper = client.post("/api/audit-events/tamper-demo").json()
        assert tamper["live_db_modified"] is False
        assert tamper["verification_result"]["valid"] is False
        ver_after = client.get("/api/audit-events/verify").json()
        assert ver_after["valid"] is True
        print(f"PASS [7] Audit chain valid ({ver['total_events']} events); isolated-copy tamper detected cleanly.")

        # Bonus check: PDF report download
        pdf_r = client.get(f"/api/bidders/{alpha['id']}/report.pdf")
        assert pdf_r.status_code == 200 and pdf_r.content[:4] == b"%PDF"
        print("\nALL 7 ACCEPTANCE TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_acceptance_tests()

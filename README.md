<<<<<<< HEAD
# GeM AI-Assisted Bid Compliance Engine

An AI-assisted procurement compliance verification system for **Government e-Marketplace (GeM)** tenders that automates statutory checks, document clause extraction, inconsistency detection, and risk scoring while **preserving final human Procurement Officer decision authority** via a tamper-evident SHA-256 audit trail.

## Features

1. **Multi-Portal API Verification Connectors (`app/services/connectors.py`)**
   - Simulates automated checks against **Udyam/MSME**, **GSTN**, **PAN/MCA21**, **EPFO/ESIC**, **DigiLocker**, and **CPPP/GeM Debarment Watchlists**.
   - Returns structured status, score, latency, SHA-256 response hash, and raw JSON payloads.
2. **AI Document OCR / NLP Parser (`app/services/doc_parser.py`)**
   - Parses uploaded **PDF / TXT / MD / CSV** files (with OCR fallback stub for scanned/image files) or pasted declaration text.
   - Extracts Make-in-India (MII) local content %, supplier class, OEM Authorization (MAF) ref & expiry, GeM bid reference, turnover, EMD exemption claims, LD clause acceptance, and non-debarment declarations.
   - Cross-checks extracted clauses against portal records to surface contradictions (e.g., 64% MII declaration vs 34.5% BOM, expired MAF, invalid MSME exemption, false non-debarment affidavit).
3. **Explainable Compliance Scoring & Risk Dashboard (`app/services/scoring.py`, `static/`)**
   - Weighted 0–100 score across 8 compliance dimensions with a critical debarment fail-safe gate.
   - Outputs Bidder Risk Level (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), missing item flags, inconsistencies, and **advisory-only** AI recommendations.
4. **Immutable Audit Trail (`app/services/audit.py`)**
   - Append-only SQL table with **SHA-256 hash chaining** (`prev_hash` → `event_hash`).
   - Records every automated portal check, document parse, scoring run, and the **Procurement Officer's final qualification sign-off** (explicitly flagging human overrides).
   - Live `/api/audit-logs/verify` endpoint recomputes the entire chain to verify integrity.

## Quick Start (Windows / macOS / Linux)

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.
API docs (Swagger UI): **http://localhost:8000/docs**

### Using PostgreSQL (Optional)

By default, the app uses local SQLite (`gem_compliance.db`) for zero-config startup. To run against **PostgreSQL 16**:

```bash
docker compose up -d
set DATABASE_URL=postgresql+psycopg2://gem_user:gem_password@localhost:5432/gem_compliance
python -m uvicorn app.main:app --reload --port 8000
```

## Demo Scenarios Included

- **BharatEdge Systems Pvt Ltd** — Compliant Class-I MSME manufacturer (Low Risk, Advise Qualify).
- **Vanguard Tech Solutions LLP** — Pending GSTR-3B filings & minor EPFO delay (Medium Risk, Clarify).
- **NovaGrid Enterprises Pvt Ltd** — Cancelled Udyam, suspended GSTIN, MII declaration vs BOM contradiction, expired MAF (High Risk).
- **Zenith Infra & Comms Ltd** — Active CPPP/GeM debarment hit + false non-debarment affidavit (Critical Gate, Advise Disqualify).

## Run Tests

```bash
python tests/test_api.py
```
=======
# CODENOVA
AI-Powered Integrated Bid Compliance Verification Platform for GeM Procurement
>>>>>>> 4da7d339ab5d2310cf34a646ce26104dccf86f42

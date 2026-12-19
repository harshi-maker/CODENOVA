# BidVerify – AI-Assisted Procurement Compliance Engine

Complete full-stack procurement compliance verification engine built with **React + TypeScript + Tailwind CSS + Recharts** (frontend) and **FastAPI + SQLAlchemy + PostgreSQL + PyMuPDF + Tesseract OCR** (backend).

> **Honest Prototype Notice:** All government portal connectors are **MOCK** REST APIs backed by seeded fictional `DEMO-*` records. When Tesseract OCR binary is not installed on the host machine, scanned fixture PNGs use a clearly labeled `OCR_FALLBACK_DEMO` text layer rather than failing silently; real uploads use PyMuPDF and (when installed) Tesseract OCR.

## Directory Structure

```
bidverify/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI routes + 7 separate mock portal APIs
│   │   ├── models.py                # SQLAlchemy models (PostgreSQL-ready)
│   │   ├── schemas.py               # Pydantic request/response schemas
│   │   ├── seed.py                  # Fictional registry + Alpha/Beta/Gamma + fixtures
│   │   └── services/
│   │       ├── doc_extractor.py     # PyMuPDF + Tesseract OCR + clause/field extractor
│   │       ├── mock_portals.py      # MOCK GSTN/Udyam/PAN-MCA21/EPFO/ESIC/DigiLocker/Debarment
│   │       ├── compliance_engine.py # Weighted scoring, risk rules, name normalization
│   │       ├── audit.py             # SHA-256 hash chaining + isolated tamper demo
│   │       └── reports.py           # Official PDF compliance report generator
│   ├── fixtures/                    # Generated PDF tenders, bidder dossiers, scanned PNG
│   └── tests/test_acceptance.py     # All 7 acceptance tests
├── frontend/                        # React + TypeScript + Tailwind + Recharts
│   └── src/pages/                   # All 8 pages (Dashboard, Tenders, Bidders, Docs, Portals, Decision, Audit, Jury)
├── docker-compose.yml               # PostgreSQL 16
├── .env.example
└── start.ps1                        # One-click Windows launcher
```

## Quick Start

```powershell
# 1. Backend
cd bidverify\backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. Frontend (new terminal)
cd bidverify\frontend
npm install
npm run dev
```

Or run `./start.ps1` from `bidverify/`.

- **Frontend Dashboard:** http://localhost:5173
- **Backend API / Swagger Docs:** http://localhost:8000/docs

## Run Acceptance Tests

```powershell
cd bidverify\backend
python tests/test_acceptance.py
```

### Seeded Acceptance Test Results

1. **Alpha Systems Pvt. Ltd. (B-001):** `100%`, `LOW` risk, `PENDING_SIGN_OFF`
2. **Beta Devices Pvt. Ltd. (B-002):** `65%`, `HIGH` risk, local content `35.0%` vs `50%`, missing OEM authorization
3. **Gamma Supply Pvt. Ltd. (B-003):** `80%`, `HIGH` risk, GST name mismatch (`Gamma Trading Pvt. Ltd.`) + simulated EPFO outage (`REVIEW`)

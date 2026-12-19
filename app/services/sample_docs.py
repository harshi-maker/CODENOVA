"""Generates realistic sample PDF bid declaration files using ReportLab."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.config import SAMPLE_DOCS_DIR


def _write_pdf(filepath: Path, title: str, lines: list[str]) -> Path:
    c = canvas.Canvas(str(filepath), pagesize=A4)
    width, height = A4
    y = height - 60
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, title)
    y -= 26
    c.setFont("Helvetica", 10)
    for line in lines:
        if y < 60:
            c.showPage()
            y = height - 60
            c.setFont("Helvetica", 10)
        c.drawString(50, y, line)
        y -= 18
    c.save()
    return filepath


def ensure_sample_pdfs() -> dict[str, Path]:
    docs = {
        "bharatedge_mii_maf.pdf": (
            "GeM Technical Bid Declaration - BharatEdge Systems Pvt Ltd",
            [
                "Bid Number: GEM/2026/B/8841203",
                "Bidder Name: BharatEdge Systems Pvt Ltd",
                "PAN: AABCB1234F",
                "GSTIN: 29AABCB1234F1Z5",
                "Udyam Registration: UDYAM-KR-03-0041289",
                "----------------------------------------------------------------",
                "1. Make-in-India (MII) Self-Certification",
                "Local content is 68.5% (Class-I Local Supplier).",
                "BOM local content: 67.8% verified by Chartered Accountant (UDIN: 26123456ABCD1234).",
                "2. OEM Authorization Form (MAF)",
                "OEM Name: BharatEdge Hardware India",
                "MAF Ref: BE-OEM-2026-991",
                "MAF valid until: 2027-12-31",
                "3. Commercial & Statutory Declarations",
                "Annual turnover of INR 14.8 Cr in FY 2025-26.",
                "We claim EMD exemption under MSME Udyam guidelines.",
                "Delivery period: 45 days from award of contract.",
                "Warranty period: 3 years comprehensive onsite.",
                "Liquidated Damages (LD clause): We accept and comply with GeM GTC.",
                "Non-Debarment: We hereby declare that we are not debarred or blacklisted.",
            ],
        ),
        "vanguard_bid_declaration.pdf": (
            "GeM Technical Bid Declaration - Vanguard Tech Solutions LLP",
            [
                "Bid Number: GEM/2026/B/8841203",
                "Bidder Name: Vanguard Tech Solutions LLP",
                "PAN: AADCV5678K",
                "GSTIN: 27AADCV5678K1Z2",
                "Udyam Registration: UDYAM-MH-19-0089412",
                "----------------------------------------------------------------",
                "1. Make-in-India (MII) Self-Certification",
                "Local content is 52.0% (Class-I Local Supplier).",
                "2. OEM Authorization",
                "OEM Name: Apex Compute Corp",
                "MAF Ref: APX-MAF-2026-114",
                "MAF valid until: 2027-06-30",
                "3. Financial & Terms",
                "Annual turnover of INR 420 Lakhs.",
                "We claim exemption from EMD under MSME policy.",
                "Delivery period: 60 days from award.",
                "Warranty: 3 years.",
                "LD clause accepted. We are not blacklisted by any Govt agency.",
            ],
        ),
        "novagrid_contradiction.pdf": (
            "GeM Technical Bid Declaration - NovaGrid Enterprises Pvt Ltd",
            [
                "Bid Number: GEM/2026/B/8841203",
                "Bidder Name: NovaGrid Enterprises Pvt Ltd",
                "PAN: AAECN9012M",
                "GSTIN: 07AAECN9012M1Z9",
                "Udyam Registration: UDYAM-DL-01-0023199",
                "----------------------------------------------------------------",
                "1. Make-in-India (MII) Self-Certification",
                "Local content is 64.0% (Class-I Local Supplier).",
                "BOM local content: 34.5% (imported motherboard & chassis).",
                "2. OEM Authorization",
                "OEM Name: Generic Import Tech",
                "MAF Ref: GIT-OLD-2025-02",
                "MAF valid until: 2026-09-30",
                "3. Financial & Exemption Claims",
                "Annual turnover of INR 3.5 Cr (self-declared).",
                "We claim MSME EMD exemption.",
                "Non-debarment: We declare that we have never been blacklisted.",
            ],
        ),
        "zenith_affidavit.pdf": (
            "Non-Debarment Affidavit & Declaration - Zenith Infra & Comms Ltd",
            [
                "Bid Number: GEM/2026/B/8841203",
                "Bidder Name: Zenith Infra & Comms Ltd",
                "PAN: AAFCZ3456P",
                "GSTIN: 24AAFCZ3456P1Z1",
                "----------------------------------------------------------------",
                "Local content is 41.0%.",
                "We solemnly declare that our firm is not debarred and not blacklisted",
                "by any Central or State Government ministry or PSU.",
            ],
        ),
        "shakti_medtech_declaration.pdf": (
            "GeM Compliance Dossier - Shakti MedTech Diagnostics Ltd",
            [
                "Bid Number: GEM/2026/B/9014572",
                "Bidder Name: Shakti MedTech Diagnostics Ltd",
                "PAN: AABCS7890R",
                "GSTIN: 33AABCS7890R1Z8",
                "----------------------------------------------------------------",
                "Local content is 74.2% (Class-I Local Supplier).",
                "BOM local content: 74.0% verified by Chartered Accountant (UDIN: 26789012WXYZ9876).",
                "OEM Name: Shakti MedTech Diagnostics Ltd",
                "MAF Ref: SMD-OEM-2026-501",
                "MAF valid until: 2028-03-31",
                "Annual turnover of INR 48 Cr.",
                "Delivery period: 30 days. Warranty period: 5 years.",
                "LD clause accepted. We are not debarred or blacklisted.",
            ],
        ),
    }

    paths: dict[str, Path] = {}
    for fname, (title, lines) in docs.items():
        path = SAMPLE_DOCS_DIR / fname
        if not path.exists():
            _write_pdf(path, title, lines)
        paths[fname] = path
    return paths

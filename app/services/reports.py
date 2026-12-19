"""
Official PDF Compliance Evaluation Dossier Generator & Formal Clarification Letter Builder.
"""
from datetime import datetime, timezone
from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import AuditLog, Bidder, Tender


def generate_bidder_report_pdf(
    bidder: Bidder,
    tender: Tender,
    latest_audit: Optional[AuditLog] = None,
) -> bytes:
    """Render a crisp, government-ready PDF compliance evaluation dossier."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "GemTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0f1f44"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "GemSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "GemH2",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle("GemBody", parent=styles["Normal"], fontSize=8.5, leading=12)

    story = []
    story.append(Paragraph("GeM AI-Assisted Bid Compliance Evaluation Dossier", title_style))
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    story.append(
        Paragraph(
            f"Generated: {now_str} &nbsp;|&nbsp; Bid No: <b>{tender.gem_bid_number}</b> &nbsp;|&nbsp; "
            f"Human-in-the-Loop Decision Record",
            sub_style,
        )
    )

    # Header Summary Box
    summary_data = [
        ["Bidder Name", bidder.company_name, "Compliance Score", f"{(bidder.compliance_score or 0):.1f} / 100"],
        ["PAN / GSTIN", f"{bidder.pan} / {bidder.gstin}", "Risk Level", bidder.risk_level],
        ["Udyam ID", bidder.udyam_number or "N/A", "AI Advisory", bidder.ai_recommendation.replace("_", " ")],
        ["Bid Amount", f"INR {bidder.bid_amount_lakhs:.2f} Lakhs", "Officer Decision", bidder.officer_decision.replace("_", " ")],
    ]
    t_sum = Table(summary_data, colWidths=[30 * mm, 66 * mm, 32 * mm, 50 * mm])
    t_sum.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f1f5f9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_sum)
    story.append(Spacer(1, 6))

    # AI Summary
    story.append(Paragraph("1. AI Advisory Assessment (Non-Binding)", h2_style))
    story.append(Paragraph(bidder.ai_summary or "No evaluation run yet.", body_style))

    # Breakdown Table
    story.append(Paragraph("2. Weighted Compliance Breakdown", h2_style))
    bd_rows = [["Category", "Weight", "Score %", "Points", "Status", "Verification Note"]]
    for _, item in (bidder.score_breakdown or {}).items():
        bd_rows.append([
            item.get("label", ""),
            f"{item.get('weight', 0)}%",
            f"{item.get('score', 0)}",
            f"{item.get('weighted_points', 0)}",
            item.get("status", ""),
            Paragraph(str(item.get("note", ""))[:130], body_style),
        ])
    t_bd = Table(bd_rows, colWidths=[38 * mm, 14 * mm, 15 * mm, 14 * mm, 20 * mm, 77 * mm])
    t_bd.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f1f44")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t_bd)

    # Inconsistencies & Flags
    story.append(Paragraph("3. Cross-Check Inconsistencies & Missing Flags", h2_style))
    issues = list(bidder.inconsistencies or []) + [
        {"severity": f.get("severity"), "category": f.get("item"), "message": f.get("message")}
        for f in (bidder.missing_flags or [])
    ]
    if issues:
        i_rows = [["Severity", "Item / Category", "Finding"]]
        for iss in issues:
            i_rows.append([
                iss.get("severity", "INFO"),
                iss.get("category", ""),
                Paragraph(str(iss.get("message", "")), body_style),
            ])
        t_iss = Table(i_rows, colWidths=[22 * mm, 44 * mm, 112 * mm])
        t_iss.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fef2f2")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#991b1b")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.6),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#fecaca")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t_iss)
    else:
        story.append(Paragraph("No inconsistencies or missing statutory items detected.", body_style))

    # Human Sign-Off Section
    story.append(Paragraph("4. Procurement Officer Final Decision Authority", h2_style))
    signoff_rows = [
        ["Final Decision", bidder.officer_decision.replace("_", " ")],
        ["Officer Name & Designation", f"{bidder.officer_name or 'Pending Sign-Off'} ({bidder.officer_designation or '—'})"],
        ["Human Override of AI?", "YES — Documented Override" if bidder.decision_override else "NO"],
        ["Official Remarks", Paragraph(bidder.officer_remarks or "Pending final officer review and signature.", body_style)],
        ["Audit Ledger Hash", Paragraph(latest_audit.event_hash if latest_audit else "N/A", body_style)],
    ]
    t_so = Table(signoff_rows, colWidths=[46 * mm, 132 * mm])
    t_so.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eff6ff")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#93c5fd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_so)
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<i>Disclaimer: This report is generated by the GeM AI-Assisted Bid Compliance Engine. "
            "All portal checks in this hackathon prototype use deterministic mock APIs. Final procurement "
            "decisions rest solely with the designated Procurement Officer under GFR / GeM GTC rules.</i>",
            sub_style,
        )
    )

    doc.build(story)
    return buf.getvalue()


def generate_clarification_letter(bidder: Bidder, tender: Tender) -> str:
    """Draft a formal GeM clarification notice listing exact missing items & inconsistencies."""
    now_date = datetime.now(timezone.utc).strftime("%d %B %Y")
    items = []
    idx = 1
    for inc in (bidder.inconsistencies or []):
        items.append(f"  {idx}. [{inc.get('severity', 'HIGH')} - {inc.get('category', 'INCONSISTENCY')}] {inc.get('message', '')}")
        idx += 1
    for flag in (bidder.missing_flags or []):
        items.append(f"  {idx}. [{flag.get('severity', 'MEDIUM')} - {flag.get('item', 'MISSING')}] {flag.get('message', '')}")
        idx += 1

    issues_block = "\n".join(items) if items else "  (No specific compliance discrepancies recorded.)"

    return f"""GOVERNMENT E-MARKETPLACE (GeM) — SEEK CLARIFICATION NOTICE
Date: {now_date}
Tender / GeM Bid No: {tender.gem_bid_number}
Ministry / Department: {tender.ministry}
Subject: Technical Bid Clarification Request — {bidder.company_name} (PAN: {bidder.pan})

Dear Authorized Signatory,

During automated statutory compliance verification and AI-assisted document scrutiny of your technical bid submitted against GeM Bid No. {tender.gem_bid_number} ("{tender.title}"), the following items require formal clarification / supporting documentation prior to final evaluation by the Procurement Officer:

{issues_block}

You are requested to submit a written clarification along with valid, digitally signed / CA-certified supporting documents (with UDIN where applicable for Make-in-India local content claims) through the GeM Clarification Window within 3 (three) working days from the date of issuance of this notice.

Please note that failure to provide verifiable documentary evidence within the stipulated timeline may lead to rejection of the technical bid in accordance with GeM General Terms & Conditions (GTC) and General Financial Rules (GFR).

This notice has been auto-drafted by the AI-Assisted Compliance Engine and requires review & approval by the designated Procurement Officer prior to dispatch.

Sincerely,
Procurement Officer
{tender.ministry}
(Ref Compliance Score: {bidder.compliance_score}/100 | Risk Level: {bidder.risk_level})
"""

from datetime import datetime, timezone
from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import AuditEvent, Bidder, OfficerDecision, Tender, VerificationResult


def build_bidder_pdf_report(
    bidder: Bidder,
    tender: Tender,
    results: list[VerificationResult],
    latest_decision: Optional[OfficerDecision],
    latest_audit: Optional[AuditEvent],
) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("BVTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0f2544"), spaceAfter=4)
    sub_s = ParagraphStyle("BVSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=8)
    h2_s = ParagraphStyle("BVH2", parent=styles["Heading2"], fontSize=10.5, textColor=colors.HexColor("#0d9488"), spaceBefore=9, spaceAfter=4)
    body_s = ParagraphStyle("BVBody", parent=styles["Normal"], fontSize=7.8, leading=11)

    story = [
        Paragraph("BidVerify – Compliance Evaluation Report", title_s),
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Tender: <b>{tender.tender_code}</b> | Prototype Policy Weights (Illustrative Only)",
            sub_s,
        ),
    ]

    meta = Table([
        ["Bidder", f"{bidder.legal_name} ({bidder.bidder_code})", "Compliance Score", f"{bidder.compliance_score or 0:.1f}%"],
        ["Bid Amount", f"INR {bidder.bid_amount_lakhs:.2f} Lakhs", "Risk Level", bidder.risk_level],
        ["Checks", f"P:{bidder.passed_count} F:{bidder.failed_count} M:{bidder.missing_count} R:{bidder.review_count}", "Officer Status", bidder.human_decision_status],
    ], colWidths=[24 * mm, 76 * mm, 32 * mm, 48 * mm])
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0fdfa")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f0fdfa")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
    ]))
    story.append(meta)

    story.append(Paragraph("1. AI-Assisted Advisory (Non-Binding)", h2_s))
    story.append(Paragraph(bidder.ai_recommendation or "No evaluation run.", body_s))

    story.append(Paragraph("2. Requirement Verification Table", h2_s))
    rows = [["Requirement", "Wt", "Expected", "Actual", "Status", "Explanation"]]
    for r in results:
        rows.append([
            Paragraph(r.label, body_s),
            f"{r.weight:.0f}",
            Paragraph(str(r.expected_value or "—"), body_s),
            Paragraph(str(r.actual_value or "—"), body_s),
            r.status,
            Paragraph(r.explanation[:150], body_s),
        ])
    tbl = Table(rows, colWidths=[34 * mm, 10 * mm, 20 * mm, 32 * mm, 18 * mm, 66 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2544")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(tbl)

    story.append(Paragraph("3. Human Officer Decision & Audit Anchor", h2_s))
    d_rows = [
        ["Decision Status", latest_decision.decision_type if latest_decision else "PENDING_SIGN_OFF"],
        ["Officer", f"{latest_decision.officer_name} ({latest_decision.officer_role})" if latest_decision else "Pending"],
        ["Justification", Paragraph(latest_decision.justification if latest_decision else "Awaiting officer review.", body_s)],
        ["Latest Audit Hash (SHA-256)", Paragraph(latest_audit.event_hash if latest_audit else "N/A", body_s)],
    ]
    dtbl = Table(d_rows, colWidths=[48 * mm, 132 * mm])
    dtbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eff6ff")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#93c5fd")),
    ]))
    story.append(dtbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "<i>Notice: All government API checks in this prototype are labeled MOCK using fictional DEMO-* records. "
        "Final qualification/disqualification authority belongs strictly to the Procurement Officer.</i>",
        sub_s,
    ))
    doc.build(story)
    return buf.getvalue()

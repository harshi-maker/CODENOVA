"""
AI Document OCR / NLP Parser for GeM Bid Submissions.

Extracts:
- Make-in-India (MII) local content percentage & supplier class
- OEM Authorization (MAF) reference, issuer, and validity date
- Tender/GeM Bid number references
- EMD / Bid Security exemption claims
- Annual turnover declarations
- Delivery timeline, warranty, and LD/penalty acceptance
- PAN / GSTIN / Udyam identifiers mentioned in documents

Cross-checks extracted clauses against tender rules and portal API results
to surface inconsistencies for human Procurement Officer review.
"""
import hashlib
import re
from io import BytesIO
from typing import Any, Dict, List, Optional

from pypdf import PdfReader

from app.models import Bidder, Tender


def extract_text_from_bytes(filename: str, content: bytes) -> tuple[str, str]:
    """Extract text from PDF, TXT/MD/CSV, or simulate OCR for scanned/image files."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        try:
            reader = PdfReader(BytesIO(content))
            pages = [p.extract_text() or "" for p in reader.pages]
            text = "\n".join(pages).strip()
            if len(text) >= 20:
                return text, "PDF_TEXT"
            return (
                "[OCR_FALLBACK] Scanned PDF detected with low embedded text. "
                "Configure Tesseract/Vision OCR for production scanned image extraction.",
                "OCR_SIMULATED",
            )
        except Exception as exc:
            return f"[PDF_PARSE_ERROR] Could not parse PDF cleanly: {exc}", "OCR_SIMULATED"

    if lower.endswith((".txt", ".md", ".csv", ".json")):
        try:
            return content.decode("utf-8", errors="ignore"), "TEXT_DIRECT"
        except Exception:
            return content.decode("latin-1", errors="ignore"), "TEXT_DIRECT"

    # Image or binary fallback
    return (
        f"[OCR_SIMULATED] Binary/image document '{filename}' received ({len(content)} bytes). "
        "Connect Tesseract/Document AI endpoint for live optical character recognition.",
        "OCR_SIMULATED",
    )


def _find_first(patterns: List[str], text: str, flags: int = re.IGNORECASE) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, text, flags)
        if m:
            return m.group(1).strip()
    return None


def parse_document_clauses(text: str) -> Dict[str, Any]:
    """NLP regex + rule-based extraction of key GeM procurement compliance clauses."""
    # Make-in-India local content %
    mii_raw = _find_first([
        r"local\s+content\s*(?:is|of|:|=|declaration)?\s*(\d{1,3}(?:\.\d{1,2})?)\s*%",
        r"domestic\s+value\s+addition\s*(?:is|of|:|=)?\s*(\d{1,3}(?:\.\d{1,2})?)\s*%",
        r"MII\s*(?:content|percentage)?\s*[:=-]\s*(\d{1,3}(?:\.\d{1,2})?)\s*%",
    ], text)
    mii_pct = float(mii_raw) if mii_raw else None

    if mii_pct is not None:
        if mii_pct >= 50:
            mii_class = "Class-I Local Supplier"
        elif mii_pct >= 20:
            mii_class = "Class-II Local Supplier"
        else:
            mii_class = "Non-Local Supplier"
    else:
        mii_class = None

    # GeM Bid Number
    gem_bid_ref = _find_first([
        r"(GEM/\d{4}/B/\d+)",
        r"Bid\s+Number\s*[:=-]\s*([A-Z0-9/\-]+)",
    ], text)

    # OEM Authorization / MAF
    maf_ref = _find_first([
        r"(?:MAF|OEM\s+Authorization)\s*(?:Ref|No|Number|ID)?\s*[:=#-]\s*([A-Z0-9/\-]+)",
    ], text)
    maf_valid_until = _find_first([
        r"(?:MAF|Authorization)\s+valid\s+(?:until|till|upto|up\s+to)\s*[:=-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",
        r"Validity\s*[:=-]\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",
    ], text)
    oem_issuer = _find_first([
        r"OEM\s*(?:Name|Issuer)?\s*[:=-]\s*([A-Za-z0-9 .,&()\-]+?)(?:\n|$|;)",
    ], text)

    # Identifiers
    pan_found = _find_first([r"\b([A-Z]{5}\d{4}[A-Z])\b"], text, flags=0)
    gstin_found = _find_first([r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b"], text, flags=0)
    udyam_found = _find_first([r"\b(UDYAM-[A-Z]{2}-\d{2}-\d{7})\b"], text)

    # Turnover (Lakhs / Crores)
    turnover_lakhs = None
    cr_match = _find_first([r"turnover\s*(?:of|:|is)?\s*(?:INR|Rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:Cr|Crore|Crores)"], text)
    lk_match = _find_first([r"turnover\s*(?:of|:|is)?\s*(?:INR|Rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:Lakh|Lakhs|L)"], text)
    if cr_match:
        turnover_lakhs = round(float(cr_match) * 100.0, 2)
    elif lk_match:
        turnover_lakhs = round(float(lk_match), 2)

    # Delivery / Warranty / Exemption flags
    delivery_days = _find_first([r"delivery\s*(?:period|timeline)?\s*[:=-]?\s*(\d{1,3})\s*days"], text)
    warranty_years = _find_first([r"warranty\s*(?:period|term)?\s*[:=-]?\s*(\d{1,2})\s*(?:year|years|yr|yrs)"], text)
    claims_emd_exemption = bool(re.search(r"(exempt(?:ed|ion)?\s+from\s+EMD|MSME\s+EMD\s+exemption|bid\s+security\s+exemption)", text, re.IGNORECASE))
    ld_accepted = bool(re.search(r"(liquidated\s+damages|LD\s+clause).{0,35}(accept|agree|comply)", text, re.IGNORECASE))
    non_debarment_declared = bool(re.search(r"(not\s+debarred|not\s+blacklisted|non[-\s]?debarment|never\s+been\s+blacklisted)", text, re.IGNORECASE))
    ca_certified = bool(re.search(r"(chartered\s+accountant|CA\s+certif|UDIN)", text, re.IGNORECASE))

    # BOM / Invoice local content cross-check if document mentions both
    bom_mii_matches = [float(x) for x in re.findall(r"(?:BOM|cost\s+sheet|verified)\s+local\s+content\s*[:=-]?\s*(\d{1,3}(?:\.\d{1,2})?)\s*%", text, re.IGNORECASE)]
    bom_mii_pct = bom_mii_matches[0] if bom_mii_matches else None

    return {
        "gem_bid_reference": gem_bid_ref,
        "mii_local_content_pct": mii_pct,
        "mii_supplier_class": mii_class,
        "bom_verified_local_content_pct": bom_mii_pct,
        "ca_certified_mii": ca_certified,
        "oem_maf_reference": maf_ref,
        "oem_maf_valid_until": maf_valid_until,
        "oem_issuer": oem_issuer,
        "pan_mentioned": pan_found,
        "gstin_mentioned": gstin_found,
        "udyam_mentioned": udyam_found,
        "declared_turnover_lakhs": turnover_lakhs,
        "delivery_days": int(delivery_days) if delivery_days else None,
        "warranty_years": int(warranty_years) if warranty_years else None,
        "claims_emd_exemption": claims_emd_exemption,
        "ld_clause_accepted": ld_accepted,
        "non_debarment_declared": non_debarment_declared,
    }


def cross_check_document_inconsistencies(
    clauses: Dict[str, Any],
    bidder: Bidder,
    tender: Tender,
    portal_results: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Cross-verify extracted document clauses against tender rules and portal APIs."""
    issues: List[Dict[str, Any]] = []
    portal_map = {p["portal_name"]: p for p in (portal_results or [])}

    # 1. Tender Bid Number mismatch
    if clauses.get("gem_bid_reference") and clauses["gem_bid_reference"].upper() != tender.gem_bid_number.upper():
        issues.append({
            "severity": "HIGH",
            "category": "TENDER_ID_MISMATCH",
            "message": f"Document references bid '{clauses['gem_bid_reference']}' instead of '{tender.gem_bid_number}'.",
        })

    # 2. MII local content below tender minimum
    mii = clauses.get("mii_local_content_pct")
    if mii is not None and mii < tender.min_local_content_pct:
        issues.append({
            "severity": "HIGH",
            "category": "MII_BELOW_THRESHOLD",
            "message": f"Declared local content ({mii}%) is below tender minimum ({tender.min_local_content_pct}%).",
        })

    # 3. MII self-declaration vs BOM/cost-sheet mismatch
    bom_mii = clauses.get("bom_verified_local_content_pct")
    if mii is not None and bom_mii is not None and abs(mii - bom_mii) >= 5.0:
        issues.append({
            "severity": "CRITICAL",
            "category": "MII_INTERNAL_CONTRADICTION",
            "message": f"Self-declared MII local content ({mii}%) contradicts BOM/cost-sheet figure ({bom_mii}%).",
        })

    # 4. MII declared vs portal claim discrepancy
    if mii is not None and abs(mii - bidder.claimed_mii_pct) >= 5.0:
        issues.append({
            "severity": "MEDIUM",
            "category": "MII_CLAIM_MISMATCH",
            "message": f"Document states {mii}% local content vs GeM bid form claim of {bidder.claimed_mii_pct}%.",
        })

    # 5. PAN / GSTIN mismatch
    if clauses.get("pan_mentioned") and clauses["pan_mentioned"] != bidder.pan:
        issues.append({
            "severity": "CRITICAL",
            "category": "PAN_MISMATCH",
            "message": f"Document PAN ({clauses['pan_mentioned']}) does not match bidder PAN ({bidder.pan}).",
        })
    if clauses.get("gstin_mentioned") and clauses["gstin_mentioned"] != bidder.gstin:
        issues.append({
            "severity": "HIGH",
            "category": "GSTIN_MISMATCH",
            "message": f"Document GSTIN ({clauses['gstin_mentioned']}) does not match bidder GSTIN ({bidder.gstin}).",
        })

    # 6. MSME EMD exemption claim vs Udyam portal result
    udyam_check = portal_map.get("UDYAM")
    if clauses.get("claims_emd_exemption") and udyam_check and udyam_check["status"] != "VERIFIED":
        issues.append({
            "severity": "HIGH",
            "category": "INVALID_MSME_EXEMPTION",
            "message": f"Document claims MSME EMD exemption, but Udyam portal status is {udyam_check['status']}.",
        })

    # 7. Non-debarment declaration vs Debarment registry hit
    debar_check = portal_map.get("DEBARMENT")
    if clauses.get("non_debarment_declared") and debar_check and debar_check["raw_response"].get("debarred"):
        issues.append({
            "severity": "CRITICAL",
            "category": "FALSE_NON_DEBARMENT_AFFIDAVIT",
            "message": "Bidder declared non-debarment in submitted affidavit, but CPPP/GeM Watchlist shows active blacklist order.",
        })

    # 8. Turnover discrepancy vs Udyam portal data
    declared_to = clauses.get("declared_turnover_lakhs")
    if declared_to is not None and udyam_check:
        portal_to = udyam_check.get("raw_response", {}).get("annual_turnover_lakhs")
        if portal_to and declared_to > portal_to * 1.35:
            issues.append({
                "severity": "HIGH",
                "category": "TURNOVER_DISCREPANCY",
                "message": f"Document declares ₹{declared_to:.1f}L turnover vs Udyam portal record of ₹{portal_to:.1f}L.",
            })

    # 9. Missing OEM MAF expiry or expired MAF
    maf_valid = clauses.get("oem_maf_valid_until")
    if maf_valid and re.match(r"^\d{4}-\d{2}-\d{2}$", maf_valid) and maf_valid < tender.submission_deadline:
        issues.append({
            "severity": "HIGH",
            "category": "EXPIRED_OEM_MAF",
            "message": f"OEM Authorization (MAF) expires on {maf_valid}, before tender deadline ({tender.submission_deadline}).",
        })

    return issues


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

import re


def extract_with_regex(text: str) -> dict:

    data = {}

    # ── Invoice Number ────────────────────────────────────────────────────────
    # FIX: "a GST-3425-26 Invoice Date" — number appears BEFORE "Invoice Date"
    # not after "Invoice No", so old keyword-based pattern never matched.
    # New approach: try keyword-after first, then keyword-before, then GST format
    invoice_patterns = [
        # Standard: "Invoice No. GST-3425-26" or "Invoice No RWTNO2/26/062288"
        r"Invoice\s*No[.\s:+]+([A-Z]{2,}[\-/][A-Z0-9\-/]+)(?=\s|$)",
        r"Invoice\s*No[.\s:+]+([A-Z0-9/\-]{4,20})(?=\s|$)",
        # Reverse: "GST-3425-26 Invoice Date" — number comes BEFORE keyword
        r"([A-Z]{2,}\-\d{3,}\-\d{2,})\s+Invoice\s*Date",
        # Bill No fallback
        r"Bill\s*No\.?\s*[:\-]?\s*([A-Z0-9/\-]{4,20})(?=\s|$)",
    ]
    for pattern in invoice_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["invoice_number"] = match.group(1).strip()
            break

    # ── Invoice Date ──────────────────────────────────────────────────────────
    date_patterns = [
        r"Invoice\s*Date\s*[:\-\*\']?\s*(\d{1,2}[\/\-][A-Za-z]{3}[\/\-]\d{2,4})",  # 23-Jul-2025
        r"Invoice\s*Date\s*[:\-\*\']?\s*(\d{2}/\d{2}/\d{4})",                        # 18/02/2026
        r"Date\s*[:\-]?\s*(\d{2}/\d{2}/\d{4})",
    ]
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["invoice_date"] = match.group(1)
            break

    # ── Reference / E-Way Bill Number ────────────────────────────────────────
    ref_patterns = [
        r"E[\-\s]?Way\s*Bill\s*No\.?\s*[:\-]?\s*(\d{8,})",
        r"Reference\s*[:\-]?\s*(\d{6,15})",
        r"Order\s*ID\s*[:\-]?\s*([A-Z0-9\-]+)",
    ]
    for pattern in ref_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["reference_number"] = match.group(1)
            break

    # ── GSTIN ─────────────────────────────────────────────────────────────────
    gstin_matches = re.findall(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]\b", text)
    if gstin_matches:
        data["gstin"] = gstin_matches[0]
    if len(gstin_matches) > 1:
        data["customer_gstin"] = gstin_matches[1]

    # ── PAN ───────────────────────────────────────────────────────────────────
    pan_match = re.search(r"PAN\s*[:\-]?\s*([A-Z]{5}[0-9]{4}[A-Z])\b", text)
    if pan_match:
        data["pan"] = pan_match.group(1)

    # ── Company / Seller Name ─────────────────────────────────────────────────
    # FIX: old pattern matched "S Shiv Engineering" (from M/S) instead of seller
    # Strategy: first line of OCR that is ALL-CAPS and not noise = company name
    # Also try "For <Company>" pattern common on invoices
    company_name = None

    # Pattern 1: "For Gujarat Freight Tools" signature block
    for_match = re.search(r"\bFor\s+([A-Z][A-Za-z\s&]+(?:Tools|Engineering|Limited|Ltd|Industries|Enterprises|Corp|Pvt))",
                          text, re.IGNORECASE)
    if for_match:
        company_name = for_match.group(1).strip()

    # Pattern 2: first ALL-CAPS line (seller name is usually top of invoice)
    if not company_name:
        for line in text.splitlines():
            line = line.strip()
            # Must be mostly uppercase, 3+ words or known business suffix
            if (len(line) > 5
                    and re.match(r'^[A-Z][A-Z\s&]{4,}$', line)
                    and not re.search(r'\d', line)):
                company_name = line
                break

    # Pattern 3: fallback — "Limited/Tools/Industries" suffix
    if not company_name:
        sfx_match = re.search(
            r"([A-Z][A-Za-z\s]+(?:Limited|Ltd\.?|Pvt\.?|Inc\.?|Tools|Industries|Enterprises|Corp))\b",
            text
        )
        if sfx_match:
            # Make sure it's not starting with M/S (that's buyer)
            val = sfx_match.group(1).strip()
            if not re.match(r'^[MS]/S\s', val, re.IGNORECASE):
                company_name = val

    if company_name:
        data["company_name"] = company_name

    # ── Customer / Buyer Name ─────────────────────────────────────────────────
    name_patterns = [
        r"M[/\\]S\.?\s+([A-Za-z][A-Za-z\s&]+?)(?=\s+(?:Challan|Address|Phone|GSTIN|Plot|\d))",
        r"Billing\s*Details\s*\n([A-Z][A-Za-z ]+?)(?=\s+Invoice|\s+\d|$)",
        r"Customer\s*Name\s*[:\-]?\s*([A-Za-z ]+)",
    ]
    for pattern in name_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            data["customer_name"] = match.group(1).strip()
            break

    # ── Subscriber ID ─────────────────────────────────────────────────────────
    sub_match = re.search(r"Subscriber\s*id\s*[:\-]?\s*(\d+)", text, re.IGNORECASE)
    if sub_match:
        data["subscriber_id"] = sub_match.group(1)

    # ── Total Amount ──────────────────────────────────────────────────────────
    total_patterns = [
        r"Total\s*Invoice\s*Value\s*₹?\s*([0-9,]+\.\d{2})",
        r"Grand\s*Total\s*[:\-]?\s*₹?\s*([0-9,]+\.\d{2})",
        r"Total\s*Amount\s*[:\-]?\s*₹?\s*([0-9,]+\.\d{2})",
    ]
    for pattern in total_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            raw = match.group(1)
            raw = re.sub(r",(?=\D)|(?<=\D),", "", raw)
            raw = re.sub(r",$", "", raw)
            data["total_amount"] = raw
            break

    # ── Taxable Value ─────────────────────────────────────────────────────────
    taxable_match = re.search(r"(?:Taxable|Sub[\s\-]?Total)\s*[:\-]?\s*₹?\s*([0-9,]+\.\d{2})", text, re.IGNORECASE)
    if taxable_match:
        data["taxable_value"] = taxable_match.group(1)

    # ── IGST ──────────────────────────────────────────────────────────────────
    igst_match = re.search(r"IGST\s*\(?\s*(\d+\.\d+)\s*%?\s*\)?\s*([0-9,]+\.\d{2})", text, re.IGNORECASE)
    if igst_match:
        data["igst_rate"]   = igst_match.group(1) + "%"
        data["igst_amount"] = igst_match.group(2)

    # ── CGST / SGST ───────────────────────────────────────────────────────────
    tax_match = re.search(r"(\d+\.\d+)%\s+(\d+\.\d+)\s+(\d+\.\d+)%\s+(\d+\.\d+)", text)
    if tax_match:
        data["cgst_rate"]   = tax_match.group(1) + "%"
        data["cgst_amount"] = tax_match.group(2)
        data["sgst_rate"]   = tax_match.group(3) + "%"
        data["sgst_amount"] = tax_match.group(4)

    # ── Billing Period ────────────────────────────────────────────────────────
    period_match = re.search(
        r"Billing Period[^:]*[:\-]?\s*(\d{2}/\d{2}/\d{4}\s*[-–]\s*\d{2}/\d{2}/\d{4})",
        text, re.IGNORECASE
    )
    if period_match:
        data["billing_period"] = period_match.group(1).strip()

    print("\n===== REGEX EXTRACTED DATA =====")
    print(data)
    print("================================\n")

    return data
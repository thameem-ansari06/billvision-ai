def validate_data(data: dict) -> dict:
    """
    Validate extracted invoice fields and attach validation_errors list.

    Checks
    ------
    - total_amount     : must be present and numeric
    - invoice_number   : must be present
    - invoice_date     : must be present
    - gstin            : if present, must be 15 chars
    - pan              : if present, must be 10 chars
    """
    errors = []

    # ── Required fields ───────────────────────────────────────────────────────
    required = {
        "total_amount":   "total missing",
        "invoice_number": "invoice number missing",
        "invoice_date":   "invoice date missing",
    }
    for field, error_msg in required.items():
        val = data.get(field)
        if not val or str(val).strip() in ("", "null", "None"):
            errors.append(error_msg)

    # ── total_amount must be numeric ──────────────────────────────────────────
    total = data.get("total_amount", "")
    if total:
        try:
            float(str(total).replace(",", ""))
        except ValueError:
            errors.append(f"total_amount not numeric: {total}")

    # ── GSTIN format: 15 chars ────────────────────────────────────────────────
    gstin = data.get("gstin") or data.get("seller_gstin") or data.get("customer_gstin")
    if gstin and len(str(gstin).strip()) != 15:
        errors.append(f"gstin invalid length: {gstin}")

    # ── PAN format: 10 chars ──────────────────────────────────────────────────
    pan = data.get("pan", "")
    if pan and len(str(pan).strip()) != 10:
        errors.append(f"pan invalid length: {pan}")

    print("\n===== VALIDATION ERRORS =====")
    print(errors)
    print("=============================\n")

    data["validation_errors"] = errors

    print("===== FINAL DATA =====")
    print(data)
    print("======================")

    return data
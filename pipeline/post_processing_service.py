import re


# Maps any alternative field name → standard field name
# Fixes Problem 2: LLM returns "total_invoice_value" but validator expects "total_amount"
_FIELD_ALIASES = {
    "total_invoice_value": "total_amount",
    "total_invoice_amount": "total_amount",
    "grand_total":          "total_amount",
    "invoice_total":        "total_amount",
    "net_total":            "total_amount",
    "seller_name":          "company_name",
    "seller_gstin":         "gstin",
    "seller_address":       "address",
    "buyer_name":           "customer_name",
    "buyer_gstin":          "customer_gstin",
    "buyer_address":        "customer_address",
    "bill_number":          "invoice_number",
    "bill_date":            "invoice_date",
    "consumer_name":        "customer_name",
    "consumer_number":      "subscriber_id",
}


def _clean_address(value: str) -> str:
    """
    Strip leading OCR noise and trailing invoice metadata from address strings.

    e.g. "Address a Park 7, Kochi - E-Way Bill No. 78456378"
         → "Park 7, Kochi"
    """
    if not value:
        return value
    value = value.strip()
    # Strip leading noise: "Address", "a", "an", "at"
    value = re.sub(r"^(?:Address|Addr|add|at|an?)\s+", "", value, flags=re.IGNORECASE)
    # Strip stray single-char prefix e.g. "a Park 7" → "Park 7"
    value = re.sub(r"^[a-zA-Z]\s+(?=[A-Z0-9#])", "", value)
    # Strip trailing E-Way Bill / Transport / Phone noise appended by OCR
    value = re.sub(r"\s*[-–]\s*E[-\s]?Way\s*Bill.*$", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*[-–]\s*Transport\s*ID.*$",     "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*[-–]\s*Phone.*$",               "", value, flags=re.IGNORECASE)
    return value.strip()


def _clean_amount(value: str) -> str:
    """Normalize amount strings: remove ₹, extra spaces, stray commas."""
    if not value:
        return value
    value = str(value).strip()
    value = value.replace("₹", "").replace(" ", "")
    # Remove commas that are NOT thousands separators e.g. "588,.82" → "588.82"
    value = re.sub(r",(?=\D)|(?<=\D),", "", value)
    value = re.sub(r",$", "", value)
    return value.strip()


def post_process(data: dict) -> dict:
    """
    Normalize extracted invoice data.

    Steps
    -----
    1. Rename aliased field names to standard names
    2. Clean amount fields (remove ₹, fix stray commas)
    3. Remove None / empty values
    4. Ensure total_amount is always present (mapped from any alias)
    """
    if not data:
        return {}

    normalized = {}

    for key, value in data.items():
        # Step 1: rename aliased keys to standard names
        standard_key = _FIELD_ALIASES.get(key, key)

        # Step 2: skip None/empty
        if value is None or str(value).strip() in ("", "null", "None"):
            continue

        # Step 3: clean amount fields
        amount_fields = {
            "total_amount", "taxable_value",
            "cgst_amount", "sgst_amount", "igst_amount",
            "amount_due",
        }
        if standard_key in amount_fields:
            value = _clean_amount(str(value))

        # Step 3b: clean address fields
        address_fields = {"address", "customer_address", "seller_address", "buyer_address"}
        if standard_key in address_fields:
            value = _clean_address(str(value))

        # Step 3c: clean invoice number — strip leading noise like "Invoices (" or "Invoice# "
        if standard_key == "invoice_number":
            value = str(value)
            value = re.sub(r"^(?:Invoice[s]?|Bill|Receipt|Inv)\s*[#:\(\s]+", "", value, flags=re.IGNORECASE)
            value = value.strip("() ")

        normalized[standard_key] = value

    # Step 4: safety fallback — if total_amount still missing, try total_invoice_value
    if "total_amount" not in normalized:
        for alias in ("total_invoice_value", "grand_total", "net_total"):
            if alias in normalized:
                normalized["total_amount"] = _clean_amount(str(normalized[alias]))
                break

    print("\n===== POST PROCESSED DATA =====")
    for k, v in normalized.items():
        print(f"  {k}: {v}")
    print("================================\n")

    return normalized
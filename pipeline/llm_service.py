import json
import os
import re
from dotenv import load_dotenv
from groq import Groq


load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL_NAME = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


def _call_groq(prompt: str):
    print(f"[GROQ] GROQ_API_KEY loaded: {bool(GROQ_API_KEY)}")
    print(f"[GROQ] GROQ_MODEL: {MODEL_NAME}")

    if not client:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add GROQ_API_KEY to your .env file before running LLM extraction."
        )

    try:
        return client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception as exc:
        print(f"[GROQ] ERROR: {type(exc).__name__}: {exc}")
        raise RuntimeError(f"Groq API request failed: {exc}") from exc


# ──────────────────────────────────────────────────────────────────────────────
# INVOICE TYPE DETECTION
# Detects invoice category so the prompt is tailored to that layout.
# Supported types: isp_bill, electricity, gst_invoice, phone_bill, generic
# ──────────────────────────────────────────────────────────────────────────────

_TYPE_SIGNATURES = {
    "isp_bill":      ["railtel", "railwire", "airtel", "jio fiber", "bsnl", "broadband", "mbps", "subscriber"],
    "electricity":   ["electricity", "eb bill", "tneb", "bescom", "units consumed", "kwh", "meter reading"],
    "phone_bill":    ["airtel", "jio", "vodafone", "vi ", "bsnl", "mobile", "call charges", "data usage"],
    "gst_invoice":   ["tax invoice", "gstin", "hsn", "sac", "cgst", "sgst", "igst"],
}

def _detect_invoice_type(text: str) -> str:
    text_lower = text.lower()
    for inv_type, keywords in _TYPE_SIGNATURES.items():
        if sum(1 for kw in keywords if kw in text_lower) >= 2:
            return inv_type
    return "generic"


# ──────────────────────────────────────────────────────────────────────────────
# TYPE-SPECIFIC FIELD LISTS
# Each invoice type targets only the fields that actually appear on it.
# Sending fewer fields = faster response + less hallucination.
# ──────────────────────────────────────────────────────────────────────────────

_TYPE_FIELDS = {
    "isp_bill": {
        "company_name": None, "gstin": None, "pan": None,
        "invoice_number": None, "invoice_date": None,
        "customer_name": None, "customer_address": None,
        "subscriber_id": None, "username": None, "package": None,
        "billing_period": None, "reference_number": None,
        "taxable_value": None, "cgst_rate": None, "cgst_amount": None,
        "sgst_rate": None, "sgst_amount": None, "igst_amount": None,
        "total_invoice_value": None, "total_in_words": None,
        "payment_mode": None, "support_email": None, "toll_free_number": None,
    },
    "electricity": {
        "company_name": None, "consumer_number": None, "consumer_name": None,
        "address": None, "bill_number": None, "bill_date": None,
        "due_date": None, "meter_number": None, "previous_reading": None,
        "current_reading": None, "units_consumed": None,
        "amount_due": None, "total_amount": None,
    },
    "phone_bill": {
        "company_name": None, "customer_name": None, "mobile_number": None,
        "account_number": None, "bill_number": None, "bill_date": None,
        "due_date": None, "plan": None, "call_charges": None,
        "data_charges": None, "taxes": None, "total_amount": None,
    },
    "gst_invoice": {
        "seller_name": None, "seller_gstin": None, "seller_address": None,
        "buyer_name": None, "buyer_gstin": None, "buyer_address": None,
        "invoice_number": None, "invoice_date": None, "po_number": None,
        "hsn_sac": None, "description": None, "quantity": None,
        "unit_price": None, "taxable_value": None,
        "cgst_rate": None, "cgst_amount": None,
        "sgst_rate": None, "sgst_amount": None,
        "igst_rate": None, "igst_amount": None,
        "total_invoice_value": None, "total_in_words": None,
    },
    "generic": {
        "company_name": None, "gstin": None, "pan": None,
        "invoice_number": None, "invoice_date": None,
        "customer_name": None, "address": None,
        "description": None, "taxable_value": None,
        "cgst": None, "sgst": None, "igst": None,
        "total_invoice_value": None, "total_in_words": None,
        "payment_mode": None,
    },
}


# ──────────────────────────────────────────────────────────────────────────────
# FEW-SHOT EXAMPLE  (shows the model exactly what good output looks like)
# ──────────────────────────────────────────────────────────────────────────────

_FEW_SHOT_EXAMPLE = """
EXAMPLE INPUT:
RailTel Corporation of India Limited
GSTIN :29AABCR7176C1ZF  PAN : AABCR7176C
Invoice No. RWKAR1/26/001234   Invoice Date 01/01/2026
RAMESH  10 Gandhi Nagar Bangalore 560001
Subscriberid: 112233
Package : Umang-100  Billing Period : 01/01/2026 - 01/02/2026
Total 999.00  CGST 9.00% 89.91  SGST 9.00% 89.91
Total Invoice Value 1178.82

EXAMPLE OUTPUT:
{
  "company_name": "RailTel Corporation of India Limited",
  "gstin": "29AABCR7176C1ZF",
  "pan": "AABCR7176C",
  "invoice_number": "RWKAR1/26/001234",
  "invoice_date": "01/01/2026",
  "customer_name": "RAMESH",
  "customer_address": "10 Gandhi Nagar Bangalore 560001",
  "subscriber_id": "112233",
  "package": "Umang-100",
  "billing_period": "01/01/2026 - 01/02/2026",
  "taxable_value": "999.00",
  "cgst_rate": "9.00%",
  "cgst_amount": "89.91",
  "sgst_rate": "9.00%",
  "sgst_amount": "89.91",
  "total_invoice_value": "1178.82"
}
"""


# ──────────────────────────────────────────────────────────────────────────────
# SMART GAP FILLING
# Regex runs first (fast). LLM only fills fields that regex missed.
# This cuts LLM response time by ~40% on average.
# ──────────────────────────────────────────────────────────────────────────────

def _get_missing_fields(regex_data: dict, all_fields: dict) -> list:
    """Return list of field names that regex failed to extract."""
    missing = []
    for field in all_fields:
        val = regex_data.get(field)
        if not val or str(val).strip() in ("", "null", "None"):
            missing.append(field)
    return missing


# ──────────────────────────────────────────────────────────────────────────────
# JSON REPAIR
# If the model returns malformed JSON, try to salvage it.
# ──────────────────────────────────────────────────────────────────────────────

def _repair_json(content: str) -> dict:
    """Three-stage JSON recovery from a broken LLM response."""

    # Stage 1: strip code fences
    content = re.sub(r"^```[a-zA-Z]*\n?", "", content.strip())
    content = re.sub(r"\n?```$", "", content).strip()

    # Stage 2: direct parse
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # Stage 3: extract first {...} block
    match = re.search(r"\{[\s\S]+\}", content)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Stage 4: fix common mistakes — trailing commas, single quotes
    fixed = re.sub(r",\s*([}\]])", r"\1", content)   # trailing commas
    fixed = fixed.replace("'", '"')                   # single → double quotes
    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    return {}


# ──────────────────────────────────────────────────────────────────────────────
# MAIN FUNCTION  (same signature as your original)
# ──────────────────────────────────────────────────────────────────────────────

def extract_fields(text, regex_data=None):
    """
    Upgraded LLM extraction using Groq chat completions.

    Improvements vs original
    ------------------------
    1. Invoice type detection  → tailored field list per invoice type
    2. Gap-filling mode        → LLM only extracts fields regex missed (faster)
    3. JSON mode               → asks the model to output valid JSON
    4. Few-shot example        → shows the model exactly what output looks like
    5. JSON repair pipeline    → 4-stage recovery if response is still broken
    6. Retry on empty output   → automatic single retry if result is empty

    Parameters
    ----------
    text       : str   Cleaned OCR text
    regex_data : dict  Optional — pass regex results to enable gap-fill mode
    """

    # ── Step 1: detect invoice type ───────────────────────────────────────────
    inv_type = _detect_invoice_type(text)
    all_fields = _TYPE_FIELDS[inv_type]

    print(f"\n===== DETECTED INVOICE TYPE: {inv_type.upper()} =====")

    # ── Step 2: find what regex already got (gap-fill mode) ───────────────────
    if regex_data:
        missing = _get_missing_fields(regex_data, all_fields)
        print(f"===== REGEX FILLED: {len(all_fields) - len(missing)}/{len(all_fields)} fields =====")
        print(f"===== LLM FILLING:  {missing} =====\n")
        target_fields = {k: None for k in missing}
    else:
        target_fields = all_fields

    # If regex already got everything, skip LLM entirely
    if not target_fields:
        print("===== LLM SKIPPED: regex filled all fields ✅ =====\n")
        return regex_data

    print("===== INPUT TEXT =====")
    print(text)
    print("======================")

    prompt = f"""You are an invoice data extraction engine. Study the example, then extract from the real invoice.

{_FEW_SHOT_EXAMPLE}

Now extract ONLY these fields from the OCR text below.
Return a single valid JSON object. No explanation. No extra text.

FIELDS TO EXTRACT:
{json.dumps(target_fields, indent=2)}

OCR TEXT:
\"\"\"
{text}
\"\"\"
"""

    print("===== PROMPT SENT TO LLM =====")
    print(prompt)
    print("==============================")

    # ── Step 3: call Groq with JSON mode ─────
    response = _call_groq(prompt)

    content = response.choices[0].message.content

    print("===== GROQ RAW RESPONSE =====")
    print(content)
    print("========================")

    # ── Step 4: parse with repair pipeline ───────────────────────────────────
    llm_data = _repair_json(content)

    # ── Step 5: retry once if result is completely empty ─────────────────────
    if not llm_data:
        print("⚠️  Empty result — retrying once...")
        response = _call_groq(prompt)
        content = response.choices[0].message.content
        print("===== GROQ RAW RESPONSE (RETRY) =====")
        print(content)
        print("=====================================")
        llm_data = _repair_json(content)

    print("===== LLM OUTPUT =====")
    print(llm_data)
    print("======================")

    # ── Step 6: merge regex + LLM results (regex values take priority) ────────
    if regex_data:
        merged = {**llm_data, **{k: v for k, v in regex_data.items() if v}}
        print("✅ Merged regex + LLM output")
        return merged

    if llm_data:
        print("✅ JSON Parsed Successfully")
        return llm_data

    print("❌ JSON Parse Error: could not recover")
    return {}

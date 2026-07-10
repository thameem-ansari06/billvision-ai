import re
 
 
# ──────────────────────────────────────────────────────────
# Noise patterns — lines matching ANY of these are dropped
# ──────────────────────────────────────────────────────────
_NOISE_PATTERNS = [
    r"^[^a-zA-Z0-9]{3,}$",              # only symbols  e.g.  "_ __ ;"
    r"^[a-z]{1,4}[A-Z][#@\'\!]{1,}",    # garbled logo  e.g.  "allTel'sH#melntemet"
    r"^Wire\s+TAX",                      # OCR artifact on logo banner
    r"^[jJ]Billing\b",                   # garbled "Billing Details" header
    r"^\s*[-_|]{2,}\s*$",               # separator lines  ----  ____
    r"^\s*[i\[\]!\-\.\s]{1,5}\s*$",     # stray single chars  "i]"  "- 50 i T"
    r"^[A-Z_\s]{1,3}$",                 # short all-caps noise  "ae"  "B"
]
_NOISE_RE = re.compile("|".join(_NOISE_PATTERNS), re.IGNORECASE)
 
 
def clean_text(text: str) -> str:
    """
    Remove noisy / garbled OCR lines and normalise whitespace.
 
    Fixes vs original
    -----------------
    * Original:  only collapsed spaces — output was IDENTICAL to input
    * Fixed:     drops garbled lines (logo artifacts, separator lines,
                 stray characters) before passing text to LLM / regex
    """
    cleaned_lines = []
 
    for line in text.splitlines():
 
        # Collapse multiple spaces
        line = re.sub(r"\s+", " ", line).strip()
 
        if not line:
            continue
 
        # Drop known noise patterns
        if _NOISE_RE.search(line):
            continue
 
        cleaned_lines.append(line)
 
    cleaned_text = "\n".join(cleaned_lines)
 
    print("\n===== CLEANED TEXT =====")
    for i, line in enumerate(cleaned_lines):
        print(i, ":", line)
    print("========================\n")
 
    return cleaned_text
 
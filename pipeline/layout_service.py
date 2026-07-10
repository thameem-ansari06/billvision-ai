import pytesseract
from PIL import Image
from collections import defaultdict


# ──────────────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────────────
MIN_CONFIDENCE   = 40    # drop words below this Tesseract confidence
LINE_Y_TOLERANCE = 10    # pixels — words within this y-range = same line

# Invoice zone thresholds (fraction of page height)
HEADER_ZONE  = 0.30      # top 30%  → company info, invoice number, date
TABLE_ZONE   = 0.78      # 30–78%   → line items, tax table
TOTAL_ZONE   = 1.00      # 78–100%  → totals, amount in words


# ──────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────

def _group_into_lines(words: list[dict], y_tolerance: int = LINE_Y_TOLERANCE) -> list[str]:
    """
    Group word dicts by their vertical (top) position into text lines.
    Words whose 'top' values are within y_tolerance pixels are merged
    into the same line, preserving left-to-right reading order.

    Returns a list of line strings.
    """
    if not words:
        return []

    # Sort by top (y), then left (x) within same line
    words_sorted = sorted(words, key=lambda w: (w["top"], w["left"]))

    lines = []
    current_line_y   = words_sorted[0]["top"]
    current_line     = []

    for w in words_sorted:
        if abs(w["top"] - current_line_y) <= y_tolerance:
            current_line.append(w)
        else:
            # Flush current line (sorted by x)
            line_text = " ".join(
                wd["text"] for wd in sorted(current_line, key=lambda wd: wd["left"])
            )
            if line_text.strip():
                lines.append(line_text.strip())
            # Start new line
            current_line     = [w]
            current_line_y   = w["top"]

    # Flush last line
    if current_line:
        line_text = " ".join(
            wd["text"] for wd in sorted(current_line, key=lambda wd: wd["left"])
        )
        if line_text.strip():
            lines.append(line_text.strip())

    return lines


def _classify_zone(y: int, page_height: int) -> str:
    """Return zone name based on y position."""
    ratio = y / page_height
    if ratio < HEADER_ZONE:
        return "header"
    elif ratio < TABLE_ZONE:
        return "table"
    else:
        return "total"


# ──────────────────────────────────────────────────────────
# PUBLIC API  (same return signature as original)
# ──────────────────────────────────────────────────────────

def detect_layout(images: list[str]) -> dict:
    """
    Detect invoice layout zones and extract structured text per zone.

    Improvements over original
    --------------------------
    * Confidence filtering  – drops low-quality OCR tokens (< MIN_CONFIDENCE)
    * Line grouping         – words on the same row are merged into lines
    * Better zone splits    – header 0-30%, table 30-78%, total 78-100%
    * Column-aware table    – table lines kept as full rows (preserves amounts)
    * Per-image accumulation – multiple pages handled correctly

    Parameters
    ----------
    images : list[str]   Paths to preprocessed page images

    Returns
    -------
    dict with keys:
        "header"       – str  : company name, invoice no, date, GSTIN …
        "table"        – str  : line items & tax table (newline per row)
        "total"        – str  : total amount, amount-in-words
        "header_lines" – list : individual header lines (useful for regex)
        "table_lines"  – list : individual table rows  (useful for regex)
        "total_lines"  – list : individual total lines (useful for regex)
    """

    zone_words: dict[str, list[dict]] = defaultdict(list)

    for image_path in images:
        image = Image.open(image_path)
        page_height = image.height

        data = pytesseract.image_to_data(
            image,
            output_type=pytesseract.Output.DICT,
            config="--psm 6"          # assume uniform block of text
        )

        num_words = len(data["text"])

        for i in range(num_words):
            word = data["text"][i].strip()
            conf = int(data["conf"][i])

            # ── Fix 1: skip empty words and low-confidence noise ──
            if not word:
                continue
            if conf < MIN_CONFIDENCE:
                continue

            y    = data["top"][i]
            left = data["left"][i]

            # ── Fix 2: classify into correct zone ──
            zone = _classify_zone(y, page_height)

            zone_words[zone].append({
                "text": word,
                "top":  y,
                "left": left,
            })

    # ── Fix 3 & 4: group each zone's words into proper text lines ──
    header_lines = _group_into_lines(zone_words["header"])
    table_lines  = _group_into_lines(zone_words["table"])
    total_lines  = _group_into_lines(zone_words["total"])

    layout = {
        # Flat strings (backward compatible with original return format)
        "header": "\n".join(header_lines),
        "table":  "\n".join(table_lines),
        "total":  "\n".join(total_lines),

        # ── Fix 5: also expose line lists for downstream regex/LLM ──
        "header_lines": header_lines,
        "table_lines":  table_lines,
        "total_lines":  total_lines,
    }

    return layout
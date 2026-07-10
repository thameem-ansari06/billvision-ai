import json
import os
from pipeline.pdf_service import convert_pdf_to_images
from pipeline.preprocessing_service import preprocess_images
from pipeline.layout_service import detect_layout
from pipeline.ocr_service import run_ocr
from pipeline.text_cleaning_service import clean_text
from pipeline.llm_service import extract_fields
from pipeline.post_processing_service import post_process
from pipeline.validation_service import validate_data
from pipeline.regex_extractor import extract_with_regex


def run_pipeline(file_path):
    print(f"[PIPELINE] Starting run_pipeline for: {file_path}")

    images = convert_pdf_to_images(file_path)

    processed_images = preprocess_images(images)

    layout = detect_layout(processed_images)

    ocr_text = run_ocr(processed_images)

    cleaned_text = clean_text(ocr_text)
    print(f"[PIPELINE] OCR text length: {len(cleaned_text or '')}")

    # Step 1: regex runs first (fast)
    regex_data = extract_with_regex(cleaned_text)

    # Step 2: LLM only fills fields regex missed (gap-fill mode)
    extracted = extract_fields(cleaned_text, regex_data=regex_data)

    normalized = post_process(extracted)

    validated = validate_data(normalized)

    # ── Attach bounding boxes to response ─────────────────
    # Frontend use pannurathu for yellow highlight feature
    box_path = "storage/uploads/_last_boxes.json"
    if os.path.exists(box_path):
        with open(box_path) as f:
            validated["_word_boxes"] = json.load(f)
    else:
        validated["_word_boxes"] = []

    return validated

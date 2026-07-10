import pytesseract
from PIL import Image
import cv2
import json
import os


def run_ocr(images):
    """
    Run OCR and return:
      - full_text : str   (same as before, pipeline use pannurathu)
      - word_boxes: list  (each word's text + position, frontend highlight use pannurathu)

    word_boxes format:
      [
        { "text": "RAJESH", "x": 120, "y": 340, "w": 80, "h": 18,
          "img_w": 1240, "img_h": 1754, "page": 0 },
        ...
      ]
    """
    full_text  = ""
    word_boxes = []

    for page_idx, img_path in enumerate(images):

        # Read image
        img  = cv2.imread(img_path)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        img_h, img_w = gray.shape

        config = "--oem 3 --psm 6"

        # ── Original text OCR (unchanged) ─────────────────
        result = pytesseract.image_to_string(gray, config=config)

        print("\n============================")
        print("OCR OUTPUT FROM IMAGE:")
        print(img_path)
        print("----------------------------")
        print(result)
        print("============================\n")

        print("===== OCR LINES =====")
        for i, line in enumerate(result.splitlines()):
            print(i, ":", line)
        print("=====================\n")

        full_text += result + "\n"

        # ── NEW: Bounding box OCR ──────────────────────────
        # image_to_data gives word-level x,y,w,h positions
        data = pytesseract.image_to_data(
            gray,
            config=config,
            output_type=pytesseract.Output.DICT
        )

        num_words = len(data["text"])
        for i in range(num_words):
            word = data["text"][i].strip()
            conf = int(data["conf"][i])

            # Skip empty words and low-confidence noise
            if not word or conf < 40:
                continue

            word_boxes.append({
                "text":  word,
                "x":     int(data["left"][i]),
                "y":     int(data["top"][i]),
                "w":     int(data["width"][i]),
                "h":     int(data["height"][i]),
                "img_w": img_w,
                "img_h": img_h,
                "page":  page_idx
            })

    # Save bounding boxes to a temp JSON file
    # Pipeline orchestrator will pick this up and pass to response
    box_path = "storage/uploads/_last_boxes.json"
    os.makedirs("storage/uploads", exist_ok=True)
    with open(box_path, "w") as f:
        json.dump(word_boxes, f)

    return full_text
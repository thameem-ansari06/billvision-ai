from pdf2image import convert_from_path
import os

OUTPUT_DIR = "storage/images"

os.makedirs(OUTPUT_DIR, exist_ok=True)


def convert_pdf_to_images(file_path):

    paths = []

    # detect file extension
    ext = os.path.splitext(file_path)[1].lower()

    # ---------------------------
    # If PDF
    # ---------------------------
    if ext == ".pdf":

        pages = convert_from_path(file_path)

        for i, page in enumerate(pages):

            path = f"{OUTPUT_DIR}/page_{i}.png"

            page.save(path, "PNG")

            paths.append(path)

    # ---------------------------
    # If Image (jpg / png / jpeg)
    # ---------------------------
    elif ext in [".png", ".jpg", ".jpeg"]:

        paths.append(file_path)

    # ---------------------------
    # Unsupported file
    # ---------------------------
    else:

        raise Exception("Unsupported file format")

    return paths
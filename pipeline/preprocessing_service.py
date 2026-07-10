import cv2
import numpy as np


# ──────────────────────────────────────────────
# STAGE 1 · Upscale low-resolution images
# Tesseract works best at 300 DPI+.
# If the image is small we enlarge it so fine
# characters are not lost in later steps.
# ──────────────────────────────────────────────
def _upscale(img: np.ndarray, min_dim: int = 1000) -> np.ndarray:
    h, w = img.shape[:2]
    if min(h, w) < min_dim:
        scale = min_dim / min(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale,
                         interpolation=cv2.INTER_CUBIC)
    return img


# ──────────────────────────────────────────────
# STAGE 2 · Shadow / uneven-illumination removal
# Dividing by a heavily blurred version of the
# image flattens lighting gradients caused by
# scanning at an angle or bad lighting.
# ──────────────────────────────────────────────
def _remove_shadows(gray: np.ndarray) -> np.ndarray:
    blur = cv2.GaussianBlur(gray, (51, 51), 0)
    result = cv2.divide(gray, blur, scale=255)
    return result


# ──────────────────────────────────────────────
# STAGE 3 · CLAHE contrast enhancement
# Contrast Limited Adaptive Histogram Equalisation
# boosts local contrast so faint ink / low-contrast
# text becomes much more visible.
# ──────────────────────────────────────────────
def _enhance_contrast(gray: np.ndarray) -> np.ndarray:
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


# ──────────────────────────────────────────────
# STAGE 4 · Deskew (rotation correction)
# Invoices are often scanned slightly tilted.
# We find the dominant text angle via Hough
# lines and rotate the image to straighten it.
# ──────────────────────────────────────────────
def _deskew(gray: np.ndarray) -> np.ndarray:
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180,
                            threshold=100,
                            minLineLength=100,
                            maxLineGap=10)
    if lines is None:
        return gray

    angles = []
    for line in lines:
        coords = np.asarray(line).reshape(-1)
        if coords.size < 4:
            continue
        x1, y1, x2, y2 = coords[:4]
        if x2 != x1:
            angles.append(np.degrees(np.arctan2(y2 - y1, x2 - x1)))

    if not angles:
        return gray

    median_angle = np.median(angles)
    # Only correct if tilt is meaningful (avoids over-rotating)
    if abs(median_angle) > 0.5:
        h, w = gray.shape
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        gray = cv2.warpAffine(gray, M, (w, h),
                              flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    return gray


# ──────────────────────────────────────────────
# STAGE 5 · Denoising
# Non-local means removes salt-and-pepper noise
# from scanned / photographed invoices without
# smearing character edges.
# ──────────────────────────────────────────────
def _denoise(gray: np.ndarray) -> np.ndarray:
    return cv2.fastNlMeansDenoising(gray, h=10,
                                    templateWindowSize=7,
                                    searchWindowSize=21)


# ──────────────────────────────────────────────
# STAGE 6 · Adaptive thresholding
# Otsu assumes uniform lighting. Adaptive threshold
# applies a local threshold per region, which is far
# better for invoices with logos, coloured backgrounds,
# or gradient illumination.
# ──────────────────────────────────────────────
def _threshold(blur: np.ndarray) -> np.ndarray:
    return cv2.adaptiveThreshold(
        blur, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=21,   # neighbourhood window (must be odd)
        C=10            # constant subtracted from mean
    )


# ──────────────────────────────────────────────
# STAGE 7 · Morphological cleanup
# A small opening (erode → dilate) removes isolated
# specks; a closing (dilate → erode) reconnects
# broken character strokes that confuse OCR.
# ──────────────────────────────────────────────
def _morphological_cleanup(thresh: np.ndarray) -> np.ndarray:
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)   # remove speckles
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)  # fix broken strokes
    return closed


# ──────────────────────────────────────────────
# PUBLIC API  (same signature as original)
# ──────────────────────────────────────────────
def preprocess_images(image_paths):
    """
    Enhanced OCR pre-processing pipeline for invoice / bill images.

    Stages
    ------
    1. Upscale        – ensure minimum resolution for fine text
    2. Shadow removal – flatten uneven illumination
    3. CLAHE          – boost local contrast
    4. Deskew         – correct scanning tilt
    5. Denoise        – remove sensor / scan noise
    6. Adaptive thresh– robust binarisation under mixed lighting
    7. Morphology     – remove specks, reconnect broken strokes

    Parameters
    ----------
    image_paths : list[str]
        Paths to source PNG images (as produced by pdf-to-image step).

    Returns
    -------
    list[str]
        Paths to the cleaned output images  (*_clean.png).
    """
    processed = []

    for path in image_paths:
        img = cv2.imread(path)
        if img is None:
            print(f"[WARN] Could not read image: {path} — skipping.")
            continue

        # Stage 1 – upscale
        img = _upscale(img)

        # Stage 2 – shadow removal (works on gray)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray = _remove_shadows(gray)

        # Stage 3 – CLAHE contrast
        gray = _enhance_contrast(gray)

        # Stage 4 – deskew
        gray = _deskew(gray)

        # Stage 5 – denoise
        gray = _denoise(gray)

        # Stage 6 – smooth before threshold (replaces original GaussianBlur)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)

        # Stage 7 – adaptive threshold (replaces original Otsu)
        thresh = _threshold(blur)

        # Stage 8 – morphological cleanup
        cleaned = _morphological_cleanup(thresh)

        # Save
        new_path = path.replace(".png", "_clean.png")
        cv2.imwrite(new_path, cleaned)
        processed.append(new_path)

    return processed

import re
import os

try:
    import pytesseract
    from PIL import Image
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False


KEYWORDS = {}  # kept for import compatibility


# ── Tesseract path configuration ───────────────────────────────────────────────
# Search common Windows install locations and set the first one found.
_TESSERACT_CANDIDATES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    r"C:\Users\{}\AppData\Local\Tesseract-OCR\tesseract.exe".format(
        os.environ.get("USERNAME", "")
    ),
]

if PYTESSERACT_AVAILABLE:
    for _candidate in _TESSERACT_CANDIDATES:
        if os.path.isfile(_candidate):
            pytesseract.pytesseract.tesseract_cmd = _candidate
            print(f"[OCR] Tesseract path set: {_candidate}")
            break
    else:
        # Not found in candidates — leave as default (relies on system PATH)
        print("[OCR] Tesseract not found in known paths — relying on system PATH.")


def _tesseract_working():
    """Return True if Tesseract is reachable. Print version or exact error."""
    if not PYTESSERACT_AVAILABLE:
        print("[OCR] pytesseract not installed.")
        return False
    try:
        version = pytesseract.get_tesseract_version()
        print(f"[OCR] Tesseract version: {version}")
        return True
    except Exception as e:
        print(f"[OCR] Error: Tesseract path not configured — {e}")
        return False


def _deskew(img_gray):
    """Detect and correct image tilt using moments."""
    try:
        coords = np.column_stack(np.where(img_gray < 128))
        if len(coords) < 10:
            return img_gray
        angle = cv2.minAreaRect(coords.astype(np.float32))[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) < 0.5:
            return img_gray
        h, w = img_gray.shape
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            img_gray, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )
        return rotated
    except Exception:
        return img_gray


def preprocess_image(img_cv):
    """
    Full preprocessing pipeline:
      1. Grayscale
      2. 2x upscale
      3. Gaussian blur (noise reduction)
      4. Adaptive threshold (handles uneven lighting)
      5. Deskew (fix tilt)
    """
    # 1. Grayscale
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)

    # 2. Resize 2x for better OCR accuracy on small text
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

    # 3. Gaussian blur to reduce noise
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    # 4. Adaptive threshold — handles shadows and uneven lighting
    thresh = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        11, 2
    )

    # 5. Deskew
    thresh = _deskew(thresh)

    return thresh


def _get_ocr_config():
    """
    Return best OCR config. Try Tamil+English first, fall back to English only.
    --oem 3  = best available LSTM engine
    --psm 6  = assume uniform block of text (good for marksheets)
    """
    try:
        langs = pytesseract.get_languages()
        if 'tam' in langs:
            return '-l eng+tam --oem 3 --psm 6'
    except Exception:
        pass
    return '--oem 3 --psm 6'


def _ocr_from_cv2(img_cv):
    """Preprocess then run OCR with best available config."""
    if CV2_AVAILABLE:
        processed = preprocess_image(img_cv)
        pil_img = Image.fromarray(processed)
    else:
        pil_img = Image.fromarray(cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB))

    config = _get_ocr_config()
    text = pytesseract.image_to_string(pil_img, config=config)
    print("OCR OUTPUT:", text)
    return text


def _parse_percentage(text):
    """Extract percentage — never rejects partial text."""
    print("[OCR] Full text:\n", text)
    t = text.lower()

    # Strategy 1: Explicit percentage value
    pct_patterns = [
        r'percentage[^\d]{0,15}(\d{2,3}\.?\d*)',
        r'(\d{2,3}\.\d+)\s*%',
        r'(\d{2,3})\s*%',
        r'%\s*(\d{2,3}\.?\d*)',
        r'total\s*percentage[^\d]{0,10}(\d{2,3}\.?\d*)',
    ]
    for pattern in pct_patterns:
        for match in re.findall(pattern, t):
            try:
                val = float(match)
                if 35.0 <= val <= 100.0:
                    print(f"[OCR] Strategy 1 (explicit %): {val}")
                    return round(val, 2)
            except ValueError:
                continue

    # Strategy 2: Total marks → calculate percentage
    total_patterns = [
        r'grand\s*total[^\d]{0,10}(\d{3,4})',
        r'total\s*marks[^\d]{0,10}(\d{3,4})',
        r'total[^\d]{0,10}(\d{3,4})',
        r'aggregate[^\d]{0,10}(\d{3,4})',
        r'marks\s*obtained[^\d]{0,10}(\d{3,4})',
    ]
    for pattern in total_patterns:
        match = re.search(pattern, t)
        if match:
            try:
                total = float(match.group(1))
                max_marks = 600 if total > 500 else 500
                pct = round((total / max_marks) * 100, 2)
                if 35.0 <= pct <= 100.0:
                    print(f"[OCR] Strategy 2 (total marks): {total}/{max_marks} = {pct}%")
                    return pct
            except ValueError:
                continue

    # Strategy 3: Average of top-5 subject scores
    subject_scores = []
    for m in re.findall(r'\b(\d{2,3})\b', text):
        try:
            val = float(m)
            if 35.0 <= val <= 100.0:
                subject_scores.append(val)
        except ValueError:
            continue

    if subject_scores:
        top5 = sorted(subject_scores, reverse=True)[:5]
        avg = round(sum(top5) / len(top5), 2)
        print(f"[OCR] Strategy 3 (subject avg): top5={top5}, avg={avg}")
        if 35.0 <= avg <= 100.0:
            return avg

    print("[OCR] No percentage found — returning 0 (partial text accepted).")
    return 0


# ── Keyword sets for document type detection ─────────────────────────────────
_DOC_KEYWORDS = {
    "10th": [
        "secondary", "sslc", "matriculation", "10th", "tenth",
        "class x", "secondary education", "icse", "ssc",
    ],
    "12th": [
        "higher secondary", "hsc", "class xii", "plus two", "+2",
        "second year higher", "second year mark", "12th",
    ],
    "degree": [
        "bachelor", "university", "b.tech", "b.sc", "degree",
        "semester", "b.e", "college", "engineering",
    ],
}


def _detect_doc_type(text):
    """Return detected document type string: '10th' | '12th' | 'degree' | 'unknown'."""
    t = text.lower()
    print("[OCR] TEXT:", t[:300])

    # Priority order: 12th before 10th to avoid 'secondary' collision
    for doc_type in ("12th", "10th", "degree"):
        if any(k in t for k in _DOC_KEYWORDS[doc_type]):
            print(f"[OCR] Detected type: {doc_type}")
            return doc_type

    # Fallback scoring
    scores = {
        dt: sum(k in t for k in kws)
        for dt, kws in _DOC_KEYWORDS.items()
    }
    print(f"[OCR] Fallback scores: {scores}")
    best = max(scores, key=scores.get)
    detected = best if scores[best] > 0 else "unknown"
    print(f"[OCR] Detected type: {detected}")
    return detected


def validate_doc_type(ocr_text, expected_type):
    """
    Validate that the OCR text matches the expected document type.

    Parameters
    ----------
    ocr_text     : str   — raw OCR output
    expected_type: str   — '10th' | '12th' | 'degree'

    Returns
    -------
    dict with keys:
        is_valid    : bool
        detected    : str   — what the document appears to be
        matched_kw  : str   — the keyword that triggered detection (or '')
        reason      : str   — human-readable explanation
    """
    try:
        if not ocr_text or not ocr_text.strip():
            return {
                "is_valid": False,
                "detected": "unknown",
                "matched_kw": "",
                "reason": "No text could be extracted from the document. Please upload a clearer image.",
            }

        t = text_lower = ocr_text.lower()

        # Find which keyword matched for the expected type
        matched_kw = ""
        for kw in _DOC_KEYWORDS.get(expected_type, []):
            if kw in t:
                matched_kw = kw
                break

        if matched_kw:
            # Expected type confirmed
            print(f"[OCR] validate_doc_type: '{expected_type}' confirmed via keyword '{matched_kw}'")
            return {
                "is_valid": True,
                "detected": expected_type,
                "matched_kw": matched_kw,
                "reason": f"{expected_type} marksheet confirmed (keyword: '{matched_kw}').",
            }

        # Expected type NOT found — detect what it actually is
        detected = _detect_doc_type(ocr_text)

        if detected == "unknown":
            # OCR ran but no recognisable document keywords found at all
            reason = (
                f"Invalid Document: Could not identify this as a {expected_type} marksheet. "
                f"No recognisable marksheet keywords were found. "
                f"Please upload the correct {expected_type} document."
            )
        else:
            # Detected a different document type
            label_map = {"10th": "10th / Secondary", "12th": "12th / Higher Secondary", "degree": "Degree / University"}
            detected_label  = label_map.get(detected,  detected)
            expected_label  = label_map.get(expected_type, expected_type)
            reason = (
                f"Invalid Document: The uploaded file appears to be a "
                f"{detected_label} marksheet, but a {expected_label} marksheet was expected. "
                f"Please upload the correct document."
            )

        print(f"[OCR] validate_doc_type: INVALID — expected '{expected_type}', detected '{detected}'")
        return {
            "is_valid": False,
            "detected": detected,
            "matched_kw": "",
            "reason": reason,
        }

    except Exception as e:
        print(f"[OCR] validate_doc_type exception: {e}")
        # On unexpected error, allow through rather than crash
        return {
            "is_valid": True,
            "detected": "unknown",
            "matched_kw": "",
            "reason": f"Validation skipped due to error: {e}",
        }


def extract_marks_from_file(filepath):
    """
    Returns (percentage, ocr_text, error_message).
    Accepts partial OCR — never rejects based on image clarity alone.
    Returns pct=0 with no error when text is found but percentage cannot be parsed.
    """
    if not _tesseract_working():
        return None, "", "Error: Tesseract path not configured. Install Tesseract and ensure the path is correct."

    ext = os.path.splitext(filepath)[1].lower()

    try:
        if ext == '.pdf':
            if not PDF2IMAGE_AVAILABLE:
                return None, "", "PDF support not available — install pdf2image."
            pages = convert_from_path(filepath, dpi=250)
            pil_img = pages[0]
            if CV2_AVAILABLE:
                img_cv = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
                text = _ocr_from_cv2(img_cv)
            else:
                config = _get_ocr_config()
                text = pytesseract.image_to_string(pil_img, config=config)
                print("OCR OUTPUT:", text)
        else:
            if CV2_AVAILABLE:
                img_cv = cv2.imread(filepath)
                if img_cv is None:
                    # Fallback: load via PIL then convert
                    pil_img = Image.open(filepath).convert('RGB')
                    img_cv = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
                text = _ocr_from_cv2(img_cv)
            else:
                config = _get_ocr_config()
                text = pytesseract.image_to_string(Image.open(filepath), config=config)
                print("OCR OUTPUT:", text)

        pct = _parse_percentage(text)
        print(f"[OCR] Final percentage: {pct}")

        # Accept partial text — only hard-fail if OCR returned nothing at all
        if not text.strip():
            return None, text, "No text could be extracted. Please upload a clearer image."

        return pct, text, None

    except Exception as e:
        print(f"[OCR] Exception: {e}")
        return None, "", f"OCR processing failed: {str(e)}"

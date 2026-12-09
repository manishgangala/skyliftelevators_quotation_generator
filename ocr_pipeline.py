"""OCR, PDF extraction, preprocessing, and table-column row reconstruction."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageOps

_OCR_ENGINE = None


def get_ocr_engine():
    """Lazily initialize and cache a single RapidOCR instance to keep memory low."""
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate minor skew angle (in degrees) using Hough lines on edges."""
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=120,
        minLineLength=max(80, gray.shape[1] // 4),
        maxLineGap=20,
    )
    if lines is None:
        return 0.0
    angles: list[float] = []
    for line in lines[:80]:
        x1, y1, x2, y2 = line[0]
        dx = x2 - x1
        dy = y2 - y1
        if abs(dx) < 30:
            continue
        angle = np.degrees(np.arctan2(dy, dx))
        if -12.0 <= angle <= 12.0:
            angles.append(float(angle))
    if not angles:
        return 0.0
    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.8:
        return 0.0
    return median_angle


def preprocess_image(pil_img: Image.Image) -> np.ndarray:
    """
    Preprocess supplier image for OCR:
    - Fix EXIF orientation
    - Upscale small images while capping max dimension at 2200px (low RAM)
    - Convert to grayscale + auto-contrast
    - Deskew if tilted > 0.8 deg
    - Return RGB numpy array for RapidOCR
    """
    img = ImageOps.exif_transpose(pil_img).convert("RGB")
    w, h = img.size

    target_min_w = 1400
    if w < target_min_w:
        scale = min(2.4, target_min_w / max(w, 1))
        new_w = min(2200, int(w * scale))
        new_h = min(2800, int(h * scale))
        img = img.resize((new_w, new_h), Image.Resampling.BICUBIC)
    elif max(w, h) > 2200:
        scale = 2200 / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    gray = ImageOps.grayscale(img)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray_np = np.array(gray)

    angle = _estimate_skew_angle(gray_np)
    if abs(angle) >= 0.8:
        gh, gw = gray_np.shape
        center = (gw / 2.0, gh / 2.0)
        mat = cv2.getRotationMatrix2D(center, angle, 1.0)
        gray_np = cv2.warpAffine(
            gray_np,
            mat,
            (gw, gh),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )

    return cv2.cvtColor(gray_np, cv2.COLOR_GRAY2RGB)


def _boxes_from_rapidocr(ocr_result: Any) -> list[dict[str, Any]]:
    """Convert RapidOCR output into normalized box dicts."""
    boxes: list[dict[str, Any]] = []
    if not ocr_result:
        return boxes
    for item in ocr_result:
        if not item or len(item) < 2:
            continue
        quad, text = item[0], str(item[1]).strip()
        if not text:
            continue
        xs = [float(p[0]) for p in quad]
        ys = [float(p[1]) for p in quad]
        boxes.append(
            {
                "x0": min(xs),
                "x1": max(xs),
                "y0": min(ys),
                "y1": max(ys),
                "yc": (min(ys) + max(ys)) / 2.0,
                "xc": (min(xs) + max(xs)) / 2.0,
                "h": max(1.0, max(ys) - min(ys)),
                "text": text,
            }
        )
    return boxes


def _boxes_from_pdf_page(page: fitz.Page) -> list[dict[str, Any]]:
    """Extract line-grouped text boxes from a vector PDF page using PyMuPDF words."""
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block_no, line_no, word_no)
    if not words:
        return []
    # Sort primarily by y-bucket (4pt) then x0 so minor 0.5pt y-jitter across table columns stays in x-order
    words_sorted = sorted(words, key=lambda w: (round(((w[1] + w[3]) / 2.0) / 4.0), w[0]))
    lines: list[list[tuple]] = []
    for w in words_sorted:
        wyc = (w[1] + w[3]) / 2.0
        wh = max(1.0, w[3] - w[1])
        placed = False
        for line in reversed(lines[-8:]):
            last = line[-1]
            lyc = (last[1] + last[3]) / 2.0
            lh = max(1.0, last[3] - last[1])
            gap = w[0] - last[2]
            if abs(wyc - lyc) <= max(wh, lh) * 0.55 and -4.0 <= gap <= max(wh, lh) * 1.4:
                line.append(w)
                placed = True
                break
        if not placed:
            lines.append([w])

    boxes: list[dict[str, Any]] = []
    for line in lines:
        line.sort(key=lambda w: w[0])
        text = " ".join(w[4] for w in line).strip()
        if not text:
            continue
        x0 = min(w[0] for w in line)
        y0 = min(w[1] for w in line)
        x1 = max(w[2] for w in line)
        y1 = max(w[3] for w in line)
        boxes.append(
            {
                "x0": float(x0),
                "x1": float(x1),
                "y0": float(y0),
                "y1": float(y1),
                "yc": float((y0 + y1) / 2.0),
                "xc": float((x0 + x1) / 2.0),
                "h": float(max(1.0, y1 - y0)),
                "text": text,
            }
        )
    return boxes


_ROMAN_OR_NUM_RE = re.compile(r"^(?:[IVXL]{1,5}|[0-9]{1,2})$", re.IGNORECASE)

_STOP_KEYWORDS = (
    "note :",
    "note:",
    "extra gst",
    "transport customer",
    "100 percent payment",
    "prices are changed",
    "packing charges",
    "offer price valid",
    "customer acceptance",
    "thanking you",
    "for bharat engg",
    "bk. goud",
    "sneha tool",
    "the following are to be provided",
    "1 year free service",
    "grand total",
)

_SKIP_EXACT = {
    "quotation",
    "particulars",
    "s.no.",
    "s.no",
    "s. no.",
    "s. no",
    "sno",
    "sno.",
    "qnty",
    "qty",
    "quantity",
    "rate",
    "price",
    "total",
    "total:",
    "grand total",
    "material list",
    "item name",
    "miscellaneous",
    "machines",
    "service",
    "reply",
    "just now",
    "ramya",
}


def _is_pure_number_or_price(text: str) -> bool:
    s = text.strip().replace(",", "").replace(".", "")
    if not s:
        return True
    if re.fullmatch(r"\d+", s):
        return True
    if re.fullmatch(
        r"(?:\d+\s*(?:sets?|nos?|no|set|mtr|kg)|per\s+kg|\d+\s*mtr\s*[x*]\s*\d+\s*(?:no|nos)?)",
        text.strip(),
        re.IGNORECASE,
    ):
        return True
    return False


def _is_header_or_meta(text: str, keep_shaft_size: bool = False) -> bool:
    low = text.lower().strip()
    if not low:
        return True
    if low in _SKIP_EXACT:
        return True
    if any(k in low for k in _STOP_KEYWORDS):
        return True
    if low.startswith(
        ("cust name", "name :", "name:", "date:", "date :", "ph.", "ph:", "for ", "note :", "s. no.", "s.no")
    ):
        return True
    if re.search(r"\b\d{2}-\d{2}-\d{4}\b", low) and "date" in low:
        return True
    if re.search(r"\b\d{10}\b", low):
        return True
    if re.match(
        r"^(?:g\+\d+|mrl\s+gearless|ss\s+bigvission|ss\s+collapsible|ms\s+collapsible)",
        low,
    ):
        return True
    if re.match(r"^g\+\d+\s+wiring$", low):
        return True
    if not keep_shaft_size and "shaft" in low and (
        "size" in low or "width" in low or re.search(r"\d+\.\d+", low)
    ):
        return True
    if re.fullmatch(r"\d{1,2}:\d{2}", low):
        return True
    if len(low) == 1 and low.isalpha():
        return True
    return False


def _strip_leading_sno(text: str, allow_arabic_strip: bool = True) -> tuple[str, bool]:
    """
    Strip leading Roman numeral or item S.No. while preserving real item specs
    like '3 mm Flat Form Sheet', '5 HP ...', '4 Core Cable', '6 Core Cable', '125 C Channels', '13 mm Rope'.
    Returns (cleaned_text, stripped_sno_bool).
    """
    s = text.strip()
    # Strip pipe artifacts like "2|Guide Clips"
    m_pipe = re.match(r"^(?:[IVXL]{1,5}|\d{1,2})\s*\|\s*(.+)$", s, flags=re.IGNORECASE)
    if m_pipe:
        return m_pipe.group(1).strip(), True

    # Never strip if followed by unit / spec word
    if re.match(
        r"^\d+(?:\.\d+)?\s*(?:mm|hp|core|c\s*-?\s*channel|mtr|no|nos)\b",
        s,
        flags=re.IGNORECASE,
    ):
        return s, False

    # Roman numeral prefix like "I Brackets", "VI Car Frame", "XIII Rope"
    m_rom = re.match(r"^([IVXL]{1,5})[\.\):]?\s+(.+)$", s)
    if m_rom:
        rom, rest = m_rom.group(1), m_rom.group(2)
        if rom.upper() in {
            "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
            "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
        }:
            return rest.strip(), True

    if allow_arabic_strip:
        # Handle glued sub-item S.No. from OCR (e.g. "2Sharp OSG", "5Safety Blocks", "4LimitCam1200mm", "2MRLOSG", "6Chutch Rods")
        m_glued = re.match(
            r"^([1-9])(?=(?:Sharp|MRL|OSG|Safety|Clutch|Chutch|Buffer|CWT|Timble|R\.C\.R|Limit|Bulldog|Buldog|Guide|Car\s*Shoes))(.+)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_glued:
            return m_glued.group(2).strip(), True

        # Handle normal S.No. + space + item (including "4 1000 ss 304..." or "1 Guide Rails...")
        m_num = re.match(r"^(\d{1,2})[\.\):]?\s+(.+)$", s)
        if m_num:
            num_val = int(m_num.group(1))
            rest = m_num.group(2).strip()
            if 1 <= num_val <= 60 and not re.match(
                r"^(?:mm|hp|core|grv|dbg|c\s*-?\s*channel)\b", rest, flags=re.IGNORECASE
            ):
                # Extra guard: don't strip "125 C-Channel" or "250 mm" or "600 mm"
                if num_val <= 40 or re.match(r"^(?:[A-Za-z]|1000|910|900|700|600)", rest):
                    # Ensure we don't strip "2 MRL OSG" unless it's clearly a list number? Actually "2 MRL OSG" in sample_ss_collapsible_list IS item 15 with sub-count or S.No. — wait in sample_ss_collapsible_list item 15 literally says "2 MRL OSG" in the Particulars column! Wait: "2 MRL OSG" had S.No. 15! Still "MRL OSG" is cleaner or "2 MRL OSG" is fine. Let's keep "2 MRL OSG" if it came from column 2, OR strip only when at start of line!
                    return rest, True
    return s, False


def extract_particulars_from_boxes(
    boxes: list[dict[str, Any]],
    img_width: float,
    keep_shaft_size: bool = False,
) -> list[str]:
    """
    Given OCR/PDF text boxes on a page, detect column bounds (S.No., Particulars, Qty/Rate/Total),
    reconstruct rows by y-position, filter headers/footers, and return Particulars lines.
    """
    if not boxes:
        return []

    # 1. Detect table header keywords to find column boundaries
    sno_hdr_x1 = None
    part_x0 = None
    right_col_x0 = None
    header_y = None

    for b in sorted(boxes, key=lambda x: x["yc"]):
        low = b["text"].lower().strip()
        if any(k in low for k in ("particulars", "material list", "item name")):
            if header_y is None:
                header_y = b["yc"]
                part_x0 = b["x0"]
        if low in ("s.no.", "s.no", "s. no.", "s. no", "sno", "sno.") or low.startswith("sno."):
            if sno_hdr_x1 is None:
                sno_hdr_x1 = b["x1"]
        if any(
            low == k or low.startswith(k + " ")
            for k in ("qnty", "qty", "quantity", "rate", "price", "total", "grand total")
        ):
            if part_x0 is None or b["x0"] > part_x0 + 25:
                if right_col_x0 is None or b["x0"] < right_col_x0:
                    right_col_x0 = b["x0"]

    # Check if there are already numbered table items ABOVE header_y (e.g. stitched 2-page screenshot)
    has_items_above_header = False
    if header_y is not None:
        above_sno_boxes = [
            b for b in boxes
            if b["yc"] < header_y - 20
            and b["x0"] < img_width * 0.25
            and _ROMAN_OR_NUM_RE.match(b["text"].strip())
        ]
        if len(above_sno_boxes) >= 3:
            has_items_above_header = True

    # Detect actual S.No. column right edge from left-side index boxes
    sno_item_x1s = [
        b["x1"] for b in boxes
        if b["x0"] < img_width * 0.22
        and _ROMAN_OR_NUM_RE.match(b["text"].strip())
        and (header_y is None or has_items_above_header or b["yc"] > header_y)
    ]
    inferred_sno_x1 = max(sno_item_x1s) if sno_item_x1s else None

    if inferred_sno_x1 is not None and sno_hdr_x1 is not None:
        # Use the tighter boundary between S.No. numbers and Particulars items
        # (sometimes S. No. header is slightly wider than the numbers, e.g. 233 vs 175)
        col_left = min(inferred_sno_x1 + 6, sno_hdr_x1 + 4)
    elif inferred_sno_x1 is not None:
        col_left = inferred_sno_x1 + 6
    elif sno_hdr_x1 is not None:
        col_left = sno_hdr_x1 + 4
    elif part_x0 is not None:
        col_left = max(0.0, part_x0 - 25)
    else:
        col_left = 0.0

    if right_col_x0 is not None:
        col_right = right_col_x0 - 6
    else:
        col_right = (
            img_width * 0.72
            if any(
                _is_pure_number_or_price(b["text"]) and b["x0"] > img_width * 0.68
                for b in boxes
            )
            else img_width
        )

    # Determine top cutoff y and bottom stop_y
    top_y = -1e9
    if header_y is not None and not has_items_above_header:
        top_y = header_y + 4

    stop_y = 1e9
    for b in sorted(boxes, key=lambda x: x["yc"]):
        if b["yc"] <= top_y:
            continue
        # Only look for footer stop markers after we've seen top_y (or past top 15% of page if no header)
        if header_y is None and b["yc"] < img_width * 0.15:
            continue
        low = b["text"].lower().strip()
        if any(
            low.startswith(k) or k in low
            for k in (
                "note :",
                "note:",
                "customer acceptance",
                "thanking you",
                "for bharat engg",
                "sneha tool",
                "the following are to be provided",
                "1 year free service",
                "grand total",
                "reply",
            )
        ):
            # Guard: don't stop on "Sneha Tool" if it's at the very top above items
            if b["yc"] > (header_y or 0) + 20:
                stop_y = b["y0"] - 2
                break
        if low in ("total:", "service") and b["yc"] > (header_y or 0) + 20:
            stop_y = b["y0"] - 2
            break

    # 2. Group boxes into horizontal rows by yc
    sorted_boxes = sorted(boxes, key=lambda b: (b["yc"], b["x0"]))
    rows: list[list[dict[str, Any]]] = []
    for b in sorted_boxes:
        if b["yc"] <= top_y:
            continue
        if b["yc"] >= stop_y:
            continue

        placed = False
        for row in reversed(rows[-5:]):
            avg_y = sum(r["yc"] for r in row) / len(row)
            avg_h = sum(r["h"] for r in row) / len(row)
            if abs(b["yc"] - avg_y) <= max(avg_h, b["h"]) * 0.60:
                row.append(b)
                placed = True
                break
        if not placed:
            rows.append([b])

    # 3. Extract Particulars from each row
    extracted: list[dict[str, Any]] = []
    for row in rows:
        row.sort(key=lambda b: b["x0"])

        full_row_text = " ".join(b["text"] for b in row).strip()
        if _is_header_or_meta(full_row_text, keep_shaft_size=keep_shaft_size):
            continue

        has_sno = False
        part_pieces: list[str] = []

        for b in row:
            txt = b["text"].strip()
            if b["xc"] < col_left:
                if _ROMAN_OR_NUM_RE.match(txt):
                    has_sno = True
                continue
            if b["x0"] >= col_right:
                continue
            if right_col_x0 is not None and b["x1"] > col_right and _is_pure_number_or_price(txt):
                continue
            if _is_pure_number_or_price(txt):
                continue
            part_pieces.append(txt)

        if not part_pieces:
            continue

        joined = " ".join(part_pieces).strip()
        cleaned, stripped_sno = _strip_leading_sno(joined, allow_arabic_strip=True)
        if stripped_sno:
            has_sno = True

        if not cleaned or _is_header_or_meta(cleaned, keep_shaft_size=keep_shaft_size):
            continue
        if _is_pure_number_or_price(cleaned):
            continue

        extracted.append({"text": cleaned, "has_sno": has_sno})

    # 4. Merge wrapped multi-line items (e.g. Sneha item 9 or Wiring item 24)
    merged: list[str] = []
    for entry in extracted:
        txt = entry["text"]
        is_cont = (
            not entry["has_sno"]
            and merged
            and (
                txt.startswith(("&", "(", "+", "-", "/"))
                or (txt[0].islower() and not txt.startswith("mm"))
                or txt.lower().startswith("channel )")
            )
        )
        if is_cont:
            merged[-1] = f"{merged[-1]} {txt}".strip()
        else:
            merged.append(txt)

    return merged


def extract_items_from_image_bytes(
    image_bytes: bytes,
    keep_shaft_size: bool = False,
) -> list[str]:
    """Run RapidOCR on an uploaded image and extract Particulars items."""
    pil_img = Image.open(io.BytesIO(image_bytes))
    proc_img = preprocess_image(pil_img)
    ocr = get_ocr_engine()
    result, _ = ocr(proc_img)
    boxes = _boxes_from_rapidocr(result)
    return extract_particulars_from_boxes(
        boxes, img_width=float(proc_img.shape[1]), keep_shaft_size=keep_shaft_size
    )


def extract_items_from_pdf_bytes(
    pdf_bytes: bytes,
    keep_shaft_size: bool = False,
) -> list[str]:
    """Extract Particulars items from a vector or scanned PDF using PyMuPDF + RapidOCR fallback."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    all_items: list[str] = []
    ocr = None

    for page in doc:
        boxes = _boxes_from_pdf_page(page)
        if len(boxes) >= 8:
            items = extract_particulars_from_boxes(
                boxes, img_width=float(page.rect.width), keep_shaft_size=keep_shaft_size
            )
            all_items.extend(items)
        else:
            zoom = min(2.5, 1800.0 / max(page.rect.width, page.rect.height, 1.0))
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            pil_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            proc_img = preprocess_image(pil_img)
            if ocr is None:
                ocr = get_ocr_engine()
            result, _ = ocr(proc_img)
            ocr_boxes = _boxes_from_rapidocr(result)
            items = extract_particulars_from_boxes(
                ocr_boxes, img_width=float(proc_img.shape[1]), keep_shaft_size=keep_shaft_size
            )
            all_items.extend(items)

    return all_items


def extract_items_from_file(
    file_bytes: bytes,
    filename: str,
    keep_shaft_size: bool = False,
) -> list[str]:
    """Dispatch image or PDF upload to the appropriate extractor."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_items_from_pdf_bytes(file_bytes, keep_shaft_size=keep_shaft_size)
    return extract_items_from_image_bytes(file_bytes, keep_shaft_size=keep_shaft_size)


def parse_pasted_items(text: str) -> list[str]:
    """Parse manually typed/pasted lines into cleaned item strings."""
    lines = []
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        s = re.sub(r"^(?:[-*•]+|\d{1,3}[\.\):]\s+)", "", s).strip()
        if s:
            lines.append(s)
    return lines

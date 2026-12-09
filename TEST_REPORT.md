# Skylift Elevators Quotation App — Test Report

**Test Date:** 2026-12-05  
**Python Environment:** Python 3.11.18 (`.venv`)  
**Zero Paid APIs / Zero LLMs:** Verified — all OCR, fuzzy matching, PDF generation, and history run locally using `rapidocr-onnxruntime`, `PyMuPDF`, `rapidfuzz`, `ReportLab`, and `SQLite`.

---

## 1. Supplier Sample OCR & Matching Accuracy

All 8 files in `supplier_image_samples/` were processed end-to-end through `ocr_pipeline.py` (`extract_items_from_file`) and `matching.py` (`match_items`, with Cabin & Bracket Set grouping and material overrides).

| Sample File | Format | Items Extracted / Expected | Auto-Matched (>= 90) | Flagged Yellow (< 90) | Notes |
| --- | --- | --- | --- | --- | --- |
| `sample_auto_door_G3.jpg` | Bharat Engg (JPG) | 22 / 22 | 22 / 22 (100.0%) | 0 | Cabin collapsed to 1 canonical line; Car Frame Set + 6 sub-items kept; specs `520x1x3x3Grv`, `13 mm 19x3` preserved. |
| `sample_ms_collapsible_G5.jpg` | Bharat Engg cropped (JPG) | 24 / 24 | 24 / 24 (100.0%) | 0 | Right-cropped Qnty/Rate/Total handled cleanly; `W/OSill` -> `without Sill`; Cabin & Bracket Set collapsed. |
| `sample_ss_collapsible_G7.jpg` | Bharat Engg (JPG) | 24 / 24 | 24 / 24 (100.0%) | 0 | `7.5 HP` & `(530x13x3Grv)` and `13 mm 31x3` preserved; Cabin & Bracket Set collapsed. |
| `sample_ss_collapsible_list.jpg` | 2-page screenshot (JPG) | 26 / 26 | 22 / 26 (84.6%) | 4 | Both halves (items 2–17 above repeated header + 18–28 below) extracted; `Service` footer excluded. |
| `sample_mrl_gearless_G3.jpeg` | Bharat MRL (JPEG) | 25 / 25 | 22 / 25 (88.0%) | 3 | `600 O/P Jhonson`, `700 O/P`, `16 + 5 mm`, `Rope 40x4` preserved; MRL-specific items flagged yellow. |
| `sample_wiring_list_G9.jpg` | WhatsApp Excel screenshot (JPG) | 26 / 26 | 24 / 26 (92.3%) | 2 | Phone status bar & WhatsApp `Reply` bar excluded; `SADDLESS3/4` -> `Saddle 3/4`; wrapped item 24 merged. |
| `sample_sneha_6_passenger.pdf` | Sneha Vector PDF | 24 / 24 | 20 / 24 (83.3%) | 4 | All prices, quantities, `Miscellaneous`/`Machines` headers, and footer discarded. |
| `sample_sneha_10_passenger.pdf` | Sneha Vector PDF | 25 / 25 | 22 / 25 (88.0%) | 3 | Multi-line item 9 merged cleanly (`Car Counter 100 Channel`); `Sharp 10 HP Machine (Totus)` matched. |
| **TOTAL** | **8 files** | **196 / 196 (100.0%)** | **180 / 196 (91.8%)** | **16** | **0 leaked prices/quantities/headers/footers.** |

---

## 2. Unit, Integration & Visual Verification

- **Unit & Integration Suite (`test_all.py`)**: Passed (`ALL UNIT & INTEGRATION TESTS PASSED!`)
  - Verified Indian number parsing (`585000`, `5,85,000`, `Rs.5,30,000/-`) and Indian words (`Five Lakhs Thirty Thousand Rupees only`, `Twelve Lakhs Fifty Thousand Rupees only`, `One Crore Rupees only`).
  - Verified electrical rules (`electrical.py`):
    - `Fan Grill` inside Cabin does NOT block `Fan` / `Car LED Light and Fan`.
    - Existing `Fan` replaces `Car LED Light and Fan` with `Car LED Light` only.
    - Existing `Infrared Door Curtain (Sensor)` prevents duplicate `AD Sensor`.
    - `NC Limit Switch` and `NO Limit Switch` are both preserved without false fuzzy merging.
    - Controller choice (`HP Mount Controller` + ARD -> `HP Mount Controller with ARD & Batteries`, `Controller Panel with VVVF Drive`, `None`) and separate `ARD with Battery` rule behave per spec.
  - Verified SQLite learning (`corrections` rename/delete, `custom_items`), 20-quotation cap pruning, JSON backup/restore round-trip, and graceful empty return on unreadable/blank images.
- **Sample PDFs (`sample_output/`)**: Visually rendered to PNG via PyMuPDF and inspected:
  1. `Quotation_Ramesh_Garu_Collapsible_SKYLIFT_ELEVATORS.pdf` (Collapsible Gate, G+4, 6 Passengers, ARD Yes) — 2 pages.
  2. `Quotation_Chandrashekar_Garu_AutoDoor_SKYLIFT_ELEVATORS.pdf` (Auto Door, G+3, 6 Passengers) — 2 pages.
  3. `Quotation_Mohd_Naser_ShaftSize_SKYLIFT_ELEVATORS.pdf` (Shaft Size 5.7 x 5.8 ft shown) — 2 pages.
  4. `Quotation_Srinivas_Reddy_LongList50_SKYLIFT_ELEVATORS.pdf` (50 items long list, page break & repeated header verification) — 2 pages.
- **Streamlit App Smoke Test**: Started `streamlit run app.py --server.port 8598 --server.headless true` and verified `HTTP 200` response.
- **v2 Hardening & Upgrades Verification (`test_v2.py` + HTTP smoke checks)**: Passed (`ALL V2 TESTS PASSED!`):
  - Verified `knowledge.py` embedded fallbacks succeed with zero `FileNotFoundError` even when `knowledge/` is absent.
  - Verified `pdf_generator.py` left-side fallback renders both `SKYLIFT` and `ELEVATORS` when `brand/logo.png` is absent (`fallback_logo_p1.png` visually inspected).
  - Verified SQLite draft persistence (`save_draft`, `load_draft`, `clear_draft`) and 14-day auth session tokens (`create_auth_token`, `validate_auth_token`, `revoke_auth_token`).
  - Verified `whatsapp_bot.py` end-to-end 7-turn image-to-PDF state machine (`Quotation_Ramesh_Garu_SKYLIFT_ELEVATORS.pdf`) plus live `uvicorn` `/health` (`{"ok":true}`) and `/webhook` challenge verification (`CHALLENGE_OK`).
  - Verified large 3024x4032 JPEG handling without crashes.

---

## 3. Compliance Checklist (Sections 3 to 7)

### Section 3 — Screens & UI
- [x] Simple 4-step wizard with progress bar (`Step 1 of 4` .. `Step 4 of 4`).
- [x] Step 1: Client name, optional Location, Amount in rupees, editable Date defaulting to today (`DD-MM-YYYY`).
- [x] Step 2: Large multiple-choice buttons for Floors (`G+1`..`G+7`, `Other`, automatic `Stops = floors + 1`), Gate type (`Collapsible Gate` / `Auto Door`), Passengers (`4`, `6`, `8`, `10`, `Other`), Door frames (`SS 202` / `SS 304` / `MS`), Cabin (`SS 202` / `SS 304`), Controller (`HP Mount Controller` / `Controller Panel with VVVF Drive` / `None`), Include ARD with Battery (`Yes` / `No`), Show shaft size (`No` / `Yes` + width/depth in feet), Add electrical items automatically (`Yes` / `No`).
- [x] Step 3: Upload JPG/PNG/WEBP/PDF or "Type / paste items instead"; Review screen with numbered list, Edit / Delete / Move up-down buttons, "Add item", separated "Electrical items (auto-added)" block showing what was added and why, yellow highlight for low-confidence (< 90) matches.
- [x] Step 4: Summary, "Make PDF", "Download PDF", "Share on WhatsApp" (`wa.me` link + instruction to attach downloaded PDF).
- [x] History page: last 3 quotations prominently with "Download again" and "Use as starting point"; up to 20 kept in SQLite; "Backup history" (`.json`) and "Restore history" (`.json`).
- [x] 4-digit PIN lock screen (`st.secrets["APP_PIN"]` / `APP_PIN` env var, default `1234`).

### Section 4 — Reading the Supplier Image (No AI)
- [x] RapidOCR (`rapidocr-onnxruntime`) + PyMuPDF (`fitz`) with grayscale/autocontrast/upscale/deskew preprocessing.
- [x] Row reconstruction by y-position and column detection isolating Particulars and discarding S.No., Qty, Rate, Total, headers, supplier info, phone numbers, NOTE blocks, signatures, shaft sizes, and section headers.
- [x] Leading Roman/Arabic S.No. stripping & OCR typo fixes.
- [x] `rapidfuzz` matching against `knowledge/items_master.json` & `knowledge/spelling_variants.json` keeping numbers/specs (`13mm 25x3`, `700`/`910`, `4 Nos`, HP/groove) and flagging < 90 in yellow.
- [x] Cabin & Bracket Set sub-items collapsed to exact canonical formats; Car Frame Set followed by its sub-items.
- [x] User's Door Frame and Cabin material answers override the image.
- [x] Never outputs prices, rates, quantity columns, or supplier names.
- [x] SQLite learning (`corrections` rename/delete + `custom_items`).

### Section 5 — Electrical Items
- [x] Uses `knowledge/electrical_rules.json` (`collapsible_gate` and `auto_door`).
- [x] Deduplicates via `equivalents_do_not_duplicate` (e.g. `Fan` -> adds `Car LED Light` instead of `Car LED Light and Fan`; `Fan Grill` does not block `Fan`; `Infrared Door Curtain (Sensor)` blocks `AD Sensor`).
- [x] ARD rule & controller placement (`before COP H/S AD and LOP H/S` for Auto Door).
- [x] Separated review block with per-item reasons + one-tap delete, plus on-demand "Add electrical items" button.

### Section 6 — Quotation PDF (A4)
- [x] Navy `#122043`, Gold `#C09026`, white background, `#F4F6FA` row shading, cropped `brand/logo.png` top-left (~2.65 cm wide, aspect ratio preserved).
- [x] Full header band, thin gold line, navy `QUOTATION` title bar, `Quotation To` & `Quotation Details`, `Specifications`, `Terms of Payment` with gold-bordered Total box & Indian words, `Scope of Supply` table with repeated header and `NOSPLIT` rows, `Electrical Items` gold subheading row.
- [x] `Service` (`1 year free service`), numbered 1–7 client responsibilities, red-gold `NOTE` box, `Terms & Conditions`, closing signatures, and per-page footer with `Page X of Y`.

### Section 7 — Rules & Edge Cases
- [x] Accepts `585000` or `5,85,000` and formats with Indian comma grouping.
- [x] Rejects empty client name or zero amount with friendly error messages.
- [x] File naming `Quotation_<ClientName>_SKYLIFT_ELEVATORS.pdf`.
- [x] Saves generated quotations (metadata + answers + items + PDF bytes) to SQLite `quotations`.
- [x] Phone-friendly single-column layout (`>= 360px` wide) with large tap targets (`>= 44–48px`).
- [x] Graceful OCR failure handling allowing manual entry / paste.
- [x] No external AI/paid API runtime calls.

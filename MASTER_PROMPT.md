# MASTER PROMPT — Skylift Elevators Quotation App

You are building a complete, working, **free-to-run** web app end to end. Do NOT ask me questions; every decision is already made below. Build it, run it, test it with the sample files in this folder, fix problems yourself, and finish with a working project plus a README. Zero paid services, zero API keys, no AI/LLM calls anywhere in the app.

## 1. What the app is
A mobile-first website for **Skylift Elevators** (lift manufacturing & installation). The user is my father, a non-technical person using it on his **phone browser**. He gives a few details, uploads the supplier's item list as an image, answers simple multiple-choice questions, and gets a professional branded quotation PDF.

## 2. Tech stack (all free)
- Python 3.11, **Streamlit** (UI), **RapidOCR (rapidocr-onnxruntime)** for reading images, **rapidfuzz** for matching, **ReportLab** for PDF, **SQLite** for history, **pdf2image/PyMuPDF** if a PDF is uploaded.
- Must deploy on **Streamlit Community Cloud** (free). Provide `requirements.txt` and `packages.txt` if needed. Keep memory low (the free tier has about 1 GB).
- No Ollama, no Gemini/OpenAI or any paid/limited API.

## 3. Screens (big buttons, large text, phone-first, English only)
Simple 4-step wizard with a progress bar:
1. **Client details**: Client name (text), Location (optional text), Amount in rupees (number). Date = today automatically (format DD-MM-YYYY, editable).
2. **Lift questions** (all multiple choice, large buttons, with sensible defaults):
   - Floors: G+1, G+2, G+3, G+4, G+5, G+6, G+7, Other (type number). Stops = floors + 1 automatically.
   - Gate type: Collapsible Gate / Auto Door
   - Passengers: 4, 6, 8, 10, Other
   - Door frames: SS 202 / SS 304 / MS
   - Cabin: SS 202 / SS 304
   - Controller: HP Mount Controller / Controller Panel with VVVF Drive / None
   - Include ARD with Battery? Yes / No
   - Show shaft size? No (default) / Yes (then width and depth in feet)
   - Add electrical items automatically? Yes (default) / No
3. **Upload items**: upload a photo/screenshot (JPG/PNG) or PDF of the supplier's list, or tap "Type / paste items instead". The app reads it and shows the **Review screen**: a numbered list, each item with Edit / Delete / Move up-down buttons, "Add item", and a clearly separated section "Electrical items (auto-added)" showing what was added and why. Items that the OCR matched with low confidence are highlighted in yellow so he checks them.
4. **Preview & Download**: show summary, "Make PDF" button, "Download PDF", and "Share on WhatsApp" (use a wa.me link with a short message plus the instruction to attach the downloaded PDF).

Also a **History** page: the last 3 quotations (client, date, amount) each with "Download again" and "Use as starting point" (loads its details and items to make a new one). Keep the last 20 in the database but show 3 prominently. Add "Backup history" (download .json) and "Restore history" (upload .json) because free hosting can reset files.

A simple 4-digit **PIN** screen on first open (PIN stored in Streamlit secrets or env var `APP_PIN`, default `1234`, document how to change it).

## 4. Reading the supplier image (no AI)
Supplier images are tables with columns like S.No., Particulars, Qty, Rate, Total (Bharat Engg Enterprises, Sneha Tool & Engg Works, etc.), with sub-items grouped under main items (e.g. "Car Frame Set..." followed by Car Shoes, CWT shoes, Timble Rods, Buffer Spring, Safety Blocks, Clutch Rods; "SS Cabin..." followed by 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill; "Bracket Set" followed by its parts).
Pipeline:
1. OCR with RapidOCR. Preprocess first (upscale small images, grayscale, auto-contrast, deskew if needed).
2. Rebuild rows from text boxes by y-position. Keep only the **Particulars** column. Discard: S.No., Qty, Rate, Total, Grand total, "QUOTATION", "Cust Name", "Date", supplier/company names and logos, phone numbers, the NOTE block (GST, Transport, Payment, Packing, Offer valid), "Customer acceptance signature", "Thanking you", "Approxly", headers like "Miscellaneous" and "Machines", and any line that is a shaft size (e.g. "Shaftsizes : 5.7/5.8") — unless the user chose to show shaft size.
3. Strip Roman numerals / leading numbers from each item. Fix common OCR errors.
4. Match each cleaned line against `knowledge/items_master.json` and `knowledge/spelling_variants.json` with rapidfuzz. If similarity >= 90: use the standard name but keep numbers that came from the image (rope size like 13mm 25x3, door size 910, counts like 4nos, motor HP). If between 70 and 90: keep the OCR text but flag yellow. Below 70: keep the OCR text and flag yellow.
5. Sub-items grouped under a main item (car frame set, cabin, bracket set): the quotation uses these formats exactly as in our past quotations:
   - Cabin: one line "SS 202 Cabin (Plain), 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill" (use 304 or 202 from the user's choice, which overrides the image).
   - Bracket Set: one line "Bracket Set: Limit Brackets, Reed Brackets, R.C.R. Coil Fixing 50x50x5 600 mm, R.C.R. Bracket, Striker, Cable Fixing Holder, Limit Cam 1200 mm".
   - Car frame set: the main line "Car Frame Set with Safety up to 1300 DBG" followed by separate lines Car Shoes, CWT Shoes, Timble Rods, Buffer Spring, Safety Blocks, Clutch Rods.
6. The user's multiple-choice answers **override** the image: door frame material (SS 202 / SS 304 / MS) and cabin material replace the material words in the matching lines.
7. Never output prices, rates, quantities columns or supplier names in the final quotation (keep numbers that are part of the item's name/spec).
8. Learning: every edit the user makes on the review screen (rename, delete, add) is saved to the SQLite table `corrections` (ocr_text -> final_text) and applied automatically next time. New items he adds are added to the items master (in the database) so matching improves with use.
Test the pipeline on every file in `supplier_image_samples/` and print a short accuracy report (how many lines were read correctly after matching) into `TEST_REPORT.md`. Aim for at least 90% of items correct before the review screen. If a sample fails badly, improve preprocessing and the row-grouping logic until it passes.

## 5. Electrical items (the "knowledge")
Load `knowledge/electrical_rules.json`. When "Add electrical items automatically" is Yes:
- Collapsible Gate -> add the `collapsible_gate` set. Auto Door -> add the `auto_door` set (detailed wiring list; the controller line goes just before "COP H/S AD" and "LOP H/S").
- Add only items not already in the uploaded list, using the `equivalents_do_not_duplicate` groups (for example, if "Fan" is already in the list, do not add "Car LED Light and Fan"; add "Car LED Light" instead).
- ARD rule exactly as described in the JSON. Controller name comes from the user's choice (HP Mount Controller with ARD & Batteries when ARD is Yes and the controller is HP Mount; otherwise as chosen).
- Show the added items in a separate, clearly labeled block on the review screen so he can remove any with one tap.
- Also support a quick button on the review screen: "Add electrical items" (runs the same logic later, for when he forgot).

## 6. Quotation PDF — NEW professional branded design (A4)
Brand colors from the logo: **Navy #122043** and **Gold #C09026**, white background, light grey #F4F6FA for row shading. Use the logo at `brand/logo.png` (keep its aspect ratio; place at top-left, about 3 cm wide; crop empty margins around it). Font: Helvetica family (or bundle a free font like Poppins/Inter if embedded correctly).
**Page layout**
- Header band: logo left; right side company name "SKYLIFT ELEVATORS" (navy, bold), tagline "Manufacturing & Installation of all types of lifts", address "Plot No. 47, Sundar Nagar Colony, Sanathnagar, E.S.I, Hyderabad, Telangana – 500018", phones "83099 12766 | 80198 82850", email "gangalakiran367@gmail.com", website "www.skyliftelevators.in". A thin gold line under the header.
- Title bar (navy with white text): "QUOTATION".
- Two info boxes side by side: "Quotation To" (client name, location if given) and "Quotation Details" (Date, Lift Type, Floors/Stops, Passengers).
- "Specifications" box: bullet list: floors, stops, passengers, gate type; shaft size only if chosen; door frames and cabin material.
- "Terms of Payment" box: Cash on Delivery; Total: Rs.X,XX,XXX/- shown in a highlighted gold-bordered box; "In words: ... Rupees only" (Indian numbering: Lakhs/Thousand, e.g. 5,30,000 -> "Five Lakhs Thirty Thousand Rupees only"); "As per specifications attached at prevailing rates without taxes."
- Item table titled "Scope of Supply": columns S. No. | Particulars. Navy header row with white text, alternating light-grey/white rows, thin borders, repeat the header on every page, never split a row across pages. Electrical items appear in the same continuous numbering under a subheading row "Electrical Items" (gold text on light-gold background).
- "Service": "1 year free service".
- "The following are to be provided by the client at his own cost" (numbered): 1. Lift shaft should be completed in all respects. 2. Machine support beams to be provided at site as per our requirement. 3. Pit should be dug of required depth and should be waterproofed. 4. Scaffolding in the lift shaft to be provided. 5. Minor builder (civil) works for grouting of the brackets, door posts, machine, controller, etc., to be provided. 6. Three phase and single phase power supply to be provided at machine room. 7. Hoist way lighting to be provided.
- NOTE box (red-gold accent): "The offer / prices are valid for 15 days within the quotation provided."
- Terms & Conditions: "We reserve the right to discontinue the work at any time until payments are made as agreed and we have assurance satisfactory to us that the subsequent payments will be made as they fall."
- Closing: "Thanking You For Your Business," then "For SKYLIFT ELEVATORS" with a signature line, and on the right "Customer Acceptance Signature" with a signature line.
- Footer on every page (small, grey, with a gold line above): company name, address and phone numbers, and "Page X of Y".
Make it look premium and clean, with consistent spacing. No page may end with a lone heading. Keep to 2 pages for typical quotations (about 25-50 items).

## 7. Rules and edge cases
- Amount input accepts 585000 or 5,85,000; format as Indian grouping in the PDF.
- Reject empty client name or zero amount with a friendly message.
- File names: `Quotation_<ClientName>_SKYLIFT_ELEVATORS.pdf`.
- Save every generated quotation (client, date, amount, all form answers, final items, PDF bytes) to SQLite `quotations`.
- Everything must work on a phone screen (>= 360 px wide): single column, big tap targets, no horizontal scroll.
- Handle OCR failure gracefully: show "I could not read this image clearly. Please try a clearer photo or use Type / paste items" and still allow manual entry.
- No external network calls at runtime other than package downloads at install time. OCR model files must be bundled or downloaded once at startup and cached.

## 8. Deliverables (must all exist when you finish)
1. Complete project folder: `app.py` (or a multipage structure), modules for ocr, matching, electrical rules, pdf generation, database, `requirements.txt`, `packages.txt`, `.streamlit/config.toml` (navy/gold theme), the `knowledge/` and `brand/` folders.
2. `README.md` with: how to run locally (`streamlit run app.py`) and **step-by-step free deployment to Streamlit Community Cloud** (create GitHub repo, push, deploy at share.streamlit.io, set `APP_PIN` secret), how to add the app to the phone home screen, how to change the PIN, how to back up / restore history.
3. `sample_output/` with 4 generated PDFs: one collapsible gate (G+4, 6 passengers, ARD yes), one auto door (G+3), one with shaft size shown, one long list (50 items) to prove page breaks. Visually check the PDFs yourself (render pages to images and inspect) and fix any layout problem before finishing.
4. `TEST_REPORT.md` as described in section 4, plus a checklist confirming every item in sections 3 to 7.
Work autonomously until all of this is done and tested. At the end, give me a short summary: what you built, how to run it, and the exact steps I must do myself (GitHub account, deploy).

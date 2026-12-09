# Skylift Elevators — Quotation Maker

A mobile-first web app for **Skylift Elevators** to turn supplier material lists (photos, screenshots, PDFs, or pasted text) into branded A4 quotation PDFs from a phone browser — with **zero paid services, zero API keys, and zero external AI calls**.

## Features

- **4-Digit PIN Lock** with optional 14-day "Keep me signed in" phone session.
- **Auto-Saved Draft Resume**: Saves your progress in SQLite at every step and edit so closing or refreshing your phone browser resumes right where you paused until the PDF is generated.
- **4-Step Phone-First Wizard**:
  1. **Client Details**: Client name, optional location, amount in rupees (Indian comma grouping + Indian words), and date (`DD-MM-YYYY`).
  2. **Lift Specs**: Tap-friendly multiple-choice options for floors (`Stops = floors + 1` automatically), gate type, passengers, door frames, cabin, controller, ARD with battery, optional shaft size, and auto-added electrical items.
  3. **Upload & Review**: Extracts items from supplier photos/screenshots/PDFs locally using RapidOCR + PyMuPDF + rapidfuzz, highlights low-confidence items in yellow, applies material overrides, auto-adds non-duplicate electrical items, and learns your edits in SQLite.
  4. **Preview & Share PDF**: Generates a branded A4 PDF (`Quotation_<ClientName>_SKYLIFT_ELEVATORS.pdf`) and shares it directly to WhatsApp via the phone's Share Sheet (or downloads it on desktop).
- **History & Backup**: Keeps the last 20 quotations (latest 3 shown prominently with *Download* and *Use Again*) plus `.json` Backup & Restore.

## Run Locally

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

```bash
git push -u origin main
```

1. Open <https://share.streamlit.io> → **Create app** → select this repo, branch `main`, main file `app.py`.
2. In **Advanced settings → Secrets**, set:
   ```toml
   APP_PIN = "1234"
   ```
3. Click **Deploy**.

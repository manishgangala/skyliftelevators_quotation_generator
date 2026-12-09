# Skylift Elevators — Quotation Studio & WhatsApp Bot

A free, Gen-Z mobile-first web app **plus** a free WhatsApp Cloud API chatbot for **Skylift Elevators** to turn supplier material lists (photos, screenshots, PDFs, or pasted text) into branded A4 quotation PDFs — with **zero paid services, zero API keys, and zero external AI calls**.

---

## What's Inside

- **Gen-Z Mobile Web App** (`app.py`):
  - **4-Digit PIN Lock** with 14-day "Keep me signed in" phone session token.
  - **Auto-Saved Draft Resume**: Automatically saves your progress in SQLite at every step and edit — closing or refreshing the phone browser brings you right back where you paused until the quotation PDF is made.
  - **Wizard Mode & Quick Chat Mode**: Use either the 4-step tappable wizard or the WhatsApp-style Quick Chat flow inside the app.
  - **Direct WhatsApp PDF Sharing**: Uses the phone's native Share Sheet (`Web Share API`) so tapping **Send PDF Directly to WhatsApp** attaches the actual `.pdf` file ready to send to any contact (with desktop fallback).
  - **Offline OCR & Learning** (`ocr_pipeline.py`, `matching.py`, `electrical.py`): RapidOCR + PyMuPDF + rapidfuzz, built-in fallback knowledge data (zero `FileNotFoundError` crashes), and SQLite learning from your edits.
  - **History & Backup**: Keeps last 20 quotations (latest 3 shown prominently) + `.json` Backup & Restore.
- **Free WhatsApp Chatbot Server** (`whatsapp_bot.py`):
  - Works with **Meta WhatsApp Cloud API** (free tier: 1,000 service conversations/month).
  - Message the bot on WhatsApp, send the supplier photo/PDF, tap interactive reply buttons for specs & electrical items, and receive the generated PDF directly in WhatsApp.

---

## Run the Web App Locally

Requires **Python 3.11**.

```bash
python3.11 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

---

## Deploy Web App Free on Streamlit Community Cloud

> **Important:** Upload the **entire folder including subfolders** (`brand/`, `knowledge/`, `.streamlit/`). Using `git push` from your terminal ensures every folder is included automatically.

1. Create a free GitHub account at <https://github.com> and create a new repository (e.g. `skylift-quotation-app`).
2. Push this entire project folder:
   ```bash
   cd /path/to/skylift_app_handoff
   git init
   git add .
   git commit -m "Skylift Elevators Quotation Studio"
   git branch -M main
   git remote add origin https://github.com/<YOUR_USERNAME>/skylift-quotation-app.git
   git push -u origin main
   ```
3. Go to <https://share.streamlit.io> → **Create app** → select your repo, branch `main`, main file `app.py`.
4. Open **Advanced settings...** → **Secrets** and set:
   ```toml
   APP_PIN = "1234"
   ```
5. Click **Deploy**.

---

## Optional Upgrade: Run the Free WhatsApp Chatbot (`whatsapp_bot.py`)

Because Streamlit Community Cloud only serves the web UI (not `POST /webhook` endpoints), run `whatsapp_bot.py` on any free web service host (e.g. **Render**, **Koyeb**, or **Railway** free tier) and connect it to Meta's free **WhatsApp Cloud API**:

1. **Test locally**:
   ```bash
   uvicorn whatsapp_bot:app --host 0.0.0.0 --port 8000
   ```
   Health check: `GET http://localhost:8000/health`
2. **Create a Free Meta WhatsApp App**:
   - Go to <https://developers.facebook.com> → **Create App** → **Business** → add **WhatsApp**.
   - Copy your **Phone Number ID** and generate an Access Token (`WHATSAPP_TOKEN`).
3. **Deploy `whatsapp_bot.py` to Render/Koyeb**:
   - Start command: `uvicorn whatsapp_bot:app --host 0.0.0.0 --port $PORT`
   - Set environment variables:
     - `WHATSAPP_TOKEN` = your Meta access token
     - `WHATSAPP_PHONE_ID` = your Meta Phone Number ID
     - `WHATSAPP_VERIFY_TOKEN` = `skylift_verify` (or your own secret)
     - `WHATSAPP_ALLOWED_NUMS` = optional comma-separated phone numbers (e.g. `919876543210`) so only your family/team can generate quotes.
4. **Connect Webhook in Meta Dashboard**:
   - Webhook URL: `https://<your-bot-host>/webhook`
   - Verify token: `skylift_verify`
   - Subscribe to **messages**.
5. **Use it on WhatsApp**: Send `Hi` or directly send a supplier list photo/PDF to your bot number, tap the interactive buttons, and receive the final branded Skylift PDF right inside WhatsApp!

---

## Add Web App to Phone Home Screen

- **Android (Chrome)**: Open app URL → **⋮** → **Add to Home screen** → **Install**.
- **iPhone (Safari)**: Open app URL → **Share** icon → **Add to Home Screen**.

## Change PIN / Backup History

- **Change PIN**: On Streamlit Cloud → App **Settings** → **Secrets** → edit `APP_PIN = "5678"` → **Save**.
- **Backup / Restore**: Open **History** tab → **Backup history (.json)** to download, or upload a `.json` file under **Restore history**.

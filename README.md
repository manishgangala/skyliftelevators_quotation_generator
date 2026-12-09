# Skylift Elevators — Quotation Maker

A free, mobile-first web app for **Skylift Elevators** to turn supplier material lists (photos, screenshots, PDFs, or pasted text) into branded A4 quotation PDFs from a phone browser — with **zero paid services, zero API keys, and zero external AI calls**.

---

## Features

- **4-Digit PIN Lock**: Protects access (`APP_PIN`, default `1234`).
- **4-Step Phone-First Wizard**:
  1. **Client Details**: Client name, optional location, amount in rupees (auto-formatted in Indian grouping `Rs.X,XX,XXX/-` and Indian words), and date (`DD-MM-YYYY`).
  2. **Lift Questions**: Large multiple-choice buttons for floors (auto-computes stops = floors + 1), gate type, passengers, door frame material, cabin material, controller, ARD with battery, optional shaft size, and auto-added electrical items.
  3. **Upload & Review**: Reads supplier images (JPG/PNG/WEBP) or PDFs locally using RapidOCR + PyMuPDF, strips prices/quantities/headers/footers, fuzzy-matches against `knowledge/items_master.json`, highlights low-confidence items in yellow, applies material overrides, auto-adds non-duplicate electrical items, and learns from your edits/deletes/additions in SQLite.
  4. **Preview & Download**: Generates a branded A4 PDF (`Quotation_<ClientName>_SKYLIFT_ELEVATORS.pdf`) with Navy `#122043` & Gold `#C09026` styling, saves to History, and provides a one-tap **Share on WhatsApp** button.
- **History & Backup**: Keeps the last 20 quotations in SQLite (showing the latest 3 prominently with *Download again* and *Use as starting point*), plus JSON **Backup** and **Restore**.

---

## Run Locally

Requires **Python 3.11**.

```bash
# 1. Create and activate a Python 3.11 virtual environment
python3.11 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

Open the URL shown in your terminal (usually `http://localhost:8501`).

---

## Free Deployment to Streamlit Community Cloud

1. **Create a GitHub account** at <https://github.com> (if you do not already have one).
2. **Create a new repository** on GitHub (e.g., `skylift-quotation-app`, Private or Public).
3. **Upload / Push this project folder** to your GitHub repository:
   ```bash
   git init
   git add .
   git commit -m "Initial Skylift Elevators quotation app"
   git branch -M main
   git remote add origin https://github.com/<YOUR_USERNAME>/skylift-quotation-app.git
   git push -u origin main
   ```
   Make sure `app.py`, `requirements.txt`, `packages.txt`, `.streamlit/config.toml`, `brand/`, `knowledge/`, and all `.py` modules are included.
4. **Deploy on Streamlit Community Cloud**:
   - Go to <https://share.streamlit.io> and sign in with your GitHub account.
   - Click **Create app** (or **New app**).
   - Select your repository (`skylift-quotation-app`), branch (`main`), and main file path (`app.py`).
   - Click **Advanced settings...** -> open the **Secrets** box and enter:
     ```toml
     APP_PIN = "1234"
     ```
     (Replace `1234` with your preferred 4-digit PIN.)
   - Click **Deploy**. The first startup installs packages and downloads RapidOCR's ONNX models once (~1–2 minutes).

---

## Add the App to Your Phone Home Screen

### Android (Chrome)
1. Open your deployed app URL in **Chrome**.
2. Tap the **⋮** menu (top-right).
3. Tap **Add to Home screen** -> **Install** / **Add**.
4. The Skylift Quotation app now opens like a normal phone app.

### iPhone (Safari)
1. Open your deployed app URL in **Safari**.
2. Tap the **Share** icon (square with upward arrow at the bottom).
3. Scroll down and tap **Add to Home Screen** -> **Add**.

---

## How to Change the PIN

- **On Streamlit Community Cloud**: Open your app dashboard on <https://share.streamlit.io> -> **Settings** -> **Secrets** -> update `APP_PIN = "5678"` -> **Save** (the app restarts automatically with the new PIN).
- **Locally**:
  - Either set the environment variable before running:
    ```bash
    APP_PIN=5678 streamlit run app.py
    ```
  - Or create `.streamlit/secrets.toml` (do not commit it to public GitHub) with:
    ```toml
    APP_PIN = "5678"
    ```

---

## How to Back Up & Restore History

Because free cloud hosting containers can occasionally restart and reset local SQLite files:
1. Open **History & Backup** at the top of the app.
2. Tap **Backup history (.json)** to download a backup file containing your saved quotations, learned OCR corrections, and custom items.
3. If history ever resets, open **History & Backup**, upload your `.json` file under **Restore history from backup (.json)**, and tap **Restore Backup Now**.

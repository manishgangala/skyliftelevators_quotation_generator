"""Skylift Elevators — Mobile-First Quotation Maker (Clean App UI)."""

from __future__ import annotations

import base64
import html
import importlib
import json
import os
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

import database as _db_mod
import knowledge as _kn_mod

if not hasattr(_db_mod, "clear_draft"):
    importlib.reload(_db_mod)
if not hasattr(_kn_mod, "_FALLBACK_ITEMS_MASTER"):
    importlib.reload(_kn_mod)

from database import (
    add_custom_item,
    clear_draft,
    create_auth_token,
    export_backup_json,
    get_recent_quotations,
    init_db,
    load_draft,
    restore_backup_json,
    revoke_auth_token,
    save_correction,
    save_draft,
    save_quotation,
    validate_auth_token,
)
from electrical import build_electrical_items
from knowledge import format_rupees, number_to_indian_words, parse_amount
from matching import apply_material_overrides, match_items
from ocr_pipeline import extract_items_from_file, parse_pasted_items
from pdf_generator import generate_quotation_pdf, safe_pdf_filename

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "brand" / "logo.png"

DRAFT_KEYS = [
    "page_mode",
    "wizard_step",
    "client_name",
    "location",
    "amount_raw",
    "quotation_date",
    "floors_choice",
    "floors_other",
    "gate_type",
    "passengers_choice",
    "passengers_other",
    "door_frames",
    "cabin",
    "controller",
    "include_ard",
    "show_shaft",
    "shaft_width",
    "shaft_depth",
    "auto_electrical",
    "main_items",
    "electrical_items",
    "items_loaded",
]

st.set_page_config(
    page_title="Skylift Elevators — Quotation Maker",
    page_icon="🛗",
    layout="centered",
    initial_sidebar_state="collapsed",
)


def _inject_app_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

        /* Force light high-contrast palette even when phone browser is in Dark Mode */
        :root, html, body, .stApp {
            color-scheme: light !important;
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            background: linear-gradient(180deg, #F4F8FF 0%, #EBF3FF 60%, #F7FAFF 100%) !important;
            color: #0F172A !important;
        }

        .block-container {
            max-width: 640px !important;
            padding-top: 0.9rem !important;
            padding-bottom: 4.5rem !important;
            padding-left: 0.95rem !important;
            padding-right: 0.95rem !important;
            overflow-x: hidden !important;
        }

        /* Hide Streamlit header clutter that overlaps mobile cards */
        #MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"] {
            display: none !important;
            visibility: hidden !important;
            height: 0 !important;
        }

        /* Explicit high-contrast dark text on all standard elements */
        .stApp p, .stApp span, .stApp label, .stApp small, .stApp li,
        .stApp h1, .stApp h2, .stApp h3, .stApp h4,
        div[data-testid="stMarkdownContainer"] *,
        div[data-testid="stWidgetLabel"] *,
        div[data-testid="stCaptionContainer"] * {
            color: #0F172A !important;
        }
        .stApp h2, .stApp h3 {
            font-size: 1.32rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.01em !important;
            margin-top: 0.35rem !important;
            margin-bottom: 0.55rem !important;
        }
        div[data-testid="stWidgetLabel"] p {
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            margin-bottom: 0.25rem !important;
        }

        /* Force full-width buttons & tactile 54px phone tap targets */
        div.stButton, div.stDownloadButton, div[data-testid="stFormSubmitButton"] {
            width: 100% !important;
        }
        div.stButton > button,
        div.stDownloadButton > button,
        div[data-testid="stFormSubmitButton"] > button {
            width: 100% !important;
            min-height: 52px !important;
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            border-radius: 16px !important;
            border: 1.5px solid #CBD5E1 !important;
            background: #FFFFFF !important;
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
            box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.08) !important;
            transition: transform 0.14s ease, box-shadow 0.14s ease !important;
        }
        div.stButton > button p,
        div.stDownloadButton > button p,
        div[data-testid="stFormSubmitButton"] > button p {
            color: #0F172A !important;
            font-size: 1.04rem !important;
            font-weight: 700 !important;
        }

        /* Primary CTA buttons (sky-to-indigo gradient, crisp white text) */
        button[kind="primary"],
        button[kind="primaryFormSubmit"],
        button[data-testid="stBaseButton-primary"],
        button[data-testid="stBaseButton-primaryFormSubmit"] {
            background: linear-gradient(135deg, #0EA5E9 0%, #2563EB 100%) !important;
            border: none !important;
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            box-shadow: 0 10px 24px -6px rgba(37, 99, 235, 0.45) !important;
        }
        button[kind="primary"] *,
        button[kind="primaryFormSubmit"] *,
        button[data-testid="stBaseButton-primary"] *,
        button[data-testid="stBaseButton-primaryFormSubmit"] * {
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
        }

        /* Keep 2-column nav/action bars and 4-column item action buttons side-by-side on mobile */
        div[data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 0.5rem !important;
            align-items: stretch !important;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
            min-width: 0 !important;
            flex: 1 1 0% !important;
        }

        /* Text inputs & textareas: always crisp white box + dark text */
        input, textarea,
        div[data-baseweb="input"],
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"],
        div[data-baseweb="base-input"] > div,
        div[data-baseweb="textarea"] > div {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
            caret-color: #0F172A !important;
            border-radius: 14px !important;
            font-size: 1.06rem !important;
            font-weight: 600 !important;
        }
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"] > div,
        div[data-baseweb="textarea"] > div {
            min-height: 50px !important;
            border: 1.5px solid #BFDBFE !important;
            box-shadow: 0 2px 8px rgba(14, 165, 233, 0.06) !important;
        }
        input::placeholder, textarea::placeholder {
            color: #64748B !important;
            -webkit-text-fill-color: #64748B !important;
            opacity: 1 !important;
        }
        /* Password eye icon visibility */
        div[data-baseweb="input"] svg {
            fill: #334155 !important;
            color: #334155 !important;
        }

        /* Checkbox & Radio Pill Cards */
        div[data-testid="stCheckbox"] label,
        div[data-testid="stCheckbox"] label span {
            color: #0F172A !important;
            font-size: 1rem !important;
            font-weight: 600 !important;
        }
        div[role="radiogroup"] {
            gap: 0.5rem !important;
        }
        div[role="radiogroup"] > label {
            background: #FFFFFF !important;
            border: 1.5px solid #CBD5E1 !important;
            border-radius: 14px !important;
            padding: 0.65rem 1rem !important;
            min-height: 48px !important;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04) !important;
        }
        div[role="radiogroup"] > label p {
            color: #0F172A !important;
            font-size: 1.02rem !important;
            font-weight: 700 !important;
        }

        /* File uploader dropzone */
        section[data-testid="stFileUploaderDropzone"] {
            border-radius: 18px !important;
            border: 2px dashed #0EA5E9 !important;
            background: #FFFFFF !important;
            padding: 1.15rem !important;
        }
        section[data-testid="stFileUploaderDropzone"] * {
            color: #0F172A !important;
        }
        section[data-testid="stFileUploaderDropzone"] button {
            background: #EFF6FF !important;
            color: #0369A1 !important;
            border: 1.5px solid #7DD3FC !important;
            border-radius: 12px !important;
            font-weight: 700 !important;
        }

        /* Hero Header */
        .sky-hero {
            background: radial-gradient(circle at top right, rgba(14, 165, 233, 0.34), transparent 58%),
                        linear-gradient(135deg, #0F172A 0%, #122043 68%, #1E293B 100%);
            padding: 1.05rem 1.15rem;
            border-radius: 22px;
            border: 1.5px solid rgba(56, 189, 248, 0.38);
            box-shadow: 0 14px 30px -10px rgba(15, 23, 42, 0.36);
            margin-bottom: 0.85rem;
        }
        .sky-hero-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
        }
        .sky-hero h1, .sky-hero-title {
            margin: 0 !important;
            font-size: 1.32rem !important;
            font-weight: 800 !important;
            letter-spacing: 0.3px !important;
            color: #FFFFFF !important;
        }
        .sky-hero-sub {
            margin: 0.25rem 0 0 0 !important;
            font-size: 0.92rem !important;
            color: #BAE6FD !important;
            font-weight: 600 !important;
        }
        .live-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: rgba(16, 185, 129, 0.2);
            border: 1px solid rgba(52, 211, 153, 0.5);
            color: #6EE7B7 !important;
            font-size: 0.8rem !important;
            font-weight: 800 !important;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            white-space: nowrap;
        }
        .live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
            display: inline-block;
        }

        /* 4-Step Progress Bar */
        .stepper-wrap {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 6px;
            margin: 0.35rem 0 0.9rem 0;
        }
        .step-pill {
            text-align: center;
            font-size: 0.86rem !important;
            font-weight: 700 !important;
            padding: 0.52rem 0.2rem;
            border-radius: 12px;
            background: #FFFFFF;
            border: 1.5px solid #CBD5E1;
            color: #475569 !important;
        }
        .step-pill.active {
            background: linear-gradient(135deg, #0EA5E9 0%, #2563EB 100%) !important;
            color: #FFFFFF !important;
            border-color: transparent !important;
            box-shadow: 0 6px 14px -4px rgba(37, 99, 235, 0.42);
        }
        .step-pill.done {
            background: #ECFDF5 !important;
            color: #047857 !important;
            border-color: #6EE7B7 !important;
        }

        /* Structured App Cards */
        .glass-card {
            background: #FFFFFF !important;
            border: 1.5px solid #CBD5E1 !important;
            border-radius: 20px;
            padding: 1rem 1.05rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 8px 22px -10px rgba(15, 23, 42, 0.10);
            font-size: 1.04rem !important;
            line-height: 1.6 !important;
            color: #0F172A !important;
        }
        .glass-card * {
            color: #0F172A !important;
        }
        .kv-row {
            display: flex;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.32rem 0;
            border-bottom: 1px solid #F1F5F9;
            font-size: 1.02rem !important;
        }
        .kv-row:last-child { border-bottom: none; }
        .kv-label {
            color: #475569 !important;
            font-weight: 600 !important;
        }
        .kv-val {
            color: #0F172A !important;
            font-weight: 700 !important;
            text-align: right;
        }

        .gold-highlight {
            background: linear-gradient(135deg, #FFFBEB 0%, #FEF3C7 100%) !important;
            border: 1.5px solid #F59E0B !important;
            border-radius: 18px;
            padding: 0.9rem 1.05rem;
            margin: 0.45rem 0 0.8rem 0;
            color: #0F172A !important;
            font-size: 1.08rem !important;
        }
        .gold-highlight * { color: #0F172A !important; }

        .resume-banner {
            background: #EFF6FF !important;
            border: 1.5px solid #60A5FA !important;
            border-radius: 16px;
            padding: 0.75rem 0.95rem;
            margin-bottom: 0.7rem;
            font-size: 0.98rem !important;
            color: #0F172A !important;
            font-weight: 600 !important;
        }
        .resume-banner * { color: #0F172A !important; }

        /* Item Review Cards */
        .item-card {
            background: #FFFFFF !important;
            border: 1.5px solid #CBD5E1 !important;
            border-radius: 16px;
            padding: 0.8rem 0.95rem;
            margin-bottom: 0.4rem;
            font-size: 1.04rem !important;
            line-height: 1.45 !important;
            color: #0F172A !important;
        }
        .item-card-yellow {
            background: #FFFBEB !important;
            border: 2px solid #F59E0B !important;
            border-radius: 16px;
            padding: 0.8rem 0.95rem;
            margin-bottom: 0.4rem;
            font-size: 1.04rem !important;
            line-height: 1.45 !important;
            color: #0F172A !important;
        }
        .item-card-elec {
            background: #F8FAFC !important;
            border: 1.5px solid #93C5FD !important;
            border-radius: 16px;
            padding: 0.8rem 0.95rem;
            margin-bottom: 0.4rem;
            font-size: 1.02rem !important;
            line-height: 1.45 !important;
            color: #0F172A !important;
        }
        .item-card *, .item-card-yellow *, .item-card-elec * {
            color: #0F172A !important;
        }
        .warn-pill {
            display: inline-block;
            background: #FEF3C7 !important;
            color: #92400E !important;
            border: 1px solid #F59E0B;
            font-size: 0.78rem !important;
            font-weight: 800 !important;
            padding: 0.12rem 0.55rem;
            border-radius: 999px;
            margin-left: 0.4rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _get_app_pin() -> str:
    try:
        if "APP_PIN" in st.secrets:
            return str(st.secrets["APP_PIN"]).strip()
    except Exception:
        pass
    return os.environ.get("APP_PIN", "1234").strip()


def _persist_draft() -> None:
    """Save unfinished wizard state to SQLite so closing the browser never loses work."""
    snapshot = {k: st.session_state.get(k) for k in DRAFT_KEYS}
    try:
        save_draft(snapshot)
    except Exception:
        pass


def _init_state() -> None:
    init_db()
    defaults: dict[str, Any] = {
        "authenticated": False,
        "auth_token": "",
        "resumed_from_draft": False,
        "page_mode": "wizard",  # 'wizard' | 'history'
        "wizard_step": 1,
        "client_name": "",
        "location": "",
        "amount_raw": "",
        "quotation_date": date.today().strftime("%d-%m-%Y"),
        "floors_choice": "G+4",
        "floors_other": 8,
        "gate_type": "Collapsible Gate",
        "passengers_choice": "6",
        "passengers_other": 12,
        "door_frames": "SS 202",
        "cabin": "SS 202",
        "controller": "Controller Panel with VVVF Drive",
        "include_ard": "Yes",
        "show_shaft": "No",
        "shaft_width": "",
        "shaft_depth": "",
        "auto_electrical": "Yes",
        "main_items": [],
        "electrical_items": [],
        "items_loaded": False,
        "show_paste_box": False,
        "editing_main_idx": None,
        "editing_elec_idx": None,
        "last_upload_sig": None,
        "generated_pdf": None,
        "generated_filename": "",
        "saved_qid": None,
    }

    first_boot = "state_initialized" not in st.session_state
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if first_boot:
        st.session_state["state_initialized"] = True
        url_token = st.query_params.get("s", "")
        if url_token and validate_auth_token(url_token):
            st.session_state["authenticated"] = True
            st.session_state["auth_token"] = url_token

        draft = load_draft()
        if draft:
            has_progress = bool(
                draft.get("client_name")
                or draft.get("amount_raw")
                or draft.get("main_items")
                or int(draft.get("wizard_step", 1)) > 1
            )
            if has_progress:
                for k in DRAFT_KEYS:
                    if k in draft and draft[k] is not None:
                        st.session_state[k] = draft[k]
                if st.session_state["page_mode"] not in ("wizard", "history"):
                    st.session_state["page_mode"] = "wizard"
                st.session_state["resumed_from_draft"] = True


def _reset_for_new_quotation() -> None:
    clear_draft()
    st.session_state["resumed_from_draft"] = False
    st.session_state["wizard_step"] = 1
    st.session_state["client_name"] = ""
    st.session_state["location"] = ""
    st.session_state["amount_raw"] = ""
    st.session_state["quotation_date"] = date.today().strftime("%d-%m-%Y")
    st.session_state["main_items"] = []
    st.session_state["electrical_items"] = []
    st.session_state["items_loaded"] = False
    st.session_state["show_paste_box"] = False
    st.session_state["editing_main_idx"] = None
    st.session_state["editing_elec_idx"] = None
    st.session_state["last_upload_sig"] = None
    st.session_state["generated_pdf"] = None
    st.session_state["generated_filename"] = ""
    st.session_state["saved_qid"] = None


def _build_form_answers() -> dict[str, Any]:
    fc = st.session_state["floors_choice"]
    if fc == "Other":
        f_num = int(st.session_state["floors_other"])
        floors_label = f"G+{f_num}"
    else:
        f_num = int(fc.replace("G+", ""))
        floors_label = fc
    stops = f_num + 1

    pc = st.session_state["passengers_choice"]
    passengers = str(st.session_state["passengers_other"]) if pc == "Other" else pc

    return {
        "floors_choice": fc,
        "floors_label": floors_label,
        "floors_num": f_num,
        "stops": stops,
        "gate_type": st.session_state["gate_type"],
        "passengers_choice": pc,
        "passengers": passengers,
        "door_frames": st.session_state["door_frames"],
        "cabin": st.session_state["cabin"],
        "controller": st.session_state["controller"],
        "include_ard": st.session_state["include_ard"] == "Yes",
        "show_shaft": st.session_state["show_shaft"] == "Yes",
        "shaft_width": st.session_state["shaft_width"],
        "shaft_depth": st.session_state["shaft_depth"],
        "auto_electrical": st.session_state["auto_electrical"] == "Yes",
    }


def _render_pin_screen() -> None:
    if LOGO_PATH.exists():
        col1, col2, col3 = st.columns([1.2, 1.6, 1.2])
        with col2:
            st.image(str(LOGO_PATH), use_container_width=True)

    st.markdown(
        """
        <div class="sky-hero">
            <div class="sky-hero-top">
                <div class="sky-hero-title">SKYLIFT ELEVATORS</div>
                <span class="live-pill"><span class="live-dot"></span> Ready</span>
            </div>
            <div class="sky-hero-sub">Quotation Maker &bull; Enter your 4-digit PIN</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("pin_form"):
        pin_input = st.text_input(
            "4-Digit PIN",
            type="password",
            max_chars=4,
            placeholder="Enter 4-digit PIN (default 1234)",
        )
        remember_me = st.checkbox("Keep me signed in on this phone (14 days)", value=True)
        submitted = st.form_submit_button("🔓 Unlock App", type="primary", use_container_width=True)
        if submitted:
            if pin_input.strip() == _get_app_pin():
                st.session_state["authenticated"] = True
                if remember_me:
                    token = create_auth_token(days=14)
                    st.session_state["auth_token"] = token
                    st.query_params["s"] = token
                st.rerun()
            else:
                st.error("Wrong PIN. Please try again.")


def _render_top_bar() -> None:
    st.markdown(
        """
        <div class="sky-hero">
            <div class="sky-hero-top">
                <div>
                    <div class="sky-hero-title">SKYLIFT ELEVATORS</div>
                    <div class="sky-hero-sub">Mobile Quotation Maker</div>
                </div>
                <span class="live-pill"><span class="live-dot"></span> Auto-Saved</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            "📝 New Quote",
            type="primary" if st.session_state["page_mode"] == "wizard" else "secondary",
            use_container_width=True,
        ):
            st.session_state["page_mode"] = "wizard"
            _persist_draft()
            st.rerun()
    with c2:
        if st.button(
            "📂 History",
            type="primary" if st.session_state["page_mode"] == "history" else "secondary",
            use_container_width=True,
        ):
            st.session_state["page_mode"] = "history"
            _persist_draft()
            st.rerun()

    if st.session_state.get("resumed_from_draft") and st.session_state["page_mode"] == "wizard":
        cname = st.session_state.get("client_name") or "Paused Draft"
        st.markdown(
            f'<div class="resume-banner">⏸️ Resumed where you paused: <b>{html.escape(cname)}</b></div>',
            unsafe_allow_html=True,
        )
        if st.button("🗑️ Discard Draft & Start Fresh", use_container_width=True):
            _reset_for_new_quotation()
            st.rerun()


def _render_stepper(current_step: int) -> None:
    labels = ["1. Client", "2. Lift", "3. Items", "4. Share"]
    pills = []
    for idx, lbl in enumerate(labels, 1):
        cls = "active" if idx == current_step else ("done" if idx < current_step else "")
        pills.append(f'<div class="step-pill {cls}">{lbl}</div>')
    st.markdown(f'<div class="stepper-wrap">{"".join(pills)}</div>', unsafe_allow_html=True)


def _render_direct_whatsapp_share(pdf_bytes: bytes, filename: str, wa_msg: str) -> None:
    """Render a full-width native Web Share button that sends the actual PDF file on phones."""
    b64 = base64.b64encode(pdf_bytes).decode("ascii")
    fn_js = json.dumps(filename)
    msg_js = json.dumps(wa_msg)
    wa_url_js = json.dumps(f"https://wa.me/?text={urllib.parse.quote(wa_msg)}")

    components.html(
        f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <style>
          * {{ box-sizing: border-box; }}
          body {{ margin: 0; padding: 2px 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: transparent; }}
          .wa-direct-btn {{
            width: 100%;
            min-height: 54px;
            border: none;
            border-radius: 16px;
            background: linear-gradient(135deg, #22C55E 0%, #16A34A 100%);
            color: #FFFFFF;
            font-size: 16.5px;
            font-weight: 800;
            cursor: pointer;
            box-shadow: 0 10px 22px -6px rgba(22, 163, 74, 0.45);
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
          }}
          .wa-direct-btn:active {{ transform: scale(0.98); }}
          .hint {{
            font-size: 13.5px;
            color: #334155;
            margin-top: 8px;
            text-align: center;
            font-weight: 600;
            line-height: 1.4;
          }}
        </style>
        </head>
        <body>
          <button class="wa-direct-btn" onclick="sharePdf()">
            <span>📲 Send PDF Directly to WhatsApp</span>
          </button>
          <div class="hint" id="waHint">Tap to open your phone Share Sheet with the PDF attached — then pick WhatsApp!</div>
          <script>
            async function sharePdf() {{
              const hint = document.getElementById('waHint');
              try {{
                const bin = atob("{b64}");
                const bytes = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
                const blob = new Blob([bytes], {{ type: "application/pdf" }});
                const file = new File([blob], {fn_js}, {{ type: "application/pdf" }});

                if (navigator.canShare && navigator.canShare({{ files: [file] }})) {{
                  await navigator.share({{
                    files: [file],
                    title: {fn_js},
                    text: {msg_js}
                  }});
                  hint.textContent = "✅ Shared!";
                  return;
                }}
              }} catch (err) {{
                if (err && err.name === "AbortError") return;
              }}
              const link = document.createElement("a");
              link.href = "data:application/pdf;base64,{b64}";
              link.download = {fn_js};
              document.body.appendChild(link);
              link.click();
              document.body.removeChild(link);
              window.open({wa_url_js}, "_blank", "noopener");
              hint.textContent = "PDF downloaded! Attach the downloaded PDF in the WhatsApp tab that opened.";
            }}
          </script>
        </body>
        </html>
        """,
        height=105,
    )


def _render_step_1() -> None:
    _render_stepper(1)
    st.subheader("Client Details")

    client_name = st.text_input(
        "Client Name *",
        value=st.session_state["client_name"],
        placeholder="e.g. Ramesh Garu",
    )
    location = st.text_input(
        "Location (Optional)",
        value=st.session_state["location"],
        placeholder="e.g. Sanathnagar, Hyderabad",
    )
    amount_raw = st.text_input(
        "Quotation Amount in Rupees (₹) *",
        value=st.session_state["amount_raw"],
        placeholder="e.g. 585000 or 5,85,000",
    )
    parsed_amt = parse_amount(amount_raw)
    if parsed_amt > 0:
        st.markdown(
            f"""
            <div class="gold-highlight">
                <b>Amount:</b> {format_rupees(parsed_amt)}<br/>
                <span style="font-size:0.96rem;">{number_to_indian_words(parsed_amt)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    quotation_date = st.text_input(
        "Date (DD-MM-YYYY)",
        value=st.session_state["quotation_date"],
    )

    changed = (
        client_name != st.session_state["client_name"]
        or location != st.session_state["location"]
        or amount_raw != st.session_state["amount_raw"]
        or quotation_date != st.session_state["quotation_date"]
    )
    st.session_state["client_name"] = client_name
    st.session_state["location"] = location
    st.session_state["amount_raw"] = amount_raw
    st.session_state["quotation_date"] = quotation_date
    if changed:
        _persist_draft()

    if st.button("Next: Lift Details →", type="primary", use_container_width=True):
        if not client_name.strip():
            st.error("Please enter the Client Name.")
            return
        if parsed_amt <= 0:
            st.error("Please enter a valid Amount greater than 0 (for example: 585000).")
            return
        st.session_state["wizard_step"] = 2
        _persist_draft()
        st.rerun()


def _render_step_2() -> None:
    _render_stepper(2)
    st.subheader("Lift Specifications")

    floor_opts = ["G+1", "G+2", "G+3", "G+4", "G+5", "G+6", "G+7", "Other"]
    st.session_state["floors_choice"] = st.radio(
        "Number of Floors",
        floor_opts,
        index=floor_opts.index(st.session_state["floors_choice"]),
        horizontal=True,
    )
    if st.session_state["floors_choice"] == "Other":
        st.session_state["floors_other"] = int(
            st.number_input(
                "Enter floors above Ground (e.g. 8 for G+8)",
                min_value=1,
                max_value=30,
                value=int(st.session_state["floors_other"]),
            )
        )
        stops = int(st.session_state["floors_other"]) + 1
    else:
        stops = int(st.session_state["floors_choice"].replace("G+", "")) + 1
    st.info(f"Automatic Stops: **{stops} Stops**")

    gate_opts = ["Collapsible Gate", "Auto Door"]
    st.session_state["gate_type"] = st.radio(
        "Gate Type",
        gate_opts,
        index=gate_opts.index(st.session_state["gate_type"]),
        horizontal=True,
    )

    pass_opts = ["4", "6", "8", "10", "Other"]
    st.session_state["passengers_choice"] = st.radio(
        "Passengers",
        pass_opts,
        index=pass_opts.index(st.session_state["passengers_choice"]),
        horizontal=True,
    )
    if st.session_state["passengers_choice"] == "Other":
        st.session_state["passengers_other"] = int(
            st.number_input(
                "Number of Passengers",
                min_value=2,
                max_value=30,
                value=int(st.session_state["passengers_other"]),
            )
        )

    df_opts = ["SS 202", "SS 304", "MS"]
    st.session_state["door_frames"] = st.radio(
        "Door Frames Material",
        df_opts,
        index=df_opts.index(st.session_state["door_frames"]),
        horizontal=True,
    )

    cab_opts = ["SS 202", "SS 304"]
    st.session_state["cabin"] = st.radio(
        "Cabin Material",
        cab_opts,
        index=cab_opts.index(st.session_state["cabin"]),
        horizontal=True,
    )

    ctrl_opts = ["HP Mount Controller", "Controller Panel with VVVF Drive", "None"]
    st.session_state["controller"] = st.radio(
        "Controller",
        ctrl_opts,
        index=ctrl_opts.index(st.session_state["controller"]),
    )

    yn_opts = ["Yes", "No"]
    st.session_state["include_ard"] = st.radio(
        "Include ARD with Battery?",
        yn_opts,
        index=yn_opts.index(st.session_state["include_ard"]),
        horizontal=True,
    )

    shaft_opts = ["No", "Yes"]
    st.session_state["show_shaft"] = st.radio(
        "Show Shaft Size in Quotation?",
        shaft_opts,
        index=shaft_opts.index(st.session_state["show_shaft"]),
        horizontal=True,
    )
    if st.session_state["show_shaft"] == "Yes":
        c1, c2 = st.columns(2)
        with c1:
            st.session_state["shaft_width"] = st.text_input(
                "Shaft Width (ft)",
                value=st.session_state["shaft_width"],
                placeholder="e.g. 5.7",
            )
        with c2:
            st.session_state["shaft_depth"] = st.text_input(
                "Shaft Depth (ft)",
                value=st.session_state["shaft_depth"],
                placeholder="e.g. 5.8",
            )

    st.session_state["auto_electrical"] = st.radio(
        "Add Electrical Items Automatically?",
        yn_opts,
        index=yn_opts.index(st.session_state["auto_electrical"]),
        horizontal=True,
    )

    if st.session_state["items_loaded"] and st.session_state["main_items"]:
        for item in st.session_state["main_items"]:
            item["name"] = apply_material_overrides(
                item["name"],
                st.session_state["door_frames"],
                st.session_state["cabin"],
            )

    _persist_draft()

    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back", use_container_width=True):
            st.session_state["wizard_step"] = 1
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("Next: Items →", type="primary", use_container_width=True):
            st.session_state["wizard_step"] = 3
            _persist_draft()
            st.rerun()


def _run_electrical_auto_add() -> None:
    existing_names = [it["name"] for it in st.session_state["main_items"]]
    st.session_state["electrical_items"] = build_electrical_items(
        existing_items=existing_names,
        gate_type=st.session_state["gate_type"],
        controller_choice=st.session_state["controller"],
        include_ard=(st.session_state["include_ard"] == "Yes"),
    )
    _persist_draft()


def _process_raw_items(raw_lines: list[str]) -> None:
    matched = match_items(
        raw_lines,
        door_frame_material=st.session_state["door_frames"],
        cabin_material=st.session_state["cabin"],
    )
    st.session_state["main_items"] = matched
    st.session_state["items_loaded"] = True
    st.session_state["editing_main_idx"] = None
    st.session_state["editing_elec_idx"] = None
    if st.session_state["auto_electrical"] == "Yes":
        _run_electrical_auto_add()
    else:
        st.session_state["electrical_items"] = []
    _persist_draft()


def _handle_uploaded_supplier_file(uploaded: Any) -> None:
    sig = f"{uploaded.name}:{uploaded.size}"
    if st.button("📷 Read Uploaded File", type="primary", use_container_width=True) or st.session_state["last_upload_sig"] != sig:
        with st.spinner("Reading supplier items..."):
            try:
                file_bytes = uploaded.getvalue()
                raw_lines = extract_items_from_file(
                    file_bytes,
                    uploaded.name,
                    keep_shaft_size=False,
                )
            except Exception:
                raw_lines = []

            st.session_state["last_upload_sig"] = sig
            if not raw_lines:
                st.error(
                    "I could not read this image clearly. Please try a clearer photo or use Type / paste items"
                )
                st.session_state["show_paste_box"] = True
                _persist_draft()
            else:
                try:
                    _process_raw_items(raw_lines)
                    st.success(f"Read {len(st.session_state['main_items'])} items! Please review below.")
                except Exception as exc:
                    st.error(f"Could not process extracted items: {exc}")
                    st.session_state["show_paste_box"] = True


def _render_review_items_block() -> None:
    main_items: list[dict[str, Any]] = st.session_state["main_items"]
    elec_items: list[dict[str, Any]] = st.session_state["electrical_items"]

    yellow_count = sum(1 for x in main_items if x.get("needs_review"))
    st.subheader(f"Review Items ({len(main_items)} main + {len(elec_items)} electrical)")
    if yellow_count:
        st.warning(
            f"{yellow_count} item(s) highlighted in yellow need a quick check — tap Edit to fix spelling if needed."
        )

    if not main_items:
        st.info("No items yet. Upload an image/PDF above or add items manually below.")

    for idx, item in enumerate(main_items):
        needs_rev = bool(item.get("needs_review"))
        card_cls = "item-card-yellow" if needs_rev else "item-card"
        badge = '<span class="warn-pill">Check</span>' if needs_rev else ""
        learned_tag = " <small>(learned)</small>" if item.get("learned") else ""
        safe_name = html.escape(item["name"])
        st.markdown(
            f'<div class="{card_cls}"><b>{idx + 1}.</b> {safe_name}{badge}{learned_tag}</div>',
            unsafe_allow_html=True,
        )

        if st.session_state["editing_main_idx"] == idx:
            new_val = st.text_input(
                f"Edit item #{idx + 1}",
                value=item["name"],
                key=f"edit_main_inp_{idx}",
            )
            ec1, ec2 = st.columns(2)
            with ec1:
                if st.button("💾 Save", key=f"save_main_{idx}", type="primary", use_container_width=True):
                    cleaned = " ".join(new_val.strip().split())
                    if cleaned:
                        if item.get("ocr_text"):
                            save_correction(item["ocr_text"], cleaned, action="rename")
                        add_custom_item(cleaned)
                        item["name"] = cleaned
                        item["needs_review"] = False
                        item["learned"] = True
                    st.session_state["editing_main_idx"] = None
                    _persist_draft()
                    st.rerun()
            with ec2:
                if st.button("Cancel", key=f"cancel_main_{idx}", use_container_width=True):
                    st.session_state["editing_main_idx"] = None
                    st.rerun()
        else:
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                if st.button("✏️ Edit", key=f"btn_edit_m_{idx}", use_container_width=True):
                    st.session_state["editing_main_idx"] = idx
                    st.rerun()
            with c2:
                if st.button("🗑️ Del", key=f"btn_del_m_{idx}", use_container_width=True):
                    removed = main_items.pop(idx)
                    if removed.get("ocr_text"):
                        save_correction(removed["ocr_text"], "", action="delete")
                    _persist_draft()
                    st.rerun()
            with c3:
                if st.button("⬆️", key=f"btn_up_m_{idx}", disabled=(idx == 0), use_container_width=True):
                    main_items[idx - 1], main_items[idx] = main_items[idx], main_items[idx - 1]
                    _persist_draft()
                    st.rerun()
            with c4:
                if st.button("⬇️", key=f"btn_dn_m_{idx}", disabled=(idx == len(main_items) - 1), use_container_width=True):
                    main_items[idx + 1], main_items[idx] = main_items[idx], main_items[idx + 1]
                    _persist_draft()
                    st.rerun()

    with st.form("add_main_item_form", clear_on_submit=True):
        new_item_txt = st.text_input("Add an item", placeholder="Type item name to add...")
        if st.form_submit_button("➕ Add Item", type="primary", use_container_width=True):
            cleaned = " ".join(new_item_txt.strip().split())
            if cleaned:
                add_custom_item(cleaned)
                st.session_state["main_items"].append(
                    {
                        "name": apply_material_overrides(
                            cleaned, st.session_state["door_frames"], st.session_state["cabin"]
                        ),
                        "ocr_text": "",
                        "confidence": 100.0,
                        "needs_review": False,
                        "learned": False,
                        "category": "main",
                    }
                )
                st.session_state["items_loaded"] = True
                _persist_draft()
                st.rerun()

    st.markdown("---")
    st.subheader("⚡ Electrical items (auto-added)")
    if st.button("⚡ Add electrical items", use_container_width=True):
        _run_electrical_auto_add()
        st.rerun()

    if not elec_items:
        st.caption("No electrical items added yet. Tap 'Add electrical items' above if needed.")
    else:
        for idx, eitem in enumerate(elec_items):
            num_display = len(main_items) + idx + 1
            reason = html.escape(eitem.get("reason", ""))
            safe_ename = html.escape(eitem["name"])
            st.markdown(
                f'<div class="item-card-elec"><b>{num_display}.</b> {safe_ename}'
                f'<br/><small style="color:#475569;">Why: {reason}</small></div>',
                unsafe_allow_html=True,
            )
            if st.session_state["editing_elec_idx"] == idx:
                new_ev = st.text_input(
                    f"Edit electrical item #{num_display}",
                    value=eitem["name"],
                    key=f"edit_elec_inp_{idx}",
                )
                ec1, ec2 = st.columns(2)
                with ec1:
                    if st.button("💾 Save", key=f"save_elec_{idx}", type="primary", use_container_width=True):
                        cleaned = " ".join(new_ev.strip().split())
                        if cleaned:
                            eitem["name"] = cleaned
                        st.session_state["editing_elec_idx"] = None
                        _persist_draft()
                        st.rerun()
                with ec2:
                    if st.button("Cancel", key=f"cancel_elec_{idx}", use_container_width=True):
                        st.session_state["editing_elec_idx"] = None
                        st.rerun()
            else:
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    if st.button("✏️ Edit", key=f"btn_edit_e_{idx}", use_container_width=True):
                        st.session_state["editing_elec_idx"] = idx
                        st.rerun()
                with c2:
                    if st.button("🗑️ Del", key=f"btn_del_e_{idx}", use_container_width=True):
                        elec_items.pop(idx)
                        _persist_draft()
                        st.rerun()
                with c3:
                    if st.button("⬆️", key=f"btn_up_e_{idx}", disabled=(idx == 0), use_container_width=True):
                        elec_items[idx - 1], elec_items[idx] = elec_items[idx], elec_items[idx - 1]
                        _persist_draft()
                        st.rerun()
                with c4:
                    if st.button("⬇️", key=f"btn_dn_e_{idx}", disabled=(idx == len(elec_items) - 1), use_container_width=True):
                        elec_items[idx + 1], elec_items[idx] = elec_items[idx], elec_items[idx + 1]
                        _persist_draft()
                        st.rerun()


def _render_step_3() -> None:
    _render_stepper(3)
    st.subheader("Upload & Review Items")

    uploaded = st.file_uploader(
        "Upload Supplier Photo / Screenshot / PDF",
        type=["jpg", "jpeg", "png", "webp", "pdf"],
        help="Take a photo or upload screenshot/PDF of the supplier quotation list.",
    )

    if uploaded is not None:
        _handle_uploaded_supplier_file(uploaded)

    if st.button("⌨️ Type / paste items instead", use_container_width=True):
        st.session_state["show_paste_box"] = not st.session_state["show_paste_box"]

    if st.session_state["show_paste_box"]:
        pasted = st.text_area(
            "Type or paste items (one item per line)",
            height=180,
            placeholder="Brackets\nGuide Clips (Car + Counter)\nSS 202 910 O/P Door Frames with Sill\n...",
        )
        if st.button("Use Pasted Items", type="primary", use_container_width=True):
            lines = parse_pasted_items(pasted)
            if not lines:
                st.warning("Please type or paste at least one item.")
            else:
                _process_raw_items(lines)
                st.session_state["show_paste_box"] = False
                st.rerun()

    st.markdown("---")
    _render_review_items_block()

    st.markdown("---")
    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back", use_container_width=True):
            st.session_state["wizard_step"] = 2
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("Next: Preview →", type="primary", use_container_width=True):
            if not st.session_state["main_items"] and not st.session_state["electrical_items"]:
                st.error("Please add at least one item before creating the PDF.")
                return
            st.session_state["generated_pdf"] = None
            st.session_state["wizard_step"] = 4
            _persist_draft()
            st.rerun()


def _generate_and_save_pdf() -> None:
    form_answers = _build_form_answers()
    client_name = st.session_state["client_name"].strip()
    location = st.session_state["location"].strip()
    quotation_date = st.session_state["quotation_date"].strip()
    amount = parse_amount(st.session_state["amount_raw"])
    main_names = [x["name"] for x in st.session_state["main_items"]]
    elec_names = [x["name"] for x in st.session_state["electrical_items"]]

    pdf_bytes = generate_quotation_pdf(
        client_name=client_name,
        location=location,
        quotation_date=quotation_date,
        amount=amount,
        form_answers=form_answers,
        main_items=main_names,
        electrical_items=elec_names,
    )
    fname = safe_pdf_filename(client_name)
    combined_items = st.session_state["main_items"] + st.session_state["electrical_items"]
    qid = save_quotation(
        client_name=client_name,
        location=location,
        quotation_date=quotation_date,
        amount=amount,
        form_answers=form_answers,
        items=combined_items,
        pdf_bytes=pdf_bytes,
    )
    st.session_state["generated_pdf"] = pdf_bytes
    st.session_state["generated_filename"] = fname
    st.session_state["saved_qid"] = qid
    clear_draft()
    st.session_state["resumed_from_draft"] = False


def _render_step_4() -> None:
    _render_stepper(4)
    st.subheader("Preview & Share PDF")

    form_answers = _build_form_answers()
    client_name = st.session_state["client_name"].strip()
    location = st.session_state["location"].strip()
    quotation_date = st.session_state["quotation_date"].strip()
    amount = parse_amount(st.session_state["amount_raw"])
    main_names = [x["name"] for x in st.session_state["main_items"]]
    elec_names = [x["name"] for x in st.session_state["electrical_items"]]

    rows_html = [
        f'<div class="kv-row"><span class="kv-label">Client</span><span class="kv-val">{html.escape(client_name)}</span></div>'
    ]
    if location:
        rows_html.append(
            f'<div class="kv-row"><span class="kv-label">Location</span><span class="kv-val">{html.escape(location)}</span></div>'
        )
    rows_html.extend(
        [
            f'<div class="kv-row"><span class="kv-label">Date</span><span class="kv-val">{html.escape(quotation_date)}</span></div>',
            f'<div class="kv-row"><span class="kv-label">Lift</span><span class="kv-val">{html.escape(form_answers["floors_label"])} ({form_answers["stops"]} Stops) &bull; {html.escape(str(form_answers["passengers"]))}P</span></div>',
            f'<div class="kv-row"><span class="kv-label">Gate</span><span class="kv-val">{html.escape(form_answers["gate_type"])}</span></div>',
            f'<div class="kv-row"><span class="kv-label">Materials</span><span class="kv-val">{html.escape(form_answers["door_frames"])} Frames &bull; {html.escape(form_answers["cabin"])} Cabin</span></div>',
        ]
    )
    if form_answers["show_shaft"]:
        rows_html.append(
            f'<div class="kv-row"><span class="kv-label">Shaft Size</span><span class="kv-val">{html.escape(form_answers["shaft_width"])} x {html.escape(form_answers["shaft_depth"])} ft</span></div>'
        )
    rows_html.append(
        f'<div class="kv-row"><span class="kv-label">Items</span><span class="kv-val">{len(main_names)} main + {len(elec_names)} electrical ({len(main_names) + len(elec_names)} total)</span></div>'
    )

    st.markdown(f'<div class="glass-card">{"".join(rows_html)}</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="gold-highlight">
            <b>Total Amount:</b> {format_rupees(amount)}<br/>
            <span style="font-size:0.96rem;">{number_to_indian_words(amount)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("📄 Make PDF", type="primary", use_container_width=True):
        if not client_name or amount <= 0:
            st.error("Client name and a valid amount > 0 are required.")
        else:
            with st.spinner("Creating branded PDF quotation..."):
                _generate_and_save_pdf()
            st.success("PDF Quotation created and saved to History!")

    if st.session_state["generated_pdf"]:
        wa_msg = (
            f"Namaste {client_name}, please find attached the Skylift Elevators quotation "
            f"({form_answers['floors_label']}, {form_answers['passengers']} Passengers, {form_answers['gate_type']}) "
            f"for {format_rupees(amount)}. Date: {quotation_date}."
        )
        _render_direct_whatsapp_share(
            st.session_state["generated_pdf"],
            st.session_state["generated_filename"],
            wa_msg,
        )
        st.download_button(
            label="⬇️ Download PDF to Phone",
            data=st.session_state["generated_pdf"],
            file_name=st.session_state["generated_filename"],
            mime="application/pdf",
            use_container_width=True,
        )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back", use_container_width=True):
            st.session_state["wizard_step"] = 3
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("🆕 New Quote", use_container_width=True):
            _reset_for_new_quotation()
            st.rerun()


def _load_quotation_into_wizard(q: dict[str, Any]) -> None:
    fa = q.get("form_answers", {})
    st.session_state["client_name"] = q.get("client_name", "")
    st.session_state["location"] = q.get("location", "")
    st.session_state["amount_raw"] = str(q.get("amount", ""))
    st.session_state["quotation_date"] = date.today().strftime("%d-%m-%Y")

    st.session_state["floors_choice"] = fa.get("floors_choice", "G+4")
    st.session_state["floors_other"] = int(fa.get("floors_num", 8))
    st.session_state["gate_type"] = fa.get("gate_type", "Collapsible Gate")
    st.session_state["passengers_choice"] = fa.get("passengers_choice", "6")
    if str(fa.get("passengers", "6")).isdigit():
        st.session_state["passengers_other"] = int(fa.get("passengers", 6))
    st.session_state["door_frames"] = fa.get("door_frames", "SS 202")
    st.session_state["cabin"] = fa.get("cabin", "SS 202")
    st.session_state["controller"] = fa.get("controller", "Controller Panel with VVVF Drive")
    st.session_state["include_ard"] = "Yes" if fa.get("include_ard", True) else "No"
    st.session_state["show_shaft"] = "Yes" if fa.get("show_shaft", False) else "No"
    st.session_state["shaft_width"] = fa.get("shaft_width", "")
    st.session_state["shaft_depth"] = fa.get("shaft_depth", "")
    st.session_state["auto_electrical"] = "Yes" if fa.get("auto_electrical", True) else "No"

    items = q.get("items", [])
    st.session_state["main_items"] = [it for it in items if it.get("category", "main") == "main"]
    st.session_state["electrical_items"] = [it for it in items if it.get("category") == "electrical"]
    st.session_state["items_loaded"] = True
    st.session_state["generated_pdf"] = None
    st.session_state["wizard_step"] = 1
    st.session_state["page_mode"] = "wizard"
    _persist_draft()


def _render_quotation_card(q: dict[str, Any], key_prefix: str) -> None:
    fa = q.get("form_answers", {})
    amt_str = format_rupees(q.get("amount", 0))
    st.markdown(
        f"""
        <div class="glass-card">
            <div class="kv-row">
                <span style="font-weight:800;font-size:1.08rem;">{html.escape(q['client_name'])}</span>
                <span style="color:#0284C7 !important;font-weight:800;font-size:1.08rem;">{amt_str}</span>
            </div>
            <div style="color:#475569 !important;font-size:0.94rem;margin-top:0.25rem;">
                {html.escape(q['quotation_date'])} &bull; {html.escape(fa.get('floors_label', ''))} &bull; {html.escape(fa.get('gate_type', ''))}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        pdf_bytes = q.get("pdf_bytes", b"")
        if not pdf_bytes:
            main_names = [it["name"] for it in q.get("items", []) if it.get("category", "main") == "main"]
            elec_names = [it["name"] for it in q.get("items", []) if it.get("category") == "electrical"]
            pdf_bytes = generate_quotation_pdf(
                client_name=q["client_name"],
                location=q.get("location", ""),
                quotation_date=q.get("quotation_date", ""),
                amount=int(q.get("amount", 0)),
                form_answers=fa,
                main_items=main_names,
                electrical_items=elec_names,
            )
        st.download_button(
            "⬇️ Download",
            data=pdf_bytes,
            file_name=safe_pdf_filename(q["client_name"]),
            mime="application/pdf",
            key=f"{key_prefix}_dl_{q['id']}",
            use_container_width=True,
        )
    with c2:
        if st.button("📋 Use Again", key=f"{key_prefix}_use_{q['id']}", type="primary", use_container_width=True):
            _load_quotation_into_wizard(q)
            st.rerun()


def _render_history_page() -> None:
    st.subheader("Recent Quotations")
    quotations = get_recent_quotations(20)

    if not quotations:
        st.info("No saved quotations yet. Create your first quotation to see it here.")
    else:
        st.caption("Showing your last 3 quotations:")
        for q in quotations[:3]:
            _render_quotation_card(q, key_prefix="top3")

        if len(quotations) > 3:
            with st.expander(f"Older Quotations ({len(quotations) - 3} more)"):
                for q in quotations[3:]:
                    _render_quotation_card(q, key_prefix="older")

    st.markdown("---")
    st.subheader("Backup & Restore History")
    st.caption(
        "Free hosting can reset local files occasionally. Download a backup file regularly to keep your history and learned item corrections safe."
    )

    backup_json = export_backup_json()
    st.download_button(
        label="💾 Backup history (.json)",
        data=backup_json.encode("utf-8"),
        file_name=f"skylift_backup_{date.today().strftime('%d-%m-%Y')}.json",
        mime="application/json",
        use_container_width=True,
    )

    restore_file = st.file_uploader(
        "Restore history from backup (.json)",
        type=["json"],
        key="restore_uploader",
    )
    if restore_file is not None:
        if st.button("♻️ Restore Backup Now", type="primary", use_container_width=True):
            try:
                q_n, c_n, i_n = restore_backup_json(restore_file.getvalue().decode("utf-8"))
                st.success(f"Restored {q_n} quotations, {c_n} corrections, and {i_n} custom items!")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not restore backup: {exc}")

    st.markdown("---")
    if st.button("🔒 Lock App (Require PIN Next Open)", use_container_width=True):
        revoke_auth_token(st.session_state.get("auth_token"))
        st.session_state["authenticated"] = False
        st.session_state["auth_token"] = ""
        if "s" in st.query_params:
            del st.query_params["s"]
        st.rerun()


def main() -> None:
    _inject_app_css()
    _init_state()

    if not st.session_state["authenticated"]:
        _render_pin_screen()
        return

    _render_top_bar()
    if st.session_state["page_mode"] == "history":
        _render_history_page()
        return

    step = st.session_state["wizard_step"]
    if step == 1:
        _render_step_1()
    elif step == 2:
        _render_step_2()
    elif step == 3:
        _render_step_3()
    else:
        _render_step_4()


if __name__ == "__main__":
    main()

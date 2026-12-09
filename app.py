"""Skylift Elevators — Gen-Z Mobile-First Quotation Maker & Quick Chat Bot."""

from __future__ import annotations

import base64
import html
import json
import os
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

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
    "chat_step",
]

st.set_page_config(
    page_title="Skylift Elevators — Quotation Studio",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)


def _inject_genz_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            font-size: 16px;
        }
        .stApp {
            background: linear-gradient(180deg, #F8FBFF 0%, #EAF4FF 55%, #F5F9FF 100%);
        }
        .block-container {
            max-width: 680px !important;
            padding-top: 0.75rem !important;
            padding-bottom: 3.5rem !important;
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
            overflow-x: hidden;
        }
        #MainMenu, footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: transparent;
            height: 0.35rem;
        }

        /* Tactile Gen-Z Buttons */
        div.stButton > button, div.stDownloadButton > button {
            min-height: 50px !important;
            font-size: 0.98rem !important;
            font-weight: 700 !important;
            border-radius: 16px !important;
            width: 100%;
            transition: all 0.16s ease !important;
            border: 1.5px solid #CFE3FA !important;
            background: rgba(255, 255, 255, 0.92) !important;
            color: #0F172A !important;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05) !important;
        }
        div.stButton > button:hover, div.stDownloadButton > button:hover {
            border-color: #38BDF8 !important;
            transform: translateY(-1px);
        }
        div.stButton > button[kind="primary"], div.stDownloadButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0EA5E9 0%, #2563EB 100%) !important;
            border: none !important;
            color: #FFFFFF !important;
            box-shadow: 0 10px 22px -6px rgba(14, 165, 233, 0.45) !important;
        }
        div.stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #0284C7 0%, #1D4ED8 100%) !important;
        }

        /* Inputs & Uploader */
        input, textarea, select {
            font-size: 1rem !important;
            font-weight: 600 !important;
        }
        div[data-baseweb="input"] > div, div[data-baseweb="base-input"] > div, textarea {
            min-height: 48px !important;
            border-radius: 14px !important;
            border: 1.5px solid #CBE1FA !important;
            background: rgba(255, 255, 255, 0.96) !important;
        }
        section[data-testid="stFileUploaderDropzone"] {
            border-radius: 20px !important;
            border: 2px dashed #38BDF8 !important;
            background: rgba(255, 255, 255, 0.85) !important;
            padding: 1rem !important;
        }

        /* Pill Radio Cards */
        div[role="radiogroup"] {
            gap: 0.45rem;
        }
        div[role="radiogroup"] > label {
            background: rgba(255, 255, 255, 0.92);
            border: 1.5px solid #CBE1FA;
            border-radius: 14px;
            padding: 0.55rem 0.9rem !important;
            min-height: 46px;
            display: flex;
            align-items: center;
            box-shadow: 0 2px 8px rgba(14, 165, 233, 0.06);
        }

        /* Hero Banner (PrintBro / Gen-Z dark slate + electric sky & gold accents) */
        .sky-hero {
            background: radial-gradient(circle at top right, rgba(14, 165, 233, 0.28), transparent 55%),
                        linear-gradient(135deg, #0F172A 0%, #122043 65%, #1E293B 100%);
            color: #FFFFFF;
            padding: 1rem 1.1rem;
            border-radius: 22px;
            border: 1.5px solid rgba(56, 189, 248, 0.35);
            box-shadow: 0 16px 34px -12px rgba(15, 23, 42, 0.38);
            margin-bottom: 0.75rem;
            position: relative;
        }
        .sky-hero-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
        }
        .sky-hero h1 {
            margin: 0;
            font-size: 1.2rem;
            font-weight: 800;
            letter-spacing: 0.3px;
            color: #FFFFFF;
        }
        .sky-hero-sub {
            margin: 0.25rem 0 0 0;
            font-size: 0.82rem;
            color: #BAE6FD;
            font-weight: 600;
        }
        .live-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: rgba(16, 185, 129, 0.16);
            border: 1px solid rgba(52, 211, 153, 0.45);
            color: #6EE7B7;
            font-size: 0.72rem;
            font-weight: 800;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            white-space: nowrap;
        }
        .live-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #10B981;
            display: inline-block;
        }

        /* Stepper Pills */
        .stepper-wrap {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 6px;
            margin: 0.5rem 0 0.75rem 0;
        }
        .step-pill {
            text-align: center;
            font-size: 0.75rem;
            font-weight: 700;
            padding: 0.42rem 0.25rem;
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.85);
            border: 1.5px solid #DCEBFA;
            color: #64748B;
        }
        .step-pill.active {
            background: linear-gradient(135deg, #0EA5E9 0%, #2563EB 100%);
            color: #FFFFFF;
            border-color: transparent;
            box-shadow: 0 6px 14px -4px rgba(37, 99, 235, 0.4);
        }
        .step-pill.done {
            background: #ECFDF5;
            color: #047857;
            border-color: #A7F3D0;
        }

        /* Glass Cards */
        .glass-card {
            background: rgba(255, 255, 255, 0.9);
            backdrop-filter: blur(14px);
            border: 1.5px solid #CBE4FD;
            border-radius: 20px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.7rem;
            box-shadow: 0 10px 26px -12px rgba(14, 165, 233, 0.22);
        }
        .gold-highlight {
            background: linear-gradient(135deg, #FFFBEB 0%, #FEF3C7 100%);
            border: 1.5px solid #F59E0B;
            border-radius: 18px;
            padding: 0.8rem 1rem;
            margin: 0.45rem 0 0.75rem 0;
            color: #0F172A;
        }
        .resume-banner {
            background: linear-gradient(135deg, #EEF2FF 0%, #E0F2FE 100%);
            border: 1.5px solid #7DD3FC;
            border-radius: 16px;
            padding: 0.65rem 0.9rem;
            margin-bottom: 0.65rem;
            font-size: 0.86rem;
            color: #0F172A;
            font-weight: 600;
        }

        /* Item Cards */
        .item-card {
            background: rgba(255, 255, 255, 0.95);
            border: 1.5px solid #DCEBFA;
            border-radius: 16px;
            padding: 0.7rem 0.85rem;
            margin-bottom: 0.38rem;
            box-shadow: 0 4px 10px -6px rgba(15, 23, 42, 0.12);
        }
        .item-card-yellow {
            background: #FFFBEB;
            border: 2px solid #F59E0B;
            border-radius: 16px;
            padding: 0.7rem 0.85rem;
            margin-bottom: 0.38rem;
        }
        .item-card-elec {
            background: linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 100%);
            border: 1.5px solid #93C5FD;
            border-radius: 16px;
            padding: 0.7rem 0.85rem;
            margin-bottom: 0.38rem;
        }
        .warn-pill {
            display: inline-block;
            background: #FEF3C7;
            color: #92400E;
            border: 1px solid #F59E0B;
            font-size: 0.72rem;
            font-weight: 800;
            padding: 0.1rem 0.5rem;
            border-radius: 999px;
            margin-left: 0.35rem;
        }

        /* WhatsApp-style Chat Bubbles for Quick Chat Mode */
        .chat-bot-bubble {
            background: #FFFFFF;
            border: 1.5px solid #CBE4FD;
            border-radius: 18px 18px 18px 4px;
            padding: 0.75rem 0.95rem;
            margin-bottom: 0.5rem;
            max-width: 92%;
            box-shadow: 0 6px 14px -8px rgba(14, 165, 233, 0.25);
            color: #0F172A;
            font-weight: 600;
        }
        .chat-user-bubble {
            background: linear-gradient(135deg, #0EA5E9 0%, #2563EB 100%);
            color: #FFFFFF;
            border-radius: 18px 18px 4px 18px;
            padding: 0.65rem 0.95rem;
            margin-bottom: 0.5rem;
            margin-left: auto;
            max-width: 85%;
            font-weight: 700;
            text-align: right;
            box-shadow: 0 6px 14px -6px rgba(37, 99, 235, 0.35);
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
    """Save current unfinished wizard/chat state to SQLite so closing the app never loses work."""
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
        "page_mode": "wizard",  # 'wizard' | 'chat' | 'history'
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
        "chat_step": 1,
    }

    first_boot = "state_initialized" not in st.session_state
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if first_boot:
        st.session_state["state_initialized"] = True
        # Auto-restore session auth if a valid token is in URL query params
        url_token = st.query_params.get("s", "")
        if url_token and validate_auth_token(url_token):
            st.session_state["authenticated"] = True
            st.session_state["auth_token"] = url_token

        # Restore paused quotation draft from SQLite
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
                st.session_state["resumed_from_draft"] = True


def _reset_for_new_quotation() -> None:
    clear_draft()
    st.session_state["resumed_from_draft"] = False
    st.session_state["wizard_step"] = 1
    st.session_state["chat_step"] = 1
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
                <h1>SKYLIFT ELEVATORS</h1>
                <span class="live-pill"><span class="live-dot"></span> Studio Ready</span>
            </div>
            <p class="sky-hero-sub">Smart Quotation Studio &bull; Enter 4-Digit PIN</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("pin_form"):
        pin_input = st.text_input(
            "4-Digit PIN",
            type="password",
            max_chars=4,
            placeholder="••••",
        )
        remember_me = st.checkbox("Keep me signed in on this phone (14 days)", value=True)
        submitted = st.form_submit_button("⚡ Unlock Studio", type="primary")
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
                    <h1>SKYLIFT ELEVATORS</h1>
                    <p class="sky-hero-sub">Instant A4 Quotations &bull; Auto-Saved Drafts</p>
                </div>
                <span class="live-pill"><span class="live-dot"></span> Ready</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button(
            "⚡ Wizard",
            type="primary" if st.session_state["page_mode"] == "wizard" else "secondary",
        ):
            st.session_state["page_mode"] = "wizard"
            _persist_draft()
            st.rerun()
    with c2:
        if st.button(
            "💬 Quick Chat",
            type="primary" if st.session_state["page_mode"] == "chat" else "secondary",
        ):
            st.session_state["page_mode"] = "chat"
            _persist_draft()
            st.rerun()
    with c3:
        if st.button(
            "📂 History",
            type="primary" if st.session_state["page_mode"] == "history" else "secondary",
        ):
            st.session_state["page_mode"] = "history"
            _persist_draft()
            st.rerun()

    if st.session_state.get("resumed_from_draft") and st.session_state["page_mode"] in ("wizard", "chat"):
        cname = st.session_state.get("client_name") or "Draft"
        rc1, rc2 = st.columns([3, 1.3])
        with rc1:
            st.markdown(
                f'<div class="resume-banner">⏸️ Resumed paused quotation: <b>{html.escape(cname)}</b></div>',
                unsafe_allow_html=True,
            )
        with rc2:
            if st.button("🗑️ Start Fresh"):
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
    """Render a native Web Share API button that sends the actual PDF file to WhatsApp on phones."""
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
          body {{ margin: 0; padding: 2px 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: transparent; }}
          .wa-direct-btn {{
            width: 100%;
            min-height: 52px;
            border: none;
            border-radius: 16px;
            background: linear-gradient(135deg, #22C55E 0%, #16A34A 100%);
            color: #FFFFFF;
            font-size: 16px;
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
            font-size: 12.5px;
            color: #475569;
            margin-top: 6px;
            text-align: center;
            font-weight: 600;
          }}
        </style>
        </head>
        <body>
          <button class="wa-direct-btn" onclick="sharePdf()">
            <span>📲 Send PDF Directly to WhatsApp</span>
          </button>
          <div class="hint" id="waHint">On mobile, this opens your Share Sheet with the PDF attached — tap WhatsApp!</div>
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
              // Fallback for desktop browsers that block navigator.share(files)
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
        height=92,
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
                <b>Formatted:</b> {format_rupees(parsed_amt)}<br/>
                <small>{number_to_indian_words(parsed_amt)}</small>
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

    if st.button("Next: Lift Specs →", type="primary"):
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
                "Shaft Width (feet)",
                value=st.session_state["shaft_width"],
                placeholder="e.g. 5.7",
            )
        with c2:
            st.session_state["shaft_depth"] = st.text_input(
                "Shaft Depth (feet)",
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
        if st.button("← Back"):
            st.session_state["wizard_step"] = 1
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("Next: Upload Items →", type="primary"):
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
    if st.button("📷 Read Uploaded File", type="primary") or st.session_state["last_upload_sig"] != sig:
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
                if st.button("💾 Save", key=f"save_main_{idx}", type="primary"):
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
                if st.button("Cancel", key=f"cancel_main_{idx}"):
                    st.session_state["editing_main_idx"] = None
                    st.rerun()
        else:
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                if st.button("✏️ Edit", key=f"btn_edit_m_{idx}"):
                    st.session_state["editing_main_idx"] = idx
                    st.rerun()
            with c2:
                if st.button("🗑️ Del", key=f"btn_del_m_{idx}"):
                    removed = main_items.pop(idx)
                    if removed.get("ocr_text"):
                        save_correction(removed["ocr_text"], "", action="delete")
                    _persist_draft()
                    st.rerun()
            with c3:
                if st.button("⬆️", key=f"btn_up_m_{idx}", disabled=(idx == 0)):
                    main_items[idx - 1], main_items[idx] = main_items[idx], main_items[idx - 1]
                    _persist_draft()
                    st.rerun()
            with c4:
                if st.button("⬇️", key=f"btn_dn_m_{idx}", disabled=(idx == len(main_items) - 1)):
                    main_items[idx + 1], main_items[idx] = main_items[idx], main_items[idx + 1]
                    _persist_draft()
                    st.rerun()

    with st.form("add_main_item_form", clear_on_submit=True):
        new_item_txt = st.text_input("Add an item", placeholder="Type item name to add...")
        if st.form_submit_button("➕ Add Item"):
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
    if st.button("⚡ Add electrical items"):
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
                    if st.button("💾 Save", key=f"save_elec_{idx}", type="primary"):
                        cleaned = " ".join(new_ev.strip().split())
                        if cleaned:
                            eitem["name"] = cleaned
                        st.session_state["editing_elec_idx"] = None
                        _persist_draft()
                        st.rerun()
                with ec2:
                    if st.button("Cancel", key=f"cancel_elec_{idx}"):
                        st.session_state["editing_elec_idx"] = None
                        st.rerun()
            else:
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    if st.button("✏️ Edit", key=f"btn_edit_e_{idx}"):
                        st.session_state["editing_elec_idx"] = idx
                        st.rerun()
                with c2:
                    if st.button("🗑️ Del", key=f"btn_del_e_{idx}"):
                        elec_items.pop(idx)
                        _persist_draft()
                        st.rerun()
                with c3:
                    if st.button("⬆️", key=f"btn_up_e_{idx}", disabled=(idx == 0)):
                        elec_items[idx - 1], elec_items[idx] = elec_items[idx], elec_items[idx - 1]
                        _persist_draft()
                        st.rerun()
                with c4:
                    if st.button("⬇️", key=f"btn_dn_e_{idx}", disabled=(idx == len(elec_items) - 1)):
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

    if st.button("⌨️ Type / paste items instead"):
        st.session_state["show_paste_box"] = not st.session_state["show_paste_box"]

    if st.session_state["show_paste_box"]:
        pasted = st.text_area(
            "Type or paste items (one item per line)",
            height=180,
            placeholder="Brackets\nGuide Clips (Car + Counter)\nSS 202 910 O/P Door Frames with Sill\n...",
        )
        if st.button("Use Pasted Items", type="primary"):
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
        if st.button("← Back"):
            st.session_state["wizard_step"] = 2
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("Next: Preview & PDF →", type="primary"):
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
    # Clear paused draft now that the quotation has been finalized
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

    shaft_line = ""
    if form_answers["show_shaft"]:
        shaft_line = f"<br/><b>Shaft:</b> {html.escape(form_answers['shaft_width'])} x {html.escape(form_answers['shaft_depth'])} ft"

    loc_line = f"<br/><b>Location:</b> {html.escape(location)}" if location else ""
    st.markdown(
        f"""
        <div class="glass-card">
            <b>Client:</b> {html.escape(client_name)}{loc_line}<br/>
            <b>Date:</b> {html.escape(quotation_date)}<br/>
            <b>Lift:</b> {html.escape(form_answers['floors_label'])} ({form_answers['stops']} Stops),
            {html.escape(str(form_answers['passengers']))} Passengers, {html.escape(form_answers['gate_type'])}<br/>
            <b>Materials:</b> Door Frames {html.escape(form_answers['door_frames'])} | Cabin {html.escape(form_answers['cabin'])}{shaft_line}<br/>
            <b>Items:</b> {len(main_names)} main + {len(elec_names)} electrical ({len(main_names) + len(elec_names)} total)
        </div>
        <div class="gold-highlight">
            <b>Amount:</b> {format_rupees(amount)}<br/>
            <small>{number_to_indian_words(amount)}</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("⚡ Make PDF", type="primary"):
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
        )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back to Review"):
            st.session_state["wizard_step"] = 3
            _persist_draft()
            st.rerun()
    with b2:
        if st.button("🆕 Start New Quotation"):
            _reset_for_new_quotation()
            st.rerun()


def _render_quick_chat_mode() -> None:
    """Conversational WhatsApp-like bot flow right inside the app."""
    st.subheader("💬 Quick Quotation Chat Bot")
    st.caption(
        "Answer in quick chat messages or upload the supplier photo directly — get the PDF in seconds."
    )

    cstep = int(st.session_state.get("chat_step", 1))

    # Render conversation history bubbles
    st.markdown(
        '<div class="chat-bot-bubble">👋 Namaste! Who is this quotation for, and what is the amount in ₹?</div>',
        unsafe_allow_html=True,
    )
    if st.session_state["client_name"] and parse_amount(st.session_state["amount_raw"]) > 0 and cstep > 1:
        amt_fmt = format_rupees(parse_amount(st.session_state["amount_raw"]))
        loc_txt = f" ({st.session_state['location']})" if st.session_state["location"] else ""
        st.markdown(
            f'<div class="chat-user-bubble">{html.escape(st.session_state["client_name"])}{html.escape(loc_txt)} • {amt_fmt}</div>',
            unsafe_allow_html=True,
        )

    if cstep == 1:
        with st.form("chat_s1"):
            cname = st.text_input("Client Name *", value=st.session_state["client_name"], placeholder="e.g. Suresh Garu")
            loc = st.text_input("Location (optional)", value=st.session_state["location"], placeholder="e.g. Kukatpally")
            amt = st.text_input("Amount (₹) *", value=st.session_state["amount_raw"], placeholder="e.g. 585000")
            if st.form_submit_button("Send →", type="primary"):
                if not cname.strip() or parse_amount(amt) <= 0:
                    st.error("Please enter both Client Name and Amount > 0.")
                else:
                    st.session_state["client_name"] = cname
                    st.session_state["location"] = loc
                    st.session_state["amount_raw"] = amt
                    st.session_state["chat_step"] = 2
                    _persist_draft()
                    st.rerun()
        return

    st.markdown(
        '<div class="chat-bot-bubble">🛗 Got it! Pick the lift specs & whether to auto-add electrical items:</div>',
        unsafe_allow_html=True,
    )
    if cstep > 2:
        fa = _build_form_answers()
        st.markdown(
            f'<div class="chat-user-bubble">{fa["floors_label"]} ({fa["stops"]} Stops) • {fa["gate_type"]} • {fa["passengers"]}P • {fa["door_frames"]} / {fa["cabin"]} • Electrical: {st.session_state["auto_electrical"]}</div>',
            unsafe_allow_html=True,
        )

    if cstep == 2:
        floor_opts = ["G+1", "G+2", "G+3", "G+4", "G+5", "G+6", "G+7"]
        st.session_state["floors_choice"] = st.radio("Floors", floor_opts, index=floor_opts.index(st.session_state["floors_choice"]) if st.session_state["floors_choice"] in floor_opts else 3, horizontal=True, key="chat_fl")
        st.session_state["gate_type"] = st.radio("Gate Type", ["Collapsible Gate", "Auto Door"], index=0 if st.session_state["gate_type"] == "Collapsible Gate" else 1, horizontal=True, key="chat_gt")
        st.session_state["passengers_choice"] = st.radio("Passengers", ["4", "6", "8", "10"], index=["4", "6", "8", "10"].index(st.session_state["passengers_choice"]) if st.session_state["passengers_choice"] in ["4", "6", "8", "10"] else 1, horizontal=True, key="chat_ps")
        st.session_state["door_frames"] = st.radio("Door Frames", ["SS 202", "SS 304", "MS"], index=["SS 202", "SS 304", "MS"].index(st.session_state["door_frames"]), horizontal=True, key="chat_df")
        st.session_state["cabin"] = st.radio("Cabin", ["SS 202", "SS 304"], index=["SS 202", "SS 304"].index(st.session_state["cabin"]), horizontal=True, key="chat_cb")
        st.session_state["controller"] = st.radio("Controller", ["HP Mount Controller", "Controller Panel with VVVF Drive", "None"], index=["HP Mount Controller", "Controller Panel with VVVF Drive", "None"].index(st.session_state["controller"]), key="chat_ct")
        st.session_state["include_ard"] = st.radio("Include ARD with Battery?", ["Yes", "No"], index=0 if st.session_state["include_ard"] == "Yes" else 1, horizontal=True, key="chat_ard")
        st.session_state["auto_electrical"] = st.radio("Auto-add electrical items?", ["Yes", "No"], index=0 if st.session_state["auto_electrical"] == "Yes" else 1, horizontal=True, key="chat_ae")
        _persist_draft()
        if st.button("Confirm Specs →", type="primary"):
            st.session_state["chat_step"] = 3
            _persist_draft()
            st.rerun()
        return

    st.markdown(
        '<div class="chat-bot-bubble">📷 Send the supplier list photo / PDF (or paste items below) and I will build your PDF right away!</div>',
        unsafe_allow_html=True,
    )

    uploaded = st.file_uploader(
        "Send Supplier Image or PDF",
        type=["jpg", "jpeg", "png", "webp", "pdf"],
        key="chat_uploader",
    )
    if uploaded is not None:
        _handle_uploaded_supplier_file(uploaded)

    pasted = st.text_area("Or paste/type items here (one per line)", height=120, key="chat_paste")
    if st.button("Load Pasted Items"):
        lines = parse_pasted_items(pasted)
        if lines:
            _process_raw_items(lines)
            st.rerun()

    if st.session_state["main_items"]:
        st.markdown(
            f'<div class="chat-user-bubble">Uploaded {len(st.session_state["main_items"])} main + {len(st.session_state["electrical_items"])} electrical items</div>',
            unsafe_allow_html=True,
        )
        with st.expander("Tap to edit/review items before sending PDF", expanded=False):
            _render_review_items_block()

        if st.button("⚡ Generate Quotation PDF Now", type="primary"):
            with st.spinner("Building your PDF..."):
                _generate_and_save_pdf()
            st.success("Ready! Send it directly on WhatsApp below:")

    if st.session_state["generated_pdf"]:
        fa = _build_form_answers()
        cname = st.session_state["client_name"].strip()
        amt = parse_amount(st.session_state["amount_raw"])
        wa_msg = (
            f"Namaste {cname}, please find attached the Skylift Elevators quotation "
            f"({fa['floors_label']}, {fa['passengers']} Passengers, {fa['gate_type']}) "
            f"for {format_rupees(amt)}."
        )
        _render_direct_whatsapp_share(
            st.session_state["generated_pdf"],
            st.session_state["generated_filename"],
            wa_msg,
        )
        st.download_button(
            "⬇️ Download PDF",
            data=st.session_state["generated_pdf"],
            file_name=st.session_state["generated_filename"],
            mime="application/pdf",
        )
        if st.button("🆕 Start Another Quote"):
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
            <b>{html.escape(q['client_name'])}</b> &bull; <span style="color:#0284C7;font-weight:800;">{amt_str}</span><br/>
            <small style="color:#475569;">Date: {html.escape(q['quotation_date'])} &bull; {html.escape(fa.get('floors_label', ''))} &bull; {html.escape(fa.get('gate_type', ''))}</small>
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
            "⬇️ Download again",
            data=pdf_bytes,
            file_name=safe_pdf_filename(q["client_name"]),
            mime="application/pdf",
            key=f"{key_prefix}_dl_{q['id']}",
        )
    with c2:
        if st.button("📋 Use as starting point", key=f"{key_prefix}_use_{q['id']}", type="primary"):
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
    )

    restore_file = st.file_uploader(
        "Restore history from backup (.json)",
        type=["json"],
        key="restore_uploader",
    )
    if restore_file is not None:
        if st.button("♻️ Restore Backup Now", type="primary"):
            try:
                q_n, c_n, i_n = restore_backup_json(restore_file.getvalue().decode("utf-8"))
                st.success(f"Restored {q_n} quotations, {c_n} corrections, and {i_n} custom items!")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not restore backup: {exc}")

    st.markdown("---")
    if st.button("🔒 Lock App (Require PIN Next Open)"):
        revoke_auth_token(st.session_state.get("auth_token"))
        st.session_state["authenticated"] = False
        st.session_state["auth_token"] = ""
        if "s" in st.query_params:
            del st.query_params["s"]
        st.rerun()


def main() -> None:
    _inject_genz_css()
    _init_state()

    if not st.session_state["authenticated"]:
        _render_pin_screen()
        return

    _render_top_bar()
    mode = st.session_state["page_mode"]
    if mode == "history":
        _render_history_page()
        return
    if mode == "chat":
        _render_quick_chat_mode()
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

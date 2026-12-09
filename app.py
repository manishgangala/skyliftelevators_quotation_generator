"""Skylift Elevators — Mobile-First Quotation Generator (Streamlit)."""

from __future__ import annotations

import os
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st

from database import (
    add_custom_item,
    export_backup_json,
    get_recent_quotations,
    init_db,
    restore_backup_json,
    save_correction,
    save_quotation,
)
from electrical import build_electrical_items
from knowledge import format_rupees, number_to_indian_words, parse_amount
from matching import apply_material_overrides, match_items
from ocr_pipeline import extract_items_from_file, parse_pasted_items
from pdf_generator import generate_quotation_pdf, safe_pdf_filename

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "brand" / "logo.png"

st.set_page_config(
    page_title="Skylift Elevators — Quotation Maker",
    page_icon="🛗",
    layout="centered",
    initial_sidebar_state="collapsed",
)


def _inject_mobile_css() -> None:
    st.markdown(
        """
        <style>
        /* Mobile-first clean styling: Navy #122043 & Gold #C09026 */
        html, body, [class*="css"] {
            font-size: 16px;
        }
        .block-container {
            max-width: 680px !important;
            padding-top: 1rem !important;
            padding-bottom: 3rem !important;
            padding-left: 0.9rem !important;
            padding-right: 0.9rem !important;
            overflow-x: hidden;
        }
        /* Hide Streamlit chrome clutter on phone */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: transparent;
            height: 0.5rem;
        }

        /* Big tap-friendly buttons */
        div.stButton > button, div.stDownloadButton > button {
            min-height: 48px !important;
            font-size: 1rem !important;
            font-weight: 600 !important;
            border-radius: 10px !important;
            width: 100%;
        }
        div.stButton > button[kind="primary"] {
            background-color: #122043 !important;
            border-color: #122043 !important;
            color: #FFFFFF !important;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #1B3063 !important;
        }

        /* Larger inputs for phone touch */
        input, textarea, select {
            font-size: 1rem !important;
        }
        div[data-baseweb="input"] > div, div[data-baseweb="base-input"] > div {
            min-height: 46px !important;
        }

        /* Radio pills look like big tap cards */
        div[role="radiogroup"] {
            gap: 0.45rem;
        }
        div[role="radiogroup"] > label {
            background: #F4F6FA;
            border: 1.5px solid #D6DCE8;
            border-radius: 10px;
            padding: 0.55rem 0.85rem !important;
            min-height: 44px;
            display: flex;
            align-items: center;
        }

        /* Custom cards & badges */
        .sky-header {
            background: linear-gradient(135deg, #122043 0%, #1C3166 100%);
            color: #FFFFFF;
            padding: 0.9rem 1rem;
            border-radius: 12px;
            border-bottom: 3px solid #C09026;
            margin-bottom: 0.8rem;
        }
        .sky-header h1 {
            margin: 0;
            font-size: 1.25rem;
            color: #FFFFFF;
            letter-spacing: 0.4px;
        }
        .sky-header p {
            margin: 0.15rem 0 0 0;
            font-size: 0.85rem;
            color: #F4D88A;
        }
        .sky-step-badge {
            display: inline-block;
            background: #FDF7E7;
            color: #9A6F12;
            border: 1px solid #C09026;
            border-radius: 999px;
            padding: 0.2rem 0.75rem;
            font-size: 0.85rem;
            font-weight: 700;
            margin-bottom: 0.35rem;
        }
        .sky-card {
            background: #F4F6FA;
            border: 1px solid #D6DCE8;
            border-left: 4px solid #122043;
            border-radius: 10px;
            padding: 0.8rem 0.9rem;
            margin-bottom: 0.65rem;
        }
        .sky-gold-card {
            background: #FDF7E7;
            border: 1.5px solid #C09026;
            border-radius: 10px;
            padding: 0.8rem 0.9rem;
            margin-bottom: 0.65rem;
        }
        .item-card {
            background: #FFFFFF;
            border: 1.5px solid #D6DCE8;
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            margin-bottom: 0.4rem;
        }
        .item-card-yellow {
            background: #FFF8DB;
            border: 2px solid #D99B00;
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            margin-bottom: 0.4rem;
        }
        .item-card-elec {
            background: #F9FBFF;
            border: 1.5px solid #C09026;
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            margin-bottom: 0.4rem;
        }
        .warn-pill {
            display: inline-block;
            background: #F59E0B;
            color: #122043;
            font-size: 0.75rem;
            font-weight: 700;
            padding: 0.1rem 0.45rem;
            border-radius: 6px;
            margin-left: 0.35rem;
        }
        .wa-btn {
            display: block;
            width: 100%;
            text-align: center;
            background-color: #25D366;
            color: #FFFFFF !important;
            font-weight: 700;
            font-size: 1.05rem;
            padding: 0.8rem 1rem;
            border-radius: 10px;
            text-decoration: none !important;
            margin-top: 0.4rem;
            margin-bottom: 0.4rem;
        }
        .wa-btn:hover {
            background-color: #1EB858;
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


def _init_state() -> None:
    init_db()
    defaults: dict[str, Any] = {
        "authenticated": False,
        "page_mode": "wizard",  # 'wizard' or 'history'
        "wizard_step": 1,
        # Step 1
        "client_name": "",
        "location": "",
        "amount_raw": "",
        "quotation_date": date.today().strftime("%d-%m-%Y"),
        # Step 2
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
        # Step 3
        "main_items": [],
        "electrical_items": [],
        "items_loaded": False,
        "show_paste_box": False,
        "editing_main_idx": None,
        "editing_elec_idx": None,
        "last_upload_sig": None,
        # Step 4
        "generated_pdf": None,
        "generated_filename": "",
        "saved_qid": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _reset_for_new_quotation() -> None:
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
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.image(str(LOGO_PATH), use_container_width=True)

    st.markdown(
        """
        <div class="sky-header">
            <h1>SKYLIFT ELEVATORS</h1>
            <p>Quotation Maker &bull; Enter 4-Digit PIN</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("pin_form"):
        pin_input = st.text_input(
            "Enter 4-digit PIN",
            type="password",
            max_chars=4,
            placeholder="••••",
        )
        submitted = st.form_submit_button("Unlock App", type="primary")
        if submitted:
            if pin_input.strip() == _get_app_pin():
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("Wrong PIN. Please try again.")


def _render_top_bar() -> None:
    st.markdown(
        """
        <div class="sky-header">
            <h1>SKYLIFT ELEVATORS</h1>
            <p>Fast Mobile Quotation Maker</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            "📝 New Quotation",
            type="primary" if st.session_state["page_mode"] == "wizard" else "secondary",
            use_container_width=True,
        ):
            st.session_state["page_mode"] = "wizard"
            st.rerun()
    with c2:
        if st.button(
            "📂 History & Backup",
            type="primary" if st.session_state["page_mode"] == "history" else "secondary",
            use_container_width=True,
        ):
            st.session_state["page_mode"] = "history"
            st.rerun()


def _render_step_1() -> None:
    st.markdown('<span class="sky-step-badge">Step 1 of 4 &bull; Client Details</span>', unsafe_allow_html=True)
    st.progress(0.25)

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
            <div class="sky-gold-card">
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

    st.session_state["client_name"] = client_name
    st.session_state["location"] = location
    st.session_state["amount_raw"] = amount_raw
    st.session_state["quotation_date"] = quotation_date

    if st.button("Next: Lift Details →", type="primary"):
        if not client_name.strip():
            st.error("Please enter the Client Name.")
            return
        if parsed_amt <= 0:
            st.error("Please enter a valid Amount greater than 0 (for example: 585000).")
            return
        st.session_state["wizard_step"] = 2
        st.rerun()


def _render_step_2() -> None:
    st.markdown('<span class="sky-step-badge">Step 2 of 4 &bull; Lift Questions</span>', unsafe_allow_html=True)
    st.progress(0.50)

    floor_opts = ["G+1", "G+2", "G+3", "G+4", "G+5", "G+6", "G+7", "Other"]
    st.session_state["floors_choice"] = st.radio(
        "Number of Floors",
        floor_opts,
        index=floor_opts.index(st.session_state["floors_choice"]),
        horizontal=True,
    )
    if st.session_state["floors_choice"] == "Other":
        st.session_state["floors_other"] = int(
            st.number_input("Enter floors above Ground (e.g. 8 for G+8)", min_value=1, max_value=30, value=int(st.session_state["floors_other"]))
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
            st.number_input("Number of Passengers", min_value=2, max_value=30, value=int(st.session_state["passengers_other"]))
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

    # If items were already loaded earlier, re-apply material overrides immediately
    if st.session_state["items_loaded"] and st.session_state["main_items"]:
        for item in st.session_state["main_items"]:
            item["name"] = apply_material_overrides(
                item["name"],
                st.session_state["door_frames"],
                st.session_state["cabin"],
            )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back"):
            st.session_state["wizard_step"] = 1
            st.rerun()
    with b2:
        if st.button("Next: Upload Items →", type="primary"):
            st.session_state["wizard_step"] = 3
            st.rerun()


def _run_electrical_auto_add() -> None:
    existing_names = [it["name"] for it in st.session_state["main_items"]]
    st.session_state["electrical_items"] = build_electrical_items(
        existing_items=existing_names,
        gate_type=st.session_state["gate_type"],
        controller_choice=st.session_state["controller"],
        include_ard=(st.session_state["include_ard"] == "Yes"),
    )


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


def _render_step_3() -> None:
    st.markdown('<span class="sky-step-badge">Step 3 of 4 &bull; Upload &amp; Review Items</span>', unsafe_allow_html=True)
    st.progress(0.75)

    uploaded = st.file_uploader(
        "Upload Supplier Photo / Screenshot / PDF",
        type=["jpg", "jpeg", "png", "webp", "pdf"],
        help="Take a photo or upload screenshot/PDF of the supplier quotation list.",
    )

    if uploaded is not None:
        sig = f"{uploaded.name}:{uploaded.size}"
        if st.button("📷 Read Uploaded File", type="primary") or st.session_state["last_upload_sig"] != sig:
            with st.spinner("Reading supplier items..."):
                try:
                    raw_lines = extract_items_from_file(
                        uploaded.getvalue(),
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
                else:
                    _process_raw_items(raw_lines)
                    st.success(f"Read {len(st.session_state['main_items'])} items! Please review below.")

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

    # Review Screen
    st.markdown("---")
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

    # Main items list
    for idx, item in enumerate(main_items):
        needs_rev = bool(item.get("needs_review"))
        card_cls = "item-card-yellow" if needs_rev else "item-card"
        badge = '<span class="warn-pill">Check</span>' if needs_rev else ""
        learned_tag = " <small>(learned)</small>" if item.get("learned") else ""
        st.markdown(
            f'<div class="{card_cls}"><b>{idx + 1}.</b> {item["name"]}{badge}{learned_tag}</div>',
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
                    st.rerun()
            with c3:
                if st.button("⬆️", key=f"btn_up_m_{idx}", disabled=(idx == 0)):
                    main_items[idx - 1], main_items[idx] = main_items[idx], main_items[idx - 1]
                    st.rerun()
            with c4:
                if st.button("⬇️", key=f"btn_dn_m_{idx}", disabled=(idx == len(main_items) - 1)):
                    main_items[idx + 1], main_items[idx] = main_items[idx], main_items[idx + 1]
                    st.rerun()

    # Add new main item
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
                st.rerun()

    # Electrical items section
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
            reason = eitem.get("reason", "")
            st.markdown(
                f'<div class="item-card-elec"><b>{num_display}.</b> {eitem["name"]}'
                f'<br/><small style="color:#6B7280;">Why: {reason}</small></div>',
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
                        st.rerun()
                with c3:
                    if st.button("⬆️", key=f"btn_up_e_{idx}", disabled=(idx == 0)):
                        elec_items[idx - 1], elec_items[idx] = elec_items[idx], elec_items[idx - 1]
                        st.rerun()
                with c4:
                    if st.button("⬇️", key=f"btn_dn_e_{idx}", disabled=(idx == len(elec_items) - 1)):
                        elec_items[idx + 1], elec_items[idx] = elec_items[idx], elec_items[idx + 1]
                        st.rerun()

    st.markdown("---")
    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back"):
            st.session_state["wizard_step"] = 2
            st.rerun()
    with b2:
        if st.button("Next: Preview & PDF →", type="primary"):
            if not st.session_state["main_items"] and not st.session_state["electrical_items"]:
                st.error("Please add at least one item before creating the PDF.")
                return
            st.session_state["generated_pdf"] = None
            st.session_state["wizard_step"] = 4
            st.rerun()


def _render_step_4() -> None:
    st.markdown('<span class="sky-step-badge">Step 4 of 4 &bull; Preview &amp; Download</span>', unsafe_allow_html=True)
    st.progress(1.0)

    form_answers = _build_form_answers()
    client_name = st.session_state["client_name"].strip()
    location = st.session_state["location"].strip()
    quotation_date = st.session_state["quotation_date"].strip()
    amount = parse_amount(st.session_state["amount_raw"])
    main_names = [x["name"] for x in st.session_state["main_items"]]
    elec_names = [x["name"] for x in st.session_state["electrical_items"]]

    shaft_line = ""
    if form_answers["show_shaft"]:
        shaft_line = f"<br/><b>Shaft:</b> {form_answers['shaft_width']} x {form_answers['shaft_depth']} ft"

    loc_line = f"<br/><b>Location:</b> {location}" if location else ""
    st.markdown(
        f"""
        <div class="sky-card">
            <b>Client:</b> {client_name}{loc_line}<br/>
            <b>Date:</b> {quotation_date}<br/>
            <b>Lift:</b> {form_answers['floors_label']} ({form_answers['stops']} Stops),
            {form_answers['passengers']} Passengers, {form_answers['gate_type']}<br/>
            <b>Materials:</b> Door Frames {form_answers['door_frames']} | Cabin {form_answers['cabin']}{shaft_line}<br/>
            <b>Items:</b> {len(main_names)} main + {len(elec_names)} electrical ({len(main_names) + len(elec_names)} total)
        </div>
        <div class="sky-gold-card">
            <b>Amount:</b> {format_rupees(amount)}<br/>
            <small>{number_to_indian_words(amount)}</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("📄 Make PDF", type="primary"):
        if not client_name or amount <= 0:
            st.error("Client name and a valid amount > 0 are required.")
        else:
            with st.spinner("Creating branded PDF quotation..."):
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
            st.success("PDF Quotation created and saved to History!")

    if st.session_state["generated_pdf"]:
        st.download_button(
            label="⬇️ Download PDF",
            data=st.session_state["generated_pdf"],
            file_name=st.session_state["generated_filename"],
            mime="application/pdf",
            type="primary",
        )

        wa_msg = (
            f"Namaste {client_name}, please find attached the Skylift Elevators quotation "
            f"({form_answers['floors_label']}, {form_answers['passengers']} Passengers, {form_answers['gate_type']}) "
            f"for {format_rupees(amount)}. Date: {quotation_date}."
        )
        wa_url = f"https://wa.me/?text={urllib.parse.quote(wa_msg)}"
        st.markdown(
            f'<a class="wa-btn" href="{wa_url}" target="_blank" rel="noopener">📲 Share on WhatsApp</a>',
            unsafe_allow_html=True,
        )
        st.info("After tapping Share on WhatsApp, attach the downloaded PDF file in your WhatsApp chat.")

    b1, b2 = st.columns(2)
    with b1:
        if st.button("← Back to Review"):
            st.session_state["wizard_step"] = 3
            st.rerun()
    with b2:
        if st.button("🆕 Start New Quotation"):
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


def _render_quotation_card(q: dict[str, Any], key_prefix: str) -> None:
    fa = q.get("form_answers", {})
    amt_str = format_rupees(q.get("amount", 0))
    st.markdown(
        f"""
        <div class="sky-card">
            <b>{q['client_name']}</b> &bull; {amt_str}<br/>
            <small>Date: {q['quotation_date']} &bull; {fa.get('floors_label', '')} &bull; {fa.get('gate_type', '')}</small>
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


def main() -> None:
    _inject_mobile_css()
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

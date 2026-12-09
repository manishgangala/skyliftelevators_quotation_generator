"""Free Meta WhatsApp Cloud API Webhook Bot for Skylift Elevators.

Zero paid APIs, zero AI/LLM calls. Uses Starlette + Uvicorn + Requests (all already
installed) and reuses the exact OCR, matching, electrical, and PDF pipeline.

Environment variables required to go live with Meta WhatsApp Cloud API:
  WHATSAPP_TOKEN         - Permanent/System User access token from Meta Developers
  WHATSAPP_PHONE_ID      - Phone Number ID from Meta WhatsApp Cloud API dashboard
  WHATSAPP_VERIFY_TOKEN  - Any secret string you set in Meta Webhook config (default: 'skylift_verify')
  WHATSAPP_ALLOWED_NUMS  - Optional comma-separated E.164 phone numbers allowed to use the bot
"""

from __future__ import annotations

import json
import os
from datetime import date
from typing import Any

import requests
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route

from database import (
    clear_wa_session,
    get_wa_session,
    init_db,
    save_quotation,
    save_wa_session,
)
from electrical import build_electrical_items
from knowledge import format_rupees, parse_amount
from matching import match_items
from ocr_pipeline import extract_items_from_file, parse_pasted_items
from pdf_generator import generate_quotation_pdf, safe_pdf_filename

GRAPH_VERSION = "v20.0"
VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "skylift_verify")
WA_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WA_PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
ALLOWED_NUMS = {
    x.strip().lstrip("+")
    for x in os.environ.get("WHATSAPP_ALLOWED_NUMS", "").split(",")
    if x.strip()
}


def _graph_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {WA_TOKEN}"}


def _send_wa_payload(payload: dict[str, Any]) -> None:
    if not WA_TOKEN or not WA_PHONE_ID:
        return
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{WA_PHONE_ID}/messages"
    requests.post(
        url,
        headers={**_graph_headers(), "Content-Type": "application/json"},
        json=payload,
        timeout=20,
    )


def send_text(to: str, body: str) -> None:
    _send_wa_payload(
        {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
    )


def send_buttons(to: str, body: str, buttons: list[tuple[str, str]]) -> None:
    """Send up to 3 quick-reply buttons: [(id, title), ...]."""
    _send_wa_payload(
        {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": bid, "title": title[:20]}}
                        for bid, title in buttons[:3]
                    ]
                },
            },
        }
    )


def send_pdf_document(to: str, pdf_bytes: bytes, filename: str, caption: str) -> bool:
    """Upload PDF bytes to Meta Media API and send it directly in WhatsApp."""
    if not WA_TOKEN or not WA_PHONE_ID:
        return False
    upload_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{WA_PHONE_ID}/media"
    resp = requests.post(
        upload_url,
        headers=_graph_headers(),
        data={"messaging_product": "whatsapp", "type": "application/pdf"},
        files={"file": (filename, pdf_bytes, "application/pdf")},
        timeout=30,
    )
    resp.raise_for_status()
    media_id = resp.json()["id"]
    _send_wa_payload(
        {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "document",
            "document": {
                "id": media_id,
                "filename": filename,
                "caption": caption,
            },
        }
    )
    return True


def _download_wa_media(media_id: str) -> tuple[bytes, str]:
    """Download an image or PDF sent by the user on WhatsApp."""
    meta_resp = requests.get(
        f"https://graph.facebook.com/{GRAPH_VERSION}/{media_id}",
        headers=_graph_headers(),
        timeout=20,
    )
    meta_resp.raise_for_status()
    info = meta_resp.json()
    media_url = info["url"]
    mime = info.get("mime_type", "image/jpeg")
    file_resp = requests.get(media_url, headers=_graph_headers(), timeout=30)
    file_resp.raise_for_status()
    ext = ".pdf" if "pdf" in mime else (".png" if "png" in mime else ".jpg")
    return file_resp.content, f"whatsapp_upload{ext}"


def _new_session() -> dict[str, Any]:
    return {
        "step": "client",
        "client_name": "",
        "location": "",
        "amount": 0,
        "floors_label": "G+4",
        "stops": 5,
        "gate_type": "Collapsible Gate",
        "passengers": "6",
        "door_frames": "SS 202",
        "cabin": "SS 202",
        "controller": "Controller Panel with VVVF Drive",
        "include_ard": True,
        "auto_electrical": True,
        "raw_items": [],
    }


def process_whatsapp_turn(
    phone: str,
    text_input: str | None = None,
    media_bytes: bytes | None = None,
    media_filename: str | None = None,
) -> dict[str, Any]:
    """
    Pure conversational state machine for a WhatsApp turn.
    Returns a dict: {'reply': str, 'buttons': list[(id, title)], 'pdf_bytes': bytes|None, 'pdf_filename': str}
    """
    init_db()
    msg = (text_input or "").strip()
    low = msg.lower()

    if low in ("restart", "reset", "new", "cancel", "start"):
        sess = _new_session()
        save_wa_session(phone, sess)
        return {
            "reply": (
                "Namaste! Let's make a *Skylift Elevators Quotation*.\n\n"
                "Step 1: Send *Client Name* (and optional Location after a comma).\n"
                "Example: _Ramesh Garu, Kukatpally_"
            ),
            "buttons": [],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    sess = get_wa_session(phone)
    if not sess:
        sess = _new_session()
        # If user immediately uploaded a supplier photo/PDF on the first message, store items & ask client name!
        if media_bytes and media_filename:
            raw = extract_items_from_file(media_bytes, media_filename)
            if raw:
                sess["raw_items"] = raw
                save_wa_session(phone, sess)
                return {
                    "reply": (
                        f"Read *{len(raw)} items* from your file!\n\n"
                        "Now send *Client Name* (and optional Location after comma).\n"
                        "Example: _Ramesh Garu, Kukatpally_"
                    ),
                    "buttons": [],
                    "pdf_bytes": None,
                    "pdf_filename": "",
                }
        save_wa_session(phone, sess)
        return {
            "reply": (
                "Namaste! Welcome to *Skylift Elevators Quotation Bot*.\n\n"
                "Send *Client Name* (and optional Location after a comma), OR upload the supplier image/PDF first.\n"
                "Example: _Ramesh Garu, Sanathnagar_"
            ),
            "buttons": [],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    step = sess["step"]

    if step == "client":
        if not msg:
            return {
                "reply": "Please type the *Client Name* (e.g. _Ramesh Garu, Sanathnagar_).",
                "buttons": [],
                "pdf_bytes": None,
                "pdf_filename": "",
            }
        parts = [p.strip() for p in msg.split(",", 1)]
        sess["client_name"] = parts[0]
        sess["location"] = parts[1] if len(parts) > 1 else ""
        sess["step"] = "amount"
        save_wa_session(phone, sess)
        return {
            "reply": f"Client: *{sess['client_name']}*\n\nStep 2: Send total *Amount in Rupees* (e.g. `585000` or `5,85,000`).",
            "buttons": [],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "amount":
        amt = parse_amount(msg)
        if amt <= 0:
            return {
                "reply": "Please send a valid number greater than 0 (for example `585000`).",
                "buttons": [],
                "pdf_bytes": None,
                "pdf_filename": "",
            }
        sess["amount"] = amt
        sess["step"] = "floors_passengers"
        save_wa_session(phone, sess)
        return {
            "reply": (
                f"Amount: *{format_rupees(amt)}*\n\n"
                "Step 3: Reply with *Floors & Passengers* (e.g. `G+4, 6` or `G+3, 8`), or tap a quick option:"
            ),
            "buttons": [
                ("G+4, 6", "G+4 • 6 Pass"),
                ("G+3, 6", "G+3 • 6 Pass"),
                ("G+5, 6", "G+5 • 6 Pass"),
            ],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "floors_passengers":
        txt = msg.upper().replace("•", ",").replace("PASS", "")
        parts = [p.strip() for p in txt.split(",") if p.strip()]
        fl = parts[0] if parts else "G+4"
        if fl.isdigit():
            fl = f"G+{fl}"
        if not fl.startswith("G+"):
            fl = "G+4"
        try:
            f_num = int(fl.replace("G+", ""))
        except ValueError:
            f_num = 4
            fl = "G+4"
        pax = parts[1] if len(parts) > 1 and parts[1].isdigit() else "6"
        sess["floors_label"] = fl
        sess["stops"] = f_num + 1
        sess["passengers"] = pax
        sess["step"] = "gate_type"
        save_wa_session(phone, sess)
        return {
            "reply": f"Saved: *{fl} ({f_num + 1} Stops), {pax} Passengers*.\n\nStep 4: Choose *Gate Type*:",
            "buttons": [
                ("Collapsible Gate", "Collapsible Gate"),
                ("Auto Door", "Auto Door"),
            ],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "gate_type":
        sess["gate_type"] = "Auto Door" if "auto" in low else "Collapsible Gate"
        sess["step"] = "materials"
        save_wa_session(phone, sess)
        return {
            "reply": (
                f"Gate: *{sess['gate_type']}*\n\n"
                "Step 5: Choose *Door Frames & Cabin Material* (or reply e.g. `MS, SS 202`):"
            ),
            "buttons": [
                ("SS 202, SS 202", "All SS 202"),
                ("SS 304, SS 304", "All SS 304"),
                ("MS, SS 202", "MS Frame + SS202"),
            ],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "materials":
        parts = [p.strip().upper() for p in msg.split(",") if p.strip()]
        df = parts[0] if parts else "SS 202"
        cb = parts[1] if len(parts) > 1 else ("SS 304" if "304" in df else "SS 202")
        sess["door_frames"] = "SS 304" if "304" in df else ("MS" if "MS" in df else "SS 202")
        sess["cabin"] = "SS 304" if "304" in cb else "SS 202"
        sess["step"] = "electrical"
        save_wa_session(phone, sess)
        return {
            "reply": (
                f"Materials: Door Frames *{sess['door_frames']}*, Cabin *{sess['cabin']}*.\n\n"
                "Step 6: *Add electrical items automatically* (with ARD & Battery)?"
            ),
            "buttons": [
                ("elec_yes", "Yes (Auto + ARD)"),
                ("elec_no", "No Electrical"),
            ],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "electrical":
        sess["auto_electrical"] = low not in ("elec_no", "no", "n")
        sess["include_ard"] = True
        sess["controller"] = (
            "HP Mount Controller" if sess["gate_type"] == "Auto Door" else "Controller Panel with VVVF Drive"
        )
        # If supplier items were already uploaded in turn 0, generate PDF immediately!
        if sess.get("raw_items"):
            return _finalize_wa_pdf(phone, sess)

        sess["step"] = "items"
        save_wa_session(phone, sess)
        return {
            "reply": (
                "Final Step: *Send the supplier list photo / PDF* right here, "
                "or paste the item list as text!"
            ),
            "buttons": [],
            "pdf_bytes": None,
            "pdf_filename": "",
        }

    if step == "items":
        raw: list[str] = []
        if media_bytes and media_filename:
            raw = extract_items_from_file(media_bytes, media_filename)
        elif msg:
            raw = parse_pasted_items(msg)

        if not raw:
            return {
                "reply": "I could not read items from that. Please send a clearer photo/PDF or paste the item names one per line.",
                "buttons": [],
                "pdf_bytes": None,
                "pdf_filename": "",
            }
        sess["raw_items"] = raw
        return _finalize_wa_pdf(phone, sess)

    clear_wa_session(phone)
    return {
        "reply": "Session reset. Send *Hi* to start a new quotation.",
        "buttons": [],
        "pdf_bytes": None,
        "pdf_filename": "",
    }


def _finalize_wa_pdf(phone: str, sess: dict[str, Any]) -> dict[str, Any]:
    matched = match_items(
        sess["raw_items"],
        door_frame_material=sess["door_frames"],
        cabin_material=sess["cabin"],
    )
    main_names = [x["name"] for x in matched]
    elec_objs = (
        build_electrical_items(
            existing_items=main_names,
            gate_type=sess["gate_type"],
            controller_choice=sess["controller"],
            include_ard=sess["include_ard"],
        )
        if sess["auto_electrical"]
        else []
    )
    elec_names = [x["name"] for x in elec_objs]
    today_str = date.today().strftime("%d-%m-%Y")
    form_answers = {
        "floors_label": sess["floors_label"],
        "stops": sess["stops"],
        "passengers": sess["passengers"],
        "gate_type": sess["gate_type"],
        "door_frames": sess["door_frames"],
        "cabin": sess["cabin"],
        "controller": sess["controller"],
        "include_ard": sess["include_ard"],
        "show_shaft": False,
        "auto_electrical": sess["auto_electrical"],
    }
    pdf_bytes = generate_quotation_pdf(
        client_name=sess["client_name"],
        location=sess["location"],
        quotation_date=today_str,
        amount=int(sess["amount"]),
        form_answers=form_answers,
        main_items=main_names,
        electrical_items=elec_names,
    )
    save_quotation(
        client_name=sess["client_name"],
        location=sess["location"],
        quotation_date=today_str,
        amount=int(sess["amount"]),
        form_answers=form_answers,
        items=matched + elec_objs,
        pdf_bytes=pdf_bytes,
    )
    clear_wa_session(phone)
    fname = safe_pdf_filename(sess["client_name"])
    return {
        "reply": (
            f"Done! Quotation for *{sess['client_name']}* ({format_rupees(sess['amount'])}) "
            f"with {len(main_names) + len(elec_names)} items is attached.\n"
            "Send *Hi* anytime to make another quotation."
        ),
        "buttons": [],
        "pdf_bytes": pdf_bytes,
        "pdf_filename": fname,
    }


async def verify_webhook(request: Request) -> PlainTextResponse:
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge", "")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        return PlainTextResponse(challenge, status_code=200)
    return PlainTextResponse("Verification failed", status_code=403)


async def handle_webhook(request: Request) -> JSONResponse:
    body = await request.json()
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                sender = str(msg.get("from", "")).lstrip("+")
                if ALLOWED_NUMS and sender not in ALLOWED_NUMS:
                    continue

                mtype = msg.get("type")
                text_in = None
                media_bytes = None
                media_fn = None

                if mtype == "text":
                    text_in = msg["text"]["body"]
                elif mtype == "interactive":
                    inter = msg["interactive"]
                    if "button_reply" in inter:
                        text_in = inter["button_reply"]["id"]
                    elif "list_reply" in inter:
                        text_in = inter["list_reply"]["id"]
                elif mtype in ("image", "document"):
                    mid = msg[mtype]["id"]
                    media_bytes, media_fn = _download_wa_media(mid)

                outcome = process_whatsapp_turn(
                    phone=sender,
                    text_input=text_in,
                    media_bytes=media_bytes,
                    media_filename=media_fn,
                )
                if outcome["pdf_bytes"]:
                    send_pdf_document(
                        sender,
                        outcome["pdf_bytes"],
                        outcome["pdf_filename"],
                        outcome["reply"],
                    )
                elif outcome["buttons"]:
                    send_buttons(sender, outcome["reply"], outcome["buttons"])
                else:
                    send_text(sender, outcome["reply"])

    return JSONResponse({"status": "ok"})


app = Starlette(
    routes=[
        Route("/webhook", verify_webhook, methods=["GET"]),
        Route("/webhook", handle_webhook, methods=["POST"]),
        Route("/health", lambda r: JSONResponse({"ok": True}), methods=["GET"]),
    ]
)

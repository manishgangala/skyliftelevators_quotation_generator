"""Professional branded A4 PDF quotation generator for Skylift Elevators."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from knowledge import format_rupees, number_to_indian_words

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "brand" / "logo.png"

NAVY = colors.HexColor("#122043")
GOLD = colors.HexColor("#C09026")
GOLD_DARK = colors.HexColor("#9A6F12")
LIGHT_GOLD = colors.HexColor("#FDF7E7")
LIGHT_GREY = colors.HexColor("#F4F6FA")
BORDER_GREY = colors.HexColor("#D6DCE8")
TEXT_DARK = colors.HexColor("#1C2434")
TEXT_MUTED = colors.HexColor("#4B5568")
RED_ACCENT = colors.HexColor("#B3261E")
LIGHT_RED_GOLD = colors.HexColor("#FFF6F2")


def safe_pdf_filename(client_name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (client_name or "Client").strip()).strip("_")
    if not cleaned:
        cleaned = "Client"
    return f"Quotation_{cleaned}_SKYLIFT_ELEVATORS.pdf"


def _find_logo_path() -> Path | None:
    for p in (BASE_DIR / "brand" / "logo.png", BASE_DIR / "logo.png"):
        if p.exists():
            return p
    return None


def _load_cropped_logo_bytes() -> tuple[io.BytesIO | None, float, float]:
    """Load brand/logo.png, composite onto white background, trim outer margins, and return buffer + (w, h) px."""
    logo_path = _find_logo_path()
    if logo_path is None:
        return None, 1.0, 1.0
    raw = Image.open(logo_path).convert("RGBA")
    white_bg = Image.new("RGBA", raw.size, (255, 255, 255, 255))
    im = Image.alpha_composite(white_bg, raw).convert("RGB")
    w, h = im.size
    px = im.load()
    min_x, min_y = w, h
    max_x, max_y = 0, 0
    for y in range(3, h - 3):
        for x in range(3, w - 3):
            r, g, b = px[x, y]
            if r < 242 or g < 242 or b < 242:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x > min_x and max_y > min_y:
        pad = 12
        crop_box = (
            max(0, min_x - pad),
            max(0, min_y - pad),
            min(w, max_x + pad),
            min(h, max_y + pad),
        )
        im = im.crop(crop_box)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    buf.seek(0)
    return buf, float(im.size[0]), float(im.size[1])


class _NumberedCanvas(canvas.Canvas):
    """Canvas that renders a branded footer with 'Page X of Y' on every page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, page_count: int):
        page_w, _ = A4
        left_x = 1.35 * cm
        right_x = page_w - 1.35 * cm
        y_line = 1.25 * cm

        self.saveState()
        self.setStrokeColor(GOLD)
        self.setLineWidth(0.9)
        self.line(left_x, y_line, right_x, y_line)

        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(NAVY)
        self.drawString(left_x, y_line - 9.5, "SKYLIFT ELEVATORS")

        self.setFont("Helvetica", 7.0)
        self.setFillColor(TEXT_MUTED)
        self.drawString(
            left_x,
            y_line - 18.5,
            "Plot No. 47, Sundar Nagar Colony, Sanathnagar, E.S.I, Hyderabad, Telangana - 500018  |  Ph: 83099 12766 | 80198 82850",
        )
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(NAVY)
        self.drawRightString(right_x, y_line - 12, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def _escape_xml(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def generate_quotation_pdf(
    client_name: str,
    location: str,
    quotation_date: str,
    amount: int,
    form_answers: dict[str, Any],
    main_items: list[str],
    electrical_items: list[str] | None = None,
) -> bytes:
    """Build and return the branded A4 quotation PDF as bytes."""
    electrical_items = electrical_items or []
    buf = io.BytesIO()

    left_margin = 1.35 * cm
    right_margin = 1.35 * cm
    top_margin = 1.0 * cm
    bottom_margin = 1.65 * cm
    content_width = A4[0] - left_margin - right_margin  # ~18.3 cm

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
        title=f"Quotation - {client_name} - Skylift Elevators",
        author="Skylift Elevators",
    )

    base = getSampleStyleSheet()
    s_company = ParagraphStyle(
        "Company", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=15.5, leading=18, textColor=NAVY, alignment=TA_RIGHT,
    )
    s_tagline = ParagraphStyle(
        "Tagline", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.5, leading=11, textColor=GOLD_DARK, alignment=TA_RIGHT,
    )
    s_contact = ParagraphStyle(
        "Contact", parent=base["Normal"], fontName="Helvetica",
        fontSize=7.8, leading=10.5, textColor=TEXT_MUTED, alignment=TA_RIGHT,
    )
    s_title_bar = ParagraphStyle(
        "TitleBar", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=11.5, leading=14, textColor=colors.white, alignment=TA_CENTER,
    )
    s_box_hdr = ParagraphStyle(
        "BoxHdr", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.8, leading=11, textColor=NAVY,
    )
    s_box_body = ParagraphStyle(
        "BoxBody", parent=base["Normal"], fontName="Helvetica",
        fontSize=8.4, leading=11.5, textColor=TEXT_DARK,
    )
    s_sec_hdr = ParagraphStyle(
        "SecHdr", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=9.5, leading=12, textColor=NAVY, spaceBefore=5, spaceAfter=3,
    )
    s_tbl_hdr = ParagraphStyle(
        "TblHdr", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.5, leading=10.5, textColor=colors.white,
    )
    s_tbl_hdr_c = ParagraphStyle(
        "TblHdrC", parent=s_tbl_hdr, alignment=TA_CENTER,
    )
    s_cell = ParagraphStyle(
        "Cell", parent=base["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=10.4, textColor=TEXT_DARK,
    )
    s_cell_c = ParagraphStyle(
        "CellC", parent=s_cell, alignment=TA_CENTER, fontName="Helvetica-Bold", textColor=NAVY,
    )
    s_elec_sub = ParagraphStyle(
        "ElecSub", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.5, leading=11, textColor=GOLD_DARK,
    )
    s_pay_amt = ParagraphStyle(
        "PayAmt", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=11, leading=13.5, textColor=NAVY, alignment=TA_CENTER,
    )
    s_note = ParagraphStyle(
        "Note", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.4, leading=11, textColor=RED_ACCENT,
    )
    s_small = ParagraphStyle(
        "Small", parent=base["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=11, textColor=TEXT_DARK,
    )
    s_sig_bold = ParagraphStyle(
        "SigBold", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.6, leading=11, textColor=NAVY,
    )
    s_sig_right = ParagraphStyle(
        "SigRight", parent=s_small, alignment=TA_RIGHT,
    )

    story = []

    # 1. Header band: Logo left + Company info right
    logo_buf, lw, lh = _load_cropped_logo_bytes()
    logo_target_w = 2.95 * cm
    logo_target_h = logo_target_w * (lh / lw)
    if logo_buf is not None:
        logo_flowable = RLImage(logo_buf, width=logo_target_w, height=logo_target_h)
    else:
        s_logo_fb = ParagraphStyle(
            "LogoFallback", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=12.5, leading=14.5, textColor=NAVY, alignment=TA_CENTER,
        )
        logo_flowable = Table(
            [[Paragraph(
                "SKYLIFT<br/><font size='9' color='#C09026'>ELEVATORS</font>",
                s_logo_fb,
            )]],
            colWidths=[2.95 * cm],
        )
        logo_flowable.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 1.2, GOLD),
                    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

    right_header = [
        Paragraph("SKYLIFT ELEVATORS", s_company),
        Paragraph("Manufacturing &amp; Installation of all types of lifts", s_tagline),
        Spacer(1, 2),
        Paragraph(
            "Plot No. 47, Sundar Nagar Colony, Sanathnagar, E.S.I, Hyderabad, Telangana – 500018",
            s_contact,
        ),
        Paragraph(
            "Ph: 83099 12766 | 80198 82850  &bull;  Email: gangalakiran367@gmail.com  &bull;  www.skyliftelevators.in",
            s_contact,
        ),
    ]
    header_tbl = Table(
        [[logo_flowable, right_header]],
        colWidths=[3.3 * cm, content_width - 3.3 * cm],
    )
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(header_tbl)
    story.append(HRFlowable(width="100%", thickness=1.4, color=GOLD, spaceBefore=2, spaceAfter=5))

    # 2. Title bar (navy with white text)
    title_tbl = Table([[Paragraph("QUOTATION", s_title_bar)]], colWidths=[content_width])
    title_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(title_tbl)
    story.append(Spacer(1, 5))

    # 3. Two info boxes side by side: Quotation To | Quotation Details
    floors_label = form_answers.get("floors_label", "G+4")
    stops_count = int(form_answers.get("stops", 5))
    passengers = form_answers.get("passengers", "6")
    gate_type = form_answers.get("gate_type", "Collapsible Gate")
    door_frames = form_answers.get("door_frames", "SS 202")
    cabin = form_answers.get("cabin", "SS 202")
    show_shaft = bool(form_answers.get("show_shaft", False))
    shaft_width = str(form_answers.get("shaft_width", "")).strip()
    shaft_depth = str(form_answers.get("shaft_depth", "")).strip()

    left_info = [
        Paragraph("Quotation To", s_box_hdr),
        Paragraph(f"<b>Client:</b> {_escape_xml(client_name)}", s_box_body),
    ]
    if (location or "").strip():
        left_info.append(Paragraph(f"<b>Location:</b> {_escape_xml(location.strip())}", s_box_body))

    right_info = [
        Paragraph("Quotation Details", s_box_hdr),
        Paragraph(
            f"<b>Date:</b> {_escape_xml(quotation_date)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Lift Type:</b> {_escape_xml(gate_type)}",
            s_box_body,
        ),
        Paragraph(
            f"<b>Floors / Stops:</b> {_escape_xml(floors_label)} ({stops_count} Stops) "
            f"&nbsp;&nbsp;|&nbsp;&nbsp; <b>Capacity:</b> {_escape_xml(str(passengers))} Passengers",
            s_box_body,
        ),
    ]

    half_w = (content_width - 0.3 * cm) / 2.0
    info_tbl = Table(
        [[left_info, "", right_info]],
        colWidths=[half_w * 0.85, 0.3 * cm, half_w * 1.15],
    )
    info_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), LIGHT_GREY),
                ("BACKGROUND", (2, 0), (2, 0), LIGHT_GREY),
                ("BOX", (0, 0), (0, 0), 0.6, BORDER_GREY),
                ("BOX", (2, 0), (2, 0), 0.6, BORDER_GREY),
                ("LINEABOVE", (0, 0), (0, 0), 2.0, GOLD),
                ("LINEABOVE", (2, 0), (2, 0), 2.0, NAVY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 7),
                ("RIGHTPADDING", (0, 0), (0, 0), 7),
                ("LEFTPADDING", (2, 0), (2, 0), 7),
                ("RIGHTPADDING", (2, 0), (2, 0), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(info_tbl)
    story.append(Spacer(1, 5))

    # 4. Specifications box & Terms of Payment box side-by-side (or stacked cleanly)
    spec_bullets = [
        f"&bull; <b>Floors &amp; Stops:</b> {_escape_xml(floors_label)} ({stops_count} Stops)",
        f"&bull; <b>Passengers:</b> {_escape_xml(str(passengers))} Passengers",
        f"&bull; <b>Gate Type:</b> {_escape_xml(gate_type)}",
        f"&bull; <b>Door Frames:</b> {_escape_xml(door_frames)} &nbsp;|&nbsp; <b>Cabin:</b> {_escape_xml(cabin)}",
    ]
    if show_shaft and (shaft_width or shaft_depth):
        w_txt = shaft_width or "-"
        d_txt = shaft_depth or "-"
        spec_bullets.append(
            f"&bull; <b>Shaft Size:</b> Width – {_escape_xml(w_txt)} feet, Depth – {_escape_xml(d_txt)} feet"
        )

    spec_flow = [Paragraph("Specifications", s_box_hdr)] + [
        Paragraph(b, s_box_body) for b in spec_bullets
    ]

    amt_str = format_rupees(amount)
    amt_words = number_to_indian_words(amount)
    amt_box = Table([[Paragraph(f"Total: {_escape_xml(amt_str)}", s_pay_amt)]], colWidths=[half_w * 1.15 - 14])
    amt_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GOLD),
                ("BOX", (0, 0), (-1, -1), 1.2, GOLD),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    pay_flow = [
        Paragraph("Terms of Payment", s_box_hdr),
        Paragraph("&bull; Cash on Delivery", s_box_body),
        Spacer(1, 3),
        amt_box,
        Spacer(1, 3),
        Paragraph(f"<b>In words:</b> {_escape_xml(amt_words)}", s_box_body),
        Paragraph("&bull; As per specifications attached at prevailing rates without taxes.", s_box_body),
    ]

    spec_pay_tbl = Table(
        [[spec_flow, "", pay_flow]],
        colWidths=[half_w * 0.85, 0.3 * cm, half_w * 1.15],
    )
    spec_pay_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (0, 0), 0.6, BORDER_GREY),
                ("BOX", (2, 0), (2, 0), 0.6, BORDER_GREY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 7),
                ("RIGHTPADDING", (0, 0), (0, 0), 7),
                ("LEFTPADDING", (2, 0), (2, 0), 7),
                ("RIGHTPADDING", (2, 0), (2, 0), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(spec_pay_tbl)
    story.append(Spacer(1, 6))

    # 5. Scope of Supply table
    story.append(Paragraph("Scope of Supply", s_sec_hdr))

    table_data: list[list[Any]] = [
        [Paragraph("S. No.", s_tbl_hdr_c), Paragraph("Particulars", s_tbl_hdr)]
    ]
    tbl_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER_GREY),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, GOLD),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("NOSPLIT", (0, 0), (-1, -1)),
    ]

    sno = 1
    row_idx = 1
    for item in main_items:
        bg = LIGHT_GREY if (sno % 2 == 0) else colors.white
        table_data.append([Paragraph(str(sno), s_cell_c), Paragraph(_escape_xml(item), s_cell)])
        tbl_styles.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))
        sno += 1
        row_idx += 1

    if electrical_items:
        table_data.append([Paragraph("Electrical Items", s_elec_sub), ""])
        tbl_styles.append(("SPAN", (0, row_idx), (1, row_idx)))
        tbl_styles.append(("BACKGROUND", (0, row_idx), (1, row_idx), LIGHT_GOLD))
        tbl_styles.append(("LINEABOVE", (0, row_idx), (1, row_idx), 0.8, GOLD))
        tbl_styles.append(("LINEBELOW", (0, row_idx), (1, row_idx), 0.8, GOLD))
        row_idx += 1

        for item in electrical_items:
            bg = LIGHT_GREY if (sno % 2 == 0) else colors.white
            table_data.append([Paragraph(str(sno), s_cell_c), Paragraph(_escape_xml(item), s_cell)])
            tbl_styles.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))
            sno += 1
            row_idx += 1

    scope_tbl = Table(
        table_data,
        colWidths=[1.4 * cm, content_width - 1.4 * cm],
        repeatRows=1,
    )
    # Apply NOSPLIT per row so rows never split across pages
    for r in range(len(table_data)):
        tbl_styles.append(("NOSPLIT", (0, r), (-1, r)))
    # Remove the global NOSPLIT that was a placeholder (table itself splits across pages)
    tbl_styles = [st for st in tbl_styles if st != ("NOSPLIT", (0, 0), (-1, -1))]
    scope_tbl.setStyle(TableStyle(tbl_styles))
    story.append(scope_tbl)
    story.append(Spacer(1, 6))

    # 6. Service + Client responsibilities (wrapped with KeepTogether so headings never orphan)
    service_block = KeepTogether(
        [
            Paragraph("Service", s_sec_hdr),
            Paragraph("&bull; 1 year free service", s_small),
            Spacer(1, 4),
        ]
    )
    story.append(service_block)

    client_tasks = [
        "1. Lift shaft should be completed in all respects.",
        "2. Machine support beams to be provided at site as per our requirement.",
        "3. Pit should be dug of required depth and should be waterproofed.",
        "4. Scaffolding in the lift shaft to be provided.",
        "5. Minor builder (civil) works for grouting of the brackets, door posts, machine, controller, etc., to be provided.",
        "6. Three phase and single phase power supply to be provided at machine room.",
        "7. Hoist way lighting to be provided.",
    ]
    client_block = KeepTogether(
        [Paragraph("The following are to be provided by the client at his own cost:", s_sec_hdr)]
        + [Paragraph(t, s_small) for t in client_tasks]
        + [Spacer(1, 5)]
    )
    story.append(client_block)

    # 7. NOTE box + Terms & Conditions + Closing signatures (kept together so no orphan headings)
    note_tbl = Table(
        [
            [
                Paragraph(
                    "<b>NOTE:</b> The offer / prices are valid for 15 days within the quotation provided.",
                    s_note,
                )
            ]
        ],
        colWidths=[content_width],
    )
    note_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_RED_GOLD),
                ("BOX", (0, 0), (-1, -1), 0.9, GOLD),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, RED_ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    sig_tbl = Table(
        [
            [
                Paragraph("Thanking You For Your Business,", s_small),
                Paragraph("", s_small),
            ],
            [
                Paragraph("For SKYLIFT ELEVATORS", s_sig_bold),
                Paragraph("", s_small),
            ],
            [Spacer(1, 16), Spacer(1, 16)],
            [
                Paragraph("______________________________<br/>Authorized Signatory", s_small),
                Paragraph("______________________________<br/>Customer Acceptance Signature", s_sig_right),
            ],
        ],
        colWidths=[content_width * 0.5, content_width * 0.5],
    )
    sig_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )

    closing_block = KeepTogether(
        [
            note_tbl,
            Spacer(1, 4),
            Paragraph("Terms &amp; Conditions", s_sec_hdr),
            Paragraph(
                "We reserve the right to discontinue the work at any time until payments are made as agreed "
                "and we have assurance satisfactory to us that the subsequent payments will be made as they fall.",
                s_small,
            ),
            Spacer(1, 8),
            sig_tbl,
        ]
    )
    story.append(closing_block)

    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()

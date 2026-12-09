# AUTO DOOR QUOTATION TEMPLATE (Skylift Elevators) - edit the variables below, then run.
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

CLIENT = "Deepak garu"
DATE = "26-10-2026"
LOCATION = ""                      # e.g. "Sanathnagar"; leave empty to hide
SHAFT = "Shaft Width – 5.7 feet, Depth – 5.8 feet"
FLOORS = "G+4"
STOPS = "5 Stops"
PASSENGERS = "6 Passengers"
LIFT_TYPE = "Lift Type – Auto Door, SS 304 Cabin, SS 202 Door Frames"
AMOUNT = "Rs.9,15,000/-"
AMOUNT_WORDS = "Nine Lakhs Fifteen Thousand Rupees only"
OUT = sys.argv[1] if len(sys.argv) > 1 else "Auto_Door_Quotation.pdf"

ITEMS = [
    "Brackets",
    "Guide Clips (Car + Counter)",
    "SS 202 700 C/O Bigvision Auto Door Landing Full Set (Goud Make) – 5 Nos",
    "SS 202 700 C/O Bigvision Auto Car Door Full Set (Goud Make) – 1 No",
    "Guide Rails 10 + 5 mm",
    "Truffs with Screw Fixing – 2.5 Mtr Length",
    "Car Frame Set with Safety up to 1300 DBG",
    "Car Shoes – 4 Nos with Fixing Plate",
    "CWT Shoes – 4 Nos",
    "Timble Rods – 6 Nos with Springs",
    "Buffer Spring – 2 Nos",
    "Safety Blocks",
    "Clutch Rods",
    "Sharp Motor 5 HP, Cal 125 Model",
    "Sharp OSG",
    "SS 304 Cabin (Plain), 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill",
    "Weights 850 DBG",
    "Rubber Pads",
    "Infrared Door Curtain (Sensor)",
    "Rope 13 mm 22x3",
    "Rope Clips (Bulldog Clips)",
    "OSG Rope",
    "OSG Bulldog Clip Set",
    # electrical / wiring
    "Flat Cable (M) 49x3",
    "4 Core Cable 0.75 (M) (Flat)",
    "6 Core Cable Round",
    "Wire Coils",
    "J Box",
    "Connector",
    "In Box",
    "A+B",
    "NC Limit Switch",
    "NO Limit Switch",
    "TVS Pencil Sensor",
    "Fan",
    "Limit Cam Full",
    "C/H Yellow Big",
    "M/S C/H",
    "Square Magnet",
    "Telephone Cable",
    "Flexible 3/4",
    "Saddle 3/4",
    "In Tapes",
    "Tie 250 mm",
    "Limit Patti",
    "Controller with ARD & Batteries (6 Passenger)",
    "COP H/S AD",
    "LOP H/S",
]

styles = getSampleStyleSheet()
normal = styles['Normal']
bold = ParagraphStyle('bold', parent=normal, fontName='Helvetica-Bold')
h_style = ParagraphStyle('h', parent=styles['Heading2'], fontSize=12, spaceBefore=10, spaceAfter=4)
center_title = ParagraphStyle('ct', parent=styles['Title'], fontSize=18, spaceAfter=6, alignment=TA_CENTER)
note_style = ParagraphStyle('note', parent=bold, textColor=colors.HexColor('#C00000'))
cell = ParagraphStyle('cell', parent=normal, fontSize=9, leading=11)
cellh = ParagraphStyle('cellh', parent=cell, fontName='Helvetica-Bold')

S = [Paragraph("SKYLIFT ELEVATORS", center_title), Spacer(1, 6),
     Paragraph(f"Client Name : {CLIENT}", normal),
     Paragraph(f"Date : {DATE}", normal)]
if LOCATION:
    S.append(Paragraph(f"Location : {LOCATION}", normal))
S += [Paragraph("Lift Specifications and Terms", h_style), Paragraph("Short Specifications:", bold)]
for x in [SHAFT, FLOORS, STOPS, PASSENGERS, LIFT_TYPE]:
    S.append(Paragraph(f"• {x}", normal))
S.append(Paragraph("Terms of Payment:", bold))
for x in ["Cash on Delivery", f"Total: {AMOUNT}", f"In words: {AMOUNT_WORDS}",
          "As per specifications attached at prevailing rates without taxes."]:
    S.append(Paragraph(f"• {x}", normal))
S += [Spacer(1, 10), Paragraph("COMPANY : SKYLIFT ELEVATORS QUOTATION", bold), Spacer(1, 6)]

data = [[Paragraph("S. No.", cellh), Paragraph("Particulars", cellh)]]
for i, it in enumerate(ITEMS, 1):
    data.append([str(i), Paragraph(it, cell)])
t = Table(data, colWidths=[1.6*cm, 14.4*cm], repeatRows=1)
t.setStyle(TableStyle([('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ('BACKGROUND', (0,0), (-1,0), colors.whitesmoke), ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ('LEFTPADDING', (0,0), (-1,-1), 4), ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3)]))
S += [t, Spacer(1, 8), Paragraph("Service", bold), Paragraph("• 1 year free service", normal),
      Spacer(1, 10), Paragraph("The following are to be provided by the client at his own cost :", bold)]
for i, c in enumerate([
    "Lift shaft should be completed in all respects.",
    "Machine support beams to be provided at site as per our requirement.",
    "Pit should be dug of required depth and should be waterproofed.",
    "Scaffolding in the lift shaft to be provided.",
    "Minor builder (civil) works for grouting of the brackets, door posts, machine, controller, etc., to be provided.",
    "Three phase and single phase power supply to be provided at machine room.",
    "Hoist way lighting to be provided."], 1):
    S.append(Paragraph(f"{i}. {c}", normal))
S += [Spacer(1, 10), Paragraph("NOTE :", bold),
      Paragraph("The offer / prices are valid for 15 days within the quotation provided.", note_style),
      Spacer(1, 10), Paragraph("TERMS & CONDITIONS", bold),
      Paragraph("We reserve the right to discontinue the work at any time until payments are made as agreed and "
                "we have assurance satisfactory to us that the subsequent payments will be made as they fall.", normal),
      Spacer(1, 16), Paragraph("Thanking You For Your Business,", normal),
      Paragraph("SKYLIFT ELEVATORS", bold), Spacer(1, 20), Paragraph("Customer Acceptance Signature", normal)]
SimpleDocTemplate(OUT, pagesize=A4, topMargin=1.5*cm, bottomMargin=1.5*cm,
                  leftMargin=1.8*cm, rightMargin=1.8*cm).build(S)
print("built", OUT, len(ITEMS))

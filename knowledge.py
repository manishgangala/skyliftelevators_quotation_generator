"""Knowledge base loaders (with embedded cloud-safe fallbacks) and Indian currency helpers."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

_FALLBACK_ITEMS_MASTER: list[str] = [
    "Brackets",
    "Guide Clips (Car + Counter)",
    "Guide Rails 10 + 5 mm",
    "Truffs with Screw Fixing – 2.5 Mtr Length",
    "G.I Truffs",
    "SS 202 910 O/P Door Frames with Sill",
    "SS 202 910 O/P Door Frames without Sill",
    "SS 304 600 O/P Jhonson Type Door Frames with Sill",
    "MS 910 O/P Door Frames with Sill",
    "SRM Gate with MS Roller Bright Patty 910 O/P",
    "Collapsible Gate SRM Heavy",
    "Gate Locks",
    "Gate Lock Box (Excel Model)",
    "Aluminum Sill Heavy",
    "Sill",
    "SS 304 700 T/S B/V Auto Door Landing Full Set (Goud Make)",
    "SS 304 700 T/S B/V Auto Car Door Full Set (Goud Make)",
    "SS 202 700 C/O Bigvision Auto Door Landing Full Set (Goud Make)",
    "SS 202 700 C/O Bigvision Auto Car Door Full Set (Goud Make)",
    "Infrared Door Curtain (Sensor)",
    "Car Frames",
    "Car Frame Set with Safety up to 1300 DBG",
    "Car Shoes – 4 Nos with Fixing Plate",
    "CWT Shoes – 4 Nos",
    "Timble Rods – 6 Nos with Springs",
    "Buffer Spring – 2 Nos",
    "Safety Blocks",
    "Clutch Rods",
    "Sharp Motor 5 HP Cal 125 Model",
    "5 HP Montinary Motor (520x13x3 Grv)",
    "7.5 HP Sharp Motor Cal 125 (530x13x3 Grv)",
    "Sharp 10 HP Machine (Totus)",
    "Sharp OSG",
    "MRL OSG",
    "OSG",
    "OSG Governor",
    "OSG Rope",
    "OSG Bulldog Clip Set",
    "OSG Rope Clamp Set",
    "SS 202 Cabin (Plain), 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill",
    "SS 304 Cabin (Plain), 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill",
    "SS Cabin 202",
    "Weights 850 DBG",
    "Counter Weights (1000 DBG)",
    "Rubber Pads",
    "Machine Rubber Pad",
    "Motor Mounting Base",
    "Bracket Set: Limit Brackets, Reed Brackets, R.C.R. Coil Fixing 50x50x5 600 mm, R.C.R. Bracket, Striker, Cable Fixing Holder, Limit Cam 1200 mm",
    "R.C.R Johnson",
    "R.C.R Bracket Sharp Type",
    "Limit Switch Patti",
    "Limit Cutting Cam",
    "125 C Channels",
    "C Channels (Estimate)",
    "Rope 13 mm 22x3",
    "Rope 13 mm 25x3",
    "Rope 13 mm 31x3",
    "Rope 13 mm 19x3",
    "Rope 13 mm 16x3",
    "Rope (USHAMARTIN) 13 mm",
    "Rope Clips (Bulldog Clips)",
    "Rope Clamp Set",
    "Junction Box",
    "Diverted Pulley",
    "ARD with Battery",
    "Erriction",
    "Fan",
]

_FALLBACK_SPELLING_VARIANTS: dict[str, list[str]] = {
    "Timble Rods": ["Trimble Rods", "Timbel Rods", "Timble Rods 6nos with springs"],
    "Truffs": ["Truss", "Truffs with Screw fixing 2.5mtr Length"],
    "Cealing": ["Ceiling"],
    "Tow Guard": ["Toe Guard"],
    "Read Brackets": ["Reed Brackets"],
    "Buldog Clips": ["Bulldog Clips", "Bul dog Clip Set"],
    "Diverter pulley": ["Diverted Pulley"],
    "Montinary": ["Monitary", "Montinary Motor"],
    "Saddless": ["Saddle"],
    "Erriction": ["Erection"],
    "Trufts": ["Truffs"],
}

_FALLBACK_ELECTRICAL_RULES: dict[str, Any] = {
    "collapsible_gate": {
        "items": [
            "Controller Panel with VVVF Drive",
            "Car Operating Panel (COP) with Display",
            "Landing Push Buttons with Floor Indicators",
            "Travelling Cable (Flat)",
            "Wiring Harness, Conduits and Junction Boxes",
            "Limit Switches and Magnetic Sensors",
            "Gate / Door Contact Switches",
            "Emergency Alarm Bell and Intercom",
            "Car LED Light and Fan",
        ],
        "controller_default": "Controller Panel with VVVF Drive",
    },
    "auto_door": {
        "items": [
            "Flat Cable (M) 49x3",
            "4 Core Cable 0.75 (M) (Flat)",
            "6 Core Cable Round",
            "AD Sensor",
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
            "COP H/S AD",
            "LOP H/S",
        ],
        "controller_default": "HP Mount Controller with ARD & Batteries",
    },
}


def load_items_master() -> list[str]:
    path = KNOWLEDGE_DIR / "items_master.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            items = list(data.get("items", []))
            if items:
                return items
        except Exception:
            pass
    return list(_FALLBACK_ITEMS_MASTER)


def load_spelling_variants() -> dict[str, list[str]]:
    path = KNOWLEDGE_DIR / "spelling_variants.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return dict(_FALLBACK_SPELLING_VARIANTS)


def load_electrical_rules() -> dict[str, Any]:
    path = KNOWLEDGE_DIR / "electrical_rules.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return dict(_FALLBACK_ELECTRICAL_RULES)


def parse_amount(raw: str | int | float) -> int:
    """Parse inputs like '585000', '5,85,000', or 'Rs.5,85,000/-' into an integer."""
    if isinstance(raw, (int, float)):
        return max(0, int(round(raw)))
    digits = re.sub(r"[^\d]", "", str(raw or ""))
    return int(digits) if digits else 0


def format_indian_number(amount: int) -> str:
    """Format integer with Indian comma grouping (e.g. 585000 -> '5,85,000')."""
    n = abs(int(amount))
    s = str(n)
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last3
    return f"-{formatted}" if amount < 0 else formatted


def format_rupees(amount: int) -> str:
    return f"Rs.{format_indian_number(amount)}/-"


_ONES = [
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
]
_TENS = [
    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",
]


def _two_digits(n: int) -> str:
    if n == 0:
        return ""
    if n < 20:
        return _ONES[n]
    t, o = divmod(n, 10)
    return f"{_TENS[t]} {_ONES[o]}".strip()


def _three_digits(n: int) -> str:
    h, rem = divmod(n, 100)
    parts = []
    if h:
        parts.append(f"{_ONES[h]} Hundred")
    if rem:
        parts.append(_two_digits(rem))
    return " ".join(parts)


def number_to_indian_words(amount: int) -> str:
    """Convert integer rupees to Indian words, e.g. 530000 -> 'Five Lakhs Thirty Thousand Rupees only'."""
    n = int(amount)
    if n <= 0:
        return "Zero Rupees only"

    parts: list[str] = []
    crores, rem = divmod(n, 10_000_000)
    if crores:
        c_words = _three_digits(crores) if crores < 1000 else str(crores)
        parts.append(f"{c_words} {'Crore' if crores == 1 else 'Crores'}")

    lakhs, rem = divmod(rem, 100_000)
    if lakhs:
        parts.append(f"{_two_digits(lakhs)} {'Lakh' if lakhs == 1 else 'Lakhs'}")

    thousands, rem = divmod(rem, 1_000)
    if thousands:
        parts.append(f"{_two_digits(thousands)} Thousand")

    if rem:
        parts.append(_three_digits(rem))

    return " ".join(parts) + " Rupees only"

"""Knowledge base loaders and Indian currency formatting helpers."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"


def load_items_master() -> list[str]:
    with open(KNOWLEDGE_DIR / "items_master.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return list(data.get("items", []))


def load_spelling_variants() -> dict[str, list[str]]:
    with open(KNOWLEDGE_DIR / "spelling_variants.json", "r", encoding="utf-8") as f:
        return json.load(f)


def load_electrical_rules() -> dict[str, Any]:
    with open(KNOWLEDGE_DIR / "electrical_rules.json", "r", encoding="utf-8") as f:
        return json.load(f)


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
        # Handle arbitrary crores recursively without "Rupees only"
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

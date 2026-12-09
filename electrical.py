"""Electrical item rules and deduplication logic."""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz

from knowledge import load_electrical_rules


def _norm(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9+/]+", " ", s)
    return " ".join(s.split())


def _is_fan_item(norm_text: str) -> bool:
    """Return True if item represents a Fan (but NOT 'Fan Grill' inside a Cabin line)."""
    if "cabin" in norm_text and "fan grill" in norm_text:
        return False
    tokens = norm_text.split()
    if "fan" in tokens:
        idx = tokens.index("fan")
        if idx + 1 < len(tokens) and tokens[idx + 1] == "grill":
            return False
        return True
    return False


def _has_ard(existing_norms: list[str]) -> bool:
    for n in existing_norms:
        if re.search(r"\bard\b", n):
            return True
    return False


def _has_controller(existing_norms: list[str]) -> bool:
    for n in existing_norms:
        if "controller" in n:
            return True
    return False


def _is_equivalent_present(candidate: str, existing_items: list[str]) -> tuple[bool, str | None]:
    """
    Check if `candidate` (or an equivalent item) is already in `existing_items`.
    Returns (already_present, replacement_name_if_partial).
    """
    cand_norm = _norm(candidate)
    existing_norms = [_norm(x) for x in existing_items]

    # Exact or COP/LOP match (never fuzzy-merge distinct short codes like NC vs NO Limit Switch)
    for ex_norm in existing_norms:
        if cand_norm == ex_norm:
            return True, None
        # Handle slight variations like 'COP G+9 H/S AD' vs 'COP H/S AD'
        if cand_norm == "cop h/s ad" and "cop" in ex_norm and "h/s" in ex_norm:
            return True, None
        if cand_norm == "lop h/s" and "lop" in ex_norm and "h/s" in ex_norm:
            return True, None
        if len(cand_norm) >= 18 and fuzz.token_sort_ratio(cand_norm, ex_norm) >= 96:
            return True, None

    # Special Rule 1: Fan vs Car LED Light and Fan (and Fan Grill is NOT a fan)
    if cand_norm == _norm("Car LED Light and Fan"):
        has_fan = any(_is_fan_item(n) for n in existing_norms)
        has_led = any("car led light" in n for n in existing_norms)
        if has_fan and has_led:
            return True, None
        if has_fan and not has_led:
            return False, "Car LED Light"
        return False, None

    if cand_norm == "fan":
        if any(_is_fan_item(n) or "car led light and fan" in n for n in existing_norms):
            return True, None
        return False, None

    # Special Rule 2: Infrared Door Curtain (Sensor) <-> AD Sensor
    if cand_norm == "ad sensor":
        if any(
            "ad sensor" in n
            or ("infrared" in n and "curtain" in n)
            or ("door curtain" in n and "sensor" in n)
            for n in existing_norms
        ):
            return True, None

    # Special Rule 3: Junction Box / J Box / Wiring Harness, Conduits and Junction Boxes
    jbox_keys = (
        "junction box",
        "j box",
        "wiring harness conduits and junction boxes",
    )
    if cand_norm in jbox_keys:
        if any(any(k in n for k in ("junction box", "j box")) for n in existing_norms):
            return True, None

    # Special Rule 4: Limit Switch Patti / Limit Patti / Limit Switches and Magnetic Sensors
    limit_patti_keys = (
        "limit switch patti",
        "limit patti",
        "limit switches and magnetic sensors",
    )
    if cand_norm in limit_patti_keys:
        if any(
            any(k in n for k in ("limit switch patti", "limit patti", "limit switches and magnetic"))
            for n in existing_norms
        ):
            return True, None

    # Special Rule 5: Limit Cutting Cam / Limit Cam Full / Limit Cam 1200 mm (inside Bracket Set)
    limit_cam_keys = (
        "limit cutting cam",
        "limit cam full",
    )
    if cand_norm in limit_cam_keys:
        if any(
            any(k in n for k in ("limit cutting cam", "limit cam full", "limit cam 1200", "full length cam"))
            for n in existing_norms
        ):
            return True, None

    # Special Rule 6: ARD
    if "ard" in cand_norm.split():
        if _has_ard(existing_norms):
            return True, None

    return False, None


def resolve_controller_name(controller_choice: str, include_ard: bool) -> str | None:
    """Resolve final controller line text from user choices."""
    choice = (controller_choice or "").strip()
    if not choice or choice.lower() == "none":
        return None
    if choice == "HP Mount Controller":
        if include_ard:
            return "HP Mount Controller with ARD & Batteries"
        return "HP Mount Controller"
    return choice


def build_electrical_items(
    existing_items: list[str],
    gate_type: str,
    controller_choice: str,
    include_ard: bool,
) -> list[dict[str, Any]]:
    """
    Generate auto-added electrical items based on knowledge/electrical_rules.json.

    Returns list of dicts: {name, reason, category='electrical', confidence=100, needs_review=False}
    """
    rules = load_electrical_rules()
    is_auto = "auto" in (gate_type or "").lower()
    section_key = "auto_door" if is_auto else "collapsible_gate"
    section = rules[section_key]
    raw_list: list[str] = list(section["items"])

    controller_name = resolve_controller_name(controller_choice, include_ard)
    existing_norms = [_norm(x) for x in existing_items]
    controller_already_present = _has_controller(existing_norms)
    ard_already_present = _has_ard(existing_norms)

    # Determine if separate ARD with Battery is needed
    need_separate_ard = (
        include_ard
        and not ard_already_present
        and (not controller_name or "ard" not in controller_name.lower())
    )

    result: list[dict[str, Any]] = []
    added_names: list[str] = list(existing_items)

    def _append_item(name: str, reason: str) -> None:
        result.append(
            {
                "name": name,
                "reason": reason,
                "category": "electrical",
                "confidence": 100,
                "needs_review": False,
                "ocr_text": "",
            }
        )
        added_names.append(name)

    base_reason = (
        "Auto-added for Auto Door lift" if is_auto else "Auto-added for Collapsible Gate lift"
    )

    if not is_auto:
        # Collapsible Gate: ARD (if separate) -> Controller (replacing default) -> rest of list
        if need_separate_ard:
            _append_item("ARD with Battery", "Included per 'Include ARD with Battery = Yes'")

        for item in raw_list:
            if item == section.get("controller_default"):
                if controller_name and not controller_already_present:
                    _append_item(controller_name, f"Selected controller ({controller_choice})")
                continue

            present, replacement = _is_equivalent_present(item, added_names)
            if present:
                continue
            if replacement:
                _append_item(
                    replacement,
                    f"{base_reason} (Fan already in uploaded list, added Car LED Light only)",
                )
            else:
                _append_item(item, base_reason)
    else:
        # Auto Door: items before COP/LOP, then ARD (if separate) & Controller just before COP H/S AD & LOP H/S
        inserted_controller = False
        for item in raw_list:
            if item in ("COP H/S AD", "LOP H/S") and not inserted_controller:
                inserted_controller = True
                if need_separate_ard:
                    _append_item("ARD with Battery", "Included per 'Include ARD with Battery = Yes'")
                if controller_name and not controller_already_present:
                    _append_item(controller_name, f"Selected controller ({controller_choice})")

            present, replacement = _is_equivalent_present(item, added_names)
            if present:
                continue
            if replacement:
                _append_item(
                    replacement,
                    f"{base_reason} (Fan already in uploaded list, added Car LED Light only)",
                )
            else:
                _append_item(item, base_reason)

        if not inserted_controller:
            if need_separate_ard:
                _append_item("ARD with Battery", "Included per 'Include ARD with Battery = Yes'")
            if controller_name and not controller_already_present:
                _append_item(controller_name, f"Selected controller ({controller_choice})")

    return result

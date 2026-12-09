"""Fuzzy matching, spec preservation, sub-item grouping, and user overrides."""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz

from database import get_all_corrections, get_custom_items, normalize_key
from knowledge import (
    load_electrical_rules,
    load_items_master,
    load_spelling_variants,
)

CANONICAL_CABIN = (
    "{material} Cabin (Plain), 3 mm Flat Form Sheet, Ceiling, Sill, Toe Guard, Fan Grill"
)
CANONICAL_BRACKET_SET = (
    "Bracket Set: Limit Brackets, Reed Brackets, R.C.R. Coil Fixing 50x50x5 600 mm, "
    "R.C.R. Bracket, Striker, Cable Fixing Holder, Limit Cam 1200 mm"
)
CANONICAL_CAR_FRAME_SET = "Car Frame Set with Safety up to 1300 DBG"


def _spaceless(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _apply_spelling_fixes(text: str) -> str:
    """Fix common OCR / supplier typos without destroying valid master terms."""
    out = text
    # Replace full-width CJK parentheses from RapidOCR
    out = out.replace("（", "(").replace("）", ")")

    fixed_pairs = [
        (r"\bapproxly\b", ""),
        (r"\bapprox\b", ""),
        (r"\bimported\b", ""),
        (r"\bheavy\b", ""),
        (r"\bdoorframes\b", "Door Frames"),
        (r"\bdoorframe\b", "Door Frame"),
        (r"\bautodoor\b", "Auto Door"),
        (r"\bcardoor\b", "Car Door"),
        (r"\bfullset\b", "Full Set"),
        (r"\bbigvission\b", "Bigvision"),
        (r"\bbul\s*dog\b", "Bulldog"),
        (r"\bbuldog\b", "Bulldog"),
        (r"\bbullock\b", "Bulldog"),
        (r"\bclipset\b", "Clip Set"),
        (r"\bcealing\b", "Ceiling"),
        (r"\btow\s*guard\b", "Toe Guard"),
        (r"\bread\s*brackets\b", "Reed Brackets"),
        (r"\btrimble\b", "Timble"),
        (r"\btimbel\b", "Timble"),
        (r"\btruffs\b", "Truffs"),
        (r"\btrufts\b", "Truffs"),
        (r"\btruss\b", "Truffs"),
        (r"\bsaddless\b", "Saddle"),
        (r"\bpase?enger\b", "Passenger"),
        (r"\bbatterries\b", "Batteries"),
        (r"\bcarframe\b", "Car Frame"),
        (r"\bchutch\b", "Clutch"),
        (r"\bclhutch\b", "Clutch"),
        (r"\bd/pully\b", "Diverted Pulley"),
        (r"\bpully\b", "Pulley"),
        (r"\bdiverter\s+pulley\b", "Diverted Pulley"),
        (r"\bjhonson\b", "Jhonson"),
        (r"\bw/o\s*sill\b", " without Sill"),
        (r"w\s*/\s*o\s*sill", " without Sill"),
        (r"\bw/o\b", "without"),
        (r"\bwith\s+out\b", "without"),
        (r"\bmtr\b", "Mtr"),
        (r"\bmonitary\b", "Montinary"),
        (r"saddless", "Saddle "),
        (r"(\d+)\s*nos\b", r"\1 Nos"),
        (r"(\d+(?:\.\d+)?)\s*hp", r" \1 HP "),
        (r"(\d+)\s*mm", r" \1 mm "),
        (r"(\d+)\s*dbg\b", r" \1 DBG"),
        (r"\bupto\b", "up to"),
    ]
    for pat, rep in fixed_pairs:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)

    out = re.sub(r"\(\s*\)", "", out)
    out = re.sub(r"\s*,\s*", ", ", out)
    out = re.sub(r"\s+", " ", out).strip(" ,;-:")
    return out


def _normalize_for_match(text: str) -> str:
    s = text.lower()
    s = s.replace("–", "-").replace("—", "-")
    s = re.sub(r"[^a-z0-9+/]+", " ", s)
    return " ".join(s.split())


def _extract_specs(text: str) -> dict[str, str | None]:
    """Extract numeric specs from cleaned OCR text to preserve them after matching."""
    t = text
    rope_dim = None
    m_rope = re.search(r"\b(\d{2}\s*[xX*]\s*\d+)\b", t)
    if m_rope:
        rope_dim = re.sub(r"\s+", "", m_rope.group(1).lower())

    mm_size = None
    m_mm = re.search(r"(?<!\d)(\d+\s*\+\s*\d+)\s*(?:mm)?", t, flags=re.IGNORECASE)
    if m_mm:
        mm_size = re.sub(r"\s*\+\s*", " + ", m_mm.group(1)).strip()

    door_size = None
    m_door = re.search(r"(?<!\d)(600|700|800|900|910|1000)(?=\b|O/P|T/S|C/O|Door)", t, flags=re.IGNORECASE)
    if m_door:
        door_size = m_door.group(1)

    hp = None
    m_hp = re.search(r"\b(\d+(?:\.\d+)?)\s*HP\b", t, flags=re.IGNORECASE)
    if m_hp:
        hp = f"{m_hp.group(1)} HP"

    grv = None
    m_grv = re.search(r"\(([^)]*grv[^)]*)\)", t, flags=re.IGNORECASE)
    if m_grv:
        grv = m_grv.group(1).strip()

    nos = None
    m_nos = re.search(r"\b(\d+)\s*Nos\b", t, flags=re.IGNORECASE)
    if m_nos:
        nos = f"{m_nos.group(1)} Nos"

    return {
        "rope_dim": rope_dim,
        "mm_size": mm_size,
        "door_size": door_size,
        "hp": hp,
        "grv": grv,
        "nos": nos,
    }


def _apply_preserved_specs(standard: str, ocr_clean: str) -> str:
    """Preserve specific numbers (rope dims, rail dims, door size, HP, groove, counts) from OCR."""
    specs = _extract_specs(ocr_clean)
    out = standard

    if specs["rope_dim"] and "rope" in out.lower():
        if re.search(r"\b\d+\s*x\s*\d+\b", out, flags=re.IGNORECASE):
            out = re.sub(r"\b\d+\s*x\s*\d+\b", specs["rope_dim"], out, flags=re.IGNORECASE)

    if specs["mm_size"] and "guide rail" in out.lower():
        out = re.sub(r"\d+\s*\+\s*\d+\s*mm", f"{specs['mm_size']} mm", out, flags=re.IGNORECASE)

    if specs["door_size"] and ("door" in out.lower() or "gate" in out.lower()):
        if re.search(r"\b(600|700|800|900|910|1000)\b", out):
            out = re.sub(r"\b(600|700|800|900|910|1000)\b", specs["door_size"], out, count=1)

    if "door frame" in out.lower():
        if re.search(r"\bwithout\s+sill\b", ocr_clean, flags=re.IGNORECASE):
            out = re.sub(r"\bwith\s+sill\b", "without Sill", out, flags=re.IGNORECASE)
        elif re.search(r"\bwith\s+sill\b", ocr_clean, flags=re.IGNORECASE):
            out = re.sub(r"\bwithout\s+sill\b", "with Sill", out, flags=re.IGNORECASE)

    if "motor" in out.lower() or "machine" in out.lower():
        if specs["hp"]:
            out = re.sub(r"\b\d+(?:\.\d+)?\s*HP\b", specs["hp"], out, flags=re.IGNORECASE)
        if specs["grv"]:
            if re.search(r"\([^)]*grv[^)]*\)", out, flags=re.IGNORECASE):
                out = re.sub(r"\([^)]*grv[^)]*\)", f"({specs['grv']})", out, flags=re.IGNORECASE)
            else:
                out = f"{out} ({specs['grv']})"

    if specs["nos"] and re.search(r"\b\d+\s*Nos\b", out, flags=re.IGNORECASE):
        out = re.sub(r"\b\d+\s*Nos\b", specs["nos"], out, count=1, flags=re.IGNORECASE)

    return out


def apply_material_overrides(
    item_text: str,
    door_frame_material: str,
    cabin_material: str,
) -> str:
    """Override door frame material (SS 202/SS 304/MS) and cabin material (SS 202/SS 304)."""
    low = item_text.lower()
    out = item_text

    if "cabin" in low and cabin_material:
        if re.search(r"\bSS\s*(?:202|304)\b", out, flags=re.IGNORECASE):
            out = re.sub(r"\bSS\s*(?:202|304)\b", cabin_material, out, flags=re.IGNORECASE)
        elif re.search(r"\bSS\s+Cabin\b", out, flags=re.IGNORECASE):
            out = re.sub(r"\bSS\s+Cabin\b", f"{cabin_material} Cabin", out, flags=re.IGNORECASE)

    is_door_line = (
        "door frame" in low
        or "auto door" in low
        or "auto car door" in low
    )
    if is_door_line and door_frame_material:
        if re.search(r"\b(?:SS\s*(?:202|304)|MS)\b", out, flags=re.IGNORECASE):
            out = re.sub(
                r"\b(?:SS\s*(?:202|304)|MS)\b",
                door_frame_material,
                out,
                count=1,
                flags=re.IGNORECASE,
            )
        elif re.search(r"\bSS\b", out, flags=re.IGNORECASE):
            out = re.sub(r"\bSS\b", door_frame_material, out, count=1, flags=re.IGNORECASE)

    return out


def _score_candidate(ocr_norm: str, cand_norm: str) -> float:
    """Combined similarity score handling both spaced tokens and OCR-concatenated words."""
    s1 = fuzz.token_sort_ratio(ocr_norm, cand_norm)
    s2 = fuzz.token_set_ratio(ocr_norm, cand_norm)
    s3 = fuzz.ratio(ocr_norm, cand_norm)
    spaced_score = 0.55 * s1 + 0.25 * s2 + 0.20 * s3

    # Spaceless ratio rescues RapidOCR cells where spaces were dropped (e.g. "FLATCABLE(M)49X3")
    sp_ocr = _spaceless(ocr_norm)
    sp_cand = _spaceless(cand_norm)
    spaceless_score = fuzz.ratio(sp_ocr, sp_cand) if (sp_ocr and sp_cand) else 0.0

    # Guard against short substring false positives when using spaceless score
    len_ratio = min(len(sp_ocr), len(sp_cand)) / max(len(sp_ocr), len(sp_cand), 1)
    if len_ratio < 0.72:
        spaceless_score *= len_ratio / 0.72

    return max(spaced_score, spaceless_score)


def _group_and_collapse_subitems(
    raw_items: list[str],
    cabin_material: str,
) -> list[str]:
    """
    Collapse grouped sub-items for Cabin and Bracket Set per spec:
    - Cabin + sub-items -> single canonical Cabin line
    - Bracket Set + sub-items -> single canonical Bracket Set line
    - Car Frame Set -> keep main line + separate sub-item lines
    """
    grouped: list[str] = []
    i = 0
    n = len(raw_items)

    cabin_subs = (
        "flatformsheet",
        "ceiling",
        "cealing",
        "sill",
        "toeguard",
        "towguard",
        "fangrill",
    )
    bracket_subs = (
        "limitbracket",
        "reedbracket",
        "readbracket",
        "rcr",
        "striker",
        "cablefixingholder",
        "limitcam1200",
    )

    while i < n:
        cur = raw_items[i]
        cur_sp = _spaceless(cur)

        # Check Cabin header followed by sub-items
        if "cabin" in cur_sp and "flatformsheet" not in cur_sp:
            j = i + 1
            consumed_sub = False
            while j < n and any(k in _spaceless(raw_items[j]) for k in cabin_subs):
                consumed_sub = True
                j += 1
            if consumed_sub:
                grouped.append(CANONICAL_CABIN.format(material=cabin_material or "SS 202"))
                i = j
                continue

        # Check Bracket Set header followed by sub-items
        if cur_sp.startswith("bracketset"):
            j = i + 1
            consumed_sub = False
            while j < n and any(k in _spaceless(raw_items[j]) for k in bracket_subs):
                consumed_sub = True
                j += 1
            if consumed_sub or cur_sp == "bracketset":
                grouped.append(CANONICAL_BRACKET_SET)
                i = j
                continue

        grouped.append(cur)
        i += 1

    return grouped


def _build_candidate_pool() -> list[str]:
    """Combine items_master.json, electrical items, and DB custom items."""
    elec = load_electrical_rules()
    pool = (
        load_items_master()
        + list(elec.get("collapsible_gate", {}).get("items", []))
        + list(elec.get("auto_door", {}).get("items", []))
        + [elec.get("auto_door", {}).get("controller_default", "HP Mount Controller with ARD & Batteries")]
        + get_custom_items()
    )
    seen: set[str] = set()
    unique: list[str] = []
    for item in pool:
        k = item.lower().strip()
        if k and k not in seen:
            seen.add(k)
            unique.append(item)
    return unique


def match_items(
    raw_lines: list[str],
    door_frame_material: str = "SS 202",
    cabin_material: str = "SS 202",
) -> list[dict[str, Any]]:
    """
    Clean, group, apply learned corrections, fuzzy match against master + variants,
    and apply user material overrides.
    """
    variants = load_spelling_variants()
    candidates = _build_candidate_pool()
    corrections = get_all_corrections()
    collapsed = _group_and_collapse_subitems(raw_lines, cabin_material)

    results: list[dict[str, Any]] = []
    for raw in collapsed:
        raw_stripped = raw.strip()
        if not raw_stripped:
            continue

        corr = corrections.get(normalize_key(raw_stripped))
        cleaned = _apply_spelling_fixes(raw_stripped)
        if not corr:
            corr = corrections.get(normalize_key(cleaned))

        if corr:
            if corr["action"] == "delete":
                continue
            final_name = apply_material_overrides(
                corr["final_text"], door_frame_material, cabin_material
            )
            results.append(
                {
                    "name": final_name,
                    "ocr_text": raw_stripped,
                    "confidence": 100.0,
                    "needs_review": False,
                    "learned": True,
                    "category": "main",
                }
            )
            continue

        if (
            cleaned == CANONICAL_CABIN.format(material=cabin_material or "SS 202")
            or cleaned == CANONICAL_BRACKET_SET
        ):
            results.append(
                {
                    "name": cleaned,
                    "ocr_text": raw_stripped,
                    "confidence": 100.0,
                    "needs_review": False,
                    "learned": False,
                    "category": "main",
                }
            )
            continue

        sp_clean = _spaceless(cleaned)

        # High-precision structural matches
        if "carframeset" in sp_clean and "safety" in sp_clean:
            if "cantilever" in sp_clean:
                results.append(
                    {
                        "name": "Cantilever Car Frame 2:1 Roping",
                        "ocr_text": raw_stripped,
                        "confidence": 96.0,
                        "needs_review": False,
                        "learned": False,
                        "category": "main",
                    }
                )
                continue
            if "channel" in sp_clean:
                results.append(
                    {
                        "name": f"{CANONICAL_CAR_FRAME_SET} (Car Counter 100 Channel)",
                        "ocr_text": raw_stripped,
                        "confidence": 96.0,
                        "needs_review": False,
                        "learned": False,
                        "category": "main",
                    }
                )
                continue
            results.append(
                {
                    "name": CANONICAL_CAR_FRAME_SET,
                    "ocr_text": raw_stripped,
                    "confidence": 98.0,
                    "needs_review": False,
                    "learned": False,
                    "category": "main",
                }
            )
            continue

        if re.match(r"^rope40x4$", sp_clean):
            results.append(
                {
                    "name": "Rope 40x4",
                    "ocr_text": raw_stripped,
                    "confidence": 96.0,
                    "needs_review": False,
                    "learned": False,
                    "category": "main",
                }
            )
            continue

        if "bulldogclip" in sp_clean and "osg" not in sp_clean:
            results.append(
                {
                    "name": "Rope Clips (Bulldog Clips)",
                    "ocr_text": raw_stripped,
                    "confidence": 96.0,
                    "needs_review": False,
                    "learned": False,
                    "category": "main",
                }
            )
            continue

        # General rapidfuzz matching against candidate pool
        ocr_norm = _normalize_for_match(cleaned)
        best_item = cleaned
        best_score = 0.0

        for cand in candidates:
            cand_norm = _normalize_for_match(cand)
            score = _score_candidate(ocr_norm, cand_norm)
            if score < 95:
                n1 = re.sub(r"\b(?:ss\s*202|ss\s*304|ms)\b", "mat", ocr_norm)
                n2 = re.sub(r"\b(?:ss\s*202|ss\s*304|ms)\b", "mat", cand_norm)
                alt_score = _score_candidate(n1, n2)
                if alt_score > score:
                    score = alt_score
            if score > best_score:
                best_score = score
                best_item = cand

        # Check spelling_variants phrase aliases
        for wrong_phrase, reps in variants.items():
            if not reps:
                continue
            s_var = _score_candidate(ocr_norm, _normalize_for_match(wrong_phrase))
            if s_var >= 88 and s_var > best_score:
                for rep in reps:
                    rep_norm = _normalize_for_match(rep)
                    for cand in candidates:
                        if _score_candidate(rep_norm, _normalize_for_match(cand)) >= 88:
                            best_score = max(best_score, s_var)
                            best_item = cand
                            break

        if best_score >= 90:
            final_text = _apply_preserved_specs(best_item, cleaned)
            final_text = apply_material_overrides(final_text, door_frame_material, cabin_material)
            results.append(
                {
                    "name": final_text,
                    "ocr_text": raw_stripped,
                    "confidence": round(best_score, 1),
                    "needs_review": False,
                    "learned": False,
                    "category": "main",
                }
            )
        else:
            flagged_text = apply_material_overrides(cleaned, door_frame_material, cabin_material)
            results.append(
                {
                    "name": flagged_text,
                    "ocr_text": raw_stripped,
                    "confidence": round(best_score, 1),
                    "needs_review": True,
                    "learned": False,
                    "category": "main",
                }
            )

    return results

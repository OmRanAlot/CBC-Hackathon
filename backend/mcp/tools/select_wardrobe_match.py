"""MCP Tool: select_wardrobe_match — Claude's final decision on which wardrobe items to wear.

Supports 1–3 outfit proposals, each with per-outfit rationale. Legacy single-slot
arguments are still accepted for older callers.
"""

import json
import sys
import time
from typing import Any, Optional


def _log_decision(
    *,
    reference_ids: list[str],
    outfits: list[dict[str, Any]],
    summary: str,
) -> None:
    """Emit a structured decision event to stderr."""
    event = {
        "event": "decision",
        "service": "stylist.ref_match",
        "timestamp": int(time.time()),
        "reference_ids": reference_ids,
        "outfit_count": len(outfits),
        "summary": summary[:400],
    }
    print(f"[stylist.ref_match] {json.dumps(event)}", file=sys.stderr, flush=True)


def _validate_slots(
    outfit: dict[str, Any],
    allowed_ids: Optional[list[str]],
    invalid: list[str],
    prefix: str,
) -> None:
    if allowed_ids is None:
        return
    allowed_set = set(allowed_ids)
    for slot in ("top", "bottom", "shoes", "outerwear"):
        item_id = (outfit.get(slot) or "").strip()
        if item_id and item_id not in allowed_set:
            invalid.append(f"{prefix}{slot}={item_id!r}")


def select_wardrobe_match(
    outfits: Optional[list[dict[str, Any]]] = None,
    summary: str = "",
    top: str = "",
    bottom: str = "",
    shoes: str = "",
    outerwear: str = "",
    reasoning: str = "",
    reference_ids: Optional[list[str]] = None,
    allowed_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Finalize wardrobe selection from reference images.

    Preferred: pass ``outfits`` (1–3 entries), each with
    label, top, bottom, shoes, outerwear, why.

    Legacy: pass top/bottom/shoes/outerwear + reasoning (mapped to one outfit).
    """
    ref_ids = reference_ids or []
    invalid: list[str] = []

    normalized: list[dict[str, Any]] = []
    if outfits:
        for i, raw in enumerate(outfits):
            if not isinstance(raw, dict):
                continue
            label = str(raw.get("label") or f"Look {i + 1}").strip()
            entry = {
                "label": label,
                "top": str(raw.get("top") or "").strip(),
                "bottom": str(raw.get("bottom") or "").strip(),
                "shoes": str(raw.get("shoes") or "").strip(),
                "outerwear": str(raw.get("outerwear") or "").strip(),
                "why": str(raw.get("why") or raw.get("rationale") or "").strip(),
            }
            _validate_slots(entry, allowed_ids, invalid, prefix=f"outfit{i}:")
            normalized.append(entry)
    else:
        entry = {
            "label": "Suggested look",
            "top": str(top or "").strip(),
            "bottom": str(bottom or "").strip(),
            "shoes": str(shoes or "").strip(),
            "outerwear": str(outerwear or "").strip(),
            "why": str(reasoning or "").strip(),
        }
        _validate_slots(entry, allowed_ids, invalid, prefix="")
        normalized.append(entry)

    if not normalized:
        normalized.append({
            "label": "Suggested look",
            "top": "",
            "bottom": "",
            "shoes": "",
            "outerwear": "",
            "why": "No outfit data received.",
        })

    summary_text = (summary or reasoning or "").strip()
    if not summary_text and normalized:
        summary_text = normalized[0].get("why") or ""

    _log_decision(reference_ids=ref_ids, outfits=normalized, summary=summary_text)

    return {
        "outfits": normalized,
        "reasoning": summary_text,
        "reference_ids": ref_ids,
        "invalid_ids": invalid,
    }

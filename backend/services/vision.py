"""Vision — name/type/tags for wardrobe uploads via OpenRouter (vision LLM)."""

import json
import os
import re
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
# Multimodal model — must match an ID from https://openrouter.ai (supports image input)
VISION_MODEL = "google/gemini-2.5-flash"

_ALLOWED_TYPES = frozenset({"top", "bottom", "shoes", "outerwear", "accessory"})

MAX_GARMENTS = 8  # cap for outfit mode to control cost and latency

# Map common model output to our schema
_TYPE_ALIASES: dict[str, str] = {
    "t-shirt": "top",
    "tshirt": "top",
    "tee": "top",
    "shirt": "top",
    "blouse": "top",
    "sweater": "top",
    "hoodie": "top",
    "cardigan": "top",
    "tank": "top",
    "jeans": "bottom",
    "pants": "bottom",
    "trousers": "bottom",
    "shorts": "bottom",
    "skirt": "bottom",
    "joggers": "bottom",
    "sneakers": "shoes",
    "boots": "shoes",
    "loafers": "shoes",
    "heels": "shoes",
    "sandals": "shoes",
    "jacket": "outerwear",
    "coat": "outerwear",
    "blazer": "outerwear",
    "parka": "outerwear",
    "bomber": "outerwear",
    "vest": "outerwear",
    "bag": "accessory",
    "hat": "accessory",
    "belt": "accessory",
    "scarf": "accessory",
    "glasses": "accessory",
    "watch": "accessory",
}


def _normalize_type(raw: str) -> str:
    t = (raw or "top").lower().strip()
    if t in _ALLOWED_TYPES:
        return t
    return _TYPE_ALIASES.get(t, "top")


def _parse_json_object(text: str) -> dict[str, Any]:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
    m = re.search(r"\{[\s\S]*\}", t)
    if m:
        t = m.group(0)
    return json.loads(t)


def _fallback() -> dict:
    return {
        "garments": [
            {
                "type": "top",
                "name": "Uploaded item",
                "aesthetic": ["casual"],
                "tags": ["uploaded"],
            }
        ],
        "aesthetic": "casual",
    }


def _fallback_outfit() -> dict:
    """Graceful fallback for outfit mode: one generic garment covering the full image."""
    return {
        "garments": [
            {
                "type": "top",
                "name": "Uploaded outfit",
                "aesthetic": ["casual"],
                "tags": ["uploaded"],
                "bbox": [0.0, 0.0, 1.0, 1.0],
            }
        ],
        "aesthetic": "casual",
    }


def _validate_bbox(bbox: Any) -> list[float]:
    """Clamp and validate a normalized [x_min, y_min, x_max, y_max] bbox."""
    try:
        coords = [float(v) for v in bbox[:4]]
    except (TypeError, ValueError, IndexError):
        return [0.0, 0.0, 1.0, 1.0]
    x0, y0, x1, y1 = [max(0.0, min(1.0, c)) for c in coords]
    if x1 <= x0 or y1 <= y0:
        return [0.0, 0.0, 1.0, 1.0]
    return [x0, y0, x1, y1]


async def analyze_image(image_data_url: str) -> dict:
    """Describe the clothing in the image: type, name, tags (real VLM, not random mock)."""
    key = os.getenv("OPEN_ROUTER_KEY", "")
    if not key:
        return _fallback()

    prompt = (
        "You are a fashion catalog assistant. Look ONLY at the main clothing or accessory item. "
        "Return ONLY a single JSON object (no markdown, no code fences) with this shape:\n"
        '{"type": "top" | "bottom" | "shoes" | "outerwear" | "accessory", '
        '"name": "2–5 words: color/texture + garment (e.g. Charcoal wool coat)", '
        '"tags": ["2–4 short words"], '
        '"aesthetic": ["1–2 style words e.g. minimal, streetwear"]}\n'
        "The name must describe what is actually visible in the image, not a generic mannequin label."
    )

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                OPENROUTER_URL,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": VISION_MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": image_data_url},
                                },
                            ],
                        }
                    ],
                },
            )
        if not resp.is_success:
            print(f"[vision] OpenRouter {resp.status_code}: {resp.text[:400]}")
            return _fallback()
        data = resp.json()
        content = data["choices"][0]["message"].get("content")
        if content is None:
            return _fallback()
        if isinstance(content, list):
            text = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            ) or str(content)
        else:
            text = str(content)

        obj = _parse_json_object(text)
        g = {
            "type": _normalize_type(str(obj.get("type", "top"))),
            "name": str(obj.get("name", "Clothing item")).strip() or "Clothing item",
            "aesthetic": obj.get("aesthetic", []) if isinstance(obj.get("aesthetic"), list) else ["casual"],
            "tags": obj.get("tags", []) if isinstance(obj.get("tags"), list) else [],
        }
        if not g["aesthetic"]:
            g["aesthetic"] = ["casual"]
        if not g["tags"]:
            g["tags"] = ["wardrobe"]
        # Title-case name lightly for display
        aes = g["aesthetic"]
        if isinstance(aes, list) and aes:
            aesthetic_top = str(aes[0]) if aes else "casual"
        else:
            aesthetic_top = "casual"
        return {"garments": [g], "aesthetic": aesthetic_top}
    except Exception as e:
        print(f"[vision] {e}")
        return _fallback()


async def analyze_outfit_image(image_data_url: str) -> dict:
    """Detect all visually separable garments in a full-outfit photo.

    Returns dict with:
      garments: list of {type, name, tags, aesthetic, bbox: [x0, y0, x1, y1] in 0-1 coords}
      aesthetic: str (dominant style)
    """
    key = os.getenv("OPEN_ROUTER_KEY", "")
    if not key:
        return _fallback_outfit()

    prompt = (
        f"You are a fashion catalog assistant analyzing a full-body outfit photo. "
        f"Identify the main clothing and footwear items (up to {MAX_GARMENTS}). "
        "For EACH item return a JSON entry with:\n"
        '  "type": one of top | bottom | shoes | outerwear | accessory\n'
        '  "name": 3-6 words: color/texture + garment (e.g. "Black oversized Essentials tee")\n'
        '  "tags": list of 2-4 short descriptor words\n'
        '  "aesthetic": list of 1-2 style words (e.g. ["streetwear", "relaxed"])\n'
        '  "bbox": [x_min, y_min, x_max, y_max] normalized 0.0–1.0 (left, top, right, bottom) '
        "giving the tight rectangular region that contains ONLY that single item\n\n"
        "INCLUDE only items that:\n"
        "- Are a dominant, clearly visible garment occupying a meaningful portion of the image (outer top, pants, full shoes, jacket).\n"
        "- Shoes: include only if the full shoe or at least most of it is visible.\n\n"
        "EXCLUDE (do NOT list):\n"
        "- Underlayers or inner garments that are only partially peeking out (e.g. a sliver of undershirt cuff or hem barely visible under an outer top — skip it).\n"
        "- Small or partially hidden accessories: rings, watches, earrings, necklaces, belts (unless the belt is the clear focal point and fully visible), backpacks worn on the back and not facing camera, bags that are mostly hidden.\n"
        "- Any item where less than roughly 40% of the garment area is clearly visible in the image.\n\n"
        "Other rules:\n"
        "- Do NOT overlap bboxes more than necessary; each bbox should tightly wrap its own item.\n"
        "- Return ONLY a single JSON object — no markdown, no code fences — with this exact shape:\n"
        '{"garments": [ {...}, {...} ], "aesthetic": "dominant style word"}'
    )

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                OPENROUTER_URL,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": VISION_MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": image_data_url},
                                },
                            ],
                        }
                    ],
                },
            )
        if not resp.is_success:
            print(f"[vision outfit] OpenRouter {resp.status_code}: {resp.text[:400]}")
            return _fallback_outfit()
        data = resp.json()
        content = data["choices"][0]["message"].get("content")
        if content is None:
            return _fallback_outfit()
        if isinstance(content, list):
            text = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            ) or str(content)
        else:
            text = str(content)

        obj = _parse_json_object(text)
        raw_garments = obj.get("garments", [])
        if not isinstance(raw_garments, list) or not raw_garments:
            return _fallback_outfit()

        garments: list[dict] = []
        for g in raw_garments[:MAX_GARMENTS]:
            if not isinstance(g, dict):
                continue
            item = {
                "type": _normalize_type(str(g.get("type", "top"))),
                "name": str(g.get("name", "Clothing item")).strip() or "Clothing item",
                "aesthetic": g.get("aesthetic", []) if isinstance(g.get("aesthetic"), list) else ["casual"],
                "tags": g.get("tags", []) if isinstance(g.get("tags"), list) else [],
                "bbox": _validate_bbox(g.get("bbox", [0.0, 0.0, 1.0, 1.0])),
            }
            if not item["aesthetic"]:
                item["aesthetic"] = ["casual"]
            if not item["tags"]:
                item["tags"] = ["wardrobe"]
            garments.append(item)

        if not garments:
            return _fallback_outfit()

        aesthetic_top = obj.get("aesthetic", "")
        if not isinstance(aesthetic_top, str) or not aesthetic_top:
            aes = garments[0].get("aesthetic", ["casual"])
            aesthetic_top = aes[0] if aes else "casual"

        return {"garments": garments, "aesthetic": aesthetic_top}
    except Exception as e:
        print(f"[vision outfit] {e}")
        return _fallback_outfit()

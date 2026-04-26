"""Outfit matcher — analyze reference images and match to wardrobe items."""

import json
import os
import re
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
VISION_MODEL = "google/gemini-2.0-flash-001"

AESTHETIC_KEYWORDS = {
    "minimal": ["neutral", "monochrome", "clean", "simple", "plain", "solid"],
    "streetwear": [
        "oversized",
        "graphic",
        "bold",
        "urban",
        "sneakers",
        "cargo",
        "hoodie",
    ],
    "bohemian": ["flowy", "patterned", "earthy", "floral", "boho", "organic"],
    "formal": ["tailored", "suit", "blazer", "dress", "polished", "crisp"],
    "casual": ["relaxed", "comfy", "laid-back", "easy", "weekend"],
    "athletic": ["sport", "performance", "gym", "active", "sweat"],
    "vintage": ["retro", "classic", "old-school", "70s", "80s", "90s"],
    "preppy": ["clean-cut", "button-up", "loafers", "tweed", "stripes"],
    "edgy": ["leather", "dark", "metallic", "distressed", "sharp"],
    "feminine": ["soft", "flowy", "lace", "pastel", "romantic"],
}

COLOR_FAMILIES = {
    "black": ["#000000", "#1a1a1a", "#333333", "#0a0a0a"],
    "white": ["#ffffff", "#fafafa", "#f5f5f5", "#eeeeee"],
    "gray": ["#808080", "#a9a9a9", "#d3d3d3", "#696969", "#b0b0b0"],
    "navy": ["#000080", "#1a2a4a", "#2a4d7a", "#1a1a2e"],
    "blue": ["#0000ff", "#4169e1", "#6495ed", "#87ceeb", "#1e90ff"],
    "brown": ["#8b4513", "#a0522d", "#cd853f", "#d2691e", "#7a4a2a"],
    "beige": ["#f5f5dc", "#d2b48c", "#c3b091", "#e8dcc8", "#efe3cf"],
    "olive": ["#808000", "#4a5a32", "#556b2f", "#6b8e23"],
    "green": ["#008000", "#228b22", "#2e8b57", "#32cd32"],
    "red": ["#ff0000", "#dc143c", "#b22222", "#cd5c5c"],
    "pink": ["#ffc0cb", "#ff69b4", "#db7093", "#f4c2c2"],
    "cream": ["#fffdd0", "#fffddf", "#f5f5dc", "#faf0e6"],
    "tan": ["#d2b48c", "#c19a6b", "#e0c097"],
    "charcoal": ["#36454f", "#2f3640", "#353b48"],
}


def _normalize_color(raw_color: str) -> str:
    """Normalize a color string to its family."""
    if not raw_color:
        return "unknown"
    c = raw_color.lower().strip().lstrip("#")
    for family, hexes in COLOR_FAMILIES.items():
        if c in [h.lstrip("#") for h in hexes]:
            return family
    if c in ["fff", "ffffff", "fafafa"]:
        return "white"
    if c in ["000", "000000", "1a1a1a"]:
        return "black"
    return "unknown"


def _extract_aesthetic_tags(text: str) -> list[str]:
    """Extract aesthetic tags from description text."""
    text_lower = text.lower()
    found = []
    for aesthetic, keywords in AESTHETIC_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            found.append(aesthetic)
    if not found:
        found.append("casual")
    return found[:2]


async def _analyze_reference(image_url: str, client: httpx.AsyncClient) -> dict:
    """Analyze a single reference image to extract aesthetic info."""
    key = os.getenv("OPEN_ROUTER_KEY", "")
    if not key:
        return {
            "colors": ["neutral"],
            "aesthetic": ["casual"],
            "silhouette": "relaxed",
            "description": "",
        }

    prompt = (
        "Analyze this outfit reference image. Return ONLY a single JSON object (no markdown):\n"
        '{"colors": ["main colors in 1-2 words"], '
        '"aesthetic": ["1-2 style keywords like minimal, streetwear, bohemian, formal, casual"], '
        '"silhouette": "one word: oversized, fitted, relaxed, structured, flowy", '
        '"mood": "1-2 words describing the vibe"}\n'
        "Focus on the overall look, colors, and style."
    )

    try:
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
                            {"type": "image_url", "image_url": {"url": image_url}},
                        ],
                    }
                ],
            },
        )
        if not resp.is_success:
            return {
                "colors": ["neutral"],
                "aesthetic": ["casual"],
                "silhouette": "relaxed",
                "mood": "",
            }

        data = resp.json()
        content = data["choices"][0]["message"].get("content", "")

        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )

        obj = _parse_json_object(content)
        return {
            "colors": obj.get("colors", ["neutral"]),
            "aesthetic": _extract_aesthetic_tags(
                " ".join(obj.get("aesthetic", ["casual"]))
            ),
            "silhouette": obj.get("silhouette", "relaxed"),
            "mood": obj.get("mood", ""),
        }
    except Exception as e:
        print(f"[matcher] analyze error: {e}")
        return {
            "colors": ["neutral"],
            "aesthetic": ["casual"],
            "silhouette": "relaxed",
            "mood": "",
        }


def _parse_json_object(text: str) -> dict:
    """Parse JSON from text, handling markdown/code fences."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
    m = re.search(r"\{[\s\S]*\}", t)
    if m:
        t = m.group(0)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return {}


def _score_item(item: dict, ref_analysis: dict) -> float:
    """Score a wardrobe item against reference analysis."""
    score = 0.0

    item_color = _normalize_color(item.get("color", ""))
    ref_colors = [c.lower() for c in ref_analysis.get("colors", [])]

    for rc in ref_colors:
        if rc in ["neutral", "black", "white", "gray"]:
            score += 0.3
        elif item_color == rc or rc in item_color or item_color in rc:
            score += 0.5
        else:
            score += 0.1

    item_aes = [a.lower() for a in item.get("aesthetic", item.get("tags", []))]
    ref_aes = [a.lower() for a in ref_analysis.get("aesthetic", [])]

    for ia in item_aes:
        for ra in ref_aes:
            if ia == ra:
                score += 0.8
            elif ia in ra or ra in ia:
                score += 0.4

    silhouette = ref_analysis.get("silhouette", "relaxed")
    if silhouette in ["oversized", "relaxed"]:
        if "loose" in " ".join(item_aes) or "relaxed" in " ".join(item_aes):
            score += 0.3
    elif silhouette in ["fitted", "structured"]:
        if "fitted" in " ".join(item_aes) or "tailored" in " ".join(item_aes):
            score += 0.3

    return score


def _build_outfit(
    top: dict | None,
    bottom: dict | None,
    shoes: dict | None,
    reasoning: str,
) -> dict:
    """Build an outfit dict from components."""
    outfit = []
    if top:
        outfit.append(
            {
                "id": top["id"],
                "type": "top",
                "name": top["name"],
                "score": top.get("score", 0),
            }
        )
    if bottom:
        outfit.append(
            {
                "id": bottom["id"],
                "type": "bottom",
                "name": bottom["name"],
                "score": bottom.get("score", 0),
            }
        )
    if shoes:
        outfit.append(
            {
                "id": shoes["id"],
                "type": "shoes",
                "name": shoes["name"],
                "score": shoes.get("score", 0),
            }
        )

    return {"items": outfit, "reasoning": reasoning}


def _are_compatible(top: dict, bottom: dict) -> bool:
    """Check if top and bottom are color/style compatible."""
    top_color = _normalize_color(top.get("color", ""))
    bottom_color = _normalize_color(bottom.get("color", ""))

    if top_color == bottom_color:
        return True

    safe_combos = [
        ("black", "white"),
        ("white", "black"),
        ("navy", "brown"),
        ("brown", "navy"),
        ("gray", "blue"),
        ("beige", "white"),
        ("cream", "brown"),
    ]
    pair = (top_color, bottom_color)
    return pair in safe_combos or pair[::-1] in safe_combos


async def match_wardrobe_to_references(
    wardrobe: list[dict],
    reference_urls: list[str],
) -> dict:
    """Match wardrobe items to reference images and return outfit suggestions.

    Args:
        wardrobe: List of garment dicts with id, name, category, color, image, aesthetic/tags
        reference_urls: List of reference image URLs

    Returns:
        dict with:
            - analysis: Combined reference aesthetic analysis
            - suggestions: List of outfit suggestions
            - matched_items: All items scored against references
    """
    if not reference_urls or not wardrobe:
        return {
            "analysis": {
                "colors": ["neutral"],
                "aesthetic": ["casual"],
                "silhouette": "relaxed",
            },
            "suggestions": [],
            "matched_items": [],
        }

    async with httpx.AsyncClient(timeout=120.0) as client:
        ref_analyses = []
        for url in reference_urls[:3]:
            analysis = await _analyze_reference(url, client)
            ref_analyses.append(analysis)

    combined_analysis = {
        "colors": list(set(c for a in ref_analyses for c in a.get("colors", []))),
        "aesthetic": list(set(a for a in ref_analyses for a in a.get("aesthetic", []))),
        "silhouette": ref_analyses[0].get("silhouette", "relaxed")
        if ref_analyses
        else "relaxed",
        "mood": " ".join([a.get("mood", "") for a in ref_analyses if a.get("mood")]),
    }

    scored_items = []
    for item in wardrobe:
        best_score = 0.0
        for analysis in ref_analyses:
            score = _score_item(item, analysis)
            if score > best_score:
                best_score = score
        scored_items.append({**item, "score": best_score})

    scored_items.sort(key=lambda x: x.get("score", 0), reverse=True)

    def _is_type(item: dict, *names: str) -> bool:
        """Match on 'type' (API/VLM field) or 'category' (frontend field), case-insensitively."""
        raw = (item.get("type") or item.get("category") or "").lower()
        return raw in names

    tops = [i for i in scored_items if _is_type(i, "top")]
    bottoms = [i for i in scored_items if _is_type(i, "bottom")]
    shoes_list = [i for i in scored_items if _is_type(i, "shoes")]
    outerwear = [i for i in scored_items if _is_type(i, "outerwear")]

    suggestions = []

    for top in tops[:3]:
        for bottom in bottoms[:3]:
            if not _are_compatible(top, bottom):
                continue

            for shoes_item in shoes_list[:2]:
                total_score = (
                    top.get("score", 0)
                    + bottom.get("score", 0)
                    + shoes_item.get("score", 0)
                )
                vibe = combined_analysis["aesthetic"][0] if combined_analysis.get("aesthetic") else "curated"
                reasoning = (
                    f"Matched to your reference: {vibe} vibe. "
                    f"Pairing {top['name']} with {bottom['name']} and {shoes_item['name']}."
                )
                suggestions.append(
                    {
                        "items": [
                            {
                                "id": top["id"],
                                "type": "top",
                                "name": top["name"],
                                "score": top.get("score", 0),
                            },
                            {
                                "id": bottom["id"],
                                "type": "bottom",
                                "name": bottom["name"],
                                "score": bottom.get("score", 0),
                            },
                            {
                                "id": shoes_item["id"],
                                "type": "shoes",
                                "name": shoes_item["name"],
                                "score": shoes_item.get("score", 0),
                            },
                        ],
                        "total_score": total_score,
                        "reasoning": reasoning,
                    }
                )

    if outerwear and suggestions:
        for s in suggestions[:2]:
            top_item = next((i for i in s["items"] if i["type"] == "top"), None)
            if top_item:
                s["items"].append(
                    {
                        "id": outerwear[0]["id"],
                        "type": "outerwear",
                        "name": outerwear[0]["name"],
                        "score": outerwear[0].get("score", 0),
                    }
                )
                s["reasoning"] = (
                    "Adding " + outerwear[0]["name"] + " on top. " + s["reasoning"]
                )
                s["total_score"] += outerwear[0].get("score", 0)

    suggestions.sort(key=lambda x: x.get("total_score", 0), reverse=True)

    return {
        "analysis": combined_analysis,
        "suggestions": suggestions[:4],
        "matched_items": scored_items[:10],
    }

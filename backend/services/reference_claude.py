"""reference_claude.py — Claude-driven reference-image → wardrobe matching.

Claude is the sole decision-maker here:
  1. We collect reference images (with notes/tags) from reference_store.
  2. We prefilter the wardrobe to ≤4 candidates per category using
     sentence-transformer embeddings (retrieval only — no final say).
  3. We send Claude a multimodal message: the reference images + garment
     thumbnails (with id|type|name captions), and ask it to call
     select_wardrobe_match with the best item IDs.
  4. Every tool call and turn is logged to stderr for demo visibility.

The HTTP route /match-claude calls match_reference_to_wardrobe().
The FastMCP server exposes the same select_wardrobe_match tool directly.
"""

import json
import os
import sys
import time
from typing import Optional

import httpx
from dotenv import load_dotenv

from mcp.tools.get_weather import get_weather, DEFAULT_LAT, DEFAULT_LON
from mcp.tools.select_wardrobe_match import select_wardrobe_match as _execute_match
from services.reference_store import reference_store
from services.wardrobe_store import load_wardrobe_manifest, wardrobe_store

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_API_KEY = os.getenv("OPEN_ROUTER_KEY", "")
CLAUDE_MODEL = "anthropic/claude-sonnet-4"

# Maximum candidates per garment category sent to Claude with images.
# Keeps the multimodal payload small while still giving Claude real choice.
_MAX_CANDIDATES_PER_TYPE = 4

SYSTEM_PROMPT = """\
You are an expert AI fashion stylist.

Your task is to look at one or more reference outfit images the user saved as inspiration,
then propose matching looks from the provided wardrobe thumbnails.

Rules you MUST follow:
1. Carefully examine every reference image for colors, silhouette, style, and mood.
2. Compare each reference look against the wardrobe candidates — thumbnails are labeled
   (id | type | name).
3. You MUST finalize by calling the select_wardrobe_match tool with 1–3 outfit objects.
4. Only use wardrobe IDs from the candidate list. Never invent IDs.
5. If no good match exists for a slot, use an empty string "" for that slot.
6. The first outfit should be your best overall match; add 1–2 alternatives when the
   wardrobe allows meaningful variation (e.g. safer vs bolder, different outer layer).
7. Each outfit's "why" must tie concrete reference details (palette, proportion, vibe)
   to the specific pieces you chose.
8. A current weather report for the user's location is included in the user message.
   Factor in temperature, precipitation, and wind when deciding which outerwear or
   layering pieces to include or exclude.
"""

TOOL_DEF = {
    "type": "function",
    "function": {
        "name": "select_wardrobe_match",
        "description": (
            "Commit 1–3 complete outfit proposals that match the reference images. "
            "You MUST call this tool — it is the only valid way to complete this task."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": (
                        "Brief overview of how you read the references vs the wardrobe "
                        "(palette, silhouette, mood)."
                    ),
                },
                "outfits": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 3,
                    "description": (
                        "Primary look first, then optional alternatives. "
                        "Each entry is a full outfit with its own rationale."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {
                                "type": "string",
                                "description": "Short label, e.g. 'Closest match' or 'Evening twist'.",
                            },
                            "top": {
                                "type": "string",
                                "description": "Wardrobe item ID for the top (empty if none).",
                            },
                            "bottom": {
                                "type": "string",
                                "description": "Wardrobe item ID for the bottom (empty if none).",
                            },
                            "shoes": {
                                "type": "string",
                                "description": "Wardrobe item ID for shoes (empty if none).",
                            },
                            "outerwear": {
                                "type": "string",
                                "description": "Wardrobe item ID for outerwear (empty if none).",
                            },
                            "why": {
                                "type": "string",
                                "description": (
                                    "Why this outfit mirrors the references — cite colors, "
                                    "layering, and silhouette."
                                ),
                            },
                        },
                        "required": ["top", "bottom", "shoes", "outerwear", "why"],
                    },
                },
            },
            "required": ["summary", "outfits"],
        },
    },
}


# ─────────────────────────────── logging helpers ───────────────────────────


def _log(event: str, **fields: object) -> None:
    record = {"event": event, "service": "reference_claude", "timestamp": int(time.time()), **fields}
    print(f"[stylist.ref_match] {json.dumps(record)}", file=sys.stderr, flush=True)


# ──────────────────────────────── prefilter ────────────────────────────────


def _prefilter_wardrobe(
    session_id: str,
    query: str,
    candidates_per_type: int = _MAX_CANDIDATES_PER_TYPE,
) -> list[dict]:
    """Return top candidates per garment type using embedding similarity.

    Falls back to the on-disk manifest when the session has no in-memory items.
    """
    items = wardrobe_store.get_items(session_id)
    if not items:
        items = load_wardrobe_manifest()

    if not items:
        return []

    # Use the store's embedding search to get the top scorers overall, then
    # cap per type so Claude sees variety across all slots.
    if session_id and wardrobe_store.get_items(session_id):
        top_k_all = wardrobe_store.search_items(session_id, query, top_k=len(items))
    else:
        # Fallback: return all items (manifest doesn't have embeddings in the store)
        top_k_all = [{k: v for k, v in i.items() if k != "embedding"} for i in items]

    per_type: dict[str, list[dict]] = {}
    for item in top_k_all:
        t = (item.get("type") or item.get("category") or "other").lower()
        bucket = per_type.setdefault(t, [])
        if len(bucket) < candidates_per_type:
            bucket.append(item)

    result = [item for bucket in per_type.values() for item in bucket]
    _log("prefilter", session_id=session_id, query=query[:120], total_items=len(items), candidates=len(result))
    return result


# ──────────────────────────────── message builder ──────────────────────────


def _format_weather_context(weather: dict) -> str:
    """Convert a get_weather response dict into a concise clothing-relevant summary."""
    if weather.get("error"):
        return f"Weather unavailable: {weather['error']}"

    lines: list[str] = []
    temp = weather.get("temperature")
    unit = weather.get("temperature_unit", "F")
    if temp is not None:
        lines.append(f"Temperature: {temp}°{unit}")

    cond = weather.get("short_forecast") or weather.get("detailed_forecast", "")[:120]
    if cond:
        lines.append(f"Conditions: {cond}")

    wind = weather.get("wind_speed") or weather.get("wind")
    if wind:
        lines.append(f"Wind: {wind}")

    precip = weather.get("precipitation_probability")
    if precip is not None:
        lines.append(f"Precipitation chance: {precip}%")

    return "\n".join(lines) if lines else "Weather data not available."


def _build_user_message(
    ref_records: list[dict],
    candidates: list[dict],
    server_base_url: str,
    weather_context: str = "",
) -> list[dict]:
    """Construct the multimodal content list for the user turn.

    Structure:
      [text intro + weather]
      [ref image 1] [ref image 2] …
      [text: wardrobe header]
      [item thumbnail 1 + caption] [item thumbnail 2 + caption] …
    """
    parts: list[dict] = []

    # Build a text summary of reference metadata (notes, aesthetic, tags)
    ref_summaries = []
    for r in ref_records:
        summary = f"Reference (id={r['id']!r})"
        if r.get("note"):
            summary += f": note='{r['note']}'"
        if r.get("aesthetic"):
            summary += f", aesthetic={r['aesthetic']}"
        if r.get("tags"):
            summary += f", tags={r['tags']}"
        ref_summaries.append(summary)

    weather_block = f"\nCURRENT WEATHER (Newark, NJ):\n{weather_context}\n" if weather_context else ""

    intro = (
        "Here are my inspiration reference images and wardrobe candidates. "
        "Please pick the items that best recreate the look from the references, "
        "taking into account today's weather conditions.\n"
        + weather_block
        + "\nREFERENCE IMAGES:\n" + "\n".join(ref_summaries)
    )
    parts.append({"type": "text", "text": intro})

    # Attach each reference image
    for r in ref_records:
        image_field = r.get("image", "")
        if not image_field:
            continue
        # image may be a relative URL like /assets/references/abc.jpg
        if image_field.startswith("data:"):
            image_url = image_field
        elif image_field.startswith("/"):
            image_url = f"{server_base_url.rstrip('/')}{image_field}"
        else:
            image_url = image_field
        parts.append({"type": "image_url", "image_url": {"url": image_url}})

    # Wardrobe section header
    allowed_ids = [c["id"] for c in candidates]
    candidate_list_text = "\n".join(
        f"  • {c['id']} | {(c.get('type') or c.get('category') or '?').lower()} | {c['name']}"
        for c in candidates
    )
    wardrobe_header = (
        f"\nWARDROBE CANDIDATES (use ONLY these IDs):\n{candidate_list_text}\n\n"
        "The garment thumbnails follow. Call select_wardrobe_match with the best-matching IDs."
    )
    parts.append({"type": "text", "text": wardrobe_header})

    # Attach each wardrobe thumbnail
    for c in candidates:
        image_field = c.get("image_url") or c.get("image", "")
        if not image_field:
            continue
        if image_field.startswith("data:"):
            item_url = image_field
        elif image_field.startswith("/"):
            item_url = f"{server_base_url.rstrip('/')}{image_field}"
        else:
            item_url = image_field
        caption = f"{c['id']} | {(c.get('type') or c.get('category') or '?').lower()} | {c['name']}"
        parts.append({"type": "text", "text": caption})
        parts.append({"type": "image_url", "image_url": {"url": item_url}})

    return parts


# ───────────────────────────────── Claude loop ─────────────────────────────


def _append_assistant_thinking(msg: dict, thinking_log: list[str]) -> None:
    """Surface Claude's natural-language turn (if any) into the UI-facing log."""
    content = msg.get("content")
    if isinstance(content, str) and content.strip():
        text = content.strip()
        cap = 360
        thinking_log.append(
            f"Claude: {text[:cap]}{'…' if len(text) > cap else ''}",
        )
    elif isinstance(content, list):
        text_parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                t = (block.get("text") or "").strip()
                if t:
                    text_parts.append(t)
        if text_parts:
            joined = " ".join(text_parts).strip()
            cap = 360
            thinking_log.append(
                f"Claude: {joined[:cap]}{'…' if len(joined) > cap else ''}",
            )


async def _call_claude(
    messages: list[dict],
    allowed_ids: list[str],
    reference_ids: list[str],
    thinking_log: list[str],
    max_loops: int = 5,
) -> dict | None:
    """Run the tool-use loop with Claude via OpenRouter.

    Logs every turn and tool call.  Returns the select_wardrobe_match result
    or None if Claude never called the tool.
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    result = None

    async with httpx.AsyncClient(timeout=120.0) as client:
        for loop_idx in range(max_loops):
            thinking_log.append(f"→ Turn {loop_idx + 1}: asking Claude to analyze references…")
            payload = {
                "model": CLAUDE_MODEL,
                "messages": messages,
                "tools": [TOOL_DEF],
                "tool_choice": "auto",
            }
            _log("turn_start", loop=loop_idx, model=CLAUDE_MODEL)

            resp = await client.post(OPENROUTER_URL, headers=headers, json=payload)
            if not resp.is_success:
                thinking_log.append(f"✗ API error {resp.status_code}")
                _log("http_error", status=resp.status_code, body=resp.text[:300])
                raise RuntimeError(f"OpenRouter {resp.status_code}: {resp.text[:200]}")

            data = resp.json()
            choice = data["choices"][0]
            msg = choice["message"]
            messages.append(msg)

            _append_assistant_thinking(msg, thinking_log)

            tool_calls = msg.get("tool_calls") or []
            _log(
                "turn_complete",
                loop=loop_idx,
                finish_reason=choice.get("finish_reason"),
                tool_calls=[tc["function"]["name"] for tc in tool_calls],
            )

            if not tool_calls:
                thinking_log.append("→ Claude returned no tool call (done or waiting).")
                break

            thinking_log.append(
                "→ Tools: "
                + ", ".join(tc["function"]["name"] for tc in tool_calls),
            )

            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                try:
                    fn_args = json.loads(tc["function"].get("arguments", "{}"))
                except json.JSONDecodeError:
                    fn_args = {}

                _log("tool_call", tool=fn_name, args_keys=list(fn_args.keys()))

                if fn_name == "select_wardrobe_match":
                    safe_keys = (
                        "outfits",
                        "summary",
                        "top",
                        "bottom",
                        "shoes",
                        "outerwear",
                        "reasoning",
                    )
                    safe_args = {k: v for k, v in fn_args.items() if k in safe_keys}
                    result = _execute_match(
                        reference_ids=reference_ids,
                        allowed_ids=allowed_ids,
                        **safe_args,
                    )
                    tool_result = json.dumps(result)
                else:
                    tool_result = json.dumps({"error": f"unknown tool {fn_name}"})

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_result,
                })

            # Stop after the commit tool has been called
            if result is not None:
                outfits = result.get("outfits") or []
                thinking_log.append(f"→ Locked in {len(outfits)} outfit option(s).")
                for i, o in enumerate(outfits):
                    label = o.get("label") or f"Option {i + 1}"
                    why = (o.get("why") or "").strip()
                    wcap = 220
                    thinking_log.append(
                        f"  · {label}: {why[:wcap]}{'…' if len(why) > wcap else ''}",
                    )
                break

    return result


# ─────────────────────────────── public entry ──────────────────────────────


async def match_reference_to_wardrobe(
    session_id: str,
    reference_ids: list[str],
    server_base_url: str = "http://localhost:8000",
) -> dict:
    """Claude-driven reference → wardrobe selection.

    Args:
        session_id: Active wardrobe session.
        reference_ids: IDs of reference images from reference_store.
        server_base_url: Used to convert /assets/... paths to absolute URLs.

    Returns:
        dict with keys: top, bottom, shoes, outerwear, reasoning, reference_ids,
        invalid_ids, and candidates (the prefiltered item list for the frontend).
    """
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPEN_ROUTER_KEY not set")

    # Load reference records
    ref_records = []
    for rid in reference_ids:
        record = reference_store.get(rid)
        if record:
            ref_records.append(record)

    if not ref_records:
        raise ValueError(f"No reference records found for ids: {reference_ids}")

    _log("match_start", session_id=session_id, reference_ids=reference_ids)

    # Build a text query from reference metadata for embedding prefilter
    query_parts: list[str] = []
    for r in ref_records:
        if r.get("note"):
            query_parts.append(r["note"])
        if r.get("aesthetic"):
            query_parts.extend(r["aesthetic"])
        if r.get("tags"):
            query_parts.extend(r["tags"])
    query = " ".join(query_parts) if query_parts else "fashion outfit"

    candidates = _prefilter_wardrobe(session_id, query)
    if not candidates:
        raise ValueError("Wardrobe is empty — upload some clothes first")

    allowed_ids = [c["id"] for c in candidates]

    # Fetch current weather for Newark, NJ and inject into context
    try:
        weather_data = get_weather(latitude=DEFAULT_LAT, longitude=DEFAULT_LON)
        weather_context = _format_weather_context(weather_data)
        _log("weather_fetched", lat=DEFAULT_LAT, lon=DEFAULT_LON, summary=weather_context[:120])
    except Exception as exc:
        weather_context = f"Weather unavailable: {exc}"
        _log("weather_error", error=str(exc))

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": _build_user_message(ref_records, candidates, server_base_url, weather_context),
        },
    ]

    thinking_log: list[str] = []
    decision = await _call_claude(messages, allowed_ids, reference_ids, thinking_log)

    if decision is None:
        _log("no_decision", session_id=session_id, reference_ids=reference_ids)
        raise RuntimeError("Claude did not call select_wardrobe_match — try again")

    outfits = decision.get("outfits") or []
    first_slots = outfits[0] if outfits else {}
    _log(
        "match_complete",
        session_id=session_id,
        outfit_count=len(outfits),
        first_label=first_slots.get("label"),
        reasoning_snippet=(decision.get("reasoning") or "")[:200],
    )

    return {
        **decision,
        "thinking_log": thinking_log,
        "candidates": [{k: v for k, v in c.items() if k != "embedding"} for c in candidates],
    }

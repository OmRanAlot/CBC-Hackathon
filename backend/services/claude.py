"""Claude service — calls Claude via OpenRouter with MCP tool support.

Uses a simulated tool-use loop: sends tools as function definitions,
parses Claude's tool_use responses, executes locally, and loops back.
"""

import os
import json
import httpx
from dotenv import load_dotenv

from mcp.tools.get_items import get_items, CLOTHING_ITEMS
from mcp.tools.get_weather import get_weather
from mcp.tools.select_outfit import select_outfit

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPEN_ROUTER_KEY", "")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "anthropic/claude-sonnet-4"

# Tool definitions in OpenAI-compatible function calling format
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_items",
            "description": "Get all available clothing items from the catalog. Returns a list of items with id, type, and name.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": (
                "Get forecast from NOAA api.weather.gov for the given coordinates (USA only). "
                "Omit both latitude and longitude to use the server's default location. "
                "Returns temperature, conditions, wind, precipitation chance, and upcoming periods."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "latitude": {
                        "type": "number",
                        "description": "Latitude in decimal degrees (WGS84), e.g. 40.7128",
                    },
                    "longitude": {
                        "type": "number",
                        "description": "Longitude in decimal degrees (WGS84), e.g. -74.0060",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "select_outfit",
            "description": (
                "Finalize an outfit selection. You MUST call this to complete any outfit request. "
                "All item IDs must come from the get_items catalog."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "top": {"type": "string", "description": "Item ID of the selected top (e.g. 'top_01')"},
                    "bottom": {"type": "string", "description": "Item ID of the selected bottom (e.g. 'bot_01')"},
                    "shoes": {"type": "string", "description": "Item ID of the selected shoes (e.g. 'shoe_01')"},
                    "reasoning": {"type": "string", "description": "Brief explanation of the selection"},
                },
                "required": ["top", "bottom", "shoes", "reasoning"],
            },
        },
    },
]

SYSTEM_PROMPT = """You are an AI stylist assistant.

RULES — follow these exactly:
1. You MUST call get_items first to see the available clothing catalog.
2. You MUST call get_weather to check forecast conditions. If the user message includes coordinates, pass them to get_weather; otherwise call it with no arguments for the default location.
3. You MUST select clothing ONLY from items returned by get_items. Never invent items.
4. You MUST consider the user's aesthetic preferences, the occasion, and the weather (temperature, precipitation, wind).
5. You MUST finalize by calling select_outfit with valid item IDs and reasoning.
6. Do NOT output free text as your final answer — always end with a select_outfit call.
"""


def _execute_tool(name: str, arguments: dict) -> str:
    """Execute a tool locally and return the JSON result."""
    if name == "get_items":
        result = get_items()
    elif name == "get_weather":
        lat = arguments.get("latitude")
        lon = arguments.get("longitude")
        try:
            lat_f = float(lat) if lat is not None else None
            lon_f = float(lon) if lon is not None else None
        except (TypeError, ValueError):
            lat_f, lon_f = None, None
        result = get_weather(latitude=lat_f, longitude=lon_f)
    elif name == "select_outfit":
        result = select_outfit(**arguments)
    else:
        result = {"error": f"Unknown tool: {name}"}
    return json.dumps(result)


async def _call_claude(messages: list[dict], max_loops: int = 6) -> dict:
    """Send messages to Claude via OpenRouter and handle tool-use loop.

    Returns the select_outfit result dict, or a fallback.
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    select_outfit_result = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        for _ in range(max_loops):
            payload = {
                "model": MODEL,
                "messages": messages,
                "tools": TOOLS,
                "tool_choice": "auto",
            }

            resp = await client.post(OPENROUTER_URL, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            # Add assistant message to conversation
            messages.append(msg)

            # Check if there are tool calls
            tool_calls = msg.get("tool_calls")
            if not tool_calls:
                # No more tool calls — Claude is done
                break

            # Process each tool call
            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                fn_args_str = tc["function"].get("arguments", "{}")
                try:
                    fn_args = json.loads(fn_args_str) if fn_args_str else {}
                except json.JSONDecodeError:
                    fn_args = {}

                result_str = _execute_tool(fn_name, fn_args)

                # If this was select_outfit, capture the result
                if fn_name == "select_outfit":
                    select_outfit_result = json.loads(result_str)

                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result_str,
                })

    return select_outfit_result


def _resolve_items(outfit_result: dict) -> list[dict]:
    """Convert item IDs from select_outfit result into full item objects."""
    items_by_id = {item["id"]: item for item in CLOTHING_ITEMS}
    resolved = []
    for slot in ["top", "bottom", "shoes"]:
        item_id = outfit_result.get(slot, "")
        item = items_by_id.get(item_id)
        if item:
            resolved.append({"id": item["id"], "type": item["type"], "name": item["name"]})
        else:
            resolved.append({"id": item_id, "type": slot, "name": f"Unknown ({item_id})"})
    return resolved


async def generate_outfit(session_data: dict, occasion: str) -> dict:
    """Generate an outfit using Claude + MCP tools.

    Args:
        session_data: Session dict with garments, aesthetic, etc.
        occasion: One of "casual", "formal", "interview", "party".

    Returns:
        dict with "outfit" (list of OutfitItem dicts) and "reasoning" (str).
    """
    aesthetic = session_data.get("aesthetic", "casual")
    garments_desc = ", ".join(
        f"{g['name']} ({g['type']})" for g in session_data.get("garments", [])
    )
    slat = session_data.get("latitude")
    slon = session_data.get("longitude")
    if slat is not None and slon is not None:
        loc_line = (
            f"User coordinates for weather: latitude {slat}, longitude {slon}. "
            "Call get_weather with these values.\n"
        )
    else:
        loc_line = (
            "No user coordinates on file. Call get_weather with no arguments for the default forecast.\n"
        )

    user_msg = (
        f"The user's current aesthetic is: {aesthetic}.\n"
        f"They currently own: {garments_desc}.\n"
        f"The occasion is: {occasion}.\n"
        f"{loc_line}\n"
        f"Please select an outfit for them from the available catalog. "
        f"First check the catalog and weather, then finalize with select_outfit."
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]

    result = await _call_claude(messages)

    if result is None:
        # Fallback if Claude didn't call select_outfit
        return {
            "outfit": [],
            "reasoning": "Could not generate outfit — Claude did not finalize selection.",
        }

    return {
        "outfit": _resolve_items(result),
        "reasoning": result.get("reasoning", ""),
    }


async def chat_refine(session_data: dict, message: str) -> dict:
    """Refine an existing outfit via chat.

    Args:
        session_data: Session dict with current outfit, aesthetic, etc.
        message: User's refinement message.

    Returns:
        dict with "outfit" and "reasoning".
    """
    aesthetic = session_data.get("aesthetic", "casual")
    current_outfit = session_data.get("outfit", [])

    current_desc = ""
    if current_outfit:
        current_desc = "Current outfit: " + ", ".join(
            f"{item['name']} ({item['type']})" for item in current_outfit
        )

    slat = session_data.get("latitude")
    slon = session_data.get("longitude")
    if slat is not None and slon is not None:
        loc_line = (
            f"User coordinates for weather: latitude {slat}, longitude {slon}. "
            "Call get_weather with these values when weather matters.\n"
        )
    else:
        loc_line = (
            "No user coordinates on file. Call get_weather with no arguments when weather matters.\n"
        )

    user_msg = (
        f"The user's aesthetic is: {aesthetic}.\n"
        f"{current_desc}\n"
        f"{loc_line}\n"
        f"The user says: \"{message}\"\n\n"
        f"Please adjust the outfit based on their feedback. "
        f"Check the catalog, then finalize with select_outfit."
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]

    result = await _call_claude(messages)

    if result is None:
        return {
            "outfit": current_outfit or [],
            "reasoning": "Could not refine outfit — Claude did not finalize selection.",
        }

    return {
        "outfit": _resolve_items(result),
        "reasoning": result.get("reasoning", ""),
    }

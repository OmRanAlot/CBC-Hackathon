"""FastMCP server — exposes styling tools for Claude to call.

Tools available:
  • get_items           — static demo catalog
  • get_weather         — current conditions
  • select_outfit       — finalize a catalog-based outfit
  • get_wardrobe_items  — list real wardrobe items from the manifest
  • select_wardrobe_match — Claude's final call after seeing reference images

Decision events are logged to stderr so MCP clients can observe Claude thinking.
"""

from typing import Optional

from fastmcp import FastMCP

from mcp.tools.get_items import get_items as _get_items
from mcp.tools.get_weather import get_weather as _get_weather
from mcp.tools.select_outfit import select_outfit as _select_outfit
from mcp.tools.select_wardrobe_match import select_wardrobe_match as _select_wardrobe_match
from services.wardrobe_store import load_wardrobe_manifest

mcp = FastMCP("AI Stylist Tools")


@mcp.tool()
def get_items() -> list[dict]:
    """Get all available clothing items from the demo catalog.
    Returns a list of items, each with id, type, and name."""
    return _get_items()


@mcp.tool()
def get_weather(latitude: Optional[float] = None, longitude: Optional[float] = None) -> dict:
    """NOAA forecast for outfit decisions (api.weather.gov; USA coordinates).

    Omit latitude and longitude to use the server default location.
    """
    return _get_weather(latitude=latitude, longitude=longitude)


@mcp.tool()
def select_outfit(top: str, bottom: str, shoes: str, reasoning: str) -> dict:
    """Finalize an outfit selection from the demo catalog.

    Args:
        top: The item ID of the selected top (e.g. 'top_01').
        bottom: The item ID of the selected bottom (e.g. 'bot_01').
        shoes: The item ID of the selected shoes (e.g. 'shoe_01').
        reasoning: A brief explanation of why these items were chosen.
    """
    return _select_outfit(top, bottom, shoes, reasoning)


@mcp.tool()
def get_wardrobe_items() -> list[dict]:
    """Get all real wardrobe items uploaded by users.

    Returns items from the wardrobe manifest with id, type, name, aesthetic, and tags.
    Use these IDs when calling select_wardrobe_match.
    """
    items = load_wardrobe_manifest()
    return [
        {
            "id": i.get("id", ""),
            "type": i.get("type", ""),
            "name": i.get("name", ""),
            "aesthetic": i.get("aesthetic", []),
            "tags": i.get("tags", []),
        }
        for i in items
    ]


@mcp.tool()
def select_wardrobe_match(
    outfits: list[dict],
    summary: str = "",
) -> dict:
    """Commit 1–3 outfit proposals that best match the reference images.

    You MUST call this tool after examining reference images and wardrobe candidates.
    Only use item IDs returned by get_wardrobe_items — never invent IDs.

    Args:
        outfits: Each entry: label, top, bottom, shoes, outerwear, why (rationale).
        summary: Short note on how references were read vs the wardrobe.
    """
    return _select_wardrobe_match(outfits=outfits, summary=summary)


if __name__ == "__main__":
    mcp.run()

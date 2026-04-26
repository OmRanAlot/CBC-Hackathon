"""MCP Tool: get_items — returns available clothing items."""
# import Path
import sys

# Static catalog of available clothing items
CLOTHING_ITEMS = [
    # Tops
    {"id": "top_01", "type": "top", "name": "White Oxford Shirt"},
    {"id": "top_02", "type": "top", "name": "Navy Crewneck Sweater"},
    {"id": "top_03", "type": "top", "name": "Black Turtleneck"},
    {"id": "top_04", "type": "top", "name": "Grey Graphic Tee"},
    {"id": "top_05", "type": "top", "name": "Olive Bomber Jacket"},
    {"id": "top_06", "type": "top", "name": "Beige Linen Shirt"},
    {"id": "top_07", "type": "top", "name": "Burgundy Polo"},
    {"id": "top_08", "type": "top", "name": "Denim Jacket"},
    # Bottoms
    {"id": "bot_01", "type": "bottom", "name": "Slim Black Chinos"},
    {"id": "bot_02", "type": "bottom", "name": "Blue Straight Jeans"},
    {"id": "bot_03", "type": "bottom", "name": "Khaki Cargo Pants"},
    {"id": "bot_04", "type": "bottom", "name": "Grey Tailored Trousers"},
    {"id": "bot_05", "type": "bottom", "name": "Navy Joggers"},
    {"id": "bot_06", "type": "bottom", "name": "Cream Wide-Leg Pants"},
    # Shoes
    {"id": "shoe_01", "type": "shoes", "name": "White Leather Sneakers"},
    {"id": "shoe_02", "type": "shoes", "name": "Black Chelsea Boots"},
    {"id": "shoe_03", "type": "shoes", "name": "Brown Suede Loafers"},
    {"id": "shoe_04", "type": "shoes", "name": "Grey Running Shoes"},
    {"id": "shoe_05", "type": "shoes", "name": "Tan Desert Boots"},
]


def get_items() -> list[dict]:
    """Return the full catalog of available clothing items."""
    return CLOTHING_ITEMS

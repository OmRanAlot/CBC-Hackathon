"""MCP Tool: select_outfit — the ONLY way to finalize an outfit."""


def select_outfit(top: str, bottom: str, shoes: str, reasoning: str) -> dict:
    """Finalize an outfit selection.

    Args:
        top: Item ID for the top (e.g. "top_01").
        bottom: Item ID for the bottom (e.g. "bot_01").
        shoes: Item ID for the shoes (e.g. "shoe_01").
        reasoning: Explanation of why these items were chosen.

    Returns:
        The finalized outfit selection.
    """
    return {
        "top": top,
        "bottom": bottom,
        "shoes": shoes,
        "reasoning": reasoning,
    }

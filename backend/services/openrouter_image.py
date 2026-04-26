"""Shared helpers for image responses from OpenRouter chat/completions (Gemini, Flux, etc.)."""

import base64
import re
import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _decode_data_url_to_bytes(url_data: str) -> bytes:
    if "," in url_data:
        _, b64 = url_data.split(",", 1)
        return base64.b64decode(b64)
    return base64.b64decode(url_data)


def extract_image_from_chat_response(data: dict) -> bytes:
    """Extract raw image bytes from an OpenRouter image model response."""
    message = data["choices"][0]["message"]

    images = message.get("images")
    if isinstance(images, list):
        for item in images:
            if not isinstance(item, dict):
                continue
            image_url = item.get("image_url")
            if isinstance(image_url, dict):
                url_data = image_url.get("url")
                if isinstance(url_data, str) and url_data:
                    return _decode_data_url_to_bytes(url_data)

    content = message.get("content")

    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "image_url":
                url_data = item["image_url"]["url"]
                return _decode_data_url_to_bytes(url_data)

    if isinstance(content, str) and "base64," in content:
        _, b64 = content.split("base64,", 1)
        b64 = b64.split()[0].strip()
        return base64.b64decode(b64)

    if isinstance(content, str):
        stripped = content.strip()
        if stripped.startswith("http"):
            r = httpx.get(stripped, timeout=60.0)
            r.raise_for_status()
            return r.content
        if match := re.search(r"data:image/[^;]+;base64,(.+)", stripped, re.DOTALL):
            return base64.b64decode(match.group(1).strip())
        try:
            return base64.b64decode(stripped)
        except Exception:
            pass

    preview = str(message)[:300]
    raise RuntimeError(
        f"Could not find image data in response. message preview: {preview}"
    )

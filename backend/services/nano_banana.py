"""Nano Banana virtual try-on service — Gemini image generation via OpenRouter."""

import base64
import mimetypes
import os
import re
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

from services.openrouter_image import OPENROUTER_URL, extract_image_from_chat_response
from services.tryon_cache import cache_get, cache_put, compute_cache_key

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPEN_ROUTER_KEY", "")
MODEL = "google/gemini-3.1-flash-image-preview"

BACKEND_DIR = Path(__file__).parents[1]
BACKEND_ASSETS_DIR = BACKEND_DIR / "assets"
BACKEND_ASSETS_DIR.mkdir(exist_ok=True)

FRONTEND_ASSETS_DIR = Path(__file__).parents[2] / "frontend" / "src" / "assets"

# Max pixel size for images sent to OpenRouter — keeps payload manageable.
_MAX_IMAGE_SIDE = 768


def _compress_to_data_url(img_bytes: bytes, source_hint: str = "") -> str:
    """Resize (if needed) and return a JPEG data URL for the given image bytes."""
    try:
        from PIL import Image

        im = Image.open(BytesIO(img_bytes))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        elif im.mode == "RGBA":
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[3])
            im = bg

        w, h = im.size
        if max(w, h) > _MAX_IMAGE_SIDE:
            im.thumbnail((_MAX_IMAGE_SIDE, _MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)

        buf = BytesIO()
        im.save(buf, format="JPEG", quality=85, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode()
        return f"data:image/jpeg;base64,{b64}"
    except Exception as exc:
        print(f"[nano_banana] compress error ({source_hint}): {exc}")
        # Fall back: encode raw bytes as-is
        b64 = base64.b64encode(img_bytes).decode()
        # Guess mime from hint extension or default to jpeg
        mime = "image/jpeg"
        for ext in (".png", ".webp", ".gif"):
            if source_hint.endswith(ext):
                mime = f"image/{ext.lstrip('.')}"
        return f"data:{mime};base64,{b64}"


def _resolve_to_data_url(image: str) -> str | None:
    """Resolve any image reference to an embeddable base64 data URL.

    Handles:
    - Already-embedded ``data:image/...;base64,...`` — returned as-is (still compressed).
    - Server-relative paths like ``/assets/uploads/abc.png`` — read from local disk.
    - Localhost URLs like ``http://localhost:8000/assets/...`` — strip origin, read locally.
    - Public HTTPS URLs — fetched server-side with httpx (for external refs like Pinterest).
    - Empty/None — returns None.
    """
    if not image:
        return None

    # --- already a data URL ---
    if image.startswith("data:"):
        # Re-compress to ensure size is manageable.
        try:
            m = re.search(r"data:(image/[^;]+);base64,(.+)", image, re.DOTALL)
            if m:
                raw = base64.b64decode(m.group(2).strip())
                return _compress_to_data_url(raw, "data-url")
        except Exception:
            pass
        return image

    parsed = urlparse(image)

    # --- localhost URL: resolve the path locally ---
    if parsed.scheme in ("http", "https") and parsed.hostname in (
        "localhost",
        "127.0.0.1",
    ):
        path = parsed.path  # e.g. /assets/uploads/abc.png
        # BACKEND_ASSETS_DIR is .../backend/assets; strip the leading /assets/ prefix.
        if path.startswith("/assets/"):
            local = BACKEND_ASSETS_DIR / path[len("/assets/"):]
        elif path.startswith("/"):
            local = BACKEND_DIR / path.lstrip("/")
        else:
            local = BACKEND_ASSETS_DIR / path

        if local.exists():
            print(f"[nano_banana] resolved localhost URL → {local.name}")
            return _compress_to_data_url(local.read_bytes(), local.name)
        print(f"[nano_banana] WARNING: localhost path not found on disk: {local}")
        return None

    # --- server-relative path /assets/... ---
    if image.startswith("/"):
        if image.startswith("/assets/"):
            local = BACKEND_ASSETS_DIR / image[len("/assets/"):]
        else:
            local = BACKEND_DIR / image.lstrip("/")
        if local.exists():
            print(f"[nano_banana] resolved path → {local.name}")
            return _compress_to_data_url(local.read_bytes(), local.name)
        print(f"[nano_banana] WARNING: path not found on disk: {local}")
        return None

    # --- public HTTPS URL (e.g. Pinterest CDN) ---
    if parsed.scheme == "https":
        try:
            print(f"[nano_banana] fetching external URL: {image[:80]}")
            r = httpx.get(image, timeout=20.0, follow_redirects=True)
            r.raise_for_status()
            ext = Path(parsed.path).suffix.lower() or ".jpg"
            return _compress_to_data_url(r.content, f"external{ext}")
        except Exception as exc:
            print(f"[nano_banana] WARNING: failed to fetch external URL: {exc}")
            return None

    print(f"[nano_banana] WARNING: unrecognised image format, skipping: {image[:60]}")
    return None


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

# Used when the user uploads their photo — transforms them into a model pose
PHOTO_PROMPT = (
    "Transform this person into a professional fashion model photo. "
    "Keep their exact face, skin tone, hair, and body shape unchanged. "
    "Place them on a solid vibrant orange background with clean studio lighting. The entire background should be orange and nothing else. "
    "The result should look like a high-end fashion editorial photograph. "
    "Do NOT change their outfit or whatever they are wearing."
)


def build_outfit_prompt(
    outfit_items: list[dict],
    has_references: bool = False,
    preserve_scene: bool = True,
) -> str:
    """Build a prompt that dresses the model in the equipped items.

    Args:
        outfit_items: Equipped wardrobe items with name/category fields.
        has_references: Whether style reference images are included in the payload.
        preserve_scene: When True, keep the existing background/lighting unchanged.
    """
    item_names = [item.get("name", "unknown item") for item in outfit_items]
    items_text = ", ".join(item_names) if item_names else "the selected outfit"

    background_instruction = (
        "Do NOT change or repaint the background, floor, wall color, shadow shape, or "
        "global lighting in any way. Keep the existing scene completely unchanged — "
        "only change the person's clothing."
        if preserve_scene
        else "Place them on a solid vibrant orange background with clean studio lighting."
    )

    image_layout = (
        "Image 1 is the person to dress. "
        + (
            "The next image(s) show the desired overall style reference — match their color palette, "
            "layering, and aesthetic closely. "
            if has_references
            else ""
        )
        + "The remaining images are the individual garment pieces to reproduce exactly (color, pattern, cut)."
    )

    return (
        f"Generate a photorealistic fashion try-on image. "
        f"{image_layout} "
        f"Keep the person's exact face, skin tone, hair, and body shape completely unchanged. "
        f"Dress them in the following clothing items: {items_text}. "
        f"{background_instruction} "
        f"The result should look like a professional fashion photograph."
    )


OUTFIT_PROMPT = (
    "Generate a photorealistic fashion try-on image of this person wearing their selected outfit. "
    "Keep their exact face, skin tone, hair, and body shape unchanged. "
    "Do NOT change the background, floor, wall color, shadow shape, or global lighting. "
    "Only change the person's clothing. "
    "The result should look like a professional fashion photograph."
)


# ---------------------------------------------------------------------------
# Core generation
# ---------------------------------------------------------------------------


async def generate_tryon_image(
    image_data_url: str,
    outfit_items: list[dict] | None = None,
    outfit_mode: bool = False,
    preserve_scene: bool = True,
    reference_images: list[str] | None = None,
) -> dict:
    """Call Gemini image generation via OpenRouter.

    Args:
        image_data_url: User's photo or base model as a data URL or resolvable path.
        outfit_items: List of equipped items [{category, name, image}, ...].
        outfit_mode: Whether to use outfit-specific prompt.
        preserve_scene: Keep background/lighting from the input photo unchanged.
        reference_images: Optional list of style reference images (any resolvable format).

    Returns:
        dict with "image_url" (backend-served path) and "version" (unix timestamp).
    """
    cache_key = compute_cache_key(
        image_data_url,
        outfit_items,
        outfit_mode,
        preserve_scene,
        reference_images,
    )
    cached = cache_get(cache_key)
    if cached:
        print(f"[nano_banana] cache HIT key={cache_key[:16]}… → {cached['image_url']}")
        cache_png = BACKEND_ASSETS_DIR / "tryon_cache" / f"{cache_key}.png"
        if FRONTEND_ASSETS_DIR.exists() and cache_png.is_file():
            try:
                (FRONTEND_ASSETS_DIR / "tryon-result.jpg").write_bytes(cache_png.read_bytes())
            except OSError:
                pass
        return {"image_url": cached["image_url"], "version": cached["version"]}

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    ref_data_urls: list[str] = []
    if reference_images:
        for raw in reference_images:
            resolved = _resolve_to_data_url(raw)
            if resolved:
                ref_data_urls.append(resolved)

    if outfit_mode and outfit_items:
        # Resolve article images
        article_data_urls: list[str] = []
        for item in outfit_items:
            raw = item.get("image", "")
            if raw:
                resolved = _resolve_to_data_url(raw)
                if resolved:
                    article_data_urls.append(resolved)

        prompt = build_outfit_prompt(
            outfit_items,
            has_references=bool(ref_data_urls),
            preserve_scene=preserve_scene,
        )

        # Resolve the base model/person image
        base_resolved = _resolve_to_data_url(image_data_url) or image_data_url

        # Build content: text → person → style refs → garment articles
        content_parts: list[dict] = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": base_resolved}},
        ]
        for ref_url in ref_data_urls:
            content_parts.append({"type": "image_url", "image_url": {"url": ref_url}})
        for art_url in article_data_urls:
            content_parts.append({"type": "image_url", "image_url": {"url": art_url}})

        print(
            f"[nano_banana] outfit content_parts: "
            f"1 base + {len(ref_data_urls)} refs + {len(article_data_urls)} articles "
            f"= {len(content_parts) - 1} images total"
        )
    else:
        prompt = OUTFIT_PROMPT if outfit_mode else PHOTO_PROMPT
        base_resolved = _resolve_to_data_url(image_data_url) or image_data_url
        content_parts = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": base_resolved}},
        ]
        print(f"[nano_banana] photo/simple content_parts: 1 image")

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": content_parts,
            }
        ],
        "modalities": ["image", "text"],
    }

    print(
        f"[nano_banana] POST {OPENROUTER_URL} model={MODEL!r} "
        f"outfit_mode={outfit_mode} items={len(outfit_items) if outfit_items else 0} "
        f"refs={len(ref_data_urls)}"
    )
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(OPENROUTER_URL, headers=headers, json=payload)

        print(f"[nano_banana] response status={resp.status_code}")
        if not resp.is_success:
            print(f"[nano_banana] ERROR body: {resp.text[:500]}")
            raise RuntimeError(f"OpenRouter {resp.status_code}: {resp.text[:300]}")
        data = resp.json()

        print(f"[nano_banana] response top-level keys={list(data.keys())}")
        if "choices" in data:
            msg = data["choices"][0]["message"]
            print(
                f"[nano_banana] message keys={list(msg.keys())} "
                f"content_type={type(msg.get('content')).__name__}"
            )

    print("[nano_banana] extracting image bytes")
    img_bytes = extract_image_from_chat_response(data)

    print(f"[nano_banana] image size={len(img_bytes)} bytes")

    meta = {
        "outfit_mode": outfit_mode,
        "equipped_count": len(outfit_items) if outfit_items else 0,
        "reference_image_count": len(reference_images or []),
        "preserve_scene": preserve_scene,
        "prompt_kind": "outfit" if outfit_mode and outfit_items else ("photo" if not outfit_mode else "simple_outfit"),
    }
    result = cache_put(cache_key, img_bytes, metadata=meta)
    print(f"[nano_banana] saved to try-on cache: {result['image_url']}")

    if FRONTEND_ASSETS_DIR.exists():
        try:
            (FRONTEND_ASSETS_DIR / "tryon-result.jpg").write_bytes(img_bytes)
        except OSError:
            pass

    return {"image_url": result["image_url"], "version": result["version"]}


async def request_tryon(
    user_image: str | None,
    outfit: list[dict] | None = None,
    outfit_mode: bool = False,
    preserve_scene: bool = True,
    reference_images: list[str] | None = None,
) -> dict:
    """Request a virtual try-on image.

    Args:
        user_image: Base64 data URL (or resolvable path/URL) of the user/model photo.
        outfit: Outfit items with descriptions and images.
        outfit_mode: Whether to use outfit-specific prompt.
        preserve_scene: Preserve the existing background and lighting (default True).
        reference_images: Optional style reference images for the desired look.

    Returns:
        dict with "image_url" and "version".
    """
    if not user_image:
        return {"image_url": "", "version": 0}
    return await generate_tryon_image(
        user_image,
        outfit_items=outfit,
        outfit_mode=outfit_mode,
        preserve_scene=preserve_scene,
        reference_images=reference_images,
    )

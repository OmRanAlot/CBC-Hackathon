"""Persistent cache for Nano Banana try-on results.

Keys are SHA-256 hashes of normalized request inputs. Each entry stores the
generated image under assets/tryon_cache/ plus a small JSON metadata sidecar.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).parents[1]
BACKEND_ASSETS_DIR = BACKEND_DIR / "assets"
CACHE_DIR = BACKEND_ASSETS_DIR / "tryon_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

MODEL_NAME = "google/gemini-3.1-flash-image-preview"


def _norm_outfit_item(item: dict) -> tuple[str, str, str]:
    return (
        (item.get("category") or "").strip().lower(),
        (item.get("name") or "").strip(),
        (item.get("image") or "").strip(),
    )


def compute_cache_key(
    user_image: str,
    outfit: list[dict] | None,
    outfit_mode: bool,
    preserve_scene: bool,
    reference_images: list[str] | None,
) -> str:
    """Stable hash for an OpenRouter try-on request."""
    outfit_norm = sorted(_norm_outfit_item(o) for o in (outfit or []))
    refs_norm = sorted((r or "").strip() for r in (reference_images or []))
    payload = {
        "v": 2,
        "ui_sha256": hashlib.sha256(
            user_image.encode("utf-8", errors="surrogatepass"),
        ).hexdigest(),
        "outfit": outfit_norm,
        "outfit_mode": outfit_mode,
        "preserve_scene": preserve_scene,
        "refs": refs_norm,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def _paths(key: str) -> tuple[Path, Path]:
    return CACHE_DIR / f"{key}.png", CACHE_DIR / f"{key}.meta.json"


def cache_get(key: str) -> dict[str, Any] | None:
    """Return cached result dict {image_url, version} or None."""
    img_path, meta_path = _paths(key)
    if not img_path.is_file() or not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    rel = f"/assets/tryon_cache/{key}.png"
    return {
        "image_url": rel,
        "version": int(meta.get("version", 0)),
        "cache_hit": True,
    }


def cache_put(
    key: str,
    image_bytes: bytes,
    *,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    """Write PNG + metadata; returns {image_url, version}."""
    img_path, meta_path = _paths(key)
    img_path.write_bytes(image_bytes)
    ts = int(time.time())
    full_meta = {
        "cache_key": key,
        "created_at": ts,
        "image_url": f"/assets/tryon_cache/{key}.png",
        "model": MODEL_NAME,
        **metadata,
    }
    meta_path.write_text(json.dumps(full_meta, indent=2), encoding="utf-8")
    return {"image_url": full_meta["image_url"], "version": ts, "cache_hit": False}

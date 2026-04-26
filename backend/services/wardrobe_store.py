"""In-memory wardrobe store with optional sentence-transformer embeddings."""

import base64
import json
import math
import os
import random
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from PIL import Image

try:
    from sentence_transformers import SentenceTransformer
    _model = SentenceTransformer("all-MiniLM-L6-v2")
except Exception:
    _model = None

MAX_ITEMS_PER_SESSION = 50
_EMBEDDING_DIM = 384
# Longest side for rembg (speed + memory); keeps quality for catalog-style output
_REMBG_MAX_SIDE = 2048

ASSETS_UPLOADS_DIR = Path(__file__).parent.parent / "assets" / "uploads"
WARDROBE_ASSETS_DIR = Path(__file__).parent.parent / "assets" / "wardrobe"
MANIFEST_PATH = WARDROBE_ASSETS_DIR / "manifest.json"


def _embed(text: str) -> list[float]:
    if _model is not None:
        return _model.encode(text).tolist()
    rng = random.Random(hash(text))
    return [rng.random() for _ in range(_EMBEDDING_DIM)]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def _resize_for_rembg(data: bytes) -> bytes:
    im = Image.open(BytesIO(data))
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    w, h = im.size
    if max(w, h) <= _REMBG_MAX_SIDE:
        out = BytesIO()
        im.save(out, format="PNG")
        return out.getvalue()
    im_copy = im.copy()
    im_copy.thumbnail((_REMBG_MAX_SIDE, _REMBG_MAX_SIDE), Image.Resampling.LANCZOS)
    out = BytesIO()
    im_copy.save(out, format="PNG")
    return out.getvalue()


def _rembg_to_white(raw: bytes) -> bytes | None:
    """Core rembg → white-background PNG. Returns None on failure."""
    try:
        from rembg import remove
    except ImportError as e:
        print(f"[rembg] not installed: {e}")
        return None
    try:
        raw = _resize_for_rembg(raw)
        cut = remove(raw)
        im = Image.open(BytesIO(cut)).convert("RGBA")
        if im.size[0] < 2 or im.size[1] < 2:
            return None
        white = Image.new("RGB", im.size, (255, 255, 255))
        alpha = im.split()[3] if im.mode == "RGBA" else None
        white.paste(im, (0, 0), alpha)
        buf = BytesIO()
        white.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception as e:
        print(f"[rembg] error: {e}")
        return None


def clean_upload(image_url: str) -> bytes | None:
    """Remove background from a data-URL image. Returns white-background PNG bytes or None."""
    load_dotenv()
    try:
        raw = decode_data_url(image_url)
    except Exception as e:
        print(f"[clean_upload] decode error: {e}")
        return None
    return _rembg_to_white(raw)


def clean_upload_bytes(raw: bytes) -> bytes | None:
    """Remove background from raw image bytes. Returns white-background PNG bytes or None."""
    return _rembg_to_white(raw)


def crop_and_clean(
    image_data_url: str,
    bbox: list[float],
    padding: float = 0.03,
) -> bytes | None:
    """Crop a region from a full-image data URL and remove its background.

    Args:
        image_data_url: Base64 data URL of the full image.
        bbox: Normalized [x_min, y_min, x_max, y_max] coords in range 0–1.
        padding: Fractional padding to add around the bbox (avoids tight clipping).

    Returns:
        White-background PNG bytes, or None if anything fails.
    """
    try:
        raw = decode_data_url(image_data_url)
        im = Image.open(BytesIO(raw)).convert("RGB")
        w, h = im.size
        x0, y0, x1, y1 = bbox
        # Apply padding and clamp
        pad_x = (x1 - x0) * padding
        pad_y = (y1 - y0) * padding
        px0 = max(0, int((x0 - pad_x) * w))
        py0 = max(0, int((y0 - pad_y) * h))
        px1 = min(w, int((x1 + pad_x) * w))
        py1 = min(h, int((y1 + pad_y) * h))
        if (px1 - px0) < 4 or (py1 - py0) < 4:
            print(f"[crop_and_clean] degenerate bbox {bbox} → pixel ({px0},{py0},{px1},{py1}), skipping")
            return None
        cropped = im.crop((px0, py0, px1, py1))
        buf = BytesIO()
        cropped.save(buf, format="PNG")
        return clean_upload_bytes(buf.getvalue())
    except Exception as e:
        print(f"[crop_and_clean] error: {e}")
        return None


def decode_data_url(data_url: str) -> bytes:
    """Decode a base64 data URL or raw base64 string to bytes."""
    match = re.search(r"data:image/[^;]+;base64,(.+)", data_url, re.DOTALL)
    if match:
        return base64.b64decode(match.group(1).strip())
    return base64.b64decode(data_url.strip())


def save_cleaned_image(data: bytes) -> tuple[str, str]:
    """Write image bytes to assets/uploads/. Returns (abs_path, public_url)."""
    ASSETS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.png"
    file_path = ASSETS_UPLOADS_DIR / filename
    file_path.write_bytes(data)
    return str(file_path), f"/assets/uploads/{filename}"


def load_wardrobe_manifest() -> list[dict]:
    """Load persisted wardrobe entries (survive server restarts)."""
    if not MANIFEST_PATH.exists():
        return []
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        return data.get("items", [])
    except Exception as e:
        print(f"[wardrobe manifest] read error: {e}")
        return []


def remove_wardrobe_manifest(item_id: str) -> bool:
    """Remove an item from the on-disk manifest by id. Returns True if found and removed."""
    items = load_wardrobe_manifest()
    new_items = [i for i in items if i.get("id") != item_id]
    if len(new_items) == len(items):
        return False
    WARDROBE_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps({"items": new_items}, indent=2),
        encoding="utf-8",
    )
    return True


def append_wardrobe_manifest(items: list[dict]) -> None:
    """Append or update items on disk; strips embeddings."""
    WARDROBE_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    by_id = {i["id"]: i for i in load_wardrobe_manifest()}
    for item in items:
        clean = {k: v for k, v in item.items() if k != "embedding"}
        by_id[clean["id"]] = clean
    MANIFEST_PATH.write_text(
        json.dumps({"items": list(by_id.values())}, indent=2),
        encoding="utf-8",
    )


class WardrobeStore:
    def __init__(self) -> None:
        self.store: dict[str, list[dict]] = {}

    def add_items(
        self,
        session_id: str,
        items: list[dict],
        skip_name_dedup: bool = False,
    ) -> list[dict]:
        existing = self.store.setdefault(session_id, [])
        existing_names = {i["name"].lower() for i in existing}
        added: list[dict] = []

        for item in items:
            if not skip_name_dedup and item["name"].lower() in existing_names:
                continue
            if len(existing) + len(added) >= MAX_ITEMS_PER_SESSION:
                break
            item = dict(item)
            item.setdefault("id", uuid4().hex)
            text = f"{item['name']} {' '.join(item.get('tags', []))} {' '.join(item.get('aesthetic', []))}"
            item["embedding"] = _embed(text)
            added.append(item)
            existing_names.add(item["name"].lower())

        existing.extend(added)
        return added

    def remove_item(self, item_id: str) -> bool:
        """Remove an item by id across all sessions. Returns True if found."""
        found = False
        for session_items in self.store.values():
            before = len(session_items)
            session_items[:] = [i for i in session_items if i.get("id") != item_id]
            if len(session_items) < before:
                found = True
        return found

    def get_items(self, session_id: str) -> list[dict]:
        return self.store.get(session_id, [])

    def search_items(self, session_id: str, query: str, top_k: int = 5) -> list[dict]:
        items = self.store.get(session_id, [])
        if not items:
            return []
        query_vec = _embed(query)
        scored = sorted(
            items,
            key=lambda i: _cosine(i.get("embedding", []), query_vec),
            reverse=True,
        )
        return [{k: v for k, v in i.items() if k != "embedding"} for i in scored[:top_k]]


wardrobe_store = WardrobeStore()

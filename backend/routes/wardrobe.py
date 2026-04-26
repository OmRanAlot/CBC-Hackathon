"""Wardrobe upload, retrieval, and search routes."""

import asyncio
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from models.schemas import (
    SearchRequest,
    SearchResponse,
    UploadRequest,
    WardrobeResponse,
    WardrobeUploadResponse,
)
from services import vision
from services.wardrobe_store import (
    append_wardrobe_manifest,
    clean_upload,
    crop_and_clean,
    decode_data_url,
    load_wardrobe_manifest,
    remove_wardrobe_manifest,
    save_cleaned_image,
    wardrobe_store,
)

router = APIRouter(prefix="/wardrobe", tags=["wardrobe"])

# Mirror AI-cleaned files next to the frontend source tree for local access (Vite can serve after refresh if needed).
_FRONTEND_WARDROBE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "assets" / "wardrobe"


def _strip_embedding(item: dict) -> dict:
    return {k: v for k, v in item.items() if k != "embedding"}


def _mirror_to_frontend(out_name: str, data: bytes) -> None:
    try:
        if _FRONTEND_WARDROBE.parent.exists():
            _FRONTEND_WARDROBE.mkdir(parents=True, exist_ok=True)
            (_FRONTEND_WARDROBE / out_name).write_bytes(data)
    except OSError as e:
        print(f"[wardrobe upload] could not mirror to frontend assets: {e}")


@router.post("/upload", response_model=WardrobeUploadResponse)
async def upload_wardrobe(req: UploadRequest):
    session_id = req.session_id or uuid4().hex

    if req.mode == "outfit":
        return await _upload_outfit(req.image, session_id)

    # --- single item mode (original behaviour) ---
    analysis, cleaned_bytes = await asyncio.gather(
        vision.analyze_image(req.image),
        asyncio.to_thread(clean_upload, req.image),
    )
    if cleaned_bytes:
        _, image_url = save_cleaned_image(cleaned_bytes)
        _mirror_to_frontend(image_url.rsplit("/", 1)[-1], cleaned_bytes)
    else:
        try:
            orig_bytes = decode_data_url(req.image)
        except Exception:
            orig_bytes = req.image.encode()
        _, image_url = save_cleaned_image(orig_bytes)

    raw_items = [
        {
            "id": uuid4().hex,
            "type": g["type"],
            "name": g["name"],
            "aesthetic": g.get("aesthetic", []),
            "tags": g.get("tags", []),
            "image": "",
            "image_url": image_url,
        }
        for g in analysis["garments"]
    ]

    added = wardrobe_store.add_items(session_id, raw_items)
    if added:
        append_wardrobe_manifest(added)
    return {"session_id": session_id, "items": [_strip_embedding(i) for i in added]}


async def _upload_outfit(image_data_url: str, session_id: str) -> dict:
    """Full-outfit upload: VLM detects garments + bboxes, each gets its own crop + rembg pass."""
    print("[wardrobe outfit] starting outfit analysis")
    analysis = await vision.analyze_outfit_image(image_data_url)
    garments = analysis.get("garments", [])
    print(f"[wardrobe outfit] detected {len(garments)} garment(s)")

    # Crop and clean each garment in parallel (CPU-bound; limit concurrency to avoid OOM)
    semaphore = asyncio.Semaphore(4)

    async def _process_one(g: dict) -> dict | None:
        bbox = g.get("bbox", [0.0, 0.0, 1.0, 1.0])
        async with semaphore:
            crop_bytes = await asyncio.to_thread(crop_and_clean, image_data_url, bbox)
        if crop_bytes:
            _, img_url = save_cleaned_image(crop_bytes)
            _mirror_to_frontend(img_url.rsplit("/", 1)[-1], crop_bytes)
        else:
            # Fallback: whole-image rembg
            fallback_bytes = await asyncio.to_thread(clean_upload, image_data_url)
            if fallback_bytes:
                _, img_url = save_cleaned_image(fallback_bytes)
                _mirror_to_frontend(img_url.rsplit("/", 1)[-1], fallback_bytes)
            else:
                img_url = ""
        return {
            "id": uuid4().hex,
            "type": g["type"],
            "name": g["name"],
            "aesthetic": g.get("aesthetic", []),
            "tags": g.get("tags", []),
            "image": "",
            "image_url": img_url,
        }

    raw_items_maybe = await asyncio.gather(*[_process_one(g) for g in garments])
    raw_items = [item for item in raw_items_maybe if item is not None]

    # skip_name_dedup=True so a batch of "top + outer top" isn't silently dropped
    added = wardrobe_store.add_items(session_id, raw_items, skip_name_dedup=True)
    if added:
        append_wardrobe_manifest(added)
    return {"session_id": session_id, "items": [_strip_embedding(i) for i in added]}


@router.get("/library", response_model=WardrobeResponse)
async def get_wardrobe_library():
    """Persisted items (JSON manifest + images under /assets/uploads) for reload after refresh."""
    return {"items": load_wardrobe_manifest()}


@router.delete("/items/{item_id}", status_code=204)
async def delete_wardrobe_item(item_id: str):
    """Remove a wardrobe item by id from in-memory store and on-disk manifest."""
    wardrobe_store.remove_item(item_id)
    found = remove_wardrobe_manifest(item_id)
    if not found:
        raise HTTPException(status_code=404, detail="Item not found")


@router.get("/{session_id}", response_model=WardrobeResponse)
async def get_wardrobe(session_id: str):
    items = wardrobe_store.get_items(session_id)
    return {"items": [_strip_embedding(i) for i in items]}


@router.post("/search", response_model=SearchResponse)
async def search_wardrobe(req: SearchRequest):
    if not wardrobe_store.get_items(req.session_id):
        raise HTTPException(status_code=404, detail="Session not found or wardrobe is empty")
    results = wardrobe_store.search_items(req.session_id, req.query, req.top_k)
    return {"results": [_strip_embedding(i) for i in results]}

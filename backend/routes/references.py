"""Reference image upload, list, and delete routes."""

from uuid import uuid4

from fastapi import APIRouter

from models.schemas import ReferenceItem, UploadReferenceRequest
from services.reference_store import reference_store, save_reference_image
from services.vision import analyze_image

router = APIRouter(prefix="/references", tags=["references"])


def _save_image(image: str) -> str:
    _, url = save_reference_image(image)
    return url


@router.post("", response_model=ReferenceItem)
async def upload_reference(
    req: UploadReferenceRequest, note: str | None = None, source: str = "Upload"
):
    image_url = _save_image(req.image)
    analysis = await analyze_image(req.image)
    aesthetic = analysis.get("aesthetic", "casual")
    tags = analysis.get("tags", [])

    item = reference_store.add(
        {
            "id": uuid4().hex,
            "image": image_url,
            "source": source,
            "note": note,
            "aesthetic": aesthetic if isinstance(aesthetic, list) else [aesthetic],
            "tags": tags,
        }
    )
    return ReferenceItem(**item)


@router.get("", response_model=list[ReferenceItem])
async def list_references():
    return reference_store.get_all()


@router.delete("/{ref_id}")
async def delete_reference(ref_id: str):
    reference_store.remove(ref_id)
    return {"ok": True}

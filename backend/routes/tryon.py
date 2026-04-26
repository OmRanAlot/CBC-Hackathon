"""POST /tryon — request a virtual try-on image."""

from fastapi import APIRouter, HTTPException
from models.schemas import TryOnRequest, TryOnResponse
from services.session_store import get_session
from services.nano_banana import request_tryon

router = APIRouter()


@router.post("/tryon", response_model=TryOnResponse)
async def tryon(req: TryOnRequest):
    print(
        f"[tryon] request — mode={req.mode!r} session_id={req.session_id!r} has_image={bool(req.image)} equipped_items={len(req.equipped_items)}"
    )

    # Prefer image sent directly in request; fall back to session-stored image
    image = req.image
    outfit = req.equipped_items  # Use equipped_items from request

    if req.session_id:
        session = get_session(req.session_id)
        print(f"[tryon] session lookup — found={session is not None}")
        if session:
            image = image or session.get("image")
            print(
                f"[tryon] session data — has_image={bool(image)} outfit_items={len(outfit) if outfit else 0}"
            )

    if not image:
        print("[tryon] ERROR: no user photo available")
        raise HTTPException(
            status_code=400, detail="No user photo — upload yourself first"
        )

    print(
        f"[tryon] calling nano_banana — outfit_mode={req.mode == 'outfit'} "
        f"equipped={len(outfit)} refs={len(req.reference_images)}"
    )
    try:
        result = await request_tryon(
            user_image=image,
            outfit=outfit,
            outfit_mode=(req.mode == "outfit"),
            preserve_scene=req.preserve_scene,
            reference_images=req.reference_images or None,
        )
        print(f"[tryon] success — image_url={result.get('image_url')!r}")
    except RuntimeError as exc:
        print(f"[tryon] RuntimeError: {exc}")
        raise HTTPException(status_code=502, detail="Try-on generation failed") from exc

    return TryOnResponse(
        image_url=result["image_url"], version=result.get("version", 0)
    )

"""POST /generate-outfit — generate an outfit using Claude + MCP tools."""

from fastapi import APIRouter, HTTPException
from models.schemas import GenerateOutfitRequest, OutfitResponse, OutfitItem
from services.session_store import get_session, update_session
from services.claude import generate_outfit

router = APIRouter()

VALID_OCCASIONS = {"casual", "formal", "interview", "party"}


@router.post("/generate-outfit", response_model=OutfitResponse)
async def generate(req: GenerateOutfitRequest):
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    if req.occasion not in VALID_OCCASIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid occasion. Must be one of: {', '.join(VALID_OCCASIONS)}",
        )

    loc_patch = {}
    if req.latitude is not None:
        loc_patch["latitude"] = req.latitude
    if req.longitude is not None:
        loc_patch["longitude"] = req.longitude
    if loc_patch:
        session = update_session(req.session_id, loc_patch) or session

    result = await generate_outfit(session, req.occasion)

    # Store outfit in session
    update_session(req.session_id, {
        "outfit": result["outfit"],
        "reasoning": result["reasoning"],
    })

    return OutfitResponse(
        outfit=[OutfitItem(**item) for item in result["outfit"]],
        reasoning=result["reasoning"],
    )

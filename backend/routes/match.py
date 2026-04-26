"""POST /match — match wardrobe to reference images and return outfit suggestions."""

from fastapi import APIRouter, HTTPException
from models.schemas import MatchRequest, MatchResponse
from services.outfit_matcher import match_wardrobe_to_references

router = APIRouter()


@router.post("/match", response_model=MatchResponse)
async def match(req: MatchRequest):
    if not req.reference_urls:
        raise HTTPException(
            status_code=400, detail="At least one reference URL is required"
        )

    if not req.wardrobe:
        raise HTTPException(status_code=400, detail="Wardrobe cannot be empty")

    result = await match_wardrobe_to_references(
        wardrobe=[g.model_dump() for g in req.wardrobe],
        reference_urls=req.reference_urls,
    )

    return MatchResponse(**result)

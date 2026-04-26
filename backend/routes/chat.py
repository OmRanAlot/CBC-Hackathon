"""POST /chat — refine outfit via conversational chat."""

from fastapi import APIRouter, HTTPException
from models.schemas import ChatRequest, ChatResponse, OutfitItem
from services.session_store import get_session, update_session
from services.claude import chat_refine

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    loc_patch = {}
    if req.latitude is not None:
        loc_patch["latitude"] = req.latitude
    if req.longitude is not None:
        loc_patch["longitude"] = req.longitude
    if loc_patch:
        session = update_session(req.session_id, loc_patch) or session

    result = await chat_refine(session, req.message)

    # Update session with refined outfit
    update_session(req.session_id, {
        "outfit": result["outfit"],
        "reasoning": result["reasoning"],
    })

    return ChatResponse(
        outfit=[OutfitItem(**item) for item in result["outfit"]],
        reasoning=result["reasoning"],
    )

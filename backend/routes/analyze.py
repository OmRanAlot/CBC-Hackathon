"""POST /analyze — extract garments and aesthetic from an image."""

from fastapi import APIRouter, HTTPException
from models.schemas import AnalyzeRequest, AnalyzeResponse, Garment
from services.session_store import create_session, get_session, update_session
from services.vision import analyze_image

router = APIRouter()


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    # Create or reuse session
    if req.session_id:
        session = get_session(req.session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        session_id = req.session_id
    else:
        session_id = create_session()

    # Analyze image
    result = await analyze_image(req.image)

    # Store in session
    session_update: dict = {
        "image": req.image,
        "garments": result["garments"],
        "aesthetic": result["aesthetic"],
    }
    if req.latitude is not None:
        session_update["latitude"] = req.latitude
    if req.longitude is not None:
        session_update["longitude"] = req.longitude
    update_session(session_id, session_update)

    return AnalyzeResponse(
        session_id=session_id,
        garments=[Garment(**g) for g in result["garments"]],
        aesthetic=result["aesthetic"],
    )

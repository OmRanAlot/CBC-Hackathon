"""POST /match-claude — Claude-driven reference image → wardrobe matching.

Claude sees the reference image(s) + wardrobe thumbnails and makes the final
decision via the select_wardrobe_match tool.  Decision events are logged to
stderr (visible in MCP client / server console) for demo purposes.
"""

from fastapi import APIRouter, HTTPException, Request

from models.schemas import ClaudeMatchRequest, ClaudeMatchResponse
from services.reference_claude import match_reference_to_wardrobe

router = APIRouter()


@router.post("/match-claude", response_model=ClaudeMatchResponse)
async def match_claude(req: ClaudeMatchRequest, request: Request):
    """Ask Claude to select wardrobe items that match the provided reference images.

    - reference_ids: IDs previously returned by POST /references
    - session_id: The session whose wardrobe should be searched
    - server_base_url: Base URL used to resolve /assets/... image paths.
      Defaults to http://localhost:8000; override in production.
    """
    if not req.reference_ids:
        raise HTTPException(status_code=400, detail="At least one reference_id is required")
    if not req.session_id:
        raise HTTPException(status_code=400, detail="session_id is required")

    # Allow callers to omit server_base_url; infer from the incoming request
    base_url = req.server_base_url
    if base_url == "http://localhost:8000":
        base_url = str(request.base_url).rstrip("/")

    try:
        result = await match_reference_to_wardrobe(
            session_id=req.session_id,
            reference_ids=req.reference_ids,
            server_base_url=base_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return ClaudeMatchResponse(**result)

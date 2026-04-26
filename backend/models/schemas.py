"""Pydantic schemas for the AI Stylist API."""

from pydantic import BaseModel
from typing import Literal, Optional


# --- Core Models ---


class Garment(BaseModel):
    type: str  # e.g. "top", "bottom", "shoes"
    name: str  # e.g. "beige hoodie"


class OutfitItem(BaseModel):
    id: str
    type: str
    name: str


# --- Wardrobe Models ---


class WardrobeItem(BaseModel):
    id: str
    type: str
    name: str
    aesthetic: list[str] = []
    tags: list[str] = []
    image: str = ""
    image_url: Optional[str] = None


class ReferenceItem(BaseModel):
    id: str
    image: str
    source: str = "Upload"
    note: Optional[str] = None
    aesthetic: list[str] = []
    tags: list[str] = []


class UploadReferenceRequest(BaseModel):
    image: str


# --- Request Models ---


class AnalyzeRequest(BaseModel):
    image: str  # base64 encoded image
    session_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class GenerateOutfitRequest(BaseModel):
    session_id: str
    occasion: str  # "casual" | "formal" | "interview" | "party"
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class TryOnRequest(BaseModel):
    session_id: Optional[str] = None
    image: Optional[str] = None
    equipped_items: list[dict] = []  # [{category, name, image}, ...]
    mode: str = "photo"  # "photo" = model-on-orange, "outfit" = outfit try-on
    preserve_scene: bool = True  # Keep background/lighting unchanged in outfit mode
    reference_images: list[str] = []  # Style reference images (paths or data URLs)


class ChatRequest(BaseModel):
    session_id: str
    message: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class MatchRequest(BaseModel):
    wardrobe: list[WardrobeItem]
    reference_urls: list[str]


class ClaudeMatchRequest(BaseModel):
    session_id: str
    reference_ids: list[str]
    server_base_url: str = "http://localhost:8000"


class ClaudeOutfitOption(BaseModel):
    label: str = ""
    top: str = ""
    bottom: str = ""
    shoes: str = ""
    outerwear: str = ""
    why: str = ""


class ClaudeMatchResponse(BaseModel):
    outfits: list[ClaudeOutfitOption]
    reasoning: str
    thinking_log: list[str] = []
    reference_ids: list[str]
    invalid_ids: list[str] = []
    candidates: list[dict] = []


# --- Response Models ---


class AnalyzeResponse(BaseModel):
    session_id: str
    garments: list[Garment]
    aesthetic: str


class OutfitResponse(BaseModel):
    outfit: list[OutfitItem]
    reasoning: str


class MatchSuggestion(BaseModel):
    items: list[OutfitItem]
    total_score: float
    reasoning: str


class MatchResponse(BaseModel):
    analysis: dict
    suggestions: list[MatchSuggestion]
    matched_items: list[dict]


class TryOnResponse(BaseModel):
    image_url: str
    version: int = 0


class ChatResponse(BaseModel):
    outfit: list[OutfitItem]
    reasoning: str


class UploadRequest(BaseModel):
    image: str
    session_id: Optional[str] = None
    mode: Literal["single", "outfit"] = "single"


class WardrobeUploadResponse(BaseModel):
    session_id: str
    items: list[WardrobeItem]


class WardrobeResponse(BaseModel):
    items: list[WardrobeItem]


class SearchRequest(BaseModel):
    session_id: str
    query: str
    top_k: int = 5


class SearchResponse(BaseModel):
    results: list[WardrobeItem]

"""AI Stylist Backend — FastAPI entry point."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from routes.analyze import router as analyze_router
from routes.generate import router as generate_router
from routes.tryon import router as tryon_router
from routes.chat import router as chat_router
from routes.wardrobe import router as wardrobe_router
from routes.match import router as match_router
from routes.match_claude import router as match_claude_router
from routes.references import router as references_router

ASSETS_DIR = Path(__file__).parent / "assets"
ASSETS_DIR.mkdir(exist_ok=True)

REFS_DIR = ASSETS_DIR / "references"
REFS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AI Stylist API",
    description="Backend for AI-powered outfit styling",
    version="0.1.0",
)

# Allow all origins for hackathon dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(analyze_router)
app.include_router(generate_router)
app.include_router(tryon_router)
app.include_router(chat_router)
app.include_router(wardrobe_router)
app.include_router(match_router)
app.include_router(match_claude_router)
app.include_router(references_router)

app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
app.mount("/assets/references", StaticFiles(directory=str(REFS_DIR)), name="refs")


@app.get("/")
async def health():
    return {"status": "ok", "service": "AI Stylist API"}

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Atelier** — an AI stylist hackathon app. Users build a digital wardrobe, pin style references, and dress a virtual mannequin with AI-generated outfit recommendations.

Two independent services:
- `backend/` — Python FastAPI + Claude (via OpenRouter) with a simulated MCP tool loop
- `frontend/` — React 19 + TanStack Start/Router + Tailwind v4, built with Bun

## Commands

### Backend

```bash
cd backend
# Activate venv (Windows)
.venv\Scripts\Activate.ps1

# Run dev server (from backend/)
uvicorn main:app --reload --port 8000

# Run FastMCP server standalone
python -m mcp.server
```

Required env: `backend/.env` — must contain `OPEN_ROUTER_KEY`.

### Frontend

```bash
cd frontend

bun install        # install deps
bun run dev        # dev server (Vite)
bun run build      # production build
bun run lint       # ESLint
bun run format     # Prettier
```

## Architecture

### Backend (`backend/`)

```
main.py                  FastAPI app, CORS, router registration
routes/
  analyze.py             POST /analyze      — vision analysis of wardrobe photo
  generate.py            POST /generate-outfit — Claude outfit generation
  tryon.py               POST /tryon        — virtual try-on
  chat.py                POST /chat         — conversational outfit refinement
services/
  claude.py              Core Claude integration — OpenRouter calls + tool-use loop
  vision.py              Vision service for image analysis
  session_store.py       In-memory session store (UUID → session dict)
  nano_banana.py         NanoBanana integration
models/schemas.py        Pydantic request/response models
mcp/
  server.py              FastMCP server (standalone, exposes same tools)
  tools/
    get_items.py         Static clothing catalog (CLOTHING_ITEMS list + get_items())
    get_weather.py       Weather mock/API
    select_outfit.py     Outfit finalization tool
```

**Claude tool-use loop** (`services/claude.py`): Calls Claude via OpenRouter (`anthropic/claude-sonnet-4`) with three tools — `get_items`, `get_weather`, `select_outfit`. Loops up to 6 rounds, executing tools locally and appending results, until `select_outfit` is called or the model stops.

**Session flow**: `POST /analyze` creates a session → `POST /generate-outfit` reads session and stores result → `POST /chat` reads and updates session. Sessions are in-memory only; they reset on server restart.

The `mcp/` directory contains a FastMCP server that wraps the same tools for standalone MCP use, separate from the inline tool-use loop in `services/claude.py`.

### Frontend (`frontend/`)

```
src/
  routes/
    __root.tsx           Root layout
    index.tsx            Single-page app — all state lives here
  components/
    WardrobeCloset.tsx   Wardrobe grid with equip/remove
    Mannequin.tsx        Virtual try-on mannequin display
    ReferenceBoard.tsx   Style inspiration pinboard
    ChatPanel.tsx        AI chat for outfit refinement (mock only)
    UploadDrop.tsx       Drag-and-drop file upload
    ui/                  shadcn/ui primitives (Radix-based)
  hooks/
    use-mobile.tsx       Responsive breakpoint hook
  assets/
    item-*.jpg           Static clothing item images
    ref-*.jpg            Style reference images
    tryon-result.jpg     Sample try-on result
  lib/
    mock-data.ts         Seed wardrobe, references, types (Garment, Reference, Category)
    utils.ts             cn() and shared utils
  router.tsx             TanStack Router instance
  styles.css             Global styles and Tailwind tokens
wrangler.jsonc           Cloudflare Workers deployment config
```

**State**: All app state (wardrobe, equipped items, references, userPhoto) lives in `routes/index.tsx` as `useState`. No global store. The frontend currently uses `mock-data.ts` and does not wire to the backend API — `ChatPanel` still uses `mockChatReplies` with a fake 900 ms delay.

**UI**: shadcn/ui components (Radix-based) in `src/components/ui/`. Tailwind v4 with CSS variables for tokens. Framer Motion for animations.

**Deployment target**: Cloudflare Workers via `wrangler.jsonc` (`tanstack-start-app`, compatibility date 2025-09-24, `nodejs_compat` flag).

## Key Constraints

- The clothing catalog is a hardcoded static list in `mcp/tools/get_items.py`. Claude must only select item IDs from this list.
- Occasions accepted by `/generate-outfit`: `casual`, `formal`, `interview`, `party`.
- The frontend's `ChatPanel` currently uses hardcoded `mockChatReplies` from `mock-data.ts` and is not connected to `POST /chat`.

<!-- code-review-graph MCP tools -->
## MCP Tools: code-review-graph

**IMPORTANT: This project has a knowledge graph. ALWAYS use the
code-review-graph MCP tools BEFORE using Grep/Glob/Read to explore
the codebase.** The graph is faster, cheaper (fewer tokens), and gives
you structural context (callers, dependents, test coverage) that file
scanning cannot.

### When to use graph tools FIRST

- **Exploring code**: `semantic_search_nodes` or `query_graph` instead of Grep
- **Understanding impact**: `get_impact_radius` instead of manually tracing imports
- **Code review**: `detect_changes` + `get_review_context` instead of reading entire files
- **Finding relationships**: `query_graph` with callers_of/callees_of/imports_of/tests_for
- **Architecture questions**: `get_architecture_overview` + `list_communities`

Fall back to Grep/Glob/Read **only** when the graph doesn't cover what you need.

### Key Tools

| Tool | Use when |
|------|----------|
| `detect_changes` | Reviewing code changes — gives risk-scored analysis |
| `get_review_context` | Need source snippets for review — token-efficient |
| `get_impact_radius` | Understanding blast radius of a change |
| `get_affected_flows` | Finding which execution paths are impacted |
| `query_graph` | Tracing callers, callees, imports, tests, dependencies |
| `semantic_search_nodes` | Finding functions/classes by name or keyword |
| `get_architecture_overview` | Understanding high-level codebase structure |
| `refactor_tool` | Planning renames, finding dead code |

### Workflow

1. The graph auto-updates on file changes (via hooks).
2. Use `detect_changes` for code review.
3. Use `get_affected_flows` to understand impact.
4. Use `query_graph` pattern="tests_for" to check coverage.

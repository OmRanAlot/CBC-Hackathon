# Current Task Tracker

## Active Task
> Update this section whenever you switch focus.

**Task:** _None assigned — update me_

**Status:** `[ ] Not Started | [ ] In Progress | [ ] Blocked | [ ] Done`

**Working in:** `backend/` | `frontend/` | `both`

---

## Last Completed Work (2026-04-26)

### Wardrobe Storage Feature
Implemented a full wardrobe upload + storage pipeline:

- `backend/services/wardrobe_store.py` — new service: per-session wardrobe store, upload/list/delete garments
- `backend/services/vision.py` — updated to use Claude vision for garment analysis
- `backend/models/schemas.py` — added wardrobe schemas (`GarmentUpload`, `GarmentItem`, `WardrobeResponse`)
- `backend/routes/wardrobe.py` — new router: `POST /wardrobe/upload`, `GET /wardrobe/{session_id}`, `DELETE /wardrobe/{session_id}/{garment_id}`
- `backend/main.py` — registered wardrobe router
- `backend/requirements.txt` — updated dependencies

---

## Backlog / Next Up

- [ ] Wire frontend `UploadDrop` to `POST /wardrobe/upload` (real API, not mock)
- [ ] Wire `ChatPanel` to `POST /chat` (currently uses `mockChatReplies`)
- [ ] Connect wardrobe items from API to `WardrobeCloset` component
- [ ] Test end-to-end: upload photo → analyze → generate outfit → chat refinement

---

## Project Quick Reference

| Thing | Detail |
|-------|--------|
| Backend dev server | `cd backend && uvicorn main:app --reload --port 8000` |
| Frontend dev server | `cd frontend && bun run dev` |
| Env file | `backend/.env` → must have `OPEN_ROUTER_KEY` |
| Claude model | `anthropic/claude-sonnet-4` via OpenRouter |
| Session store | In-memory only — resets on server restart |

---

## Notes

_Add any context, blockers, or decisions here as you go._

"""In-memory session store. No database needed."""

import uuid

# Global in-memory store: session_id -> session data dict
_sessions: dict[str, dict] = {}


def create_session() -> str:
    """Create a new session and return its ID."""
    session_id = str(uuid.uuid4())
    _sessions[session_id] = {
        "image": None,
        "garments": [],
        "aesthetic": None,
        "outfit": None,
        "reasoning": None,
    }
    return session_id


def get_session(session_id: str) -> dict | None:
    """Get session data by ID. Returns None if not found."""
    return _sessions.get(session_id)


def update_session(session_id: str, data: dict) -> dict | None:
    """Update a session with new data. Returns updated session or None."""
    session = _sessions.get(session_id)
    if session is None:
        return None
    session.update(data)
    return session

"""Helpers for stable identifiers associated with a Streamlit browser session."""
import uuid


def ensure_session_id(session_state):
    """Return a UUID for this session, creating it once and reusing it on reruns."""
    if not session_state.get("session_id"):
        session_state["session_id"] = str(uuid.uuid4())
    return session_state["session_id"]

class ContextManager:
    """In-memory conversation state keyed by session ID."""
    def __init__(self):
        self._contexts = {}

    def get(self, session_id):
        if session_id not in self._contexts:
            self._contexts[session_id] = {
                "transaction": None,
                "reason": None,
                "details": None,
                "pending": "transaction",
                "last_case": None,
            }
        return self._contexts[session_id]

    def update(self, session_id, **values):
        self.get(session_id).update(values)

    def clear(self, session_id):
        self._contexts.pop(session_id, None)

class CaseGenerator:
    def __init__(self, db):
        self.db = db

    def create_case(self, transaction, reason, details=None):
        return self.db.create_dispute(
            transaction_id=transaction["transaction_id"],
            reason=reason,
            details=details or "",
        )

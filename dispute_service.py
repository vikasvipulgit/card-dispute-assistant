class DisputeService:
    def __init__(self, db):
        self.db = db

    def get_case(self, case_id):
        return self.db.get_case(case_id)

    def get_case_by_transaction(self, transaction_id):
        return self.db.get_case_by_transaction(transaction_id)

    def add_category(self, case_id, category, details=""):
        return self.db.add_dispute_category(case_id, category, details)

    def update_case_status(self, case_id, status):
        return self.db.update_case_status(case_id, status)

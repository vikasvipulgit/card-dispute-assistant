class TransactionService:
    def __init__(self, db):
        self.db = db

    def find_by_id(self, transaction_id):
        return self.db.get_transaction(transaction_id.upper())

    def find_by_merchant(self, text):
        return self.db.find_transaction_by_merchant(text)

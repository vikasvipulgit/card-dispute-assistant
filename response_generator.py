class ResponseGenerator:
    """Reusable response templates for consistent conversational wording."""
    @staticmethod
    def ask_transaction():
        return "Please share the transaction ID (for example, TXN1001) or the merchant name so I can find the transaction."

    @staticmethod
    def ask_reason():
        return (
            "What is the reason for disputing this transaction? For example:\n"
            "- I do not recognize this transaction / unauthorized\n"
            "- I was charged twice\n"
            "- I was charged the wrong amount\n"
            "- Goods or services were not received\n"
            "- I received a refund but it is not reflected"
        )

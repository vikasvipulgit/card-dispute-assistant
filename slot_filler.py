import re

class SlotFiller:
    # More specific categories must be checked before generic phrases such as
    # "not received". This prevents "refund not received" being classified as
    # "goods/services not received".
    REASONS = {
        "unauthorized": [
            "unauthorized", "not mine", "didn't make", "did not make", "fraud",
            "without my permission", "don't recognize", "do not recognize"
        ],
        "duplicate": ["duplicate", "charged twice", "twice", "double charged"],
        "wrong_amount": ["wrong amount", "incorrect amount", "amount is wrong", "overcharged"],
        "refund_not_received": [
            "refund not received", "refund hasn't arrived", "refund has not arrived",
            "not refunded", "refund", "money back not received"
        ],
        "goods_not_received": [
            "goods/services not received", "goods not received", "service not received",
            "services not received", "never received", "not delivered", "goods"
        ],
    }
    LABELS = {
        "unauthorized": "Unauthorized transaction",
        "duplicate": "Duplicate charge",
        "wrong_amount": "Wrong amount",
        "goods_not_received": "Goods/services not received",
        "refund_not_received": "Refund not received",
    }

    def extract_reason(self, text):
        value = (text or "").lower().strip()
        value = re.sub(r"[^a-z0-9]+", " ", value)
        value = re.sub(r"\\s+", " ", value).strip()

        # Explicit refund wording takes precedence over the generic
        # "not received" wording used by goods/services disputes.
        if "refund" in value or "not refunded" in value or "money back" in value:
            return "refund_not_received"

        if any(phrase in value for phrase in self.REASONS["goods_not_received"]):
            return "goods_not_received"

        for reason in ("unauthorized", "duplicate", "wrong_amount"):
            if any(phrase in value for phrase in self.REASONS[reason]):
                return reason
        return None

    def extract_details(self, text):
        value = (text or "").strip()
        return value if value else None

    def display_reason(self, reason):
        return self.LABELS.get(reason, (reason or "").replace("_", " ").title())

    def available_categories(self):
        return list(self.LABELS.items())

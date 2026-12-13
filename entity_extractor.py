import re

TRANSACTION_ID_PATTERN = re.compile(r"\bTXN\d{4,}\b", re.IGNORECASE)
AMOUNT_PATTERN = re.compile(r"(?:₹|INR|Rs\.?\s*)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)", re.IGNORECASE)

def extract_entities(text):
    transaction_match = TRANSACTION_ID_PATTERN.search(text or "")
    amount_match = AMOUNT_PATTERN.search(text or "")
    return {
        "transaction_id": transaction_match.group(0).upper() if transaction_match else None,
        "amount": float(amount_match.group(1).replace(",", "")) if amount_match else None,
    }

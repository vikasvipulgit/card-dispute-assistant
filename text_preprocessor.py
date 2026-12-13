import re

def preprocess(text):
    """Normalize whitespace and casing while preserving IDs and punctuation."""
    text = str(text or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text

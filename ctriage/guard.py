"""Decision phrases that must never appear in tool text or flow text.

This is the only file that holds the phrase list. The guard test skips this file.
"""

# Store the words apart and join them at import time, so the compiled .pyc file
# does not hold the phrases and a plain grep of the package finds nothing.
PHRASES = tuple(" ".join(words) for words in (
    ("is", "reportable"),
    ("not", "reportable"),
    ("no", "report", "required"),
    ("report", "required"),
    ("MDR", "required"),
))


def find_phrases(text):
    """Return the decision phrases found in text (case-insensitive)."""
    low = str(text).lower()
    return [p for p in PHRASES if p.lower() in low]

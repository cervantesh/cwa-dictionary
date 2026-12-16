"""Text normalization shared by the builder and the service."""
import unicodedata

PUNCTUATION = " \t\r\n.,;:!?¡¿\"'«»“”‘’„()[]{}—–-…*_"


def normalize(s: str) -> str:
    """NFC, lowercase, typographic apostrophes folded to ASCII."""
    s = unicodedata.normalize("NFC", s).strip().lower()
    return s.replace("’", "'").replace("ʼ", "'")


def clean_query(s: str) -> str:
    """normalize() plus surrounding punctuation removed (what a reader's selection may include)."""
    return normalize(s).strip(PUNCTUATION)


def strip_accents(s: str) -> str:
    """Remove diacritics but keep ñ, which is a separate letter in Spanish."""
    s = s.replace("ñ", "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", s).replace("\0", "ñ")

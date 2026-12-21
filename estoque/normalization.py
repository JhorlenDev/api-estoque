import re
import unicodedata


def normalize_product_name(value: str) -> str:
    """Return the canonical key used to detect duplicated product names."""
    decomposed = unicodedata.normalize("NFKD", value or "")
    without_accents = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    return re.sub(r"\s+", " ", without_accents).strip().casefold()

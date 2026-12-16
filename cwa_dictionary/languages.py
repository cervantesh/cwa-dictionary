"""Supported languages and the kaikki.org (wiktextract) dumps each one is built from.

Every language has up to two sources, named "<language>-<wiktionary edition>":
  * native  ("fr-fr"): the language's own Wiktionary, definitions in that language (preferred).
  * english ("fr-en"): English Wiktionary entries for that language, definitions in English. It knows many
    inflected forms the native edition lacks, so it is used to reach the dictionary form, and as a last resort.
English has a single source ("en-en").

To add a language: add an entry here, add morphology rules in morphology.py if it needs any,
add its interface strings in static/cwa-dictionary.js, and add fixtures and tests.
"""

KAIKKI = "https://kaikki.org"

LANGUAGES = {
    "en": {
        "name": "English",
        "iso": ("en", "eng"),
        "native": f"{KAIKKI}/dictionary/English/kaikki.org-dictionary-English.jsonl.gz",
        "english": None,
    },
    "es": {
        "name": "Español",
        "iso": ("es", "spa"),
        "native": f"{KAIKKI}/eswiktionary/Espa%C3%B1ol/kaikki.org-dictionary-Espa%C3%B1ol.jsonl.gz",
        "english": f"{KAIKKI}/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl.gz",
    },
    "fr": {
        "name": "Français",
        "iso": ("fr", "fra", "fre"),
        "native": f"{KAIKKI}/frwiktionary/Fran%C3%A7ais/kaikki.org-dictionary-Fran%C3%A7ais.jsonl.gz",
        "english": f"{KAIKKI}/dictionary/French/kaikki.org-dictionary-French.jsonl.gz",
    },
    "de": {
        "name": "Deutsch",
        "iso": ("de", "deu", "ger"),
        "native": f"{KAIKKI}/dewiktionary/Deutsch/kaikki.org-dictionary-Deutsch.jsonl.gz",
        "english": f"{KAIKKI}/dictionary/German/kaikki.org-dictionary-German.jsonl.gz",
    },
    "it": {
        "name": "Italiano",
        "iso": ("it", "ita"),
        "native": f"{KAIKKI}/itwiktionary/Italiano/kaikki.org-dictionary-Italiano.jsonl.gz",
        "english": f"{KAIKKI}/dictionary/Italian/kaikki.org-dictionary-Italian.jsonl.gz",
    },
    "pt": {
        "name": "Português",
        "iso": ("pt", "por"),
        "native": f"{KAIKKI}/ptwiktionary/Portugu%C3%AAs/kaikki.org-dictionary-Portugu%C3%AAs.jsonl.gz",
        "english": f"{KAIKKI}/dictionary/Portuguese/kaikki.org-dictionary-Portuguese.jsonl.gz",
    },
}


def native_source(lang: str) -> str:
    return f"{lang}-{lang}"


def english_source(lang: str) -> str | None:
    return f"{lang}-en" if LANGUAGES[lang]["english"] else None


def sources_for(lang: str) -> dict[str, str]:
    """Source id -> default download URL for a language."""
    out = {native_source(lang): LANGUAGES[lang]["native"]}
    if LANGUAGES[lang]["english"]:
        out[english_source(lang)] = LANGUAGES[lang]["english"]
    return out


def parse_source(source: str) -> str:
    """Language of a source id such as "fr-en"; raises ValueError for unknown ones."""
    lang, _, edition = source.partition("-")
    if lang not in LANGUAGES or edition not in (lang, "en") or (edition == "en" and lang != "en" and not LANGUAGES[lang]["english"]):
        raise ValueError(f"unknown source {source!r}; expected <language>-<language> or <language>-en, languages: {', '.join(LANGUAGES)}")
    return lang

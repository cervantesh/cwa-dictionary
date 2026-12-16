"""Language-specific rewrites tried when a word is not found as written.

Each function returns candidate spellings, best first. They only run after the plain lookup
(exact, accent-insensitive and inflected-form lookups) has failed, so false candidates are cheap.
"""
from .text import clean_query, strip_accents

SPANISH_CLITICS = ("selas", "selos", "sela", "selo", "nos", "les", "los", "las", "me", "te", "se", "le", "lo", "la", "os")
FRENCH_ELISIONS = ("qu'", "l'", "d'", "j'", "n'", "s'", "c'", "m'", "t'")
ITALIAN_CLITICS = ("gliele", "glielo", "gliela", "glieli", "gli", "mi", "ti", "si", "ci", "vi", "lo", "la", "li", "le", "ne")
PORTUGUESE_OLD_SPELLINGS = (("ph", "f"), ("th", "t"), ("pt", "t"), ("ct", "t"), ("mn", "n"), ("y", "i"))


def spanish_without_clitics(word: str) -> list[str]:
    """dijéronle -> dijeron, dámelo -> da, levantóse -> levantó, vámonos -> vamos (classic and modern Spanish)."""
    w = clean_query(word)
    out = []
    for _ in range(2):
        for clitic in SPANISH_CLITICS:
            if w.endswith(clitic) and len(w) - len(clitic) >= 2:
                w = w[: -len(clitic)]
                break
        else:
            break
        out += [w, strip_accents(w)]
        if w.endswith("mo"):  # vámonos -> vamos
            out.append(strip_accents(w) + "s")
    return out


def spanish_archaic(word: str) -> list[str]:
    """Old spellings: echallo -> echarlo, veníades -> veníais, teníedes -> teníeis, escribistes -> escribisteis."""
    w = clean_query(word)
    out = []
    for ending in ("llos", "llas", "llo", "lla"):  # assimilated infinitive + pronoun
        if w.endswith(ending) and len(w) > len(ending) + 2:
            out.append(w[: -len(ending)] + "rl" + ending[2:])
    if w.endswith("ades") and len(w) > 6:
        out.append(w[:-4] + "ais")
    if w.endswith("edes") and len(w) > 6:
        out.append(w[:-4] + "eis")
    if w.endswith("istes") and len(w) > 6:
        out.append(w[:-5] + "isteis")
    return out


def english_variants(word: str) -> list[str]:
    """Possessives (cousin's -> cousin) and archaic participles (group'd -> grouped)."""
    w = clean_query(word)
    out = []
    if w.endswith("'s") and len(w) > 3:
        out.append(w[:-2])
    if w.endswith("'d") and len(w) > 3:
        out += [w[:-2] + "ed", w[:-2] + "d"]
    return out


def without_elision(word: str, prefixes=None) -> list[str]:
    """Elided articles and pronouns: l'homme -> homme, qu'il -> il, dell'anno -> anno, grand'onore -> onore.

    With prefixes=None any short word before the apostrophe is removed (Italian elides many words).
    """
    w = clean_query(word)
    head, sep, tail = w.partition("'")
    if not sep or len(tail) < 2:
        return []
    if prefixes is None:
        return [tail] if len(head) <= 6 else []
    return [tail] if head + "'" in prefixes else []


def italian_variants(word: str) -> list[str]:
    """Elision (ch'erano -> erano), truncation (rimaner -> rimanere, chiamavan -> chiamavano,
    salvazion -> salvazione) and attached pronouns (stuzzicarlo -> stuzzicare, dimostratagli -> dimostrata)."""
    w = clean_query(word)
    out = without_elision(w)
    if out:
        return out
    endings = {"n": ("o", "e"), "r": ("e",), "l": ("e", "o")}  # chiamavan(o), rimaner(e), fedel(e)
    if len(w) > 4:
        out += [w + ending for ending in endings.get(w[-1], ())]
    for clitic in ITALIAN_CLITICS:
        if w.endswith(clitic) and len(w) - len(clitic) >= 4:
            stem = w[: -len(clitic)]
            out.append(stem + "e" if stem[-1:] == "r" else stem)  # infinitive lost its final -e
            break
    return out


def portuguese_variants(word: str) -> list[str]:
    """Hyphenated pronouns (disse-lhe -> disse, fazê-lo -> fazer), the old -l- form (pedil[-o] -> pedir)
    and pre-1943 spellings (difficil -> dificil, principaes -> principais, esculptor -> escultor)."""
    w = clean_query(word)
    if "-" in w:
        head, tail = w.split("-", 1)
        out = [head]
        for accented, plain in (("á", "ar"), ("ê", "er"), ("é", "er"), ("i", "ir"), ("ô", "or")):
            if head.endswith(accented) and tail in ("lo", "la", "los", "las"):
                out.append(head[: -len(accented)] + plain)
        return out
    out = []
    if w.endswith(("al", "el", "il")) and len(w) > 4:  # pedil-o, percebel-o: infinitive before a pronoun
        out.append(w[:-1] + "r")
    modern = w
    for old, new in PORTUGUESE_OLD_SPELLINGS:
        modern = modern.replace(old, new)
    modern = "".join(c for i, c in enumerate(modern) if i == 0 or c != modern[i - 1] or c in "rs")  # ff, tt, mm...
    if modern.endswith("aes"):
        modern = modern[:-3] + "ais"
    if modern != w:
        out.append(modern)
    return out


def german_compound_heads(word: str) -> list[str]:
    """The last parts of a compound, longest first: Wohnungstüre -> ...türe, Kleiderrechen -> rechen.
    Used only when the whole word is missing; the reader sees which part was defined."""
    w = clean_query(word)
    return [w[i:] for i in range(3, len(w) - 3)] if len(w) >= 8 else []


def candidates(word: str, lang: str) -> list[str]:
    if lang == "es":
        return spanish_archaic(word)
    if lang == "en":
        return english_variants(word)
    if lang == "fr":
        return without_elision(word, FRENCH_ELISIONS)
    if lang == "it":
        return italian_variants(word)
    if lang == "pt":
        return portuguese_variants(word)
    if lang == "de":
        return german_compound_heads(word)
    return []

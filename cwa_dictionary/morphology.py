"""Language-specific rewrites tried when a word is not found as written.

Each function returns candidate spellings, best first. They only run after the plain lookup
(exact, accent-insensitive and inflected-form lookups) has failed, so false candidates are cheap.
"""
from .text import clean_query, strip_accents

SPANISH_CLITICS = ("selas", "selos", "sela", "selo", "nos", "les", "los", "las", "me", "te", "se", "le", "lo", "la", "os")
FRENCH_ELISIONS = ("qu'", "l'", "d'", "j'", "n'", "s'", "c'", "m'", "t'")
ITALIAN_ELISIONS = ("dell'", "dall'", "nell'", "sull'", "all'", "coll'", "quell'", "bell'", "un'", "l'", "d'", "c'", "s'")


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


def without_elision(word: str, prefixes) -> list[str]:
    """French/Italian elided articles and pronouns: l'homme -> homme, dell'anno -> anno."""
    w = clean_query(word)
    for prefix in prefixes:
        if w.startswith(prefix) and len(w) > len(prefix) + 1:
            return [w[len(prefix):]]
    return []


def portuguese_variants(word: str) -> list[str]:
    """Hyphenated clitic pronouns: disse-lhe -> disse, fazê-lo -> fazer, dá-me -> dá."""
    w = clean_query(word)
    if "-" not in w:
        return []
    head = w.split("-", 1)[0]
    out = [head]
    for accented, plain in (("á", "ar"), ("ê", "er"), ("é", "er"), ("i", "ir"), ("ô", "or")):
        if head.endswith(accented) and w.split("-", 1)[1] in ("lo", "la", "los", "las"):
            out.append(head[: -len(accented)] + plain)
    return out


def candidates(word: str, lang: str) -> list[str]:
    if lang == "es":
        return spanish_archaic(word)
    if lang == "en":
        return english_variants(word)
    if lang == "fr":
        return without_elision(word, FRENCH_ELISIONS)
    if lang == "it":
        return without_elision(word, ITALIAN_ELISIONS)
    if lang == "pt":
        return portuguese_variants(word)
    return []

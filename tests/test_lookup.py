"""Lookup behaviour against the fixture dictionary."""
import unittest

from support import service, words
from cwa_dictionary import morphology


class Spanish(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(words(service.define("casa", "es"))[0], "casa")

    def test_inflected_form_leads_to_lemma(self):
        self.assertIn("correr", words(service.define("corrieron", "es")))

    def test_ambiguous_plural(self):
        found = words(service.define("casas", "es"))
        self.assertIn("casa", found)
        self.assertIn("casar", found)

    def test_missing_accent(self):
        self.assertIn("canción", words(service.define("cancion", "es")))

    def test_common_word_before_proper_noun(self):
        block = service.define("Hidalgo", "es")["blocks"][0]
        self.assertEqual(block["entries"][0]["w"], "hidalgo")

    def test_enclitic_pronoun(self):
        self.assertIn("decir", words(service.define("dijéronle", "es")))

    def test_two_hops(self):
        self.assertIn("vuestro", words(service.define("vuestras", "es")))

    def test_lemma_through_english_wiktionary(self):
        block = service.define("hablábamos", "es")["blocks"][0]
        self.assertEqual((block["word"], block["via"]), ("hablar", "hablábamos"))
        self.assertEqual(block["entries"][0]["source"], "es-es")  # definition stays in Spanish

    def test_archaic_spelling(self):
        block = service.define("echallo", "es")["blocks"][0]
        self.assertEqual((block["word"], block["via"]), ("echar", "echallo"))


class English(unittest.TestCase):
    def test_inflection_and_exact(self):
        self.assertIn("run", words(service.define("ran", "en")))
        self.assertEqual(words(service.define("ineffable", "en")), ["ineffable"])

    def test_possessive(self):
        block = service.define("anyone’s", "en")["blocks"][0]
        self.assertEqual((block["word"], block["via"]), ("anyone", "anyone’s"))


class OtherLanguages(unittest.TestCase):
    def test_french_elision_and_plural(self):
        self.assertEqual(words(service.define("l'homme", "fr")), ["homme"])
        self.assertEqual(words(service.define("L’hommes", "fr")), ["homme"])

    def test_french_lemma_through_english_wiktionary(self):
        block = service.define("allions", "fr")["blocks"][0]
        self.assertEqual((block["word"], block["entries"][0]["source"]), ("aller", "fr-fr"))

    def test_italian_elision(self):
        self.assertEqual(words(service.define("dell'anno", "it")), ["anno"])

    def test_portuguese_hyphenated_pronouns(self):
        self.assertIn("dizer", words(service.define("disse-lhe", "pt")))
        self.assertEqual(words(service.define("fazê-lo", "pt")), ["fazer"])

    def test_german_capitalized_noun_and_umlaut_plural(self):
        self.assertEqual(words(service.define("Häuser", "de")), ["Haus"])

    def test_german_compound_prefers_the_noun(self):
        block = service.define("Notenpult", "de")["blocks"][0]
        self.assertEqual((block["word"], block["via"]), ("Pult", "Notenpult"))

    def test_italian_truncation_and_clitics(self):
        self.assertEqual(words(service.define("rimaner", "it")), ["rimanere"])
        self.assertEqual(words(service.define("stuzzicarlo", "it")), ["stuzzicare"])
        self.assertEqual(words(service.define("ch'anno", "it")), ["anno"])

    def test_portuguese_old_spelling_and_pronoun_form(self):
        self.assertEqual(words(service.define("difficil", "pt")), ["difícil"])
        self.assertEqual(words(service.define("pedil", "pt")), ["pedir"])


class Fallbacks(unittest.TestCase):
    def test_other_installed_language(self):
        result = service.define("anyone", "es")
        self.assertEqual((result.get("notice"), result["lang"]), ("other_language", "en"))

    def test_other_languages_skip_their_rewrites(self):
        # "Kuchenpult" would match German "Pult" through compound splitting, but not from a Spanish book
        self.assertEqual(service.define("kuchenpult", "es")["blocks"], [])
        self.assertEqual(words(service.define("Kuchenpult", "de")), ["Pult"])

    def test_not_found(self):
        self.assertEqual(service.define("xyzzy", "es")["blocks"], [])

    def test_punctuation_only(self):
        self.assertEqual(service.define("¡¿...?!", "es")["blocks"], [])

    def test_installed_languages(self):
        self.assertEqual(service.installed_languages(), ["en", "es", "fr", "de", "it", "pt"])


class Morphology(unittest.TestCase):
    def test_spanish_clitics(self):
        self.assertIn("vamos", morphology.spanish_without_clitics("vámonos"))
        self.assertIn("da", morphology.spanish_without_clitics("dase"))
        self.assertEqual(morphology.spanish_without_clitics("sol"), [])

    def test_spanish_archaic(self):
        archaic = morphology.spanish_archaic
        self.assertEqual(archaic("echallo"), ["echarlo"])
        self.assertEqual(archaic("representallas"), ["representarlas"])
        self.assertEqual(archaic("veníades"), ["veníais"])
        self.assertEqual(archaic("teníedes"), ["teníeis"])
        self.assertEqual(archaic("escribistes"), ["escribisteis"])
        self.assertEqual(archaic("casa"), [])

    def test_english(self):
        self.assertEqual(morphology.english_variants("group'd"), ["grouped", "groupd"])
        self.assertEqual(morphology.english_variants("cat"), [])

    def test_elision_and_portuguese(self):
        self.assertEqual(morphology.candidates("qu'il", "fr"), ["il"])
        self.assertEqual(morphology.candidates("aujourd'hui", "fr"), [])  # not an elided article
        self.assertEqual(morphology.candidates("maison", "fr"), [])
        self.assertEqual(morphology.candidates("un'ora", "it"), ["ora"])
        self.assertEqual(morphology.candidates("quantunque'x", "it"), [])  # too long to be an elided word
        self.assertEqual(morphology.italian_variants("chiamavan"), ["chiamavano", "chiamavane"])
        self.assertEqual(morphology.italian_variants("dimostratagli"), ["dimostrata"])
        self.assertEqual(morphology.portuguese_variants("principaes"), ["principais"])
        self.assertEqual(morphology.portuguese_variants("esculptor"), ["escultor"])
        self.assertEqual(morphology.portuguese_variants("affirmativamente"), ["afirmativamente"])
        self.assertEqual(morphology.portuguese_variants("terra"), [])  # rr is kept
        self.assertEqual(morphology.german_compound_heads("Notenpult")[-1], "pult")
        self.assertEqual(morphology.german_compound_heads("Haus"), [])
        self.assertEqual(morphology.candidates("dá-me", "pt"), ["dá"])
        self.assertEqual(morphology.candidates("casa", "pt"), [])
        self.assertEqual(morphology.candidates("Haus", "de"), [])


if __name__ == "__main__":
    unittest.main()

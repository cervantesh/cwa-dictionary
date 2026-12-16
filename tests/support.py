"""Builds a small dictionary from tests/fixtures once and points the service at it."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
sys.path.insert(0, ROOT)

from cwa_dictionary import build, service  # noqa: E402,F401  (re-exported for the tests)

SOURCES = [
    ("es-es", "es-es.jsonl"),
    ("es-en", "es-en.jsonl"),
    ("en-en", "en-en.jsonl.gz"),  # also exercises .gz reading
    ("fr-fr", "fr-fr.jsonl"),
    ("fr-en", "fr-en.jsonl"),
    ("it-it", "it-it.jsonl"),
    ("pt-pt", "pt-pt.jsonl"),
    ("de-de", "de-de.jsonl"),
]
DB = os.path.join(tempfile.mkdtemp(), "test.sqlite")
build.build(DB, [(source, os.path.join(FIXTURES, name)) for source, name in SOURCES], log=lambda *a: None)
os.environ["DICTIONARY_DB"] = DB


def words(result):
    return [block["word"] for block in result["blocks"]]

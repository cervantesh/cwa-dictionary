"""HTTP service: word definitions for the CWA reader from a read-only SQLite dictionary.

  GET /api/define?word=WORD&lang=LANG  -> JSON definitions
  GET /api/languages                   -> JSON list of the languages in the database
  GET /cwa-dictionary.js               -> the reader popup script
  GET /health                          -> "ok"

Standard library only. Meant to be served on the same origin as CWA under a path prefix such as
/dictionary/ (the reverse proxy strips the prefix). It never logs the words looked up.

Configuration: DICTIONARY_DB (default /data/dictionary.sqlite), DICTIONARY_PORT (default 8080),
DICTIONARY_HOST (default 0.0.0.0).
"""
import json
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .languages import LANGUAGES, english_source, native_source
from .morphology import candidates, spanish_without_clitics
from .text import clean_query, strip_accents

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAX_WORD = 80
_local = threading.local()
_languages_cache: dict[str, list[str]] = {}


def db_path() -> str:
    return os.environ.get("DICTIONARY_DB", "/data/dictionary.sqlite")


def connection() -> sqlite3.Connection:
    """One read-only connection per thread, reopened if DICTIONARY_DB changes."""
    path = db_path()
    conn = getattr(_local, "conn", None)
    if conn is None or getattr(_local, "path", None) != path:
        conn = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True, check_same_thread=False)
        _local.conn, _local.path = conn, path
    return conn


def installed_languages() -> list[str]:
    """Languages with at least one source in the database, in registry order."""
    path = db_path()
    if path not in _languages_cache:
        rows = connection().execute("SELECT k FROM meta WHERE k LIKE 'source:%'").fetchall()
        present = {k[len("source:"):].split("-")[0] for (k,) in rows}
        _languages_cache[path] = [code for code in LANGUAGES if code in present]
    return _languages_cache[path]


def fetch_entries(lang, term, sources):
    rows = connection().execute("SELECT source, data FROM entries WHERE lang=? AND term=?", (lang, term)).fetchall()
    return [(source, json.loads(data)) for source, data in rows if source in sources]


def is_inflection(data) -> bool:
    return all(sense.get("f") for sense in data["s"])


def lemmas_of(data) -> list[str]:
    out = []
    for sense in data["s"]:
        for word in sense.get("f", []):
            if word not in out:
                out.append(word)
    return out


def search(lang, word, sources):
    """Blocks [{word, via, entries}] for a word in one language, following inflected forms to their lemma."""
    term = clean_query(word)
    if not term:
        return []
    blocks, seen = [], set()

    def add(key, via=None):
        if key in seen:
            return []
        seen.add(key)
        found = fetch_entries(lang, key, sources)
        # common (lowercase) word first, then proper nouns; inflected forms last
        found.sort(key=lambda item: (item[1]["w"] != item[1]["w"].lower(), is_inflection(item[1])))
        if found:
            blocks.append({"word": found[0][1]["w"], "via": via, "entries": [{"source": s, **d} for s, d in found]})
        return found

    found = add(term)
    if not found:  # forgotten accents: "cancion" -> "canción"
        for (key,) in connection().execute("SELECT term FROM unaccented WHERE lang=? AND k=? LIMIT 3", (lang, strip_accents(term))):
            found += add(key)
    lemmas = []
    for _, data in found:
        if is_inflection(data):
            lemmas += [x for x in lemmas_of(data) if x not in lemmas]
    if not found or not lemmas:
        for (lemma,) in connection().execute("SELECT DISTINCT lemma FROM forms WHERE lang=? AND term=? LIMIT 4", (lang, term)):
            if lemma not in lemmas:
                lemmas.append(lemma)
    for lemma in lemmas[:4]:
        found_lemma = add(clean_query(lemma), via=word)
        # one more hop: vuestras -> vuestra -> vuestro
        if found_lemma and all(is_inflection(d) for _, d in found_lemma):
            for second in lemmas_of(found_lemma[0][1])[:2]:
                add(clean_query(second), via=word)
    return blocks


def _with_via(blocks, word):
    for block in blocks:
        block["via"] = word
    return blocks


MAX_REWRITE_DEPTH = 2


def _nouns_first(blocks):
    """German compound heads are nouns: prefer the capitalized entry (Waren) over the verb form (waren)."""
    for block in blocks:
        block["entries"].sort(key=lambda e: e["w"][:1] != e["w"][:1].upper())
        block["word"] = block["entries"][0]["w"]
    return blocks


def lookup(word, lang, rewrites=True, depth=0):
    """Blocks for a word in one language, trying every strategy that language supports.

    rewrites=False skips the language-specific rewrites (used when probing other languages, where
    they would produce false matches); depth limits rewrites of rewrites (echallo -> echarlo -> echar).
    """
    native = [native_source(lang)]
    english = english_source(lang)
    blocks = search(lang, word, native)
    only_bare_inflections = blocks and all(b["via"] is None and all(is_inflection(e) for e in b["entries"]) for b in blocks)
    if english and (not blocks or only_bare_inflections):
        # English Wiktionary knows more inflected forms: use it to reach the lemma, then define it natively
        lemmas = []
        for block in search(lang, word, [english]):
            for entry in block["entries"]:
                if is_inflection(entry):
                    lemmas += lemmas_of(entry)
                elif block["word"] not in lemmas:
                    lemmas.append(block["word"])
        for lemma in lemmas[:3]:
            for block in search(lang, lemma, native):
                block["via"] = block["via"] or word
                if all(block["word"] != b["word"] for b in blocks):
                    blocks.append(block)
    if not blocks and rewrites and depth < MAX_REWRITE_DEPTH:
        for candidate in (spanish_without_clitics(word) if lang == "es" else []) + candidates(word, lang):
            blocks = lookup(candidate, lang, depth=depth + 1)
            if blocks:
                return _with_via(_nouns_first(blocks) if lang == "de" else blocks, word)
    if not blocks and english:
        blocks = search(lang, word, [english])
    return blocks


def define(word, lang, try_others=True):
    """Definitions of a word. If the book's language has none, other installed languages are tried."""
    result = {"query": word, "lang": lang, "blocks": []}
    if lang in LANGUAGES:
        result["blocks"] = lookup(word, lang)
    if not result["blocks"] and try_others:
        for other in installed_languages():
            if other != lang:
                blocks = lookup(word, other, rewrites=False)
                if blocks:
                    return {"query": word, "lang": other, "blocks": blocks, "notice": "other_language"}
    return result


class Handler(BaseHTTPRequestHandler):
    server_version = f"cwa-dictionary/{__version__}"

    def log_message(self, fmt, *args):  # never log looked-up words
        pass

    def send(self, code, body, content_type="application/json; charset=utf-8", cache="no-store", head=False):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def respond(self, head=False):
        url = urlparse(self.path)
        if url.path in ("/health", "/salud"):
            return self.send(200, "ok", "text/plain; charset=utf-8", head=head)
        if url.path in ("/cwa-dictionary.js", "/cwa-diccionario.js"):  # second name: deployments of v0.1
            with open(os.path.join(STATIC, "cwa-dictionary.js"), "rb") as fh:
                return self.send(200, fh.read(), "text/javascript; charset=utf-8", "no-cache", head=head)
        try:
            if url.path == "/api/languages":
                body = {"version": __version__,
                        "languages": [{"code": c, "name": LANGUAGES[c]["name"], "iso": LANGUAGES[c]["iso"]} for c in installed_languages()]}
                return self.send(200, json.dumps(body, ensure_ascii=False), cache="max-age=3600", head=head)
            if url.path == "/api/define":
                query = parse_qs(url.query)
                word = (query.get("word") or [""])[0][:MAX_WORD]
                lang = (query.get("lang") or [""])[0][:3].lower()
                if not clean_query(word):
                    return self.send(400, json.dumps({"error": "missing word"}), head=head)
                if lang not in LANGUAGES:
                    return self.send(400, json.dumps({"error": f"unsupported language, expected one of {', '.join(LANGUAGES)}"}), head=head)
                body = json.dumps(define(word, lang), ensure_ascii=False)
                return self.send(200, body, cache="max-age=86400", head=head)
        except sqlite3.Error as e:
            return self.send(503, json.dumps({"error": "dictionary database unavailable", "detail": type(e).__name__}), head=head)
        return self.send(404, json.dumps({"error": "not found"}), head=head)

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond(head=True)


def main():  # pragma: no cover
    port = int(os.environ.get("DICTIONARY_PORT", "8080"))
    host = os.environ.get("DICTIONARY_HOST", "0.0.0.0")
    print(f"cwa-dictionary {__version__} listening on {host}:{port} with {db_path()}", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":  # pragma: no cover
    main()

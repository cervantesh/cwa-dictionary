"""Build the dictionary SQLite database from kaikki.org (wiktextract) Wiktionary dumps.

Usage:
  python -m cwa_dictionary.build OUTPUT.sqlite LANGUAGE|SOURCE=ORIGIN [...]

  LANGUAGE       a language code (en, es, fr, de, it, pt): its sources are streamed from kaikki.org
                 without being saved to disk.
  SOURCE=ORIGIN  one source ("es-es", "fr-en", ...) read from a local .jsonl / .jsonl.gz file or a URL.

Examples:
  python -m cwa_dictionary.build dictionary.sqlite es en
  python -m cwa_dictionary.build dictionary.sqlite fr de it pt
  python -m cwa_dictionary.build test.sqlite es-es=es-es.jsonl en-en=en-en.jsonl.gz

Building into an existing database replaces only the sources given. Wiktionary data is CC BY-SA 4.0 / GFDL.
"""
import gzip
import io
import json
import os
import sqlite3
import sys
import time

from .languages import LANGUAGES, parse_source, sources_for
from .text import normalize, strip_accents

MAX_SENSES = 12
MAX_EXAMPLES = 1
MAX_EXAMPLE_LENGTH = 300
BATCH = 20000
SKIPPED_FORM_TAGS = {"table-tags", "inflection-template", "romanization"}

SCHEMA = """
PRAGMA journal_mode=OFF;
PRAGMA synchronous=OFF;
CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY, source TEXT, lang TEXT, term TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS forms(lang TEXT, term TEXT, lemma TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""

INDEXES = """
DROP TABLE IF EXISTS unaccented;
CREATE TABLE unaccented AS
  SELECT DISTINCT lang, strip_accents(term) AS k, term FROM entries WHERE strip_accents(term) <> term;
DELETE FROM forms WHERE rowid NOT IN (SELECT MIN(rowid) FROM forms GROUP BY lang, term, lemma);
CREATE INDEX IF NOT EXISTS i_entries ON entries(lang, term);
CREATE INDEX IF NOT EXISTS i_forms ON forms(lang, term);
CREATE INDEX IF NOT EXISTS i_unaccented ON unaccented(lang, k);
"""


def summarize(entry: dict) -> dict | None:
    """Compact form of a wiktextract entry: {w: word, p: part of speech, i: IPA, s: senses}.

    Each sense is {g: gloss, t: tags, e: examples, f: lemmas it is a form of}. Returns None without usable senses.
    """
    senses = []
    for sense in entry.get("senses", []):
        glosses = sense.get("glosses") or []
        if not glosses:
            continue
        item = {"g": " — ".join(glosses[-2:]) if len(glosses) > 1 else glosses[0]}
        tags = [t for t in (sense.get("tags") or []) if t != "form-of"]
        labels = ((sense.get("raw_tags") or []) + tags + (sense.get("topics") or []))[:4]
        if labels:
            item["t"] = labels
        examples = []
        for example in (sense.get("examples") or [])[:MAX_EXAMPLES]:
            text = example.get("text") if isinstance(example, dict) else None
            if text and len(text) < MAX_EXAMPLE_LENGTH:
                examples.append(text)
        if examples:
            item["e"] = examples
        lemmas = [f.get("word") for f in (sense.get("form_of") or []) + (sense.get("alt_of") or []) if f.get("word")]
        if lemmas:
            item["f"] = lemmas
        senses.append(item)
        if len(senses) >= MAX_SENSES:
            break
    if not senses:
        return None
    out = {"w": entry["word"], "p": entry.get("pos_title") or entry.get("pos"), "s": senses}
    ipa = next((s["ipa"] for s in entry.get("sounds") or [] if s.get("ipa")), None)
    if ipa:
        out["i"] = ipa
    return out


def inflected_forms(entry: dict):
    """Inflected forms the entry declares (plurals, conjugations...), skipping table headers and phrases."""
    for f in entry.get("forms") or []:
        form = f.get("form")
        if not form or SKIPPED_FORM_TAGS & set(f.get("tags") or []):
            continue
        if " " in form.strip() and len(form) > 40:
            continue
        yield form


def open_source(origin: str):
    """Text stream for a local .jsonl or .jsonl.gz file, or an http(s) URL (gzip-decoded on the fly)."""
    if origin.startswith(("http://", "https://")):
        import urllib.request

        raw = urllib.request.urlopen(origin, timeout=60)
        if origin.endswith(".gz"):
            raw = gzip.GzipFile(fileobj=raw)
        return io.TextIOWrapper(raw, encoding="utf-8")
    if origin.endswith(".gz"):
        return gzip.open(origin, "rt", encoding="utf-8")
    return open(origin, encoding="utf-8")


def load_source(db: sqlite3.Connection, source: str, origin: str, log=print) -> int:
    lang = parse_source(source)
    db.execute("DELETE FROM entries WHERE source=?", (source,))
    db.execute("DELETE FROM forms WHERE source=?", (source,))
    started = time.time()
    lines = entries = forms = 0
    entry_rows, form_rows = [], []

    def flush():
        db.executemany("INSERT INTO entries(source, lang, term, data) VALUES(?,?,?,?)", entry_rows)
        db.executemany("INSERT INTO forms VALUES(?,?,?,?)", form_rows)
        entry_rows.clear()
        form_rows.clear()

    with open_source(origin) as stream:
        for line in stream:
            lines += 1
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("lang_code") != lang or not entry.get("word"):
                continue
            data = summarize(entry)
            if not data:
                continue
            term = normalize(entry["word"])
            entry_rows.append((source, lang, term, json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
            entries += 1
            for form in inflected_forms(entry):
                key = normalize(form)
                if key != term:
                    form_rows.append((lang, key, entry["word"], source))
                    forms += 1
            if len(entry_rows) >= BATCH:
                flush()
            if lines % 200000 == 0:  # pragma: no cover - progress for real dumps
                log(f"  {source}: {lines} lines, {entries} entries, {forms} forms, {time.time() - started:.0f}s")
    flush()
    db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"source:{source}", f"{origin}|{entries} entries|{time.strftime('%Y-%m-%d')}"))
    db.commit()
    log(f"{source}: {entries} entries, {forms} forms in {time.time() - started:.0f}s")
    return entries


def finish(db: sqlite3.Connection, log=print) -> None:
    """Rebuild derived tables and indexes, then compact the file."""
    log("Indexes and accent-insensitive keys...")
    db.create_function("strip_accents", 1, strip_accents, deterministic=True)
    db.executescript(INDEXES)
    db.commit()
    db.execute("VACUUM")
    db.close()


def build(output: str, sources: list[tuple[str, str]], log=print) -> None:
    db = sqlite3.connect(output)
    db.executescript(SCHEMA)
    for source, origin in sources:
        load_source(db, source, origin, log)
    finish(db, log)


def merge(output: str, parts: list[str], log=print) -> None:
    """Copy every source of other databases (for example per-language release files) into output."""
    db = sqlite3.connect(output)
    db.executescript(SCHEMA)
    for part in parts:
        db.execute("ATTACH DATABASE ? AS part", (part,))
        sources = [k[len("source:"):] for (k,) in db.execute("SELECT k FROM part.meta WHERE k LIKE 'source:%'")]
        for source in sources:
            db.execute("DELETE FROM entries WHERE source=?", (source,))
            db.execute("DELETE FROM forms WHERE source=?", (source,))
            db.execute("INSERT INTO entries(source, lang, term, data) "
                       "SELECT source, lang, term, data FROM part.entries WHERE source=?", (source,))
            db.execute("INSERT INTO forms SELECT lang, term, lemma, source FROM part.forms WHERE source=?", (source,))
            db.execute("INSERT OR REPLACE INTO meta SELECT k, v FROM part.meta WHERE k=?", (f"source:{source}",))
        db.commit()
        db.execute("DETACH DATABASE part")
        log(f"merged {', '.join(sources)} from {os.path.basename(part)}")
    finish(db, log)


def parse_args(args: list[str]) -> list[tuple[str, str]]:
    sources = []
    for arg in args:
        if "=" in arg:
            source, origin = arg.split("=", 1)
            parse_source(source)
            sources.append((source, origin))
        elif arg in LANGUAGES:
            sources += list(sources_for(arg).items())
        else:
            raise ValueError(f"unknown language or source {arg!r}; languages: {', '.join(LANGUAGES)}")
    return sources


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        sources = parse_args(argv[1:])
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    build(argv[0], sources)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

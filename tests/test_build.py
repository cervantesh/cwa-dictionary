"""The database builder."""
import gzip
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from support import DB, FIXTURES, ROOT, build
from cwa_dictionary import languages, text


def rows(sql, *args, db=DB):
    conn = sqlite3.connect(db)
    try:
        return conn.execute(sql, args).fetchall()
    finally:
        conn.close()


class Build(unittest.TestCase):
    def data(self, term):
        (value,) = rows("SELECT data FROM entries WHERE source='es-es' AND term=?", term)[0]
        return json.loads(value)

    def test_sense_summary(self):
        data = self.data("rareza")
        self.assertEqual(len(data["s"]), 1)  # the sense without a gloss is dropped
        sense = data["s"][0]
        self.assertEqual(sense["g"], "Cualidad de raro. — Cosa rara.")
        self.assertEqual(sense["t"], ["poco usado", "figurative", "literatura"])  # without "form-of"
        self.assertEqual(sense["e"], ["Una rareza."])  # one example at most
        self.assertEqual(self.data("casa")["i"], "[ˈka.sa]")

    def test_skips_unusable_lines(self):
        self.assertEqual(rows("SELECT * FROM entries WHERE term='vacía'"), [])  # no usable senses
        self.assertEqual(rows("SELECT * FROM entries WHERE source='es-es' AND term='dog'"), [])  # wrong language
        forms = [f for (f,) in rows("SELECT term FROM forms WHERE lemma='rareza'")]
        self.assertEqual(forms, ["rarezas"])  # no table headers, no long phrases, no duplicates

    def test_meta_and_unaccented(self):
        meta = dict(rows("SELECT k, v FROM meta"))
        self.assertIn("source:es-es", meta)
        self.assertIn(("es", "cancion", "canción"), rows("SELECT lang, k, term FROM unaccented"))

    def test_text_helpers(self):
        self.assertEqual(text.strip_accents("Cañón"), "Cañon")
        self.assertEqual(text.normalize(" L’Hôpital "), "l'hôpital")
        self.assertEqual(text.clean_query("«casa»,"), "casa")

    def test_rebuilding_replaces_a_source(self):
        tmp = tempfile.mkdtemp()
        db = os.path.join(tmp, "b.sqlite")
        for _ in range(2):
            build.build(db, [("en-en", os.path.join(FIXTURES, "en-en.jsonl"))], log=lambda *a: None)
        self.assertEqual(rows("SELECT COUNT(*) FROM entries WHERE term='run'", db=db)[0][0], 1)
        shutil.rmtree(tmp, ignore_errors=True)

    def test_reads_gzipped_url(self):
        tmp = tempfile.mkdtemp()
        shutil.copy(os.path.join(FIXTURES, "en-en.jsonl.gz"), tmp)

        class Quiet(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=tmp, **k)

            def log_message(self, *a):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with build.open_source(f"http://127.0.0.1:{server.server_address[1]}/en-en.jsonl.gz") as stream:
                self.assertIn('"run"', stream.readline())
        finally:
            server.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_plain_gzip_file(self):
        tmp = tempfile.mkdtemp()
        path = os.path.join(tmp, "x.jsonl.gz")
        with open(os.path.join(FIXTURES, "fr-fr.jsonl"), "rb") as src, gzip.open(path, "wb") as dst:
            dst.write(src.read())
        with build.open_source(path) as stream:
            self.assertIn("homme", stream.readline())
        shutil.rmtree(tmp, ignore_errors=True)


class Arguments(unittest.TestCase):
    def test_language_expands_to_its_sources(self):
        self.assertEqual([s for s, _ in build.parse_args(["fr"])], ["fr-fr", "fr-en"])
        self.assertEqual([s for s, _ in build.parse_args(["en"])], ["en-en"])
        self.assertEqual(build.parse_args(["es-es=x.jsonl"]), [("es-es", "x.jsonl")])

    def test_rejects_unknown(self):
        for bad in (["xx"], ["xx-xx=a"], ["es-fr=a"], ["en-en-x=a"]):
            with self.assertRaises(ValueError):
                build.parse_args(bad)

    def test_registry_is_consistent(self):
        for code, info in languages.LANGUAGES.items():
            self.assertIn(code, info["iso"])
            self.assertTrue(info["native"].startswith("https://kaikki.org/"))
            for source in languages.sources_for(code):
                self.assertEqual(languages.parse_source(source), code)

    def test_command_line(self):
        tmp = tempfile.mkdtemp()
        db = os.path.join(tmp, "c.sqlite")
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": ROOT}
        run = [sys.executable, "-m", "cwa_dictionary.build"]
        ok = subprocess.run(run + [db, "en-en=" + os.path.join(FIXTURES, "en-en.jsonl")], capture_output=True, env=env)
        self.assertEqual(ok.returncode, 0, ok.stderr.decode("utf-8", "replace"))
        self.assertGreater(os.path.getsize(db), 0)
        usage = subprocess.run(run, capture_output=True, env=env)
        self.assertEqual(usage.returncode, 2)
        self.assertIn("Usage", usage.stderr.decode("utf-8", "replace"))
        self.assertEqual(build.main([db, "zz"]), 2)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

"""Downloading and merging per-language release databases."""
import gzip
import hashlib
import os
import shutil
import sqlite3
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from support import FIXTURES, build
from cwa_dictionary import download


class Release(unittest.TestCase):
    """A local server laid out like https://github.com/<repo>/releases/download/<tag>/<file>."""

    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        folder = os.path.join(cls.root, "owner", "repo", "releases", "download", "v9")
        os.makedirs(folder)
        sums = []
        for lang, sources in (("fr", ["fr-fr", "fr-en"]), ("it", ["it-it"])):
            db = os.path.join(cls.root, f"{lang}.sqlite")
            build.build(db, [(s, os.path.join(FIXTURES, f"{s}.jsonl")) for s in sources], log=lambda *a: None)
            name = download.asset_name(lang)
            with open(db, "rb") as src, gzip.open(os.path.join(folder, name), "wb") as dst:
                dst.write(src.read())
            with open(os.path.join(folder, name), "rb") as fh:
                sums.append(f"{hashlib.sha256(fh.read()).hexdigest()}  {name}")
        sums.append("0000  cwa-dictionary-pt.sqlite.gz")  # listed, but its file will not match
        with open(os.path.join(folder, "SHA256SUMS"), "w") as fh:
            fh.write("\n".join(sums) + "\n")
        with open(os.path.join(folder, download.asset_name("pt")), "wb") as fh:
            fh.write(b"tampered")
        root = cls.root

        class Quiet(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=root, **k)

            def log_message(self, *a):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.root, ignore_errors=True)

    def output(self):
        return os.path.join(tempfile.mkdtemp(), "out.sqlite")

    def test_downloads_verifies_and_merges(self):
        out = self.output()
        download.download(out, ["fr", "it"], "v9", "owner/repo", self.url, log=lambda *a: None)
        conn = sqlite3.connect(out)
        sources = sorted(k for (k,) in conn.execute("SELECT k FROM meta"))
        self.assertEqual(sources, ["source:fr-en", "source:fr-fr", "source:it-it"])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM forms WHERE term='hommes'").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM entries WHERE term='anno'").fetchone()[0], 1)
        conn.close()

    def test_merging_twice_does_not_duplicate(self):
        out = self.output()
        for _ in range(2):
            download.download(out, ["it"], "v9", "owner/repo", self.url, log=lambda *a: None)
        conn = sqlite3.connect(out)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM entries WHERE term='anno'").fetchone()[0], 1)
        conn.close()

    def test_rejects_bad_checksum_and_unknown_files(self):
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            download.download(self.output(), ["pt"], "v9", "owner/repo", self.url, log=lambda *a: None)
        with self.assertRaisesRegex(ValueError, "not listed"):
            download.download(self.output(), ["de"], "v9", "owner/repo", self.url, log=lambda *a: None)
        with self.assertRaisesRegex(ValueError, "unknown language"):
            download.download(self.output(), ["xx"], "v9", "owner/repo", self.url, log=lambda *a: None)

    def test_command_line(self):
        self.assertEqual(download.main([self.output(), "it", "--release", "v9", "--repo", "owner/repo", "--server", self.url]), 0)
        self.assertEqual(download.main([self.output(), "pt", "--release", "v9", "--repo", "owner/repo", "--server", self.url]), 1)

    def test_urls(self):
        self.assertEqual(download.release_url("a/b", "latest", "f"), "https://github.com/a/b/releases/latest/download/f")
        self.assertEqual(download.release_url("a/b", "v1", "f"), "https://github.com/a/b/releases/download/v1/f")
        self.assertEqual(download.parse_checksums("abc  *x.gz\nbad line here\n"), {"x.gz": "abc"})


if __name__ == "__main__":
    unittest.main()

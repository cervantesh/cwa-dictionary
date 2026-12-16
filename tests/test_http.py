"""The HTTP interface."""
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from support import DB, service, words


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), service.Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def get(self, path, method="GET"):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, method=method), timeout=5) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_health(self):
        self.assertEqual(self.get("/health")[0], 200)
        self.assertEqual(self.get("/salud")[0], 200)  # v0.1 name

    def test_define(self):
        status, headers, body = self.get("/api/define?word=corrieron&lang=es")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertIn("max-age", headers["Cache-Control"])
        self.assertIn("correr", words(json.loads(body)))

    def test_define_validates_input(self):
        self.assertEqual(self.get("/api/define?word=&lang=es")[0], 400)
        self.assertEqual(self.get("/api/define?word=casa&lang=xx")[0], 400)
        self.assertEqual(self.get("/api/define?word=casa")[0], 400)

    def test_languages(self):
        status, _, body = self.get("/api/languages")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual([lang["code"] for lang in data["languages"]], ["en", "es", "fr", "de", "it", "pt"])
        self.assertEqual(data["languages"][1]["name"], "Español")

    def test_script_under_both_names(self):
        for name in ("/cwa-dictionary.js", "/cwa-diccionario.js"):
            status, headers, body = self.get(name)
            self.assertEqual(status, 200)
            self.assertIn("javascript", headers["Content-Type"])
            self.assertEqual(headers["Cache-Control"], "no-cache")
            self.assertIn(b"api/define", body)

    def test_head(self):
        status, headers, body = self.get("/cwa-dictionary.js", method="HEAD")
        self.assertEqual((status, body), (200, b""))
        self.assertGreater(int(headers["Content-Length"]), 1000)

    def test_not_found(self):
        self.assertEqual(self.get("/nothing")[0], 404)

    def test_security_headers(self):
        self.assertEqual(self.get("/health")[1]["X-Content-Type-Options"], "nosniff")

    def test_database_unavailable(self):
        previous = os.environ["DICTIONARY_DB"]
        os.environ["DICTIONARY_DB"] = os.path.join(tempfile.gettempdir(), "does-not-exist-cwa.sqlite")
        try:
            self.assertEqual(self.get("/api/define?word=casa&lang=es")[0], 503)
        finally:
            os.environ["DICTIONARY_DB"] = previous
        self.assertEqual(os.environ["DICTIONARY_DB"], DB)


if __name__ == "__main__":
    unittest.main()

"""Pruebas de extremo a extremo: construye una base pequeña con datos de ejemplo y consulta el servicio."""
import importlib
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(RAIZ, "tests", "fixtures")
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "servicio"))

import construir  # noqa: E402

_TMP = tempfile.mkdtemp()
DB = os.path.join(_TMP, "prueba.sqlite")
construir.construir(DB, [
    ("es-es", os.path.join(FIX, "es-es.jsonl")),
    ("es-en", os.path.join(FIX, "es-en.jsonl")),
    ("en-en", os.path.join(FIX, "en-en.jsonl.gz")),  # también prueba la lectura .gz
])
os.environ["DICCIONARIO_DB"] = DB
diccionario = importlib.import_module("diccionario")


def palabras(res):
    return [b["palabra"] for b in res["bloques"]]


class Busquedas(unittest.TestCase):
    def test_exacta(self):
        self.assertEqual(palabras(diccionario.definir("casa", "es"))[0], "casa")

    def test_forma_flexionada_lleva_al_lema(self):
        self.assertIn("correr", palabras(diccionario.definir("corrieron", "es")))

    def test_plural_ambiguo(self):
        p = palabras(diccionario.definir("casas", "es"))
        self.assertIn("casa", p)
        self.assertIn("casar", p)

    def test_tilde_olvidada(self):
        self.assertIn("canción", palabras(diccionario.definir("cancion", "es")))

    def test_nombre_comun_antes_que_propio(self):
        bloque = diccionario.definir("Hidalgo", "es")["bloques"][0]
        self.assertEqual(bloque["entradas"][0]["w"], "hidalgo")

    def test_enclitico(self):
        p = palabras(diccionario.definir("dijéronle", "es"))
        self.assertIn("decir", p)

    def test_ingles(self):
        self.assertIn("run", palabras(diccionario.definir("ran", "en")))
        self.assertEqual(palabras(diccionario.definir("ineffable", "en")), ["ineffable"])

    def test_otra_lengua(self):
        r = diccionario.definir("anyone", "es")
        self.assertEqual(r.get("aviso"), "otra_lengua")
        self.assertEqual(r["lang"], "en")

    def test_sin_resultado(self):
        self.assertEqual(diccionario.definir("xyzzy", "es")["bloques"], [])


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), diccionario.Manejador)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def get(self, ruta):
        try:
            with urllib.request.urlopen(self.base + ruta, timeout=5) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_salud(self):
        self.assertEqual(self.get("/salud")[0], 200)

    def test_api(self):
        st, h, cuerpo = self.get("/api/definir?w=corrieron&lang=es")
        self.assertEqual(st, 200)
        self.assertIn("application/json", h["Content-Type"])
        self.assertIn("correr", palabras(json.loads(cuerpo)))

    def test_api_sin_palabra(self):
        self.assertEqual(self.get("/api/definir?w=&lang=es")[0], 400)

    def test_script(self):
        st, h, cuerpo = self.get("/cwa-diccionario.js")
        self.assertEqual(st, 200)
        self.assertIn("javascript", h["Content-Type"])
        self.assertIn(b"api/definir", cuerpo)

    def test_404(self):
        self.assertEqual(self.get("/nada")[0], 404)


if __name__ == "__main__":
    unittest.main()

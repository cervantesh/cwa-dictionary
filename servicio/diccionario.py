#!/usr/bin/env python3
"""Servicio de diccionario local para el lector de Calibre-Web-Automated.

GET /api/definir?w=palabra&lang=es|en   -> JSON con definiciones (Wiktionary local)
GET /cwa-diccionario.js                 -> script que añade la ventanita al lector EPUB
GET /salud                              -> "ok"

Solo biblioteca estándar. Base de datos de solo lectura (DICCIONARIO_DB).
Pensado para publicarse en el mismo origen que CWA bajo /diccionario/ (el proxy quita el prefijo).
"""
import json
import os
import re
import sqlite3
import threading
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DB = os.environ.get("DICCIONARIO_DB", "/datos/diccionario.sqlite")
PUERTO = int(os.environ.get("DICCIONARIO_PUERTO", "8080"))
AQUI = os.path.dirname(os.path.abspath(__file__))
_local = threading.local()

LEMA_RE = {
    # "Forma del plural de casa.", "Primera persona del singular ... de correr."
    "es": re.compile(r"\bde ([\wáéíóúüñ-]+)\.?\s*$", re.I),
    "en": re.compile(r"\bof ([\w'-]+)\s*$", re.I),
}


def con():
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True, check_same_thread=False)
        _local.c = c
    return c


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).strip().lower().replace("’", "'").replace("ʼ", "'")
    return s.strip(" \t\r\n.,;:!?¡¿\"'«»“”‘’()[]{}—–-…*_")


def sin_tildes(s: str) -> str:
    s = s.replace("ñ", "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", s).replace("\0", "ñ")


def entradas(lang, clave, fuentes=None):
    q = "SELECT fuente, datos FROM entradas WHERE lang=? AND clave=?"
    filas = con().execute(q, (lang, clave)).fetchall()
    out = [(f, json.loads(d)) for f, d in filas if not fuentes or f in fuentes]
    return out


def es_flexion(d):
    return all(s.get("f") for s in d["s"])


def lemas_de(d, lang):
    out = []
    for s in d["s"]:
        for w in s.get("f", []):
            if w not in out:
                out.append(w)
    return out


def buscar_en(lang, palabra, fuentes):
    """Devuelve lista de bloques {palabra, fuente, entradas, via} para una lengua."""
    clave = norm(palabra)
    if not clave:
        return []
    bloques = []
    vistos = set()

    def anadir(clave_, via=None):
        if (clave_, tuple(fuentes)) in vistos:
            return []
        vistos.add((clave_, tuple(fuentes)))
        es = entradas(lang, clave_, fuentes)
        # primero la palabra en minúscula (común), luego nombres propios; las formas flexionadas al final
        es.sort(key=lambda fd: (fd[1]["w"] != fd[1]["w"].lower(), es_flexion(fd[1])))
        if es:
            bloques.append({"palabra": es[0][1]["w"], "via": via, "entradas": [{"fuente": f, **d} for f, d in es]})
        return es

    es = anadir(clave)
    if not es and clave != clave.lower():
        es = anadir(clave.lower())
    if not es:
        # tildes olvidadas o mayúsculas: "cancion" -> "canción"
        for (c,) in con().execute("SELECT clave FROM sintilde WHERE lang=? AND k=? LIMIT 3", (lang, sin_tildes(clave))):
            es += anadir(c)
    # Formas flexionadas: seguir hasta el lema
    lemas = []
    for _, d in es:
        if es_flexion(d):
            lemas += [l for l in lemas_de(d, lang) if l not in lemas]
    if not es or not lemas:
        for (lema,) in con().execute("SELECT DISTINCT lema FROM formas WHERE lang=? AND clave=? LIMIT 4", (lang, clave)):
            if lema not in lemas:
                lemas.append(lema)
    for lema in lemas[:4]:
        es2 = anadir(norm(lema), via=palabra)
        # un salto más: vuestras -> vuestra -> vuestro
        if es2 and all(es_flexion(d) for _, d in es2):
            for l2 in lemas_de(es2[0][1], lang)[:2]:
                anadir(norm(l2), via=palabra)
    return bloques


CLITICOS = ("selas", "selos", "sela", "selo", "nos", "les", "los", "las", "me", "te", "se", "le", "lo", "la", "os")


def sin_cliticos(palabra):
    """dijéronle -> dijeron, dámelo -> da, levantóse -> levantó (español clásico y actual)."""
    w = norm(palabra)
    out = []
    for _ in range(2):
        for c in CLITICOS:
            if w.endswith(c) and len(w) - len(c) >= 3:
                w = w[: -len(c)]
                break
        else:
            break
        out.append(w)
        out.append(sin_tildes(w))
        if w.endswith("mo"):  # vámonos -> vamos
            out.append(sin_tildes(w) + "s")
    return out


def definir(palabra, lang, probar_otra=True):
    otra = "en" if lang == "es" else "es"
    res = {"consulta": palabra, "lang": lang, "bloques": []}
    if lang == "es":
        b = buscar_en("es", palabra, ["es-es"])
        if not b or all(x["via"] is None and all(es_flexion(e) for e in x["entradas"]) for x in b):
            # Wiktionary en inglés conoce más formas verbales: lo usamos para llegar al lema
            lemas = []
            for x in buscar_en("es", palabra, ["es-en"]):
                for e in x["entradas"]:
                    if es_flexion(e):
                        lemas += lemas_de(e, "es")
                    elif x["palabra"] not in lemas:
                        lemas.append(x["palabra"])
            for lema in lemas[:3]:
                for y in buscar_en("es", lema, ["es-es"]):
                    y["via"] = y["via"] or palabra
                    if all(y["palabra"] != z["palabra"] for z in b):
                        b.append(y)
        if not b:
            for cand in sin_cliticos(palabra):
                b = definir(cand, "es", probar_otra=False)["bloques"]
                if b:
                    for y in b:
                        y["via"] = palabra
                    break
        if not b:
            b = buscar_en("es", palabra, ["es-en"])
        res["bloques"] = b
    else:
        res["bloques"] = buscar_en("en", palabra, ["en-en"])
    if not res["bloques"]:
        # quizá el libro mezcla lenguas
        alt = definir(palabra, otra, probar_otra=False) if probar_otra else None
        if alt and alt["bloques"]:
            alt["aviso"] = "otra_lengua"
            return alt
    return res


class Manejador(BaseHTTPRequestHandler):
    server_version = "cwa-diccionario/1"

    def log_message(self, fmt, *args):  # sin registrar palabras consultadas
        pass

    def _enviar(self, codigo, cuerpo, tipo="application/json; charset=utf-8", cache="no-store"):
        datos = cuerpo if isinstance(cuerpo, bytes) else cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/salud":
            return self._enviar(200, "ok", "text/plain; charset=utf-8")
        if u.path == "/cwa-diccionario.js":
            with open(os.path.join(AQUI, "cwa-diccionario.js"), "rb") as fh:
                return self._enviar(200, fh.read(), "text/javascript; charset=utf-8", "no-cache")
        if u.path == "/api/definir":
            qs = parse_qs(u.query)
            w = (qs.get("w") or [""])[0][:80]
            lang = (qs.get("lang") or ["es"])[0][:2].lower()
            if lang not in ("es", "en"):
                lang = "es"
            if not norm(w):
                return self._enviar(400, json.dumps({"error": "falta la palabra"}))
            try:
                r = definir(w, lang)
            except sqlite3.Error as e:
                return self._enviar(503, json.dumps({"error": "base de datos no disponible", "detalle": type(e).__name__}))
            return self._enviar(200, json.dumps(r, ensure_ascii=False), cache="max-age=86400")
        self._enviar(404, json.dumps({"error": "no existe"}))


if __name__ == "__main__":
    print(f"cwa-diccionario escuchando en :{PUERTO} con {DB}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador).serve_forever()

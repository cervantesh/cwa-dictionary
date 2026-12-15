#!/usr/bin/env python3
"""Banco de pruebas local: imita la página del lector EPUB de CWA y el prefijo /diccionario/ de la puerta Caddy.

  python probar_local.py [puerto]   ->  http://127.0.0.1:8765/leer/<libro>  (sirve libros/<libro>.epub)

Necesita una carpeta de referencia (CWA_REFERENCIA, por defecto ./referencia-cwa, fuera de git) con:
  static/                      copiado del contenedor: docker cp calibre-web-automated:/app/calibre-web-automated/cps/static referencia-cwa/
  read-con-diccionario.html    cps/templates/read.html del contenedor con las 2 líneas de deploy/read.html.snippet
  libros/<libro>.epub          cualquier EPUB de prueba
"""
import os
import re
import sys
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "servicio"))
os.environ.setdefault("DICCIONARIO_DB", os.path.join(AQUI, "diccionario.sqlite"))
import diccionario  # noqa: E402

REF = os.path.abspath(os.environ.get("CWA_REFERENCIA", os.path.join(AQUI, "referencia-cwa")))
TIPOS = {".js": "text/javascript", ".css": "text/css", ".gif": "image/gif", ".ico": "image/x-icon",
         ".epub": "application/epub+zip", ".woff": "font/woff", ".ttf": "font/ttf", ".svg": "image/svg+xml",
         ".eot": "application/vnd.ms-fontobject", ".woff2": "font/woff2"}


def plantilla(libro):
    with open(os.path.join(REF, "read-con-diccionario.html"), encoding="utf-8") as fh:
        h = fh.read()
    h = re.sub(r"\{\{\s*url_for\('static', filename='([^']+)'\)\s*\}\}", r"/static/\1", h)
    h = re.sub(r"\{\{\s*url_for\('web.serve_book'[^}]*\}\}", f"/libros/{libro}.epub", h)
    h = re.sub(r"\{\{\s*url_for\([^}]*\}\}", "/", h)
    h = re.sub(r"\{%\s*if g\.google.*?\{%\s*endif\s*%\}", "", h, flags=re.S)
    h = h.replace("{{ csrf_token() }}", "x")
    h = re.sub(r"\{\{\s*kosync_progress[^}]*\}\}", "null", h)
    h = re.sub(r"\{\{\s*current_user[^}]*\}\}", "false", h)
    h = re.sub(r"\{\{\s*bookmark[^}]*\}\}", "", h)
    h = re.sub(r"\{\{\s*_\('([^']*)'\)\s*\}\}", r"\1", h)
    h = re.sub(r"\{\{\s*title\s*\}\}", libro, h)
    return h


class Prueba(diccionario.Manejador):
    def do_GET(self):
        p = urlparse(self.path).path
        if p.startswith("/diccionario/"):
            self.path = self.path[len("/diccionario"):]
            return super().do_GET()
        if p.startswith("/leer/"):
            return self._enviar(200, plantilla(p.split("/")[-1]), "text/html; charset=utf-8")
        ruta = os.path.normpath(os.path.join(REF, p.lstrip("/")))
        if ruta.startswith(REF) and os.path.isfile(ruta):
            with open(ruta, "rb") as fh:
                return self._enviar(200, fh.read(), TIPOS.get(os.path.splitext(ruta)[1], "application/octet-stream"), "max-age=60")
        self._enviar(404, "{}")


if __name__ == "__main__":
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Banco de pruebas en http://127.0.0.1:{puerto}/leer/<libro>", flush=True)
    ThreadingHTTPServer(("127.0.0.1", puerto), Prueba).serve_forever()

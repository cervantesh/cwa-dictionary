#!/usr/bin/env python3
"""Local bench: the real CWA reader page plus the dictionary under /dictionary/, as a reverse proxy would serve it.

  python tools/dev_server.py [port]   ->  http://127.0.0.1:8765/read/<book>   (serves books/<book>.epub)

Needs a reference folder (CWA_REFERENCE, default ./cwa-reference, ignored by git) containing:
  static/                     copied from the container:
                              docker cp calibre-web-automated:/app/calibre-web-automated/cps/static cwa-reference/
  read-with-dictionary.html   the container's cps/templates/read.html plus the lines of deploy/read.html.snippet
  books/<book>.epub           any EPUB to test with
and a built database (DICTIONARY_DB, default ./dictionary.sqlite).
"""
import os
import re
import sys
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("DICTIONARY_DB", os.path.join(ROOT, "dictionary.sqlite"))
from cwa_dictionary.service import Handler  # noqa: E402

REFERENCE = os.path.abspath(os.environ.get("CWA_REFERENCE", os.path.join(ROOT, "cwa-reference")))
TYPES = {".js": "text/javascript", ".css": "text/css", ".gif": "image/gif", ".ico": "image/x-icon", ".svg": "image/svg+xml",
         ".epub": "application/epub+zip", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
         ".eot": "application/vnd.ms-fontobject"}


def reader_page(book: str) -> str:
    """Render the Jinja template just enough for the reader to run outside Flask."""
    with open(os.path.join(REFERENCE, "read-with-dictionary.html"), encoding="utf-8") as fh:
        html = fh.read()
    html = re.sub(r"\{\{\s*url_for\('static', filename='([^']+)'\)\s*\}\}", r"/static/\1", html)
    html = re.sub(r"\{\{\s*url_for\('web.serve_book'[^}]*\}\}", f"/books/{book}.epub", html)
    html = re.sub(r"\{\{\s*url_for\([^}]*\}\}", "/", html)
    html = re.sub(r"\{%\s*if g\.google.*?\{%\s*endif\s*%\}", "", html, flags=re.S)
    html = html.replace("{{ csrf_token() }}", "x")
    html = re.sub(r"\{\{\s*kosync_progress[^}]*\}\}", "null", html)
    html = re.sub(r"\{\{\s*current_user[^}]*\}\}", "false", html)
    html = re.sub(r"\{\{\s*bookmark[^}]*\}\}", "", html)
    html = re.sub(r"\{\{\s*_\('([^']*)'\)\s*\}\}", r"\1", html)
    return re.sub(r"\{\{\s*title\s*\}\}", book, html)


class DevHandler(Handler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/dictionary/"):
            self.path = self.path[len("/dictionary"):]
            return super().do_GET()
        if path.startswith("/read/"):
            return self.send(200, reader_page(path.split("/")[-1]), "text/html; charset=utf-8")
        file = os.path.normpath(os.path.join(REFERENCE, path.lstrip("/")))
        if file.startswith(REFERENCE + os.sep) and os.path.isfile(file):
            with open(file, "rb") as fh:
                return self.send(200, fh.read(), TYPES.get(os.path.splitext(file)[1], "application/octet-stream"), "max-age=60")
        self.send(404, "{}")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Dev bench at http://127.0.0.1:{port}/read/<book>", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), DevHandler).serve_forever()

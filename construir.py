#!/usr/bin/env python3
"""Construye diccionario.sqlite a partir de volcados JSONL de Wiktionary (kaikki.org / wiktextract).

Fuentes (licencia CC BY-SA 4.0 y GFDL, Wiktionary):
  es-es  Wiktionary en español, palabras en español  (definiciones en español)
  en-en  Wiktionary en inglés, palabras en inglés    (definiciones en inglés)
  es-en  Wiktionary en inglés, palabras en español   (definiciones en inglés; sobre todo para resolver formas flexionadas)

Uso: python construir.py SALIDA.sqlite fuente=ORIGEN [fuente=ORIGEN ...]
  ORIGEN: archivo .jsonl, archivo .jsonl.gz, URL, o "web" para leer al vuelo la versión comprimida
  de kaikki.org sin guardar nada (es-es ~109 MB, es-en ~103 MB, en-en ~534 MB de transferencia).
  Ejemplo sin descarga previa:  python construir.py diccionario.sqlite es-es=web es-en=web en-en=web
"""
import gzip
import io
import json
import sqlite3
import sys
import time
import unicodedata

MAX_SENSES = 12
MAX_EXAMPLES = 1
LANG_OF_SOURCE = {"es-es": "es", "en-en": "en", "es-en": "es"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).strip().lower()
    return s.replace("’", "'").replace("ʼ", "'")


def sin_tildes(s: str) -> str:
    # quita tildes pero conserva la ñ
    s = s.replace("ñ", "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", s).replace("\0", "ñ")


def resumen(d: dict) -> dict | None:
    senses = []
    lemas = set()
    for s in d.get("senses", []):
        gl = s.get("glosses") or []
        if not gl:
            continue
        item = {"g": " — ".join(gl[-2:]) if len(gl) > 1 else gl[0]}
        tags = [t for t in (s.get("tags") or []) if t not in ("form-of",)]
        raw = s.get("raw_tags") or []
        topics = s.get("topics") or []
        etiquetas = (raw + tags + topics)[:4]
        if etiquetas:
            item["t"] = etiquetas
        ex = []
        for e in (s.get("examples") or [])[:MAX_EXAMPLES]:
            txt = e.get("text") if isinstance(e, dict) else None
            if txt and len(txt) < 300:
                ex.append(txt)
        if ex:
            item["e"] = ex
        fo = [f.get("word") for f in (s.get("form_of") or []) + (s.get("alt_of") or []) if f.get("word")]
        if fo:
            item["f"] = fo
            lemas.update(fo)
        senses.append(item)
        if len(senses) >= MAX_SENSES:
            break
    if not senses:
        return None
    ipa = None
    for snd in d.get("sounds") or []:
        if snd.get("ipa"):
            ipa = snd["ipa"]
            break
    out = {"w": d["word"], "p": d.get("pos_title") or d.get("pos"), "s": senses}
    if ipa:
        out["i"] = ipa
    return out, lemas


def formas(d: dict):
    """Formas flexionadas que la entrada declara (plural, conjugaciones...)."""
    for f in d.get("forms") or []:
        form = f.get("form")
        tags = f.get("tags") or []
        if not form or "table-tags" in tags or "inflection-template" in tags or "romanization" in tags:
            continue
        if " " in form.strip() and len(form) > 40:
            continue
        yield form


URLS = {  # versiones comprimidas de kaikki.org: se leen al vuelo, sin guardar el volcado
    "es-es": "https://kaikki.org/eswiktionary/Espa%C3%B1ol/kaikki.org-dictionary-Espa%C3%B1ol.jsonl.gz",
    "es-en": "https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl.gz",
    "en-en": "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz",
}


def abrir(origen: str):
    """Archivo .jsonl, archivo .jsonl.gz, URL, o 'web' (URL por defecto de esa fuente)."""
    if origen.startswith(("http://", "https://")):
        import urllib.request
        crudo = urllib.request.urlopen(origen, timeout=60)
        if origen.endswith(".gz"):
            crudo = gzip.GzipFile(fileobj=crudo)
        return io.TextIOWrapper(crudo, encoding="utf-8")
    if origen.endswith(".gz"):
        return gzip.open(origen, "rt", encoding="utf-8")
    return open(origen, encoding="utf-8")


def construir(salida: str, fuentes: list[tuple[str, str]]):
    db = sqlite3.connect(salida)
    db.executescript(
        """
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE IF NOT EXISTS entradas(id INTEGER PRIMARY KEY, fuente TEXT, lang TEXT, clave TEXT, datos TEXT);
        CREATE TABLE IF NOT EXISTS formas(lang TEXT, clave TEXT, lema TEXT, fuente TEXT);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        """
    )
    for fuente, archivo in fuentes:
        lang = LANG_OF_SOURCE[fuente]
        db.execute("DELETE FROM entradas WHERE fuente=?", (fuente,))
        db.execute("DELETE FROM formas WHERE fuente=?", (fuente,))
        t0 = time.time()
        n = e = f = 0
        lote_e, lote_f = [], []
        with abrir(archivo) as fh:
            for linea in fh:
                n += 1
                try:
                    d = json.loads(linea)
                except json.JSONDecodeError:
                    continue
                if d.get("lang_code") != lang or not d.get("word"):
                    continue
                r = resumen(d)
                if not r:
                    continue
                datos, _ = r
                clave = norm(d["word"])
                lote_e.append((fuente, lang, clave, json.dumps(datos, ensure_ascii=False, separators=(",", ":"))))
                e += 1
                for form in formas(d):
                    k = norm(form)
                    if k != clave:
                        lote_f.append((lang, k, d["word"], fuente))
                        f += 1
                if len(lote_e) >= 20000:
                    db.executemany("INSERT INTO entradas(fuente,lang,clave,datos) VALUES(?,?,?,?)", lote_e)
                    db.executemany("INSERT INTO formas VALUES(?,?,?,?)", lote_f)
                    lote_e.clear(); lote_f.clear()
                if n % 200000 == 0:
                    print(f"  {fuente}: {n} líneas, {e} entradas, {f} formas, {time.time()-t0:.0f}s", flush=True)
        db.executemany("INSERT INTO entradas(fuente,lang,clave,datos) VALUES(?,?,?,?)", lote_e)
        db.executemany("INSERT INTO formas VALUES(?,?,?,?)", lote_f)
        db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"fuente:{fuente}", f"{archivo}|{e} entradas|{time.strftime('%Y-%m-%d')}"))
        db.commit()
        print(f"{fuente}: {e} entradas, {f} formas en {time.time()-t0:.0f}s", flush=True)

    print("Índices y claves sin tilde...", flush=True)
    db.create_function("sin_tildes", 1, sin_tildes, deterministic=True)
    db.executescript(
        """
        DROP TABLE IF EXISTS sintilde;
        CREATE TABLE sintilde AS SELECT DISTINCT lang, sin_tildes(clave) AS k, clave FROM entradas WHERE sin_tildes(clave) <> clave;
        DELETE FROM formas WHERE rowid NOT IN (SELECT MIN(rowid) FROM formas GROUP BY lang, clave, lema);
        CREATE INDEX IF NOT EXISTS i_entradas ON entradas(lang, clave);
        CREATE INDEX IF NOT EXISTS i_formas ON formas(lang, clave);
        CREATE INDEX IF NOT EXISTS i_sintilde ON sintilde(lang, k);
        """
    )
    db.commit()
    db.execute("VACUUM")
    db.close()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pares = [tuple(a.split("=", 1)) for a in sys.argv[2:]]
    pares = [(f, URLS[f] if o == "web" else o) for f, o in pares]
    construir(sys.argv[1], pares)

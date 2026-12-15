# cwa-dictionary

**Look up words while you read in [Calibre-Web-Automated](https://github.com/crocodilestick/Calibre-Web-Automated) (CWA).**
Double-click a word in the web EPUB reader (or long-press it on a touch screen) and a small popup shows its definition.
Spanish and English, fully self-hosted, no AI and no cloud services.

*Versión en español más abajo.*

## Features

- **Local dictionaries.** Definitions come from Wiktionary, using the [kaikki.org](https://kaikki.org) (wiktextract) dumps, stored in a read-only SQLite file on your own server.
- **Spanish and English.** The language comes from the book's metadata. ES/EN buttons in the popup switch it, and the choice is remembered per book. If a word is not found, the other language is tried and the popup says so.
- **Finds the dictionary form.** Conjugated and plural forms lead to the base word: *corrieron → correr*, *casas → casa / casar*, *ran → run*. Missing accents are tolerated: *cancion → canción*. Old Spanish enclitic forms work too: *dijéronle → decir*, *levantóse → levantar*.
- **One small service.** A single Python file that uses only the standard library and takes about 15 MB of RAM. It does not log the words you look up.
- **Unobtrusive.** An «Aa?» button in the reader toolbar turns the feature on and off. The popup follows the reader's dark theme.
- **Optional public website.** A «Web pública ↗» link opens the word on the RAE dictionary (Spanish) or Wiktionary (English). That is the only time anything leaves your server, and only when you click it.

## How it works

```
CWA reader page ──(script tag)──> /diccionario/cwa-diccionario.js
      │                                   │
      └──── same origin ────> reverse proxy ──> cwa_diccionario:8080 ──> diccionario.sqlite (read-only)
```

The service is published **on the same origin as CWA** under `/diccionario/`, so no extra port, CORS or login is needed.
CWA itself is not modified beyond two lines in its reader template.

## Install

### 1. Build the dictionary

You need Python 3.10 or later. The dumps are streamed and never written to disk; the download is about 750 MB of compressed data.

```bash
python construir.py diccionario.sqlite es-es=web es-en=web en-en=web
```

The result is about 1 GB. You can build only the parts you need: `es-es=web` alone gives a Spanish-only dictionary, and `en-en=web` alone an English-only one.
Each source also accepts a local `.jsonl` or `.jsonl.gz` file, or any URL.

| Source | Content |
|---|---|
| `es-es` | Spanish Wiktionary, Spanish words, definitions in Spanish |
| `es-en` | English Wiktionary, Spanish words, definitions in English. Used to reach the dictionary form of conjugated words, and as a last resort |
| `en-en` | English Wiktionary, English words, definitions in English |

### 2. Run the service

Copy `servicio/diccionario.py` and `servicio/cwa-diccionario.js` to `app/`, put the database in `datos/`, then use [`deploy/compose.yaml`](deploy/compose.yaml).
Adjust the network name to the one your CWA container uses (`docker network ls`).

```bash
docker compose up -d
```

### 3. Route `/diccionario/` in your reverse proxy

See [`deploy/Caddyfile.example`](deploy/Caddyfile.example) or [`deploy/nginx.example.conf`](deploy/nginx.example.conf).
Check it with `curl https://your-cwa/diccionario/salud`, which should print `ok`.

### 4. Add the script to the CWA reader

1. Copy CWA's template out of the container:
   `docker cp calibre-web-automated:/app/calibre-web-automated/cps/templates/read.html ./read.html`
2. Paste the two lines from [`deploy/read.html.snippet`](deploy/read.html.snippet) right after the `epub-progress.js` script line.
3. Mount the edited copy over the original:
   ```yaml
   volumes:
     - ./read.html:/app/calibre-web-automated/cps/templates/read.html:ro
   ```
4. Restart CWA.

> **When you update CWA**, compare the new `read.html` with your copy and redo the two lines. A stale template can break the reader.
> **When you edit a single-file bind mount**, write in place (`cat new > read.html`), not with `sed -i` or `mv`. Docker follows the original inode.

## Development

```bash
python -m unittest discover -s tests -v   # builds a tiny dictionary from tests/fixtures and tests lookups + HTTP
node --check servicio/cwa-diccionario.js
```

`probar_local.py` runs a local bench with the real CWA reader. Its docstring explains what to copy from the container.

The code, its comments and its identifiers are in Spanish. Issues and pull requests are welcome in **English or Spanish**.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions that would be especially welcome:

- More languages (French, Portuguese, Italian, and so on). Wiktionary has them; the lookup rules are per language.
- Translating the popup's interface text, which is in Spanish for now.
- Testing on phones and tablets, where the long-press gesture has not been verified yet.
- A Word Wise-style mode that underlines rare words in advance.
- A cleaner way to inject the script than a template override, ideally upstream in CWA.

## License

- **Code**: [GPL-3.0-or-later](LICENSE), the same license as Calibre-Web and CWA.
- **Dictionary data**: not included in this repository. When you build it, it comes from Wiktionary under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and GFDL. If you share a built database, keep that attribution and license.

This is an independent community project and is not affiliated with CWA, Calibre or Wikimedia.

---

## En español

**Diccionario para el lector EPUB web de Calibre-Web-Automated.** Haces doble clic en una palabra (o la mantienes pulsada en una pantalla táctil) y aparece su definición en español o en inglés.
Funciona en tu propio servidor, con los volcados de Wiktionary de kaikki.org guardados en una base SQLite. No usa IA ni servicios en la nube.

Para instalarlo:

1. Construye la base con `python construir.py diccionario.sqlite es-es=web es-en=web en-en=web`.
2. Levanta el servicio con `deploy/compose.yaml`.
3. Publica `/diccionario/` en tu proxy, en el mismo origen que CWA.
4. Añade las dos líneas de `deploy/read.html.snippet` al `read.html` de CWA.

Cualquier ayuda es bienvenida, en español o en inglés: probarlo en móviles, añadir más idiomas o mejorar las búsquedas.

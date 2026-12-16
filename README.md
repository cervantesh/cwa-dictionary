# cwa-dictionary

[![CI](https://github.com/cervantesh/cwa-dictionary/actions/workflows/ci.yml/badge.svg)](https://github.com/cervantesh/cwa-dictionary/actions/workflows/ci.yml)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)

**Look up words while you read in [Calibre-Web-Automated](https://github.com/crocodilestick/Calibre-Web-Automated) (CWA).**
Double-click a word in the web EPUB reader (or long-press it on a touch screen) and a small popup shows its definition.
English, Spanish, French, German, Italian and Portuguese. Fully self-hosted: no AI, no cloud services, nothing logged.

*Resumen en español al final.*

## Features

- **Local dictionaries.** Definitions come from Wiktionary, using the [kaikki.org](https://kaikki.org) (wiktextract) dumps, stored in a read-only SQLite file on your server.
- **Six languages.** Each language uses its own Wiktionary first, with definitions in that language. English Wiktionary is used to find the dictionary form of inflected words.
- **Finds the dictionary form.**
  - Conjugations and plurals: *corrieron → correr*, *ran → run*, *Häuser → Haus*, *allions → aller*.
  - Elision and attached pronouns: *l'homme*, *dell'anno*, *disse-lhe*, *dijéronle*.
  - Possessives and old spellings: *cousin's*, *echallo*, *veníades*, *difficil*, *rimaner*.
  - German compounds: *Notenpult → Pult*.
  - Missing accents: *cancion → canción*.
- **Follows the book.** The lookup language comes from the book's metadata, and ISO codes like `fre` and `deu` work. Buttons in the popup switch language, and the choice is remembered per book. If a word is not found, the other installed languages are tried, and the popup says so.
- **Translated interface.** The popup text follows the browser's language. It also follows the reader's dark theme, and the «Aa?» button in the toolbar turns it on and off.
- **Small and safe.** The service is standard-library Python and uses about 15 MB of RAM. It is read-only, runs unprivileged and needs no published port.
- **Measured.** Every release reports the share of 500 random words from public-domain books that the dictionary finds in the book's own language. Measured for v0.2.0: English 100% (*Pride and Prejudice*), French 99.6% (*Les Misérables*), German 99.6% (*Die Verwandlung*), Spanish 96.2% (*Don Quijote*), Italian 95.0% (*I promessi sposi*), Portuguese 95.0% (*Dom Casmurro*).

A «Public website ↗» link in the popup (RAE for Spanish, Wiktionary for the others) is the only thing that leaves your server, and only when you click it.

## Accessibility

- **Keyboard:**
  - Select a word in the book and press **D** to define it. To select with the keyboard, turn on caret browsing with **F7**.
  - Press **D** with nothing selected to type any word.
  - Focus moves into the popup, **Tab** moves through its controls, and **Esc** closes it and returns focus to the book.
- **Screen readers:** the popup is a labelled dialog, and each definition is announced when it arrives.
- **Contrast and touch:** text meets WCAG AA contrast in the light and dark themes, and the controls are large enough to tap.
- **Tests:** CI checks all of the above in a real browser.

The gesture on real phones and tablets still needs confirming ([#5](https://github.com/cervantesh/cwa-dictionary/issues/5)), so reports are welcome.

## How it works

```
CWA reader page ── <script> ──> /dictionary/cwa-dictionary.js
       │                                  │
       └──── same origin ────> reverse proxy ──> cwa_dictionary:8080 ──> dictionary.sqlite (read-only)
```

The service sits **on the same origin as CWA** under `/dictionary/`, so it needs no extra port, CORS or login.

## Quick start (Docker)

You need CWA running behind a reverse proxy (Caddy, nginx, Traefik…) and Docker Compose.

```bash
mkdir cwa-dictionary && cd cwa-dictionary
curl -fsSLO https://raw.githubusercontent.com/cervantesh/cwa-dictionary/main/deploy/compose.yaml
mkdir data
# edit compose.yaml: the CWA network name, and the languages in the "download" service
docker compose run --rm download   # fetches and verifies the prebuilt dictionaries
docker compose up -d dictionary
```

Then do two things:

1. **Route `/dictionary/` to the container** in your reverse proxy. See [`deploy/Caddyfile.example`](deploy/Caddyfile.example) or [`deploy/nginx.example.conf`](deploy/nginx.example.conf).
   Check it with `curl https://your-cwa/dictionary/health`, which prints `ok`.
2. **Load the script in the reader**, with one of the options below.

### Loading the script in the reader

| Option | Best for | How |
|---|---|---|
| **nginx `sub_filter`** | nginx users | The proxy adds the script tag to the reader page as it passes through. CWA is not touched. See [`deploy/nginx.example.conf`](deploy/nginx.example.conf). |
| **Userscript** | Any proxy, few readers | Install [`deploy/cwa-dictionary.user.js`](deploy/cwa-dictionary.user.js) in Tampermonkey or Violentmonkey and set `@match` to your CWA address. It applies only to browsers that have it installed. |
| **Template override** | Any proxy, every reader | See the steps below. |

Steps for the template override:

1. Copy CWA's template out of the container:
   `docker cp calibre-web-automated:/app/calibre-web-automated/cps/templates/read.html ./read.html`
2. Paste the two lines of [`deploy/read.html.snippet`](deploy/read.html.snippet) after the `epub-progress.js` script line.
3. Mount the edited file over the original:
   `- ./read.html:/app/calibre-web-automated/cps/templates/read.html:ro`
4. Restart CWA. After every CWA update, redo the edit on the new `read.html`.

When you edit a single-file bind mount, write in place (`cat new > read.html`), not with `sed -i` or `mv`, because Docker follows the original inode.

## Languages

| Code | Language | Main source | Inflected forms from | Wiktionary dumps (compressed) |
|---|---|---|---|---|
| `en` | English | English Wiktionary | — | ~530 MB |
| `es` | Spanish | Spanish Wiktionary | English Wiktionary | ~210 MB |
| `fr` | French | French Wiktionary | English Wiktionary | ~460 MB |
| `de` | German | German Wiktionary | English Wiktionary | ~410 MB |
| `it` | Italian | Italian Wiktionary | English Wiktionary | ~120 MB |
| `pt` | Portuguese | Portuguese Wiktionary | English Wiktionary | ~95 MB |

Install only the languages you read. Adding a language is a good first contribution: see [CONTRIBUTING.md](CONTRIBUTING.md#adding-a-language).

## Building the dictionary yourself

Instead of downloading a release, you can build from the Wiktionary dumps. This needs Python 3.10 or later. The dumps are streamed and never written to disk.

```bash
python -m cwa_dictionary.build dictionary.sqlite es en            # or: docker compose run --rm download, with the build command
python -m cwa_dictionary.build dictionary.sqlite es-es=es.jsonl.gz # a local file or URL for one source
python -m cwa_dictionary.download dictionary.sqlite fr --release v0.2.0
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `DICTIONARY_DB` | `/data/dictionary.sqlite` | Path to the database |
| `DICTIONARY_PORT` | `8080` | Port the service listens on |
| `DICTIONARY_HOST` | `0.0.0.0` | Address it binds to |

## HTTP API

| Request | Answer |
|---|---|
| `GET /api/define?word=corrieron&lang=es` | `{"query", "lang", "blocks": [{"word", "via", "entries": [{"source", "w", "p", "i", "s": [{"g", "t", "e", "f"}]}]}], "notice"?}` |
| `GET /api/languages` | `{"version", "languages": [{"code", "name", "iso"}]}` |
| `GET /cwa-dictionary.js` | The popup script |
| `GET /health` | `ok` |

The fields inside an entry are kept short because they are stored for millions of words:

- `w`: the word
- `p`: part of speech
- `i`: IPA pronunciation
- `s`: senses, each with:
  - `g`: gloss
  - `t`: tags
  - `e`: examples
  - `f`: the dictionary forms it is a form of

## Troubleshooting

| Symptom | Check |
|---|---|
| No «Aa?» button in the reader | The script is not loaded. Look for `cwa-dictionary.js` in the browser's network tab, and check the template, `sub_filter` or userscript. |
| The popup says it could not reach the dictionary | Open `https://your-cwa/dictionary/health`. If it fails, the proxy route or the container is wrong (`docker logs cwa_dictionary`). |
| The service answers 503 | The database is missing or unreadable at `DICTIONARY_DB`. Run the download again, and check that the file is readable by uid 65534. |
| Words are looked up in the wrong language | The book's language metadata is missing or wrong. Use the language buttons; the choice is remembered per book. |
| It stopped working after updating CWA | With the template override, redo the edit on the new `read.html`. |
| `sub_filter` does nothing | Compression from CWA must be off for that location (`proxy_set_header Accept-Encoding "";`). |

## Upgrading

1. Read [CHANGELOG.md](CHANGELOG.md).
2. Pull the new image: `docker compose pull && docker compose up -d dictionary`.
3. If the changelog says the database format changed, run `docker compose run --rm download` again.

## Development

```bash
pip install -r requirements-dev.txt && python -m playwright install chromium
python -m coverage run -m unittest discover -s tests && python -m coverage report   # unit, HTTP and browser tests
ruff check .
python tools/measure_accuracy.py dictionary.sqlite --misses                         # needs a full database
python tools/dev_server.py                                                          # the real CWA reader, locally
```

## Contributing

Contributions are welcome, whether they are code, translations, test reports from your device, or new languages. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md).
Issues labelled [`good first issue`](https://github.com/cervantesh/cwa-dictionary/labels/good%20first%20issue) are a good place to begin.
To learn how decisions are made, see [GOVERNANCE.md](GOVERNANCE.md).

## License

- **Code**: [GPL-3.0-or-later](LICENSE), the same license as Calibre-Web and CWA.
- **Dictionary data**: built from Wiktionary under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and GFDL. The popup shows this attribution. If you redistribute a built database, keep the attribution and the license.

This is an independent community project, not affiliated with CWA, Calibre, kaikki.org or Wikimedia.

---

## Resumen en español

Diccionario para el lector EPUB web de Calibre-Web-Automated. Haces doble clic en una palabra (o la mantienes pulsada en una pantalla táctil) y ves su definición. Funciona en inglés, español, francés, alemán, italiano y portugués.
Todo se ejecuta en tu servidor, con datos libres de Wiktionary. No usa IA ni servicios en la nube.

Para instalarlo:

1. Descarga `deploy/compose.yaml` y elige tus idiomas.
2. Ejecuta `docker compose run --rm download` y después `docker compose up -d dictionary`.
3. Publica `/dictionary/` en tu proxy.
4. Carga el script en el lector, con `sub_filter` de nginx, el userscript o la plantilla.

Toda ayuda es bienvenida, en cualquiera de estos idiomas.

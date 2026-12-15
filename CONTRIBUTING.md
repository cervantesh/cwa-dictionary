# Contributing

Thanks for wanting to help! Issues and pull requests are welcome in **English or Spanish**.

## Ground rules

- `main` is protected: every change goes through a pull request, and CI must pass before it is merged.
- Keep each pull request to one self-contained change, and explain *why* in its description.
- Add or update a test in `tests/` when you change lookup behaviour. The fixtures in `tests/fixtures/` are tiny hand-written wiktextract lines, and you can add your own.
- Do not commit dictionary databases, Wiktionary dumps, CWA assets or EPUB files. `.gitignore` already excludes them.
- The service must keep working with **only the Python standard library**, read-only and as an unprivileged user. Any new dependency needs a good reason.
- Privacy is a feature. Do not add logging of the words people look up, analytics, or calls to external services, except links the user clicks on purpose.
- No AI or cloud APIs for definitions or translations. The point of the project is local, free-licensed data.

## Setup

```bash
python -m unittest discover -s tests -v
node --check servicio/cwa-diccionario.js
```

To try it against the real reader, see the docstring of `probar_local.py`.

## Code style

The code, its comments and its identifiers are in Spanish, so please follow the style of the file you are editing. Keep functions small and readable.
Python 3.10 or later.

## Adding a language

1. Add the kaikki.org source to `URLS` and `LANG_OF_SOURCE` in `construir.py`.
2. Teach `definir()` in `servicio/diccionario.py` which sources to search for that language. Inflection and clitic rules are language-specific.
3. Add the language button and its public-web link in `servicio/cwa-diccionario.js`.
4. Add fixtures and tests.

## Reporting security issues

Do not open a public issue. See [SECURITY.md](SECURITY.md).

By contributing you agree that your contribution is licensed under GPL-3.0-or-later and that you follow the [Code of Conduct](CODE_OF_CONDUCT.md).

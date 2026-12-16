# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [semantic versioning](https://semver.org).

## [0.2.0] - 2026-12-15

### Added
- French, German, Italian and Portuguese, next to Spanish and English. Each language uses its own Wiktionary, plus English Wiktionary to reach the dictionary form of inflected words.
- Language-specific rules:
  - French and Italian elision (*l'homme*, *dell'anno*).
  - Italian truncated words and attached pronouns (*rimaner*, *stuzzicarlo*).
  - Portuguese hyphenated pronouns and pre-1943 spellings (*disse-lhe*, *difficil*).
  - German compounds (*Notenpult*).
  - English possessives (*cousin's*).
  - Old Spanish spellings (*echallo*, *veníades*).
- The popup interface is translated into the six languages and follows the browser's language. The language buttons list the languages installed in the database.
- Container image `ghcr.io/cervantesh/cwa-dictionary` for amd64, arm64 and arm/v7.
- Prebuilt per-language dictionaries on every release, verified with SHA256SUMS, and `python -m cwa_dictionary.download` to fetch and merge them.
- Two ways to load the script without editing CWA's template: an nginx `sub_filter` snippet and a userscript.
- `GET /api/languages`, `HEAD` support, and `/health`.
- Browser tests (Playwright), coverage reporting, linting, a container smoke test in CI, and an accuracy report measured on real book words at every release.
- Governance, maintainers, roadmap and support documents.

### Changed
- **Breaking:** the code, files, HTTP API, JSON fields and database schema are now in English.
  - The service moved to the `cwa_dictionary` package.
  - The API is now `/api/define?word=&lang=`, and responses use `blocks`, `word`, `entries` and `notice`.
  - Environment variables are now `DICTIONARY_DB` and `DICTIONARY_PORT`.
  - **Rebuild or download the database after upgrading.**
- The default URL prefix is `/dictionary/`. The script still works under any prefix, and `/cwa-diccionario.js` and `/salud` keep working for v0.1 deployments.

## [0.1.0] - 2026-12-15

### Added
- First public version: a double-click popup in the CWA EPUB reader with Spanish and English definitions from a self-hosted Wiktionary database.

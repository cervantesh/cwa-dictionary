# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [semantic versioning](https://semver.org).

## [0.3.1] - 2026-12-17

### Fixed
- Wiktionary usage notes such as "also used as a noun" arrived as a bare English tag. On a Spanish adjective this showed as "[noun]". The popup now shows them in the interface language ("[también sustantivo]", "[also a noun]"), and drops them when they only repeat the entry's own part of speech.

## [0.3.0] - 2026-12-15

### Added
- Keyboard use. With the reader focused:
  - Select a word (for example with caret browsing, F7) and press **D** to define it.
  - Press **D** with nothing selected to open a field where you can type any word.
  - Focus moves into the popup, and **Esc** returns it to the book.
  - The «Aa?» toggle works with Enter and Space.
- Screen readers: the definition is announced through a polite live region, and the dialog is labelled by its word.
- A search field in every popup, to look up another spelling or any word.
- Accessibility tests in the browser: keyboard flow, focus return, announcements, WCAG AA contrast in the light and dark themes, and touch target size.

### Changed
- Muted text uses colors that meet WCAG AA contrast instead of transparency.
- Buttons and links in the popup are at least 28 px tall, and the close button is 32 px, for touch.
- A lookup made with the mouse or by touch no longer moves the focus, so the arrow keys keep turning pages.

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

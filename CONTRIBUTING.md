# Contributing

Thanks for wanting to help! You can write issues and pull requests in English, Spanish, French, German, Italian or Portuguese. Code is always written in English.

## Ways to help

- **Use it and report back.** Reports of what works, and what does not, on your device, browser or proxy are valuable. Phones and tablets are especially useful to hear about.
- **Translate the popup.** The strings are in `STRINGS` in `cwa_dictionary/static/cwa-dictionary.js`.
- **Add a language** (see below).
- **Improve accuracy.** Run `tools/measure_accuracy.py --misses` and teach the lookup the patterns it misses.
- Look at [`good first issue`](https://github.com/cervantesh/cwa-dictionary/labels/good%20first%20issue) and the [roadmap](ROADMAP.md).

## Ground rules

- `main` is protected. Every change goes through a pull request, and CI must pass (lint, unit tests on Python 3.10 to 3.13, browser tests with coverage of at least 90%, and a container smoke test).
- Keep each pull request to one self-contained change, and explain *why* in its description.
- Add or update tests for behaviour changes. The fixtures in `tests/fixtures/` are tiny, hand-written wiktextract lines; add your own.
- Do not commit dictionary databases, Wiktionary dumps, CWA assets or EPUB files. `.gitignore` excludes them.
- **Code is in English**: identifiers, file names, comments, commit messages, API fields. Interface text is translated through `STRINGS`.
- The service must keep working with **only the Python standard library**, read-only, as an unprivileged user.
- Privacy is a feature. Do not log looked-up words, add analytics, or call external services, except links the reader clicks on purpose.
- No AI or cloud APIs for definitions or translations. The project relies on local, free-licensed data.

The principles behind these rules, and how to change them, are in [GOVERNANCE.md](GOVERNANCE.md).

## Setup

```bash
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m coverage run -m unittest discover -s tests && python -m coverage report
ruff check .
```

To try it against the real reader, see the docstring of `tools/dev_server.py`.

## Project layout

| Path | What it is |
|---|---|
| `cwa_dictionary/languages.py` | The language registry and its kaikki.org sources |
| `cwa_dictionary/build.py` | Builds and merges the SQLite database from wiktextract JSONL |
| `cwa_dictionary/download.py` | Fetches and verifies prebuilt per-language databases from a release |
| `cwa_dictionary/service.py` | The HTTP service and the lookup strategy |
| `cwa_dictionary/morphology.py` | Language-specific rewrites (clitics, elision, possessives, old spellings) |
| `cwa_dictionary/static/cwa-dictionary.js` | The popup injected into the reader |
| `tests/` | Unit, HTTP, download and browser tests, plus the word samples used to measure accuracy |
| `deploy/` | Compose file, proxy examples, template snippet and userscript |

## Adding a language

1. Add an entry to `LANGUAGES` in `cwa_dictionary/languages.py`, with its kaikki.org URLs. They must exist: open them in a browser first.
2. If the language needs rewrites (elision, clitics, compounds…), add them to `cwa_dictionary/morphology.py` and to `candidates()`.
3. Add its interface strings to `STRINGS` in `cwa_dictionary/static/cwa-dictionary.js`.
4. Add fixtures (`tests/fixtures/<lang>-<lang>.jsonl`), list them in `tests/support.py`, and add lookup tests.
5. Add `tests/accuracy/words-<lang>.txt`: 500 random words from a public-domain book, in the format of the existing files.
6. Add the language to the release workflow matrix and to the README table.

## Releasing

Maintainers only.

1. Update `__version__` in `cwa_dictionary/__init__.py`, `pyproject.toml` and the userscript, and add a section to `CHANGELOG.md`. Merge that in a pull request.
2. Tag the merge commit and push the tag: `git tag v0.2.0 && git push origin v0.2.0`.
3. The release workflow then:
   - checks that the tag matches the version;
   - builds the per-language dictionaries and measures their accuracy;
   - publishes the multi-architecture image to GHCR;
   - creates the GitHub release with the dictionaries, `SHA256SUMS` and the accuracy report.

## Reporting security issues

Do not open a public issue. See [SECURITY.md](SECURITY.md).

By contributing, you agree that your contribution is licensed under GPL-3.0-or-later and that you will follow the [Code of Conduct](CODE_OF_CONDUCT.md).

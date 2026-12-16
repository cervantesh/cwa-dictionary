#!/usr/bin/env python3
"""Share of a sample of real book words that the dictionary finds in the book's own language.

Usage: python tools/measure_accuracy.py DICTIONARY.sqlite [--min LANG=RATIO ...] [--misses]

Word samples live in tests/accuracy/words-<lang>.txt. Needs a full database, not the test fixture one.
Exits with status 1 when a language is below its minimum (defaults below).
"""
import argparse
import glob
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "tests", "accuracy")
DEFAULT_MINIMUMS = {"en": 0.98, "es": 0.94, "fr": 0.97, "de": 0.97, "it": 0.93, "pt": 0.93}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("db")
    parser.add_argument("--min", action="append", default=[], metavar="LANG=RATIO")
    parser.add_argument("--misses", action="store_true", help="list the words that were not found")
    args = parser.parse_args(argv)
    minimums = dict(DEFAULT_MINIMUMS)
    for item in args.min:
        lang, ratio = item.split("=")
        minimums[lang] = float(ratio)
    os.environ["DICTIONARY_DB"] = os.path.abspath(args.db)
    sys.path.insert(0, ROOT)
    from cwa_dictionary import service

    ok = True
    installed = service.installed_languages()
    for path in sorted(glob.glob(os.path.join(SAMPLES, "words-*.txt"))):
        lang = os.path.basename(path)[len("words-"):-len(".txt")]
        if lang not in installed:
            print(f"{lang}: skipped, not in this database")
            continue
        with open(path, encoding="utf-8") as fh:
            words = [w.strip() for w in fh if w.strip() and not w.startswith("#")]
        started = time.perf_counter()
        misses, elsewhere = [], 0
        for word in words:
            result = service.define(word, lang)
            if not result["blocks"]:
                misses.append(word)
            elif result.get("notice") == "other_language":  # not counted as found: likely a different word
                misses.append(word)
                elsewhere += 1
        per_word = (time.perf_counter() - started) * 1000 / len(words)
        ratio = 1 - len(misses) / len(words)
        minimum = minimums.get(lang, 0.0)
        print(f"{lang}: {ratio:.1%} found ({len(words) - len(misses)}/{len(words)}), {elsewhere} of the misses only in another language, "
              f"{per_word:.1f} ms per word, minimum {minimum:.0%}")
        if args.misses and misses:
            print("   not found:", ", ".join(misses))
        ok &= ratio >= minimum
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

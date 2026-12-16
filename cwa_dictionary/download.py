"""Download prebuilt dictionaries from a GitHub release instead of building them.

Usage:
  python -m cwa_dictionary.download OUTPUT.sqlite LANGUAGE [...] [--release TAG] [--repo OWNER/NAME]

Each release carries one compressed database per language (cwa-dictionary-<lang>.sqlite.gz) and a SHA256SUMS
file. The files are verified against SHA256SUMS and merged into OUTPUT. Examples:
  python -m cwa_dictionary.download dictionary.sqlite es en
  python -m cwa_dictionary.download /data/dictionary.sqlite fr --release v0.2.0
"""
import argparse
import gzip
import hashlib
import os
import shutil
import sys
import tempfile
import urllib.request

from .build import merge
from .languages import LANGUAGES

REPOSITORY = "cervantesh/cwa-dictionary"
CHUNK = 1 << 20


def asset_name(lang: str) -> str:
    return f"cwa-dictionary-{lang}.sqlite.gz"


def release_url(repo: str, release: str, name: str, server: str = "https://github.com") -> str:
    if release == "latest":
        return f"{server}/{repo}/releases/latest/download/{name}"
    return f"{server}/{repo}/releases/download/{release}/{name}"


def fetch(url: str, path: str) -> str:
    """Save url to path and return its SHA-256."""
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as response, open(path, "wb") as out:
        while chunk := response.read(CHUNK):
            digest.update(chunk)
            out.write(chunk)
    return digest.hexdigest()


def parse_checksums(text: str) -> dict[str, str]:
    sums = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2:
            sums[parts[1].lstrip("*")] = parts[0].lower()
    return sums


def download(output: str, langs: list[str], release="latest", repo=REPOSITORY, server="https://github.com", log=print) -> None:
    for lang in langs:
        if lang not in LANGUAGES:
            raise ValueError(f"unknown language {lang!r}; languages: {', '.join(LANGUAGES)}")
    tmp = tempfile.mkdtemp(prefix="cwa-dictionary-")
    try:
        sums_path = os.path.join(tmp, "SHA256SUMS")
        fetch(release_url(repo, release, "SHA256SUMS", server), sums_path)
        with open(sums_path, encoding="utf-8") as fh:
            sums = parse_checksums(fh.read())
        parts = []
        for lang in langs:
            name = asset_name(lang)
            if name not in sums:
                raise ValueError(f"{name} is not listed in the release's SHA256SUMS")
            compressed = os.path.join(tmp, name)
            log(f"downloading {name}...")
            if fetch(release_url(repo, release, name, server), compressed) != sums[name]:
                raise ValueError(f"{name}: checksum mismatch, refusing to use it")
            part = compressed[: -len(".gz")]
            with gzip.open(compressed, "rb") as src, open(part, "wb") as dst:
                shutil.copyfileobj(src, dst, CHUNK)
            os.remove(compressed)
            parts.append(part)
        merge(output, parts, log)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Download prebuilt dictionaries from a GitHub release.")
    parser.add_argument("output")
    parser.add_argument("languages", nargs="+", metavar="LANGUAGE", help=", ".join(LANGUAGES))
    parser.add_argument("--release", default="latest", help="release tag (default: latest)")
    parser.add_argument("--repo", default=REPOSITORY)
    parser.add_argument("--server", default="https://github.com", help="mirror serving the same release layout")
    args = parser.parse_args(argv)
    try:
        download(args.output, args.languages, args.release, args.repo, args.server)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

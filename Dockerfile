# cwa-dictionary service image. The dictionary database is not included: mount it at /data/dictionary.sqlite
# (see deploy/compose.yaml, which can download a prebuilt one).
FROM python:3.12-alpine@sha256:e064671ca452259bab50e8e2c7bd896e39e9a343bb06ca25234adf6fe18d0fc7

LABEL org.opencontainers.image.source="https://github.com/cervantesh/cwa-dictionary" \
      org.opencontainers.image.description="Self-hosted Wiktionary definitions for the Calibre-Web-Automated EPUB reader" \
      org.opencontainers.image.licenses="GPL-3.0-or-later"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DICTIONARY_DB=/data/dictionary.sqlite \
    DICTIONARY_PORT=8080

WORKDIR /app
COPY cwa_dictionary/ /app/cwa_dictionary/

# Unprivileged user; the service only reads /data.
USER 65534:65534
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"]
# -s -E: ignore user site-packages and PYTHON* variables; -m runs from /app, which holds only this package
ENTRYPOINT ["python", "-s", "-E", "-m"]
CMD ["cwa_dictionary.service"]

# Security policy

## Reporting a vulnerability

Please report security problems **privately** through
[GitHub private vulnerability reporting](https://github.com/cervantesh/cwa-dictionary/security/advisories/new).
Do not open a public issue for them. You should get a reply within a week.

## Scope

The service is designed to run with these properties:

- Read-only, as an unprivileged user, with no published ports.
- Reachable only through the same reverse proxy that serves CWA.
- It does not log the words looked up, and it calls no external service.

Please report anything that breaks these properties, along with any injection, path traversal or XSS through the popup.
Only the latest release on `main` is supported.

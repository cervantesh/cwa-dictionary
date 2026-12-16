# Governance

cwa-dictionary is a small community project. This page says how decisions are made and how to take part in them.

## Roles

- **Users** run it and report what works and what does not. That is already a contribution.
- **Contributors** send issues, pull requests, reviews, translations or test reports.
- **Maintainers** review and merge pull requests, publish releases and enforce the [Code of Conduct](CODE_OF_CONDUCT.md).
  They are listed in [MAINTAINERS.md](MAINTAINERS.md).

## How decisions are made

1. Most changes are decided in the pull request itself. A maintainer merges it once CI passes and the review threads are resolved.
2. For larger changes, open an issue labelled `proposal` first. Examples: a new dependency, a change to the database format or the HTTP API, a new way to load the script, or dropping a language.
   The proposal stays open for at least **7 days** so people in other time zones can comment.
3. Maintainers aim for consensus. When there is none, the lead maintainer decides and writes down why in the issue.
4. Decisions that affect users are recorded in [CHANGELOG.md](CHANGELOG.md).

## Non-negotiable principles

Changing any of these needs a `proposal` issue and agreement from every maintainer:

- **Self-hosted and private.** Lookups never leave the user's server. No telemetry, no analytics, and no logging of the words looked up.
- **Free data.** Definitions come from free-licensed sources, Wiktionary today, with their attribution shown. No AI or cloud APIs generate or translate definitions.
- **Small and safe to run.** The service stays standard-library Python, read-only, unprivileged, with no published port required.

## Becoming a maintainer

After several merged contributions or useful reviews, a contributor can be invited, or can ask in an issue.
The existing maintainers decide together. Maintainers who are inactive for a year are moved to an "emeritus" list, with thanks.

## Releases

Releases follow [semantic versioning](https://semver.org) and are cut by pushing a `vX.Y.Z` tag that matches `cwa_dictionary.__version__`.
The release workflow publishes the container image, the prebuilt dictionaries and an accuracy report. See [CONTRIBUTING.md](CONTRIBUTING.md#releasing).
While the version is `0.x`, minor versions may change the database format; the changelog says when a rebuild or new download is needed.

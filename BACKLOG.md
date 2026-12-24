# Backlog

Open items only. Closed items are in [`CHANGELOG.md`](CHANGELOG.md), the decision
records in `docs/adr/` and Git history.

## Open

- **Redirect from plain HTTP** (the rest of B-02 in `audit/`). GitHub serves
  `github.io` sites over HTTPS automatically; the redirect depends on the
  "Enforce HTTPS" setting, which only the owner can read in the Pages settings.
- **Legal facts.** The notice makes no categorical ECG exemption or comprehensive
  GDPR claim, and it does not describe e-mail correspondence. Confirm applicability
  separately, and establish the mail provider, retention and any transfer first.
- **Assistive technology and Safari.** The current layout was measured in Chromium,
  Firefox and WebKitGTK on Linux. A session with a screen reader and one with Safari
  itself are still missing.
- **Unused files.** No page uses `fonts/dm-mono-latin-500-normal.woff2`,
  `fonts/dm-mono-latin-ext-500-normal.woff2` or `favicon-32.png`, and none is
  published. Deleting them is the owner's decision; Git history keeps them.
- **HTML validator dependencies.** The gate pins the validator, but npx resolves the
  packages it depends on again whenever its cache is empty. A lockfile would fix them.
- **`security.txt`** expires on 2027-09-30. See
  [the runbook](docs/operations/publication.md#renew-securitytxt).

## Verified on 2026-12-24

- Repository settings, read through the GitHub API: secret scanning, push protection
  and private vulnerability reporting are on, and a ruleset protects `main`.
- A gitleaks 8.30.1 scan of the complete history of `main` (255 commits) found no
  secrets. Pull request refs were not part of the scan.

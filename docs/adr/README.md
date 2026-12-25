# Architecture decision records

MADR-style records, numbered `NNNN-title.md`. Statuses: proposed,
accepted, superseded. Backfilled records (0002 to 0006) document
decisions that predate the log; each marks what is evidence and what is
unknowable. See ADR 0001 for the process. Records are not rewritten: later
changes are appended as dated amendments. Older records cite conventions in
CLAUDE.md that now live in AGENTS.md.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions as ADRs | accepted | 2026-06-12 |
| [0002](0002-plain-html-css-with-no-build-step.md) | Plain HTML/CSS with no build step, framework, or bundler | accepted, amended | 2026-06-12 (backfilled) |
| [0003](0003-self-hosted-fonts-no-third-party-requests.md) | Self-hosted fonts; no third-party requests | accepted, amended | 2026-06-12 (backfilled) |
| [0004](0004-github-pages-hosting-from-repo-root.md) | GitHub Pages hosting from the repo root, Jekyll disabled | superseded by 0011 | 2026-06-12 (backfilled) |
| [0005](0005-single-shared-stylesheet-with-page-scoped-extras.md) | Single shared stylesheet plus page-unique head styles | accepted, amended | 2026-06-12 (backfilled) |
| [0006](0006-renovate-for-dependency-automation.md) | Renovate (best-practices preset) for dependency automation | accepted, amended | 2026-06-04 (backfilled) |
| [0007](0007-meta-csp-for-github-pages.md) | Meta CSP on every page, hashes for inline scripts | accepted, amended | 2026-06-12 |
| [0008](0008-prune-or-regenerate-orphaned-binary-assets.md) | Prune or regenerate orphaned portrait and font binaries | accepted | 2026-06-12 |
| [0009](0009-ci-html-validation-on-pull-requests.md) | Run html-validate in CI on pull requests | accepted, amended | 2026-06-12 |
| [0010](0010-enforce-contrast-and-link-budgets-in-ci.md) | Enforce a contrast budget and link integrity in CI | accepted, amended | 2026-08-05 |
| [0011](0011-allowlisted-publication.md) | Explicitly allowlisted Pages artifact | accepted, amended | 2026-10-24 |
| [0012](0012-evidence-layout-without-scripts.md) | Statement and evidence layout, no scripts | superseded by 0013 | 2026-12-24 |
| [0013](0013-plain-personal-page.md) | One plain page about the person | accepted when merged | 2026-12-24 |

The 2026-06-12 audit's phase 4 fixes were single-line, behavior-
preserving corrections; the one structural follow-up (footers moved out
of `<main>` after review to restore the contentinfo landmark) is
recorded in `audit/03-final-report.md`. None rose to ADR significance,
so no per-fix ADRs exist.

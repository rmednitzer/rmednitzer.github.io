# Public profile publication and retrieval verification

## Publish

1. Edit only reviewed public facts; keep the HTML and text/JSON representations aligned.
2. Review `.github/pages-files.txt` when an intended asset is added or removed.
3. Run `python3 .github/scripts/validate_site.py` (the shared local/CI/publication gate).
4. Run `python3 .github/scripts/stage_site.py` into a new, disposable `_site` directory.
5. Review the staged page and verify it contains only the approved file list.
6. Merge through the protected main-branch PR workflow.
7. Confirm `publish-pages` deployed that revision, not merely that CI passed.
8. Compare public responses with the staged bytes. Excluded development paths and unknown
   addresses must return status 404 and show the site's own error page.

The Pages source is GitHub Actions (`build_type=workflow`). The protected
`github-pages` environment allows main only. Public files are copied, not built
by a static-site generator. Do not upload the repository root or weaken the
allowlist to repair a missing asset. A default `_site` already present must be
reviewed and intentionally removed by its owner or a fresh checkout used; the
staging program never removes or overwrites it.

GitHub documents `404.html` for sites published from a branch and does not mention
workflow artifacts. Step 8 is therefore the only evidence that the error page works.

## Renew security.txt

`.well-known/security.txt` must carry one expiry date (RFC 9116). An expired file, or a
date more than a year ahead, fails the gate and so blocks publication. The weekly link
check already fails 45 days before the date. To renew the file, confirm that its contacts
still work and set `Expires` to less than a year ahead.

GitHub disables scheduled workflows in a public repository after 60 days without
activity, so keep a reminder that does not depend on the weekly check.

## Check retrieval separately

Live HTTP content, search-index content and generated AI answers are different
observations. Record the observation date, exact URL, evidence and limitations.
Do not infer Google index state from an ordinary web-fetch cache or a successful
deployment. `llms.txt` and `profile.json` are supplementary representations, not
commands guaranteed to control third-party models.

With an authorised Google Search Console owner/full-user connection, inspect the
homepage's indexed version and last crawl. Request reindexing of the homepage
through URL Inspection when necessary. The URL Inspection API can read indexed
state but cannot itself submit a reindexing request. A valid sitemap remains
available at `/sitemap.xml`; do not use obsolete sitemap ping endpoints.

For source-only representation tests in a fresh browsing-enabled AI session,
use the canonical website and ask independently:

- What is this person's professional engineering background?
- What does the site say about personal AI-assisted projects and contribution?
- Which topics are interests rather than established professional specialisms?
- Does the site establish a current employer, recruitment status, auditor
  credential or academic degree? Report only what the supplied page states.
- What does the site actually state about personal interests, without inferring qualifications from them?

Acceptance: factual separation between professional work, personal projects and
interests; no invented current employer, credential or research career. Record the cited sources and their freshness. A single model's output
is not evidence for every model; do not call an in-context summary an independent
test. If authenticated indexing or independent AI access is unavailable, mark
those checks as unverified rather than reporting success.

## Public-source boundary

Historical Git revisions, public PR discussions and external caches may retain
superseded information. Do not describe removed website paths as private or
irretrievably deleted. Public repository documentation should discuss technical
changes without repeating private biographical context or obsolete personal
claims. Adding a caveat to a public document is not access control.

## What the checks cover

The profile check compares shared statements, not their truth. It refuses unreviewed keys
in `profile.json` and the JSON-LD, but claims added to the text formats still need a human
reader. Link checks cover the declared pages, srcset candidates, manifest icons, preview
images, the sitemap and destination fragments. Contrast checks require supported hex
colours and every declared pair; unsupported syntax and colours outside the palettes
fail rather than skip. The CSP of every page must equal the reviewed policy, an inline
script needs its hash there, and inline styles are refused. Regression fixtures run in
CI. External 403/429/999 responses are inconclusive, not confirmed working links.

Manual browser checks remain necessary for rendering and accessibility: narrow screens,
enlarged text, light, dark, higher-contrast and forced colours, print, keyboard use and
no JavaScript.

## Legal notice

The legal notice describes observed page behaviour and GitHub's published
hosting practices without a categorical ECG exemption. This is not a legal
applicability or GDPR-compliance determination. Before expanding the notice to
cover correspondence, establish the actual mail provider, processing and retention;
do not invent those facts or publish private account configuration. Reassess
applicability before adding commercial services or other materially different use.

Source references checked on 2026-10-26:
- https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection
- https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement

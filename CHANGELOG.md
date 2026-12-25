# Website changelog

This file records software, layout and publication changes, not a biography.
The canonical public profile is [the website](https://rmednitzer.github.io/).

On 2026-10-24 the owner authorised publication hygiene. Earlier editorial notes
were condensed into the technical summary below so superseded personal wording
is not repeated in the current documentation. Prior revisions remain in Git
history; this is not a history rewrite or an erasure claim.

## 2026-12-25 — Home page text rewritten

- Rewrite the text of the home page. The structured data names the same technologies as the page, and `profile.json` the same interests.
- Stop requiring one fixed sentence in the profile check, and remove its test case.

## 2026-12-25 — Home page wording

- Make four sentences of the home page clearer.
- State the date of the first publication in the structured data.

## 2026-12-25 — Locked HTML validator

- Install the HTML validator and its dependencies from a lockfile with digests (`.github/tools/`), and let Renovate update it.
- Keep no Git credential in the validation jobs. Agents no longer have npm commands approved in advance.

## 2026-12-25 — Home page text

- Rework the text of the home page and order the sections work, lab, interests. The shared description states role, place and experience.
- Name the technologies that the page names in the structured data as well.

## 2026-12-24 — One plain page

- Replace the evidence layout with one short page: portrait and contact, work, interests and lab (ADR 0013). Projects are only named and linked.
- Use one frame and one typeface on all pages. Remove DM Mono, the preview image and its source, and `favicon-32.png`; link previews show the portrait.
- Reduce `index.md` to the text of the page, `llms.txt` to links and `profile.json` to facts about the person (format version 3). The gate compares the text and links of the page with `index.md`.
- Link to the licence and notice on GitHub, because browsers download the published copies instead of showing them. Print the address after each external link.

## 2026-12-24 — Evidence layout, no scripts, stricter validation

- Redesign all pages around one line: a statement on the left, what backs or limits it on the right (ADR 0012). New palettes keep all text at 7:1 or better in dark, light, higher-contrast and print; forced colours and print have their own rules. Enlarged text is limited by the width of its column, so the longest words stay in one piece on narrow screens.
- Remove the copyright year from the footers and with it the only script. No page contains executable code, and the CSP allows none. The profile states its copyright and review date in one line.
- Add an error page (`404.html`), a 1200 × 630 link preview image, and icons in the new colours; `favicon.ico` now holds 16 and 32 px images.
- Stop publishing DM Mono 500 and `favicon-32.png`, which no page uses.
- Add the focus line and introduction to the text and JSON formats where they were missing; order `llms.txt` as its specification describes.
- Hold every page to the exact CSP, all text tokens to 7:1, and colours to the palettes. Check browser theme colours, preview images, the sitemap, the visible review date and the `security.txt` expiry; refuse unbalanced braces in the stylesheet, markup that hides or collapses text on the profile page, and unreviewed keys at any level of `profile.json` and the JSON-LD. All validators share one page list and have regression tests that do not depend on the wording of the pages.
- Correct the documentation: contact route and response targets in `SECURITY.md`, legal references, required tool versions, open backlog items, and a renewal step for `security.txt`. Amend ADRs 0002, 0007, 0009, 0010 and 0011.

## 2026-11-23 — Layout polish

- Keep focus-line phrases intact on narrow screens with non-breaking spaces.
- Align evidence links across each card row on wide screens.
- Keep section headings and introductions with their content when printing; version the shared stylesheet.

## 2026-11-23 — Working principles

- Add a "How I work" section with six principles, each linked to public repository evidence, across HTML, Markdown, llms.txt and profile.json.
- Extend profile consistency checks to the principles and their evidence links; add a drift regression.

## 2026-11-23 — Profile wording

- State professional capabilities and project contributions directly; keep the AI-assistance boundary explicit.
- Align relay-shell and osint-workbench summaries with their current repository documentation.
- Add AI in operations to the focus line and structured topics; update the review date across all public formats.

## 2026-10-26 — Validation and presentation polish

- Share one complete validation entry point across local, PR and publication use; keep the exact CLI pin discoverable by Renovate.
- Enforce stylesheet content digests on both pages and add stale/missing-version and failure-propagation regressions.
- Adjust desktop project proportions, remove overlapping introduction wording, align locale metadata and remove an unused font preload.
- Preserve the static-site architecture, publication allowlist and responsive stacking rules.

## 2026-10-26 — Platform-neutral capability description

- Align the integration summary and structured topic metadata around infrastructure, services and applications.

## 2026-10-26 — Public profile focus

- Shorten the professional summary and project context while keeping contribution and maturity boundaries explicit.
- Align visible profile content, structured metadata and supplementary text; remove unused presentation styling.
- Preserve profile-consistency regression checks, publication scope and existing contact routes.

## 2026-10-26 — Repository control reconciliation

- Align shared profile statements across HTML, Markdown and structured formats; clarify capability and project descriptions.
- Parse picture references and destination fragments; check manifest icons and distinguish inconclusive external probes.
- Validate attributed executable elements against effective CSP directives and fail closed on unsupported contrast syntax or incomplete pair coverage.
- Add regression fixtures to PR and publication gates, reconcile active guidance and amend historical implementation decisions.
- Remove unused presentation selectors, retain the legacy about anchor and version the shared stylesheet.
- Narrow legal wording to observed behaviour and referenced provider practices; retain explicit applicability limits in the publication notes.

## 2026-10-26 — Project layout and personal perspective

- Simplify profile sections and project descriptions; align public profile formats and remove the listening-profile link.

- Version the shared stylesheet URL to avoid stale presentation after deployment.
- Use responsive project rows with consistent description, boundary and documentation placement.
- Give the experimentation note its own spacing and align personal perspective across profile formats.
- Retain semantic headings, keyboard links, contrast tokens and the existing publication scope.

## 2026-10-26 — Concise public profile

- Align HTML, Markdown, structured profile v2 and discovery metadata around a concise profile.
- Update consistency checks for summary-based professional content and project attribution.
- Preserve the publication allowlist, static layout, self-hosted assets and contact links.

## 2026-10-24 — Explicit publication boundary

- Package only exact paths listed in `.github/pages-files.txt` for GitHub Pages.
- Validate the public artifact before deployment, including links, profile
  consistency, byte equality, and rejection of unexpected files and links.
- Keep development guidance, audit reports, change history and source-only images
  out of the deployed website; preserve required assets and licence notices.
- Replace repository-root publication with a protected-main Actions deployment.
- Add a short personal-interest sentence near the top of the existing profile.
- Keep crawler policy unchanged and distinguish live verification from indexing.

## 2026-10-24 — Profile presentation and consistency

- Refined responsive layout, navigation, project cards and personal-interest
  sections while preserving established professional facts.
- Aligned visible content, social metadata, JSON-LD and alternative text formats.
- Added representation-consistency checks and removed an obsolete status block.
- Verified keyboard navigation, themes, print and JavaScript-disabled behaviour.

## 2026-10-20 — CI maintenance

- Isolated workflow reruns and coalesced initial pull-request checks.
- Made dependency-update policy repository-owned.

## 2026-10-14 — Contributor guidance

- Consolidated agent guidance and secure-development expectations.

## 2026-10-05 — Profile formats and repository maintenance

- Added consistent machine-readable profile formats and refreshed metadata.
- Reviewed repository settings and renewed the security contact record.

## 2026-09-10 to 2026-09-12 — Readability and link validation

- Refined type hierarchy, section navigation, timeline and project presentation.
- Updated external-link handling for bot-filtered responses.

## 2026-08-05 to 2026-08-14 — Accessibility and licensing

- Added contrast and internal-link budgets to CI.
- Refreshed layout and retained upstream font licences and attribution.
- Added contributor documentation and issue templates.

## 2026-07-16 — Page simplification

- Consolidated project presentation into the homepage and retired a separate page.

## 2026-06-12 to 2026-06-21 — Static-site audit and hardening

- Recorded a revision-bound audit and architecture decisions.
- Added HTML validation and hash-based CSP, corrected markup and accessibility
  issues, and removed unused style/font assets.
- Updated the legal page, metadata and project presentation.

## 2026-05-06 to 2026-05-28 — Content and layout maintenance

- Simplified the site to a profile and legal page, removed obsolete article assets,
  and reconciled links, layout and metadata.

## 2026-03-07 to 2026-03-28 — Initial site and self-hosted assets

- Established the static site, favicon, manifest and sitemap.
- Added self-hosted fonts, legal information and security-contact metadata.

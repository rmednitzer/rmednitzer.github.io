# Add a hash-based meta Content-Security-Policy to both pages

- Status: accepted
- Date: 2026-06-12 (proposed and accepted the same day; owner approved
  the backlog burn-down with ADR 0009 landing first)
- Deciders: repository owner
- Source: audit findings S-01 and S-02, backlog B-01

## Context and problem statement

GitHub Pages cannot set HTTP response headers, so the usual CSP,
X-Frame-Options, and frame-ancestors hardening is unavailable
server-side (ADR 0004). The only available mechanism is
`<meta http-equiv="Content-Security-Policy">`, which can restrict
script/style/img/font sources but cannot express frame-ancestors or
reporting.

The site's actual exposure is small: no authentication, no user input,
one constant inline script per page. CSP here is defense in depth
against platform-level compromise, not a fix for an existing hole.

## Considered options

1. Hash-based meta CSP, for example:
   `default-src 'none'; img-src 'self'; style-src 'self' 'sha256-...';
   font-src 'self'; script-src 'sha256-...'; base-uri 'none';
   form-action 'none'`.
   The year-updater script is byte-identical on both pages (one hash);
   the index `<style>` block needs its own hash or `'unsafe-inline'`
   for style-src. JSON-LD data blocks are not executed and need no
   allowance.
2. Meta CSP with `'unsafe-inline'` for style only, hash for script.
3. No CSP (status quo), documented as an accepted residual risk.

## Decision outcome

Option 1, accepted and implemented after ADR 0009 landed, which removed
the main argument against it: `.github/scripts/check_csp_hashes.py`
recomputes the hashes of every bare inline `<script>`/`<style>` block
on both pages and fails CI when a hash is missing from the page's meta
CSP, so silent breakage cannot reach main through a pull request. Both
pages carry one canonical policy: `default-src 'none'; base-uri 'none';
form-action 'none'; img-src 'self'; style-src 'self' 'sha256-...';
script-src 'sha256-...'; font-src 'self'; manifest-src 'self'`. The
style hash is unused on legal.html (which has no inline style block)
and harmless there; frame-ancestors remains inexpressible via meta and
stays an accepted residual (documented in the audit register, S-01).

### Consequences (if option 1 or 2 is adopted)

- Good: injected or platform-tampered scripts and third-party loads are
  blocked client-side.
- Bad: hash maintenance on every inline-content edit; meta CSP still
  cannot prevent framing.

## Implementation amendment (2026-10-26)

There are no inline style blocks or style hashes in the current pages. The year script retains its hash. Validation parses inline executable elements with attributes, excludes JSON-LD data, and checks the effective script-src-elem/style-src-elem directive or its fallback. This prevents stale hashes from escaping the gate merely by adding an element attribute; it is not a complete browser CSP implementation.

## Implementation amendment (2026-12-24)

The footer-year script is removed, so no page contains executable code. The policy has no `script-src` any more: `default-src 'none'` blocks every script, and the JSON-LD data blocks are unaffected. The current policy on every page, including the error page, is `default-src 'none'; base-uri 'none'; form-action 'none'; img-src 'self'; style-src 'self'; font-src 'self'; manifest-src 'self'`.

`check_csp_hashes.py` used to look only for missing hashes and accepted a wider policy. It now compares the directives of every page with this set, requires the policy before the first resource, and refuses inline styles as well as remote addresses in `src`, `srcset`, `poster` and loading `link` elements. The hash of a reviewed inline script remains possible.

A meta element cannot deliver HSTS, `X-Content-Type-Options`, `frame-ancestors`, violation reports or `Cross-Origin-Opener-Policy` (OWASP ASVS 5.0.0, requirements 3.4.1, 3.4.4, 3.4.6, 3.4.7 and 3.4.8), and this repository cannot set response headers on GitHub Pages. Requirement 3.4.3 asks for the policy itself in a response header, so a meta element does not meet it to the letter. That is accepted residual risk for a site without input, sessions or scripts. Headers that GitHub sends on its own were not assessed. The referrer policy (3.4.5) is set in every page.

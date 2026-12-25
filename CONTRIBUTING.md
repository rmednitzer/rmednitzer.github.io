# Contributing

This is a personal website, not a community project. That shapes what is
useful to send.

## What is welcome

- **Bug reports.** Broken layout, a link that 404s, something that renders
  wrong in your browser, a validation error CI did not catch.
- **Accessibility findings.** Contrast, focus order, landmark structure,
  screen-reader behaviour, reduced-motion handling. These are the most valuable
  reports this repository can receive, because they are the hardest for one
  person to test alone.
- **Security reports.** Privately, see [`SECURITY.md`](SECURITY.md).
- **Small correctness fixes** as pull requests: typos, a stale link, a metadata
  tag that is wrong.

## What will be declined

- **Content changes.** The prose, the biography, and the portraits are personal
  content and rights reserved (see [`NOTICE`](NOTICE)). Corrections to a factual
  error are welcome as an issue; rewrites are not.
- **Redesigns**, or changes to the visual identity.
- **Adding a build step, framework, or bundler.** The site is deliberately pure
  HTML and CSS with no build. This is a standing constraint, not an oversight.
- **External CDN references** for fonts, CSS, or JS. Everything is self-hosted
  on purpose, for privacy and for the content security policy.

If you want to reuse the layout, take the code (Apache-2.0) and supply your own
content. You do not need permission for that, and you do not need to ask.

## Making a change

There is no application build step or application dependency installation. The gate requires Python 3.11 or newer and Node.js 24.8 or newer with npm (22.22 and later 22 releases also work; CI uses 26); npm installs the locked HTML validator into `.github/tools/node_modules/`, which Git ignores. Edit the file, then run the gate.

### The gate

CI and publication run the same complete gate:

```sh
python3 .github/scripts/validate_site.py
```

The HTML validator and its dependencies are locked in `.github/tools/`; Renovate updates them.
To change the version by hand, edit `package.json` there, then run
`npm install --prefix .github/tools --package-lock-only --ignore-scripts`.
The gate checks HTML, JSON/XML and JSON-LD, CSP, contrast, local references,
profile consistency, stylesheet versions and the publication/validator regressions.

When editing `style.css`, calculate its SHA-256 digest and use the first 12 hex
characters in `/style.css?v=<digest>` on every HTML page. The gate rejects stale,
missing or duplicate version values. It checks content identity, not CDN state.
With GNU tools:

```sh
sed -i "s/style\.css?v=[0-9a-f]*/style.css?v=$(sha256sum style.css | cut -c1-12)/" *.html
```

Off-site link reachability is checked weekly rather than per pull request, so a
rate-limited host never blocks a merge. Run it on demand with
`python3 .github/scripts/check_links.py --external`.

For a visual check:

```sh
python3 -m http.server --bind 127.0.0.1 8000
# open http://localhost:8000/
```

Extensionless URLs such as `/legal` resolve only on GitHub Pages. Locally, open
`/legal.html`.

Look at narrow and wide windows, enlarged text and extra text spacing, the light, dark,
higher-contrast and forced-colour modes, and the print preview. Go through the page once
with the keyboard alone and once with JavaScript off. Look at layout changes in a second
browser engine as well (Firefox or Safari).

### Enforced checks and review requirements

- **Adding a script or a remote resource.** The pages have none, and the CSP allows none.
  `check_csp_hashes.py` compares every page with the reviewed policy, so widening it is a
  visible edit to that file. A deliberate inline script needs its hash in the policy.
- **Lowering contrast.** `--fg`, `--fg-strong`, `--muted` and `--accent` need 7:1 against
  `--bg`, in the dark, light, both `prefers-contrast: more` and print palettes. Every other rule
  may use the palette tokens only: no literal or named colour, no gradient or image, and
  nothing translucent. System colours belong in the forced-colours block, and
  `fonts/fonts.css` only declares fonts.
- **Adding an inline `style="…"` attribute or a `<style>` element**, or referencing a stylesheet other than the shared site/font stylesheets. Shared styles belong in `style.css`.
- **Changing the text or a link in only one place.** The profile check compares the page with `index.md`, and it refuses markup that hides or collapses text on the page. It does not evaluate the stylesheet. A new key at any level of `profile.json` or the JSON-LD needs a reviewed entry in `check_profile.py`.
- **Missing a local image source, manifest icon, preview image or destination fragment.**
- **Letting `.well-known/security.txt` expire.** See [how to renew it](docs/operations/publication.md#renew-securitytxt).

A new page needs an entry in `PAGES` (`.github/scripts/stage_site.py`), in `.github/pages-files.txt`, in the sitemap and its expected list in `check_links.py`, and a link from the home page. Staging refuses an HTML page that is not in `PAGES`.

## Conventions

The canonical workflow and conventions live in [`AGENTS.md`](AGENTS.md).
`CLAUDE.md` imports it; `.github/copilot-instructions.md` points to it and
summarises repository essentials. Keep those references consistent.

Append a dated technical section to [`CHANGELOG.md`](CHANGELOG.md) for substantive
changes. Do not copy superseded personal claims, private context or editorial
rationale into the log. Owner-authorised publication-hygiene condensation is
recorded explicitly; original revisions remain in Git history.

## Privacy

Do not add private data to this repository: no phone number, no street address,
no day-level dates of life events. The public e-mail address is fine. This
applies to issues and pull request descriptions too, not only to committed
files.

## Code of conduct

Participation is governed by [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Automation

Renovate follows `renovate.json5`, which this repository owns and does not inherit from
another project. Review policy changes and the extracted dependencies before merging.

A new push to a pull request cancels the validation of the older revision; only a
successful run for the current head counts. A publication that is already running is not
cancelled by a newer one.

## Publication boundary

GitHub Pages receives only the artifact selected by `.github/pages-files.txt`.
See [publication and retrieval verification](docs/operations/publication.md).
Do not deploy the repository root. The source repository remains public.

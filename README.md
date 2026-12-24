# Roman Mednitzer · Public profile

Static personal website: **[rmednitzer.github.io](https://rmednitzer.github.io/)**.

A personal introduction bringing together practical systems engineering, working habits with public evidence, independent AI-assisted projects and interests in technology, science fiction and music. Professional work, working habits, projects and interests each have a dedicated section. The two featured projects are **relay-shell** and **osint-workbench**. Professional experience, private experiments and personal interests remain distinct.

## Site

- `index.html`: canonical public profile and matching Person/ProfilePage JSON-LD.
- `legal.html`: legal notice and privacy information.
- `404.html`: error page.
- `style.css`: shared layout, dark/light/high-contrast/print styles. [ADR 0012](docs/adr/0012-evidence-layout-without-scripts.md) explains the layout.
- `social-card.png`: link preview image, rendered from `docs/design/social-card.html`.
- `index.md`, `llms.txt`, `profile.json`: alternative public profile formats. They carry the same factual boundaries; they are not a promise of indexing or AI-search placement.

Plain HTML/CSS, no JavaScript, no build step, no framework or runtime package dependencies. Fonts and images are self-hosted. The former `#about` anchor resolves to the professional summary.

Pages deploys only the exact files in `.github/pages-files.txt`, not the repository
root. Development documentation and editorial history are not website assets.
The repository and its history are still public. See
[publication verification](docs/operations/publication.md) and [ADR 0011](docs/adr/0011-allowlisted-publication.md).

## Validation

Run `python3 .github/scripts/validate_site.py` for the same complete gate used by CI and publication. It includes the exact HTML validator pin, dependency-free Python checks and regression tests. Requirements and visual checks are in [`CONTRIBUTING.md`](CONTRIBUTING.md); report vulnerabilities as described in [`SECURITY.md`](SECURITY.md).

## Privacy and licensing

Publish only the reviewed public profile. Do not copy private CVs, phone numbers, addresses, interview notes, hostnames, credentials, topology or operational logs into source, issues, commits or PRs.

Code: [Apache-2.0](LICENSE). Content: © Roman Mednitzer. Fonts: [OFL 1.1](fonts/README.md). See [NOTICE](NOTICE) and the [legal notice](https://rmednitzer.github.io/legal).

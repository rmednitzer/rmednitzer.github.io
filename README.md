# Roman Mednitzer · Public profile

Static personal website: **[rmednitzer.github.io](https://rmednitzer.github.io/)**.

One short page about me: work, lab and interests. The projects it mentions are documented in their own repositories.

## Site

- `index.html`: the personal page, with matching Person/ProfilePage JSON-LD.
- `legal.html`: legal notice and privacy information.
- `404.html`: error page.
- `style.css`: shared layout, dark/light/high-contrast/print styles. [ADR 0013](docs/adr/0013-plain-personal-page.md) explains the layout.
- `index.md`: the same text as Markdown. `llms.txt` links to the formats, and `profile.json` holds the structured facts. None of them is a promise of indexing or AI-search placement.

Plain HTML/CSS, no JavaScript, no build step, no framework or runtime package dependencies. Fonts and images are self-hosted.

Pages deploys only the exact files in `.github/pages-files.txt`, not the repository
root. Development documentation and editorial history are not website assets.
The repository and its history are still public. See
[publication verification](docs/operations/publication.md) and [ADR 0011](docs/adr/0011-allowlisted-publication.md).

## Validation

Run `python3 .github/scripts/validate_site.py` for the same complete gate used by CI and publication. It includes the exact HTML validator pin, dependency-free Python checks and regression tests. Requirements and visual checks are in [`CONTRIBUTING.md`](CONTRIBUTING.md); report vulnerabilities as described in [`SECURITY.md`](SECURITY.md).

## Privacy and licensing

Publish only the reviewed public profile. Do not copy private CVs, phone numbers, addresses, interview notes, hostnames, credentials, topology or operational logs into source, issues, commits or PRs.

Code: [Apache-2.0](LICENSE). Content: © Roman Mednitzer. Fonts: [OFL 1.1](fonts/README.md). See [NOTICE](NOTICE) and the [legal notice](https://rmednitzer.github.io/legal).

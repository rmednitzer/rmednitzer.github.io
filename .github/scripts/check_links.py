#!/usr/bin/env python3
"""Check local page/asset/fragment references; optionally probe off-site links.

Run from the source or staged site root. External rate limits and access denials
are reported as inconclusive and do not block a merge. No browser is implied.

security.txt is checked here as well because it goes stale without anyone
touching it. An expired file fails every run; the scheduled --external run
already fails while there is still time to renew it.
"""
import argparse
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from stage_site import PAGES

CSS_FILES = ('style.css', 'fonts/fonts.css')
SITEMAP = 'sitemap.xml'
SITE_ORIGIN = 'https://rmednitzer.github.io'
# Every page except the error page, which has no address of its own.
SITEMAP_URLS = [SITE_ORIGIN + '/', SITE_ORIGIN + '/legal']
SECURITY_TXT = '.well-known/security.txt'
RENEWAL_NOTICE = timedelta(days=45)
EXTERNAL_TIMEOUT = 20
INCONCLUSIVE_STATUSES = {403, 429, 999}
USER_AGENT = ('Mozilla/5.0 (compatible; rmednitzer.github.io link check; '
              '+https://github.com/rmednitzer/rmednitzer.github.io)')


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.references = []
        self.ids = set()
        self.meta = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            self.meta[a.get('property') or a.get('name')] = a.get('content') or ''
        if 'id' in a:
            self.ids.add(a['id'])
        for key in ('href', 'src'):
            if a.get(key):
                self.references.append(a[key])
        if a.get('srcset'):
            # This site's source sets contain local URLs and optional w/x descriptors.
            # Data URLs (which contain commas) are deliberately unsupported here.
            for candidate in a['srcset'].split(','):
                fields = candidate.split()
                if fields:
                    self.references.append(fields[0])


def references(html: str):
    return Document(html).references


def css_urls(css: str):
    return re.findall(r'url\(([^)]+)\)', css, re.I)


def png_size(path: str) -> tuple[int, int] | None:
    header = Path(path).read_bytes()[:24]
    if header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        return None
    return int.from_bytes(header[16:20]), int.from_bytes(header[20:24])


def is_external(url: str) -> bool:
    parts = urlsplit(url)
    origin = urlsplit(SITE_ORIGIN)
    return bool(parts.netloc) and (parts.netloc != origin.netloc or
                                  parts.scheme not in ('', origin.scheme))


def resolve(path: str, relative_to: str) -> str | None:
    path = unquote(urlsplit(path).path)
    base = Path(path.lstrip('/')) if path.startswith('/') else Path(relative_to).parent / path
    root = Path.cwd().resolve()
    if not (root / base).resolve().is_relative_to(root):
        return None
    if str(base) in ('', '.'):
        base = Path('index.html')
    for candidate in (base, Path(str(base) + '.html'), base / 'index.html'):
        if candidate.is_file():
            return str(candidate)
    return None


def check_preview_image(page: str, meta: dict) -> list[str]:
    """Link previews are fetched by other sites, so a broken one is never seen here."""
    failures = []
    for key in ('og:image', 'twitter:image'):
        if key not in meta:
            continue
        target = None if is_external(meta[key]) else resolve(meta[key], page)
        if not meta[key].startswith(SITE_ORIGIN + '/') or target is None:
            failures.append(f'{page}: {key} {meta[key]} is not an absolute URL of a site file')
        elif key == 'og:image':
            declared = (meta.get('og:image:width'), meta.get('og:image:height'))
            if png_size(target) is None or declared != tuple(map(str, png_size(target))):
                failures.append(f'{page}: og:image size {declared} differs from {target}')
    return failures


def check_security_txt(now: datetime, notice: timedelta = timedelta(0)) -> list[str]:
    """Check the RFC 9116 fields that a contributor can break or forget."""
    fields = {}
    for line in Path(SECURITY_TXT).read_text(encoding='utf-8').splitlines():
        if line.strip() and not line.startswith('#'):
            name, _, value = line.partition(':')
            fields.setdefault(name.strip().lower(), []).append(value.strip())
    failures = []
    if not fields.get('contact'):
        failures.append('Contact is missing')
    if fields.get('canonical') != [f'{SITE_ORIGIN}/{SECURITY_TXT}']:
        failures.append('Canonical is not the published address')
    try:
        (value,) = fields.get('expires', [])
        expires = datetime.fromisoformat(value)
        remaining = expires - now
    except (TypeError, ValueError):
        failures.append('exactly one Expires date with a time zone is required')
    else:
        if remaining <= notice:
            failures.append(f'Expires {value} has passed or is due; review the file and renew it')
        elif remaining > timedelta(days=366):
            failures.append(f'Expires {value} is more than a year ahead')
    return [f'{SECURITY_TXT}: {message}' for message in failures]


def check_internal() -> list[str]:
    failures = check_security_txt(datetime.now(timezone.utc))
    documents = {name: Document(Path(name).read_text(encoding='utf-8')) for name in PAGES}
    for page, document in documents.items():
        failures.extend(check_preview_image(page, document.meta))
        for ref in document.references:
            parts = urlsplit(ref)
            if parts.scheme == 'mailto' or is_external(ref):
                continue
            if parts.scheme not in ('', 'https'):
                failures.append(f'{page}: unsupported URL scheme: {ref}')
                continue
            if page == '404.html' and parts.path and not parts.path.startswith('/'):
                failures.append(f'{page}: {ref} must start with a slash; this page is served at any depth')
                continue
            target = resolve(ref, page) if parts.path or parts.netloc else page
            if target is None:
                failures.append(f'{page}: {ref} does not resolve to a file')
            elif parts.fragment:
                destination = documents.get(target)
                if destination is None and target.endswith('.html'):
                    destination = Document(Path(target).read_text(encoding='utf-8'))
                if destination is not None and unquote(parts.fragment) not in destination.ids:
                    failures.append(f'{page}: {ref} has no matching destination id')
    for css_file in CSS_FILES:
        css = re.sub(r'/\*.*?\*/', '', Path(css_file).read_text(encoding='utf-8'), flags=re.S)
        if re.search(r'@import\b|\bimage-set\(', css, re.I):
            failures.append(f'{css_file}: @import and image-set() can load files this check does not see')
        for url in css_urls(css):
            url = url.strip().strip('\'"')
            if urlsplit(url).scheme or urlsplit(url).netloc:
                failures.append(f'{css_file}: external reference {url}; assets must be self-hosted')
            elif resolve(url, css_file) is None:
                failures.append(f'{css_file}: url({url}) does not resolve')
    for icon in json.loads(Path('site.webmanifest').read_text(encoding='utf-8')).get('icons', []):
        src = icon.get('src')
        if not src or is_external(src) or resolve(src, 'site.webmanifest') is None:
            failures.append(f'site.webmanifest: icon {src} does not resolve locally')
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    listed = [loc.text or '' for loc in ElementTree.parse(SITEMAP).findall('.//s:loc', ns)]
    for url in listed:
        if not url.startswith(SITE_ORIGIN + '/') or resolve(url, SITEMAP) is None:
            failures.append(f'{SITEMAP}: {url} does not resolve to a site page')
    if sorted(listed) != sorted(SITEMAP_URLS):
        failures.append(f'{SITEMAP}: expected exactly {", ".join(SITEMAP_URLS)}')
    return failures


def check_external() -> list[str]:
    targets = {}
    for page in PAGES:
        for ref in references(Path(page).read_text(encoding='utf-8')):
            if is_external(ref):
                targets.setdefault(ref, page)
    failures = check_security_txt(datetime.now(timezone.utc), RENEWAL_NOTICE)
    inconclusive = 0
    for url, page in sorted(targets.items()):
        request = urllib.request.Request(url, method='GET', headers={'User-Agent': USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=EXTERNAL_TIMEOUT) as response:
                status = response.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        except (urllib.error.URLError, OSError) as exc:
            failures.append(f'{page}: {url} -> {type(exc).__name__}: {exc}')
            continue
        if status in INCONCLUSIVE_STATUSES:
            inconclusive += 1
            print(f'  inconclusive  {status}  {url}')
        elif 200 <= status < 300:
            print(f'  ok  {status}  {url}')
        else:
            failures.append(f'{page}: {url} -> HTTP {status}')
    print(f'External probes: {len(targets)} targets, {inconclusive} inconclusive')
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external', action='store_true')
    args = parser.parse_args()
    failures = check_external() if args.external else check_internal()
    if failures:
        print('\n'.join(failures))
        return 1
    print('External probes completed without definitive failures' if args.external
          else 'Internal links, assets, anchors and sitemap all resolve; security.txt is current')
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Check public-profile consistency without fetching or generating site content.

This guards representation drift; it is not a factual or SEO certification.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
from urllib.parse import urlsplit

from stage_site import PAGES, ROOT

# Every key the structured formats may contain, as full paths. A new key publishes a new
# kind of fact, so it needs a decision here and not only an edit of the data.
PROFILE_KEYS = {tuple(path.split('.')) for path in '''
    format formatVersion lastReviewed canonicalUrl
    person person.name person.handle person.headline person.specialisation
    person.focusLine person.intro person.summary person.description
    person.professionalFocus person.interests person.outlook person.personalPerspective
    person.location person.location.city person.location.country person.location.countryCode
    person.profiles person.profiles.website person.profiles.github person.profiles.linkedin
    professionalWork professionalWork.background professionalWork.approach
    professionalWork.capabilities professionalWork.capabilities.area
    professionalWork.capabilities.description
    workingPrinciples workingPrinciples.introduction workingPrinciples.principles
    workingPrinciples.principles.principle workingPrinciples.principles.description
    workingPrinciples.principles.evidenceLabel workingPrinciples.principles.evidenceUrl
    featuredProjects featuredProjects.name featuredProjects.url featuredProjects.statusUrl
    featuredProjects.classification featuredProjects.reasonFeatured featuredProjects.boundary
    personalLab personalLab.classification personalLab.description
    interpretation interpretation.interestPolicy interpretation.privacyBoundary
    interpretation.projectExperienceBoundary
'''.split()}
JSON_LD_KEYS = {tuple(path.split('.')) for path in '''
    @context @type @id name url description inLanguage dateCreated dateModified
    publisher publisher.@id
    itemListElement itemListElement.@type itemListElement.position itemListElement.name
    itemListElement.item
    mainEntity mainEntity.@type mainEntity.@id mainEntity.name mainEntity.givenName
    mainEntity.familyName mainEntity.alternateName mainEntity.jobTitle mainEntity.description
    mainEntity.url mainEntity.email mainEntity.sameAs mainEntity.knowsAbout
    mainEntity.image mainEntity.image.@type mainEntity.image.url mainEntity.image.width
    mainEntity.image.height
    mainEntity.address mainEntity.address.@type mainEntity.address.addressLocality
    mainEntity.address.addressCountry
'''.split()}


# These elements do not separate words. A link before a full stop leaves the sentence as it was.
INLINE = set('a abbr b bdi bdo cite code data del dfn em i ins kbd mark q s samp small span strong sub sup time u var wbr'.split())


def key_paths(node: object, path: tuple = ()):
    """Yield the full path of every key. List items share the path of their list."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield (*path, key)
            yield from key_paths(value, (*path, key))
    elif isinstance(node, list):
        for item in node:
            yield from key_paths(item, path)


def unreviewed(node: object, reviewed: set) -> list[str]:
    return sorted('.'.join(path) for path in set(key_paths(node)) - reviewed)


class ProfilePage(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.ids: list[str] = []
        self.hrefs: list[str] = []
        self.headings: list[int] = []
        self.sections: list[str] = []
        self.visible: list[str] = []
        self.title: list[str] = []
        self.in_title = False
        self.in_body = False
        self.hidden_depth = 0
        self.concealed: list[str] = []
        self.dates: list[str] = []
        self.remote_embeds: list[str] = []
        self.json_ld: list[str] = []
        self.in_json_ld = False

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        a = {key: value or '' for key, value in attributes}
        self.separate(tag)
        if 'style' in a or tag == 'style':
            self.remote_embeds.append('inline style')
        if tag == 'link' and a.get('rel') == 'stylesheet':
            if urlsplit(a.get('href', '')).path not in ('/style.css', '/fonts/fonts.css'):
                self.remote_embeds.append('unexpected stylesheet')
        if ('hidden' in a or 'popover' in a or tag in ('datalist', 'details', 'dialog', 'noscript', 'template') or
                'sr-only' in a.get('class', '').split() and a.get('href') != '#content'):
            self.concealed.append(tag)
        if tag == 'time':
            self.dates.append(a.get('datetime', ''))
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'section' and 'id' in a:
            self.sections.append(a['id'])
        if tag == 'meta':
            self.meta[a.get('name', a.get('property', a.get('http-equiv', '')))] = a.get('content', '')
        if tag == 'link':
            self.links.append(a)
        if tag == 'a':
            self.hrefs.append(a.get('href', ''))
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.headings.append(int(tag[1]))
        if tag == 'title':
            self.in_title = True
        if tag == 'body':
            self.in_body = True
        if tag in ('script', 'style'):
            self.hidden_depth += 1
        if tag == 'script' and a.get('type', '').strip().lower() == 'application/ld+json':
            self.in_json_ld = True
            self.json_ld.append('')
        if tag in ('iframe', 'object', 'embed') or (tag == 'script' and a.get('src')):
            self.remote_embeds.append(tag)
        if tag in ('img', 'source', 'link'):
            url = a.get('src', a.get('srcset', ''))
            if tag == 'link' and a.get('rel') in ('stylesheet', 'preload', 'preconnect', 'dns-prefetch'):
                url = a.get('href', '')
            if url.startswith(('https://', 'http://', '//')):
                self.remote_embeds.append(url)

    def separate(self, tag: str) -> None:
        if tag not in INLINE:
            self.visible.append(' ')

    def handle_endtag(self, tag: str) -> None:
        self.separate(tag)
        if tag == 'title':
            self.in_title = False
        if tag == 'body':
            self.in_body = False
        if tag in ('script', 'style'):
            self.hidden_depth -= 1
            self.in_json_ld = False

    def handle_data(self, text: str) -> None:
        if self.in_json_ld:
            self.json_ld[-1] += text
        if self.in_title:
            self.title.append(text)
        if self.in_body and not self.hidden_depth:
            self.visible.append(text)


def validate(root: Path) -> list[str]:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    profile = json.loads((root / 'profile.json').read_text(encoding='utf-8'))
    person = profile['person']
    html = (root / 'index.html').read_text(encoding='utf-8')
    page = ProfilePage()
    page.feed(html)
    visible = ' '.join(''.join(page.visible).split())
    canonical = profile['canonicalUrl']
    description = person['description']
    expected_title = person['name'] + ' | ' + person['headline']
    check(''.join(page.title) == expected_title, 'Title differs from structured profile')
    for key in ('description', 'og:description', 'twitter:description'):
        check(page.meta.get(key) == description, f'{key} differs from public description')
    for key in ('og:title', 'twitter:title'):
        check(page.meta.get(key) == expected_title, f'{key} differs from page title')
    check(page.meta.get('og:url') == canonical, 'Open Graph URL differs from canonical URL')
    canonicals = [a.get('href') for a in page.links if a.get('rel') == 'canonical']
    check(canonicals == [canonical], 'Missing, duplicate or inconsistent canonical link')
    check(page.headings.count(1) == 1, 'Expected exactly one h1')
    check(all(b <= a + 1 for a, b in zip(page.headings, page.headings[1:])), 'Skipped heading level')
    check(len(page.ids) == len(set(page.ids)), 'Duplicate HTML ids')
    check('#content' in page.hrefs and 'content' in page.ids, 'Skip navigation is missing')
    check(not page.remote_embeds, 'Unexpected remote resource or embedded widget')
    check(person['headline'] in visible and person['name'] in visible, 'Identity absent from visible content')
    # Statements count as visible below, so nothing but the skip link may be out of sight. This
    # reads the markup only: a class that the stylesheet hides goes unnoticed here.
    check(not page.concealed, 'Hidden or collapsed elements do not count as visible content')
    for crawler in ('robots', 'googlebot', 'bingbot'):
        directives = re.split(r'[\s,]+', page.meta.get(crawler, '').lower())
        check(not {'noindex', 'none'} & set(directives), f'Profile unexpectedly excludes indexing: {crawler}')
    check(page.dates == [profile['lastReviewed']],
          'index.html needs exactly one <time>, the review date from profile.json')
    unknown = unreviewed(profile, PROFILE_KEYS)
    check(not unknown, f'Unreviewed profile keys: {unknown}')
    check('unsafe-inline' not in page.meta.get('Content-Security-Policy', ''), 'CSP allows unsafe inline content')
    check('interests' in page.sections and '#interests' in page.hrefs,
          'Personal interests must remain a directly linked section')
    check('open-source' in page.sections and 'stack' in page.sections,
          'Projects or professional work summary is missing')
    check('experience' not in page.sections and 'track-item' not in html,
          'Employment timeline must remain absent')
    check('experience' not in profile and 'education' not in person,
          'Employment chronology and education records must remain absent')
    check(profile.get('formatVersion') == 2, 'Unexpected public profile format')
    check(profile['professionalWork']['background'] in visible,
          'Professional background differs from the visible summary')
    for capability in profile['professionalWork']['capabilities']:
        check(capability['area'] in visible and capability['description'] in visible,
              'Professional capability differs from visible content')
    check('availability' not in person, 'Public recruitment availability must remain absent')
    recruitment = re.compile(r'open to (?:full-time )?systems,\s*platform and integration roles', re.I)
    for filename in ('index.html', 'index.md', 'llms.txt', 'profile.json'):
        check(not recruitment.search((root / filename).read_text(encoding='utf-8')),
              f'{filename}: public recruitment wording reintroduced')
        content = (root / filename).read_text(encoding='utf-8')
        check(not re.search(r'(?mi)^#{1,6} (?:professional experience|work experience|education|employment|career)', content),
              f'{filename}: detailed CV section reintroduced')

    for filename in PAGES:
        other = ProfilePage()
        other.feed((root / filename).read_text(encoding='utf-8'))
        unknown = unreviewed([json.loads(block) for block in other.json_ld], JSON_LD_KEYS)
        check(not unknown, f'{filename}: unreviewed JSON-LD keys: {unknown}')
    blocks = [json.loads(block) for block in page.json_ld]
    pages = [b for b in blocks if isinstance(b, dict) and b.get('@type') == 'ProfilePage']
    check(len(pages) == 1, 'Expected one ProfilePage JSON-LD block')
    if pages:
        entity = pages[0]['mainEntity']
        check(entity.get('@type') == 'Person', 'Profile must describe a Person')
        check(entity.get('name') == person['name'], 'JSON-LD name mismatch')
        check(entity.get('jobTitle') == person['headline'], 'JSON-LD role mismatch')
        check(entity.get('description') == description, 'JSON-LD description mismatch')
        check(not any(key in entity for key in ('worksFor', 'alumniOf', 'memberOf', 'knowsLanguage')),
              'Structured identity must not add employment, education, memberships or language records')
        check(pages[0]['dateModified'].startswith(profile['lastReviewed']), 'JSON-LD review date mismatch')
        for url in entity.get('sameAs', []):
            check(url in page.hrefs, f'Identity link is not visible: {url}')

    # Text formats retain Markdown links; compare their visible labels, not markup.
    def normalise(text: str) -> str:
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        return ' '.join(text.split())

    shared = [' · '.join(person['focusLine']), person['intro'],
              profile['professionalWork']['background'],
              profile['professionalWork']['approach'],
              profile['interpretation']['projectExperienceBoundary'],
              profile['personalLab']['description'], *person['personalPerspective']]
    shared.extend(c['description'] for c in profile['professionalWork']['capabilities'])
    for project in profile['featuredProjects']:
        shared.extend((project['reasonFeatured'], project['boundary']))
    principles = profile['workingPrinciples']
    shared.append(principles['introduction'])
    shared.extend(p['description'] for p in principles['principles'])
    check('approach' in page.sections and '#approach' in page.hrefs,
          'Working principles must remain a directly linked section')
    for principle in principles['principles']:
        check(principle['principle'] in visible, f"Principle not visible: {principle['principle']}")
        check(principle['evidenceUrl'] in page.hrefs, f"Principle evidence link absent: {principle['principle']}")
        check(principle['evidenceUrl'].startswith('https://github.com/rmednitzer/'),
              f"Principle evidence must be public repository content: {principle['principle']}")
    check(person['summary'] == profile['professionalWork']['background'],
          'Structured summary differs from professional background')
    check(person['outlook'] in person['personalPerspective'],
          'Structured outlook differs from personal perspective')
    for filename, content in [('index.html', visible),
                              *[(name, (root / name).read_text(encoding='utf-8'))
                                for name in ('index.md', 'llms.txt')]]:
        for statement in shared:
            check(normalise(statement) in normalise(content),
                  f'{filename}: shared profile statement missing or changed: {statement}')
    for label, url in person['profiles'].items():
        check(url in page.hrefs or url == canonical,
              f'Structured profile link absent from page: {label}')

    names = [p['name'] for p in profile['featuredProjects']]
    check(names == ['relay-shell', 'osint-workbench'], 'Unexpected featured project selection')
    for project in profile['featuredProjects']:
        check(project['url'] in page.hrefs, f"Project link absent: {project['name']}")
        check(project['name'] in visible, f"Project not visible: {project['name']}")
    for removed in ('infra', 'automation'):
        check('https://github.com/rmednitzer/' + removed not in page.hrefs, f'{removed} unexpectedly featured')
    for filename in ('index.md', 'llms.txt'):
        text = (root / filename).read_text(encoding='utf-8')
        check(person['name'] in text and person['headline'] in text, f'{filename}: identity mismatch')
        check(profile['lastReviewed'] in text, f'{filename}: stale review date')
        for project in profile['featuredProjects']:
            check(project['url'] in text, f'{filename}: missing featured project')
        for principle in profile['workingPrinciples']['principles']:
            check(principle['evidenceUrl'] in text, f"{filename}: missing principle evidence: {principle['principle']}")
        check('AI-assisted' in text, f'{filename}: missing attribution boundary')
    check('AI-assisted' in visible, 'Visible AI attribution missing')
    check('My musical tastes lean towards' in visible, 'Personal music interests are missing')
    check(not any('open.spotify.com' in url for url in page.hrefs), 'Removed listening profile reintroduced')
    manifest = json.loads((root / 'site.webmanifest').read_text(encoding='utf-8'))
    check(manifest['description'] == description, 'Manifest description mismatch')
    check(manifest['name'] == f"{person['name']} · {person['headline']}", 'Manifest name mismatch')
    sitemap = ElementTree.parse(root / 'sitemap.xml')
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    home = [url for url in sitemap.findall('s:url', ns) if url.findtext('s:loc', namespaces=ns) == canonical]
    check(len(home) == 1 and (home[0].findtext('s:lastmod', namespaces=ns) or '').startswith(profile['lastReviewed']), 'Sitemap profile date mismatch')
    return failures


def main() -> int:
    try:
        failures = validate(ROOT)
    except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError) as exc:
        print(f'Profile validation failed: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    if failures:
        print('\n'.join(failures), file=sys.stderr)
        return 1
    print('Public identity, metadata, project selection and attribution are consistent')
    return 0


if __name__ == '__main__':
    sys.exit(main())

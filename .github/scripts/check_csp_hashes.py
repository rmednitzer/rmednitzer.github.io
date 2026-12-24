#!/usr/bin/env python3
"""Check every page's CSP and its inline executable content.

JSON-LD is data, not executable JavaScript. HTML attributes must not hide
executable blocks from this check. This is a site policy check, not a CSP engine.
"""
import base64
import hashlib
from html.parser import HTMLParser
import re
import sys
from urllib.parse import urlsplit

from stage_site import PAGES

# What the pages need and nothing else. A wider policy is a design change (ADR 0007),
# not a way to make this check pass. The hash of a reviewed inline script may be added.
POLICY = {
    'default-src': ["'none'"], 'base-uri': ["'none'"], 'form-action': ["'none'"],
    'img-src': ["'self'"], 'style-src': ["'self'"], 'font-src': ["'self'"],
    'manifest-src': ["'self'"],
}
HASH = re.compile(r"'sha256-[A-Za-z0-9+/]{43}='")
# Links that make a browser contact their target without a click. CSP does not cover all of them.
LOADING = {'stylesheet', 'icon', 'apple-touch-icon', 'mask-icon', 'manifest', 'preload',
           'modulepreload', 'prefetch', 'prerender', 'preconnect', 'dns-prefetch'}


def sha256_token(content: str) -> str:
    digest = hashlib.sha256(content.encode()).digest()
    return "'sha256-" + base64.b64encode(digest).decode() + "'"


class InlineContent(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.policies = []
        self.scripts = []
        self.current = None
        self.errors = []
        self.unprotected = False

    def handle_starttag(self, tag, attrs):
        a = {key: value or '' for key, value in attrs}
        if tag == 'meta' and a.get('http-equiv', '').lower() == 'content-security-policy':
            self.policies.append(a.get('content', ''))
        # A policy in a meta element does not apply to anything that comes before it.
        if tag in ('link', 'script', 'style', 'img') and not self.policies:
            self.unprotected = True
        rel = set(a.get('rel', '').lower().split()) if tag == 'link' else set()
        if 'stylesheet' in rel and urlsplit(a.get('href', '')).path not in ('/style.css', '/fonts/fonts.css'):
            self.errors.append('Only the shared site and font stylesheets are allowed')
        if tag == 'style' or 'style' in a or any(key.startswith('on') for key in a):
            self.errors.append('Inline styles and event handlers are not allowed')
        if tag in ('iframe', 'object', 'embed'):
            self.errors.append(f'Embedded content is not allowed: {tag}')
        loaded = [a.get('src', ''), a.get('poster', ''), *a.get('srcset', '').split(',')]
        if rel & LOADING:
            loaded += [a.get('href', ''), *a.get('imagesrcset', '').split(',')]
        for url in map(str.strip, loaded):
            if urlsplit(url).scheme or urlsplit(url).netloc:
                self.errors.append(f'Remote resource is not allowed: {url}')
        if tag == 'script':
            if a.get('src'):
                self.errors.append('External scripts are not allowed')
            if a.get('type', '').lower().strip() != 'application/ld+json':
                self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if self.current is not None and tag == 'script':
            self.scripts.append(''.join(self.current))
            self.current = None


def parse_policy(policy: str) -> tuple[dict, list[str]]:
    directives, failures = {}, []
    for item in policy.split(';'):
        words = item.split()
        if not words:
            continue
        name = words[0].lower()
        if name in directives:
            failures.append(f'Duplicate CSP directive: {name}')
        directives.setdefault(name, words[1:])
    return directives, failures


def validate(html: str) -> list[str]:
    """Return problems with inline content, whatever the page's policy is."""
    page = InlineContent()
    page.feed(html)
    failures = list(page.errors)
    if len(page.policies) != 1:
        return failures + ['Expected exactly one meta Content-Security-Policy']
    directives, duplicates = parse_policy(page.policies[0])
    failures.extend(duplicates)
    effective = directives.get('script-src-elem',
                directives.get('script-src', directives.get('default-src', [])))
    for content in page.scripts:
        token = sha256_token(content)
        if token not in effective:
            failures.append(f'Inline script hash {token} missing from effective CSP directive')
    return failures


def validate_policy(html: str) -> list[str]:
    """Hold a page to the reviewed policy, apart from hashes for scripts."""
    page = InlineContent()
    page.feed(html)
    failures = ['CSP must come before the first link, script, style or image'] if page.unprotected else []
    for policy in page.policies:
        directives = parse_policy(policy)[0]
        if 'script-src' in directives and all(map(HASH.fullmatch, directives['script-src'])):
            del directives['script-src']
        if directives != POLICY:
            changed = sorted(name for name in {*directives, *POLICY}
                             if directives.get(name) != POLICY.get(name))
            failures.append(f'CSP differs from the reviewed policy: {", ".join(changed)}')
    return failures


def main() -> int:
    failures = []
    for page in PAGES:
        with open(page, encoding='utf-8') as source:
            html = source.read()
        failures.extend(f'{page}: {message}' for message in validate(html) + validate_policy(html))
    if failures:
        print('\n'.join(failures))
        return 1
    print('Every page uses the reviewed CSP, and it covers all inline executable content')
    return 0


if __name__ == '__main__':
    sys.exit(main())

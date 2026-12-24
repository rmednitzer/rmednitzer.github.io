#!/usr/bin/env python3
"""Regression cases for demonstrated false passes, using disposable site copies."""
import contextlib
from datetime import datetime, timedelta, timezone
import io
import hashlib
import re
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stage_site import PAGES, ROOT, public_paths
import check_contrast as contrast
import check_csp_hashes as csp
import check_links as links
import check_profile as profile
import check_asset_versions as assets
import validate_site as gate


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='site-validator-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in public_paths(ROOT):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        # Images for the tests, so that renaming an icon breaks none. The checks read only the header.
        header = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR' + (300).to_bytes(4) + (200).to_bytes(4)
        (self.root / 'fixture.png').write_bytes(header)
        (self.root / 'fixture.webp').touch()

    def mutate(self, filename, old, new):
        path = self.root / filename
        content = path.read_text(encoding='utf-8')
        self.assertIn(old, content)
        path.write_text(content.replace(old, new), encoding='utf-8')

    def edit_profile(self, *steps_and_value):
        """Change one value in profile.json, so that everything repeating it disagrees.

        Editing the pages instead would tie the tests to how they wrap and escape a sentence.
        """
        *steps, last, value = steps_and_value
        path = self.root / 'profile.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        node = data
        for step in steps:
            node = node[step]
        node[last] = value
        path.write_text(json.dumps(data), encoding='utf-8')

    def page_with(self, content, policy=csp.POLICY):
        """A minimal page under the reviewed policy, whatever the real pages contain by now."""
        rules = '; '.join(' '.join((name, *words)) for name, words in policy.items())
        return f'<meta http-equiv="Content-Security-Policy" content="{rules}">{content}'

    def current(self, filename, pattern):
        """Look up what the site says now, so that an ordinary edit of the site breaks no test."""
        return re.search(pattern, (self.root / filename).read_text(encoding='utf-8')).group(1)

    def append(self, filename, text):
        with open(self.root / filename, 'a', encoding='utf-8') as file:
            file.write(text)

    def assert_refused(self, script, message):
        result = self.run_check(script)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stdout)
        self.assertNotIn('Traceback', result.stderr)

    def assert_drift(self, *names):
        failures = profile.validate(self.root)
        for name in names:
            self.assertEqual(len([f for f in failures if f.startswith(f'{name}: shared profile statement')]), 1, name)

    @contextlib.contextmanager
    def restored(self, *names):
        originals = {name: (self.root / name).read_bytes() for name in names}
        try:
            yield
        finally:
            for name, content in originals.items():
                (self.root / name).write_bytes(content)

    def run_check(self, name):
        return subprocess.run([sys.executable, str(ROOT / '.github/scripts' / name)],
                              cwd=self.root, capture_output=True, text=True)

    def test_current_site_passes(self):
        self.assertEqual(profile.validate(self.root), [])
        for script in ('check_links.py', 'check_contrast.py', 'check_csp_hashes.py', 'check_asset_versions.py'):
            with self.subTest(script=script):
                result = self.run_check(script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_stylesheet_change_requires_new_version_on_every_page(self):
        self.append('style.css', '\n')
        self.assertEqual(len(assets.validate(self.root)), len(PAGES))
        digest = hashlib.sha256((self.root / 'style.css').read_bytes()).hexdigest()[:12]
        for name in PAGES:
            stale = re.search(r'/style.css\?v=[a-f0-9]+', (self.root / name).read_text(encoding='utf-8')).group(0)
            self.mutate(name, stale, '/style.css?v=' + digest)
        self.assertEqual(assets.validate(self.root), [])

    def test_missing_or_duplicate_stylesheet_version_is_refused(self):
        path = self.root / 'legal.html'
        original = path.read_text(encoding='utf-8')
        digest = self.current('legal.html', r'/style.css\?v=([a-f0-9]+)')
        for replacement in ('/style.css', '/style.css?v=old', '/style.css?v=old&v=other', f'/style.css?v={digest}#x',
                            f'//example.invalid/style.css?v={digest}'):
            with self.subTest(replacement=replacement):
                path.write_text(re.sub(r'/style.css\?v=[a-f0-9]+', replacement, original), encoding='utf-8')
                self.assertTrue(assets.validate(self.root))
        link = re.search(r'<link rel="stylesheet" href="/style.css[^>]+>', original).group(0)
        path.write_text(original.replace(link, link + link), encoding='utf-8')
        self.assertEqual(assets.validate(self.root), ['legal.html: expected one shared stylesheet reference'])

    def test_validation_stops_after_failed_command(self):
        with patch.object(gate.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['fixture'])), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(), 1)
            self.assertEqual(gate.subprocess.run.call_count, 1)
            command = gate.subprocess.run.call_args.args[0]
            self.assertEqual(command[-len(PAGES):], list(PAGES))
            self.assertIn('--ignore-scripts', command)

    def test_gate_needs_an_exact_validator_version(self):
        with patch.object(gate, 'HTML_VALIDATE_VERSION', '^11'), patch.object(gate.subprocess, 'run') as run, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(), 1)
        run.assert_not_called()

    def test_gate_runs_every_check_and_the_tests(self):
        with patch.object(gate.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(), 0)
        commands = [' '.join(call.args[0]) for call in run.call_args_list]
        self.assertEqual(sorted(Path(command).name for command in commands if '/check_' in command),
                         sorted(path.name for path in (ROOT / '.github/scripts').glob('check_*.py')))
        self.assertIn('unittest discover', commands[-1])

    def test_gate_refuses_missing_or_malformed_data(self):
        (self.root / '.claude').mkdir()
        shutil.copyfile(ROOT / '.claude/settings.json', self.root / '.claude/settings.json')
        for name, old, new, message in (
                ('legal.html', 'application/ld+json', 'application/json', 'legal.html: no JSON-LD blocks'),
                *((name, '{', '{,', 'Expecting property name') for name in
                  ('index.html', 'legal.html', 'profile.json', 'site.webmanifest', '.claude/settings.json')),
                ('sitemap.xml', '</urlset>', '', 'no element found')):
            with self.subTest(name=name), self.restored(name), patch.object(gate, 'ROOT', self.root), \
                    patch.object(gate.subprocess, 'run'), contextlib.redirect_stderr(io.StringIO()) as output:
                self.mutate(name, old, new)
                self.assertEqual(gate.main(), 1)
                self.assertIn(message, output.getvalue())

    def test_project_description_drift(self):
        self.edit_profile('featuredProjects', 0, 'reasonFeatured', 'Synthetic unrelated description.')
        self.assert_drift('index.html', 'index.md', 'llms.txt')

    def test_working_principle_drift(self):
        principle = ('workingPrinciples', 'principles', -1)
        self.edit_profile(*principle, 'description', 'Synthetic unsupported claim.')
        self.assert_drift('index.html', 'index.md', 'llms.txt')
        self.edit_profile(*principle, 'evidenceUrl', 'https://example.invalid/')
        self.assertTrue(any('Principle evidence link absent' in f for f in profile.validate(self.root)))

    def test_every_format_repeats_the_shared_statements(self):
        for steps, value in ((('professionalWork', 'background'), 'Synthetic.'), (('person', 'intro'), 'Synthetic.'),
                             (('person', 'focusLine'), ['Synthetic']), (('person', 'personalPerspective', 0), 'Synthetic.'),
                             (('featuredProjects', 0, 'boundary'), 'Synthetic.')):
            with self.subTest(steps=steps), self.restored('profile.json'):
                self.edit_profile(*steps, value)
                self.assert_drift('index.html', 'index.md', 'llms.txt')

    def test_markup_inside_a_shared_statement(self):
        self.edit_profile('person', 'intro', 'Synthetic words meet, here.')
        for markup in ('<p>Synthetic <em>words</em> <a href="#content">meet</a>, here.</p>', '<p>Synthetic</p><p>words meet, here.</p>'):
            with self.subTest(markup=markup), self.restored('index.html'):
                self.mutate('index.html', '</main>', markup + '</main>')
                self.assertFalse(any('index.html' in failure for failure in profile.validate(self.root)))

    def test_srcset_missing_file(self):
        self.mutate('legal.html', '</main>', '<img srcset="/fixture.webp 1x, /missing.webp 2x" alt=""></main>')
        self.assert_refused('check_links.py', 'legal.html: /missing.webp does not resolve to a file')

    def test_cross_page_fragments(self):
        for href in ('/#missing-fixture', 'https://rmednitzer.github.io/#missing-fixture'):
            with self.subTest(href=href), self.restored('legal.html'):
                self.mutate('legal.html', '</main>', f'<a href="{href}">x</a></main>')
                self.assert_refused('check_links.py', 'no matching destination id')

    def test_valid_query_fragment_and_srcset_descriptors(self):
        valid = ('/?v=fixture#approach', 'https://rmednitzer.github.io#approach', 'index.html#approach', '/fixture.png#x')
        image = '<img srcset="/fixture.webp 1x, /fixture.png 2x" alt="">'
        self.mutate('legal.html', '</main>', image + ''.join(f'<a href="{url}">x</a>' for url in valid) + '</main>')
        result = self.run_check('check_links.py')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_manifest_icon_missing(self):
        path = self.root / 'site.webmanifest'
        manifest = json.loads(path.read_text(encoding='utf-8'))
        for icon in ({'src': '/missing.png'}, {'src': 'https://example.invalid/fixture.png'}, {'src': ''}, {}):
            with self.subTest(icon=icon):
                path.write_text(json.dumps({**manifest, 'icons': [{'src': '/fixture.png'}, icon]}), encoding='utf-8')
                self.assert_refused('check_links.py', f"icon {icon.get('src')} does not resolve locally")

    def test_paths_outside_the_site_do_not_resolve(self):
        self.assertFalse(links.is_external('https://rmednitzer.github.io/legal'))
        for url in ('http://rmednitzer.github.io/legal', '//example.invalid/legal'):
            self.assertTrue(links.is_external(url))
        with contextlib.chdir(self.root / 'fonts'):
            self.assertEqual(links.resolve('/fonts.css', 'index.html'), 'fonts.css')
            self.assertIsNone(links.resolve('/../index.html', 'index.html'))

    def test_contrast_formula(self):
        # Reference values for WCAG 2.2. The strong colours show that each channel has its own weight.
        for colour, ratio in (('#000', 21), ('#ff0000', 4.0), ('#00ff00', 1.37), ('#0000ff', 8.59), ('#767676', 4.54)):
            self.assertAlmostEqual(contrast.contrast(colour, '#ffffff'), ratio, delta=0.005)

    def redefine(self, token, value):
        """Change a token of the dark palette, which comes first in the stylesheet."""
        self.mutate('style.css', self.current('style.css', rf'({token}: #\w+;)'), value and f'{token}: {value};')

    def test_unusable_palette_colours(self):
        for token, value, message in (
                ('--muted', 'rgb(10,14,19)', 'dark: unsupported colour syntax for --muted'),
                ('--muted', '#xyz', 'dark: unsupported colour syntax for --muted'),
                ('--line', '#26383b80', 'dark: unsupported colour syntax for --line'),
                ('--line', 'gray', 'dark: unsupported colour syntax for --line'),
                ('--muted', '#0a0e13', 'dark: --muted (#0a0e13) on --bg'),
                # 4.5:1 would accept this grey, 7:1 does not.
                ('--muted', '#869a9a', 'below the 7.0:1 budget'),
                ('--edge', '#333333', 'below the 3.0:1 budget'),
                ('--bg-surface', '#777777', ' on --bg-surface (#777777) is '),
                ('--bg-surface', 'rgb(0 0 0)', 'dark: unsupported colour syntax for --bg-surface'),
                ('--bg-surface', '', 'dark: --fg or --bg-surface is undefined'),
                ('--bg', '', 'dark: --fg or --bg is undefined'),
                ('--muted', '', 'dark: --muted or --bg is undefined')):
            with self.subTest(token=token, value=value), self.restored('style.css'):
                self.redefine(token, value)
                self.assert_refused('check_contrast.py', message)

    def test_palettes_inherit_like_the_cascade(self):
        dark, light = re.findall(r'--muted: (#\w+);', (self.root / 'style.css').read_text(encoding='utf-8'))[:2]
        self.mutate('style.css', f'--muted: {light};', '')
        self.assert_refused('check_contrast.py', f'light: --muted ({dark}) on --bg')

    def test_every_palette_is_checked(self):
        self.mutate('style.css', '@media print', '@media speech')
        self.assert_refused('check_contrast.py', 'no :root block found for print')
        self.assert_refused('check_contrast.py', 'Incomplete contrast checks')

    def test_colours_outside_the_checked_palettes(self):
        for rule, message in (
                ('body { color: #777; }', 'literal colour #777'),
                ('a { color: RGB(1 2 3); }', 'literal colour RGB('),
                *((f'a {{ --shade: {name}(1 2 3); }}', f'literal colour {name}(') for name in
                  'rgb rgba hsl hsla hwb lab lch oklab oklch color color-mix'.split()),
                ('a { color: Gray; }', "contains ['gray']"),
                ('a { BACKGROUND: gray; }', "contains ['gray']"),
                ('a { all: revert; }', "contains ['revert']"),
                ('a { color: LinkText; }', "contains ['linktext']"),
                ('@media (forced-colors: active) { a { color: gray; } }', "contains ['gray']"),
                ('a { color: var(--accent, gray); }', "contains ['gray']"),
                ('a { border-color: light-dark(gray, silver); }', "contains ['gray', 'light-dark', 'silver']"),
                ('p { color: transparent; }', "contains ['transparent']"),
                ('p { -webkit-text-fill-color: transparent; }', "contains ['transparent']"),
                ('p { color: var(--edge); }', 'not a palette token checked for this use'),
                ('p { --shade: gray; background: var(--shade); }', 'not a palette token checked for this use'),
                ('main { --muted: var(--edge); }', 'redefines a token'),
                ('@media (prefers-contrast: less) { :root { --muted: var(--edge); } }', 'redefines a token'),
                ('p { opacity: .5; }', 'cannot measure'),
                *((f'p::before {{ {image}; }}', 'contains an image, a gradient or url()') for image in (
                    'content: url(/x.svg)', 'content: conic-gradient(red, blue)', 'list-style: URL(/x.svg)', 'cursor: url(/x.svg), auto',
                    'background: repeating-linear-gradient(red, blue)', 'mask: image-set("/x.svg" 1x)')),
                ('p { mix-blend-mode: screen; }', 'cannot measure')):
            with self.subTest(rule=rule), self.restored('style.css'):
                self.append('style.css', rule)
                self.assert_refused('check_contrast.py', message)
        self.mutate('style.css', 'color-scheme: light;', 'color-scheme: light; accent-color: gray;')
        self.assert_refused('check_contrast.py', "style.css: accent-color: gray contains ['gray']")

    def test_every_property_that_paints_is_checked(self):
        for name in '''all color accent-color background background-color background-image border border-color
                border-top border-block border-inline-start border-image border-image-source outline fill stroke
                box-shadow text-shadow filter text-decoration text-emphasis column-rule list-style-image mask'''.split():
            with self.subTest(name=name):
                self.assertEqual(len(contrast.stray_colours(f'a {{ {name}: gray; }}', set(), set())), 1)

    def test_font_stylesheet_only_declares_fonts(self):
        self.append('fonts/fonts.css', 'body { margin: 0; }')
        self.assert_refused('check_contrast.py', 'fonts/fonts.css: only @font-face rules belong here')

    def test_unbalanced_braces_are_refused(self):
        for brace in '{}':
            with self.subTest(brace=brace), self.restored('style.css'):
                self.append('style.css', brace)
                self.assert_refused('check_contrast.py', 'a brace is missing or left over')

    def test_system_colours_belong_in_the_forced_colours_block(self):
        rules = 'a { color: LinkText; border-color: GrayText; &:hover { background: Highlight; color: HighlightText; } }'
        for query, code in (('(forced-colors: active)', 0), ('(forced-colors:active)', 0),
                            ('screen and (forced-colors: active) and (min-width: 40rem)', 0),
                            ('not screen and (forced-colors: active)', 1), ('screen, (forced-colors: active)', 1),
                            ('(forced-colors: active), screen', 1), ('(forced-colors: none)', 1), ('screen', 1)):
            with self.subTest(query=query), self.restored('style.css'):
                self.append('style.css', f'@media {query} {{ {rules} }} b {{ color: var(--fg); }}')
                result = self.run_check('check_contrast.py')
                self.assertEqual((result.returncode, result.stdout.count('System colours belong')), (code, 4 * code))

    def test_ordinary_declarations_are_accepted(self):
        self.append('style.css', """
            a { fill-rule: evenodd; clip-rule: evenodd; column-rule: thin solid var(--line); }
            a { border: thin dashed var(--edge); border-radius: calc(.5rem + 1px); border-collapse: collapse; }
            a { color: var(--accent) !important; text-decoration: underline wavy; outline-style: auto; }
            a { &:hover { background: var(--bg-surface); list-style: square; background-repeat: repeat-x; } }
            a { &:focus { @media (min-width: 1rem) { color: inherit; } } }""")
        result = self.run_check('check_contrast.py')
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_palette_in_a_comment_does_not_count(self):
        self.redefine('--muted', '#333')
        css = (self.root / 'style.css').read_text(encoding='utf-8')
        decoy = '/* :root { --fg: #fff; --fg-strong: #fff; --muted: #fff; --accent: #fff; --edge: #fff; --bg: #000; --bg-surface: #000; } */'
        (self.root / 'style.css').write_text(decoy + css, encoding='utf-8')
        self.assert_refused('check_contrast.py', 'dark: --muted (#333)')

    def test_theme_colours_follow_the_page_background(self):
        for name in ('404.html', 'site.webmanifest'):
            with self.subTest(name=name), self.restored(name):
                self.mutate(name, self.current('style.css', r'--bg: (#\w+);'), '#000001')
                self.assert_refused('check_contrast.py', name)

    def test_every_page_needs_exactly_one_policy(self):
        for html in ('<p>x</p>', self.page_with('') * 2):
            self.assertIn('Expected exactly one meta Content-Security-Policy', csp.validate(html))

    def test_wider_policy_is_refused(self):
        html = self.page_with('')
        self.assertEqual(csp.validate(html) + csp.validate_policy(html), [])
        for old, new, directive in (
                ("default-src 'none'", "default-src 'self'", 'default-src'),
                ("img-src 'self'", "img-src 'self' https:", 'img-src'),
                ("style-src 'self'", "style-src 'self' 'unsafe-inline'", 'style-src'),
                ("base-uri 'none'", "script-src 'self'", 'base-uri, script-src'),
                ("form-action 'none'", '', 'form-action')):
            with self.subTest(new=new):
                self.assertEqual(html.count(old), 1)
                self.assertEqual(csp.validate_policy(html.replace(old, new)),
                                 [f'CSP differs from the reviewed policy: {directive}'])
        doubled = html.replace("img-src 'self'", "img-src 'self'; img-src *")
        self.assertEqual(csp.validate(doubled), ['Duplicate CSP directive: img-src'])
        self.mutate('404.html', "img-src 'self'", 'img-src *')
        self.assert_refused('check_csp_hashes.py', '404.html: CSP differs from the reviewed policy: img-src')

    def test_policy_may_gain_a_hash_for_reviewed_inline_code(self):
        body = 'document.title += 1'
        html = self.page_with(f'<script>{body}</script>', {**csp.POLICY, 'script-src': [csp.sha256_token(body)]})
        self.assertEqual(csp.validate(html) + csp.validate_policy(html), [])

    def test_policy_must_precede_everything_it_governs(self):
        for markup in ('<link rel="icon" href="/fixture.png">', '<img src="/fixture.png" alt="">',
                       '<script></script>', '<style></style>'):
            with self.subTest(markup=markup):
                self.assertEqual(csp.validate_policy(markup + self.page_with('')),
                                 ['CSP must come before the first link, script, style or image'])

    def test_remote_resources_are_refused_on_every_page(self):
        for markup in ('<img src="https://example.invalid/x.png" alt="">',
                       '<img src="/x.png" srcset="/x.png 1x, //example.invalid/x.png 2x" alt="">',
                       '<link rel="PRECONNECT" href="https://example.invalid">',
                       '<link rel="alternate Stylesheet" href="https://example.invalid/style.css">'):
            for page in PAGES:
                with self.subTest(markup=markup, page=page), self.restored(page):
                    self.mutate(page, '</body>', markup + '</body>')
                    self.assert_refused('check_csp_hashes.py', 'Remote resource is not allowed')

    def test_everything_that_loads_is_checked(self):
        links_that_load = '''icon apple-touch-icon mask-icon manifest preload modulepreload
            prefetch prerender preconnect dns-prefetch'''.split()
        for url in ('//example.invalid/x', 'data:image/gif;base64'):
            for markup in (*(f'<link rel="{rel}" href="{url}">' for rel in links_that_load),
                           f'<link rel="preload" imagesrcset="{url}">',
                           f'<video poster="{url}"></video>', f'<source src="{url}">'):
                with self.subTest(markup=markup):
                    self.assertEqual(csp.validate(self.page_with(markup)), [f'Remote resource is not allowed: {url}'])

    def test_embeds_and_script_files_are_refused_on_every_page(self):
        for page in PAGES:
            self.mutate(page, '</body>', '<iframe></iframe><object></object><embed><script src="/x.js"></script></body>')
        for page in PAGES:
            for tag in ('iframe', 'object', 'embed'):
                self.assert_refused('check_csp_hashes.py', f'{page}: Embedded content is not allowed: {tag}')
            self.assert_refused('check_csp_hashes.py', f'{page}: External scripts are not allowed')

    def test_inline_styles_and_handlers_are_refused_on_every_page(self):
        for markup in ('<style>p { margin: 0; }</style>', '<p style="margin:0">x</p>', '<p onfocus="x()">x</p>'):
            for page in PAGES:
                self.mutate(page, '</body>', markup + '</body>')
            for page in PAGES:
                with self.subTest(markup=markup, page=page):
                    self.assert_refused('check_csp_hashes.py', f'{page}: Inline styles and event handlers are not allowed')
            for page in PAGES:
                self.mutate(page, markup, '')

    def test_error_page_links_work_at_any_depth(self):
        self.mutate('404.html', '</main>', '<a href="legal">x</a></main>')
        self.assert_refused('check_links.py', '404.html: legal must start with a slash')

    def test_broken_and_unsupported_links(self):
        for markup, message in (
                ('<a href="/missing">x</a>', '/missing does not resolve to a file'),
                ('<img src="/missing.png" alt="">', '/missing.png does not resolve to a file'),
                *((f'<a href="{url}">x</a>', f'unsupported URL scheme: {url}') for url in
                  ('blob:synthetic', 'javascript:void(0)', 'data:text/html,x', 'tel:0', 'http:/legal'))):
            with self.subTest(markup=markup), self.restored('legal.html'):
                self.mutate('legal.html', '</main>', markup + '</main>')
                self.assert_refused('check_links.py', f'legal.html: {message}')

    def test_stylesheet_references_the_link_check_would_miss(self):
        for rule, message in (('@font-face { src: URL(/missing.woff2); }', 'does not resolve'),
                              ('@font-face { src: url(//example.invalid/x.woff2); }', 'must be self-hosted'),
                              ('@font-face { src: url(data:font/woff2;base64,AA); }', 'must be self-hosted'),
                              ('@import "/other.css";', '@import'),
                              ('a { background: image-set("/x.png" 1x); }', 'image-set()')):
            for name in ('style.css', 'fonts/fonts.css'):
                with self.subTest(rule=rule, name=name), self.restored(name):
                    self.append(name, rule)
                    self.assert_refused('check_links.py', message)

    def test_preview_image_exists_with_the_declared_size(self):
        # A later meta element replaces the page's own one in the check.
        def image(address, width=300):
            return ''.join(f'<meta property="og:image{key}" content="{value}">' for key, value in
                           (('', address), (':width', width), (':height', 200)))
        for address in ('https://example.invalid/fixture.png', links.SITE_ORIGIN + '/missing.png', '/fixture.png'):
            for markup in (image(address), f'<meta name="twitter:image" content="{address}">'):
                with self.subTest(markup=markup), self.restored('legal.html'):
                    self.mutate('legal.html', '</head>', markup + '</head>')
                    self.assert_refused('check_links.py', f'image {address} is not an absolute URL of a site file')
        for name, width, code in (('fixture.png', 300, 0), ('fixture.png', 299, 1), ('fixture.webp', 300, 1)):
            with self.subTest(name=name, width=width), self.restored('legal.html'):
                self.mutate('legal.html', '</head>', image(f'{links.SITE_ORIGIN}/{name}', width) + '</head>')
                result = self.run_check('check_links.py')
                self.assertEqual((result.returncode, 'legal.html: og:image size' in result.stdout), (code, bool(code)))

    def test_sitemap_lists_exactly_the_indexable_pages(self):
        home, legal, *_ = links.SITEMAP_URLS
        for address, message in ((home, 'expected exactly'), (home + '404', 'expected exactly'),
                                 *((wrong, f'{wrong} does not resolve to a site page')
                                   for wrong in (home + 'missing', '/legal', 'https://example.invalid/'))):
            with self.subTest(address=address), self.restored('sitemap.xml'):
                self.mutate('sitemap.xml', legal, address)
                self.assert_refused('check_links.py', message)

    def security_failures(self, now, *notice):
        with contextlib.chdir(self.root):
            return links.check_security_txt(now, *notice)

    def test_security_txt_expiry(self):
        text = (self.root / '.well-known/security.txt').read_text(encoding='utf-8')
        expires = datetime.fromisoformat(re.search(r'(?m)^Expires: (.+)$', text).group(1))
        due = expires - timedelta(days=30)
        self.assertEqual(self.security_failures(due), [])
        self.assertTrue(self.security_failures(due, links.RENEWAL_NOTICE))
        self.assertTrue(self.security_failures(expires))
        self.assertTrue(self.security_failures(expires - timedelta(days=400)))

    def test_security_txt_is_part_of_both_runs(self):
        path = self.root / '.well-known/security.txt'
        soon = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(timespec='seconds')
        path.write_text(re.sub(r'(?m)^Expires: .+$', f'Expires: {soon}', path.read_text(encoding='utf-8')), encoding='utf-8')
        self.assertEqual(self.run_check('check_links.py').returncode, 0)
        with patch.object(links, 'PAGES', ()), contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(len(links.check_external()), 1)
        self.mutate('.well-known/security.txt', soon, '2020-01-01T00:00:00Z')
        self.assert_refused('check_links.py', 'Expires 2020-01-01T00:00:00Z has passed')

    def test_security_txt_required_fields(self):
        path = self.root / '.well-known/security.txt'
        original = path.read_text(encoding='utf-8')
        now = datetime.fromisoformat(re.search(r'(?m)^Expires: (.+)$', original).group(1)) - timedelta(days=90)
        self.assertEqual(self.security_failures(now), [])
        for pattern, new in ((r'(?m)^Expires: .+$', 'Expires: soon'), (r'(?m)^Expires: .+\n', ''),
                             (r'(?m)^(Expires: .+)$', r'\1\n\1'), (r'(?m)^Expires: .+$', 'Expires: 2027-01-01T00:00:00'),
                             (r'(?m)^Contact: .+\n', ''), (r'(?m)^Canonical: .+$', 'Canonical: https://example.invalid/')):
            with self.subTest(pattern=pattern, new=new):
                changed = re.sub(pattern, new, original)
                self.assertNotEqual(changed, original)
                path.write_text(changed, encoding='utf-8')
                self.assertEqual(len(self.security_failures(now)), 1)

    def test_manifest_identity_drift(self):
        self.edit_profile('person', 'headline', 'Synthetic')
        self.assertIn('Manifest name mismatch', profile.validate(self.root))

    def test_required_statement_must_be_visible(self):
        for old, new in (('<body>', '<body hidden>'), *(('</main>', markup + '</main>') for markup in (
                '<p hidden>x</p>', '<p popover>x</p>', '<p class="lead sr-only">x</p>', '<datalist>x</datalist>',
                '<details>x</details>', '<dialog>x</dialog>', '<noscript>x</noscript>', '<template>x</template>'))):
            with self.subTest(new=new), self.restored('index.html'):
                self.mutate('index.html', old, new)
                self.assertEqual(profile.validate(self.root), ['Hidden or collapsed elements do not count as visible content'])

    def test_title_and_data_blocks_do_not_count_as_visible(self):
        person = json.loads((self.root / 'profile.json').read_text(encoding='utf-8'))['person']
        block = f'<script type="application/ld+json">{json.dumps([person["name"], person["headline"]])}</script>'
        path = self.root / 'index.html'
        head, _ = path.read_text(encoding='utf-8').split('<body')
        path.write_text(f'{head}<body>{block}</body></html>', encoding='utf-8')
        self.assertIn('Identity absent from visible content', profile.validate(self.root))

    def test_recruitment_wording_stays_out_of_every_format(self):
        person = self.current('profile.json', r'"name": "([^"]+)"')
        for name in ('index.html', 'index.md', 'llms.txt', 'profile.json'):
            with self.subTest(name=name), self.restored(name):
                self.mutate(name, person, 'Open to full-time systems, platform and integration roles')
                self.assertIn(f'{name}: public recruitment wording reintroduced', profile.validate(self.root))

    def test_every_profile_rule_reports_its_own_failure(self):
        data = json.loads((self.root / 'profile.json').read_text(encoding='utf-8'))
        project, principle = data['featuredProjects'][0], data['workingPrinciples']['principles'][0]
        elsewhere = 'https://example.invalid/'
        for name, old, new, message in (
                # Metadata
                ('index.html', '<title>', '<title>Synthetic ', 'Title differs from structured profile'),
                ('index.html', 'name="description" content="', 'name="description" content="Synthetic ', 'description differs from public description'),
                ('index.html', 'property="og:description" content="', 'property="og:description" content="Synthetic ', 'og:description differs from public description'),
                ('index.html', 'name="twitter:description" content="', 'name="twitter:description" content="Synthetic ', 'twitter:description differs from public description'),
                ('index.html', 'property="og:title" content="', 'property="og:title" content="Synthetic ', 'og:title differs from page title'),
                ('index.html', 'name="twitter:title" content="', 'name="twitter:title" content="Synthetic ', 'twitter:title differs from page title'),
                ('index.html', 'property="og:url" content="', 'property="og:url" content="' + elsewhere, 'Open Graph URL differs from canonical URL'),
                ('index.html', 'rel="canonical" href="', 'rel="canonical" href="' + elsewhere, 'Missing, duplicate or inconsistent canonical link'),
                ('index.html', "style-src 'self'", "style-src 'unsafe-inline'", 'CSP allows unsafe inline content'),
                ('site.webmanifest', '"description": "', '"description": "Synthetic ', 'Manifest description mismatch'),
                ('sitemap.xml', data['lastReviewed'], '2020-01-01', 'Sitemap profile date mismatch'),
                # Structure and navigation
                ('index.html', '</main>', '<h1>Synthetic</h1></main>', 'Expected exactly one h1'),
                ('index.html', '</main>', '<h6>Synthetic</h6></main>', 'Skipped heading level'),
                ('index.html', '</main>', '<p id="content"></p></main>', 'Duplicate HTML ids'),
                *(('index.html', '</main>', markup + '</main>', 'Unexpected remote resource or embedded widget')
                  for markup in ('<iframe></iframe>', '<object></object>', '<embed>', '<script src="/x.js"></script>',
                                 '<p style="margin:0"></p>', '<style></style>', '<link rel="stylesheet" href="/x.css">',
                                 *(f'<img src="{scheme}//example.invalid/x.png" alt="">' for scheme in ('https:', 'http:', '')),
                                 *(f'<link rel="{rel}" href="//example.invalid/">' for rel in ('preload', 'preconnect', 'dns-prefetch')))),
                *(('index.html', old, new, 'Skip navigation is missing') for old, new in
                  (('href="#content"', 'href="#stack"'), ('id="content"', 'id="other"'))),
                *(('index.html', old, new, 'Personal interests must remain a directly linked section') for old, new in
                  (('href="#interests"', 'href="#stack"'), ('id="interests"', 'id="other"'))),
                *(('index.html', old, new, 'Working principles must remain a directly linked section') for old, new in
                  (('href="#approach"', 'href="#stack"'), ('id="approach"', 'id="other"'))),
                *(('index.html', f'id="{section}"', 'id="other"', 'Projects or professional work summary is missing')
                  for section in ('open-source', 'stack')),
                # Statements that must stay visible
                ('index.html', f'href="{project["url"]}"', f'href="{elsewhere}"', f"Project link absent: {project['name']}"),
                ('index.html', project['name'], 'synthetic', f"Project not visible: {project['name']}"),
                ('index.html', 'AI-assisted', 'assisted', 'Visible AI attribution missing'),
                ('index.html', 'musical', 'Synthetic', 'Personal music interests are missing'),
                # Records that must stay absent
                *(('index.html', '</main>', markup + '</main>', 'Employment timeline must remain absent')
                  for markup in ('<section id="experience"></section>', '<p class="track-item">x</p>')),
                *(('index.html', '</main>', f'<a href="https://github.com/rmednitzer/{name}">x</a></main>', f'{name} unexpectedly featured')
                  for name in ('infra', 'automation')),
                ('index.html', '</main>', '<a href="https://open.spotify.com/x">x</a></main>', 'Removed listening profile reintroduced'),
                *(('profile.json', '"person": {', new, 'Employment chronology and education records must remain absent')
                  for new in ('"person": {"education": 1,', '"experience": 1, "person": {')),
                ('profile.json', '"person": {', '"person": {"availability": 1,', 'Public recruitment availability must remain absent'),
                *(('index.html', '"jobTitle"', f'"{key}": 1, "jobTitle"',
                   'Structured identity must not add employment, education, memberships or language records')
                  for key in ('worksFor', 'alumniOf', 'memberOf', 'knowsLanguage')),
                # JSON-LD
                ('index.html', '"@type": "ProfilePage"', '"@type": "WebPage"', 'Expected one ProfilePage JSON-LD block'),
                ('index.html', '"@type": "Person"', '"@type": "Thing"', 'Profile must describe a Person'),
                ('index.html', '"name": "', '"name": "Synthetic ', 'JSON-LD name mismatch'),
                ('index.html', '"jobTitle": "', '"jobTitle": "Synthetic ', 'JSON-LD role mismatch'),
                ('index.html', '"description": "', '"description": "Synthetic ', 'JSON-LD description mismatch'),
                ('index.html', '"dateModified": "', '"dateModified": "1', 'JSON-LD review date mismatch'),
                ('index.html', '"sameAs": [', f'"sameAs": ["{elsewhere}",', f'Identity link is not visible: {elsewhere}'),
                # profile.json against itself and the page
                ('profile.json', '"formatVersion": 2', '"formatVersion": 3', 'Unexpected public profile format'),
                ('profile.json', '"summary": "', '"summary": "Synthetic ', 'Structured summary differs from professional background'),
                ('profile.json', '"outlook": "', '"outlook": "Synthetic ', 'Structured outlook differs from personal perspective'),
                ('profile.json', '"linkedin": "', '"linkedin": "' + elsewhere, 'Structured profile link absent from page: linkedin'),
                ('profile.json', '"evidenceUrl": "', '"evidenceUrl": "' + elsewhere,
                 f"Principle evidence must be public repository content: {principle['principle']}"),
                ('profile.json', f'"name": "{project["name"]}"', '"name": "infra"', 'Unexpected featured project selection'),
                # Text formats
                ('index.md', data['lastReviewed'], '2020-01-01', 'index.md: stale review date'),
                ('llms.txt', project['url'], elsewhere, 'llms.txt: missing featured project'),
                ('index.md', principle['evidenceUrl'], elsewhere, f"index.md: missing principle evidence: {principle['principle']}"),
                ('llms.txt', 'AI-assisted', 'assisted', 'llms.txt: missing attribution boundary')):
            with self.subTest(message=message, new=new), self.restored(name):
                self.mutate(name, old, new)
                self.assertIn(message, profile.validate(self.root))
        for *steps, message in (
                *(('person', key, message) for key in ('name', 'headline') for message in
                  ('Identity absent from visible content', 'llms.txt: identity mismatch', 'index.md: identity mismatch')),
                ('professionalWork', 'background', 'Professional background differs from the visible summary'),
                ('professionalWork', 'capabilities', 0, 'area', 'Professional capability differs from visible content'),
                ('professionalWork', 'capabilities', 0, 'description', 'Professional capability differs from visible content'),
                ('workingPrinciples', 'principles', 0, 'principle', 'Principle not visible: Synthetic')):
            with self.subTest(steps=steps, message=message), self.restored('profile.json'):
                self.edit_profile(*steps, 'Synthetic')
                self.assertIn(message, profile.validate(self.root))

    def test_review_date_and_indexing(self):
        for old, new in (('<time datetime="', '<time datetime="1'), ('</main>', '<time datetime="2016">x</time></main>')):
            with self.subTest(new=new), self.restored('index.html'):
                self.mutate('index.html', old, new)
                self.assertIn('index.html needs exactly one <time>, the review date from profile.json', profile.validate(self.root))
        for crawler, directive in (('robots', 'noindex'), ('googlebot', 'none'), ('bingbot', 'nofollow,NOINDEX')):
            with self.subTest(crawler=crawler), self.restored('index.html'):
                self.mutate('index.html', '</head>', f'<meta name="{crawler}" content="{directive}"></head>')
                self.assertIn(f'Profile unexpectedly excludes indexing: {crawler}', profile.validate(self.root))

    def test_json_ld_may_be_a_list(self):
        self.mutate('index.html', '</body>', '<script type="application/ld+json">[{"@type": "WebSite"}]</script></body>')
        self.assertEqual(profile.validate(self.root), [])

    def test_new_kinds_of_personal_data_need_review(self):
        for steps, key in (((), 'employment'), ((), 'person.name'), (('person',), 'birthDate'),
                           (('person', 'location'), 'streetAddress'), (('featuredProjects', 0), 'client')):
            with self.subTest(key=key), self.restored('profile.json'):
                self.edit_profile(*steps, key, 'synthetic')
                unknown = '.'.join(step for step in (*steps, key) if step != 0)
                self.assertIn(f"Unreviewed profile keys: ['{unknown}']", profile.validate(self.root))
        for page, old, new, unknown in (
                ('index.html', '"jobTitle"', '"hasCredential": "synthetic", "jobTitle"', 'mainEntity.hasCredential'),
                ('index.html', '"addressLocality"', '"streetAddress": "synthetic", "addressLocality"',
                 'mainEntity.address.streetAddress'),
                ('404.html', '</head>', "<script type='Application/LD+JSON'>{\"author\": 1}</script></head>", 'author')):
            with self.subTest(unknown=unknown), self.restored(page):
                self.mutate(page, old, new)
                self.assertIn(f"{page}: unreviewed JSON-LD keys: ['{unknown}']", profile.validate(self.root))
        for heading in ('## Work experience', '#### Career', '##### employment history'):
            with self.subTest(heading=heading), self.restored('llms.txt'):
                self.append('llms.txt', f'\n{heading}\n')
                self.assertIn('llms.txt: detailed CV section reintroduced', profile.validate(self.root))

    def test_attributed_scripts_and_effective_directive(self):
        body = "document.getElementById('y').textContent = '2099';"
        token = csp.sha256_token(body)
        for attrs in ('type="text/javascript"', "type='module'", 'defer'):
            with self.subTest(attrs=attrs):
                html = f'<meta http-equiv="Content-Security-Policy" content="script-src {token}"><script {attrs}>{body}</script>'
                self.assertEqual(csp.validate(html), [])
                self.assertTrue(csp.validate(html.replace(token, "'none'")))
                self.assertTrue(csp.validate(html.replace('script-src', 'style-src')))
                self.assertTrue(csp.validate(html.replace(f'script-src {token}', f'script-src {token}; script-src-elem \'none\'')))

    def test_jsonld_is_not_executable_and_inline_attributes_are_refused(self):
        html = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'"><script type="application/ld+json">{}</script>'
        self.assertEqual(csp.validate(html), [])
        self.assertTrue(csp.validate(html + '<p style="color:red">x</p>'))
        self.assertTrue(csp.validate(html + '<p onclick="alert(1)">x</p>'))
        self.assertTrue(csp.validate(html + '<link rel="stylesheet" href="/page-only.css">'))

    def test_external_denials_are_inconclusive(self):
        # The renewal notice for security.txt has its own tests and must not make this one fail when it is due.
        url = 'https://example.invalid/'
        for status in (403, 429, 999):
            error = links.urllib.error.HTTPError(url, status, 'Denied', {}, None)
            with self.subTest(status=status), patch.object(links, 'check_security_txt', return_value=[]), \
                    patch.object(links, 'PAGES', ('index.html',)), patch.object(links, 'references', return_value=[url]), \
                    patch.object(links.urllib.request, 'urlopen', side_effect=error), \
                    contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(links.check_external(), [])
                self.assertIn(f'inconclusive  {status}', output.getvalue())
                self.assertNotIn('  ok ', output.getvalue())

    def test_external_failures_are_reported(self):
        url = 'https://example.invalid/'
        for error, message in ((links.urllib.error.HTTPError(url, 404, 'Not found', {}, None), 'HTTP 404'),
                               (links.urllib.error.URLError('synthetic'), 'URLError: ')):
            with self.subTest(message=message), patch.object(links, 'check_security_txt', return_value=[]), \
                    patch.object(links, 'PAGES', ('index.html',)), patch.object(links, 'references', return_value=[url]), \
                    patch.object(links.urllib.request, 'urlopen', side_effect=error), \
                    contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()):
                (failure,) = links.check_external()
                self.assertTrue(failure.startswith(f'index.html: {url} -> {message}'), failure)


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Fail when a palette token drops below its WCAG contrast budget.

The site has no build step and no automated browser tests, so a colour
tweak in style.css is otherwise only checked by eye, in whichever theme
the author happened to have active.

Every text token is checked against both surfaces it is painted on (--bg
for the page, --bg-surface for the band), in every palette the stylesheet
defines: dark, light, their prefers-contrast: more variants, and print.
All of them are used at small text sizes, so all are held to the enhanced
ratio of 7:1 (WCAG 2.2 SC 1.4.6). --edge draws the outline of the contact
buttons and needs 3:1 (SC 1.4.11).

The check only means something if these palettes are the whole story. Every
property that paints may therefore use nothing but palette tokens and a few
keywords, text may use only the tokens checked for text, no rule outside the
palettes may redefine a token, and nothing may be translucent or blended. The
font stylesheet may only declare fonts. The browser theme colours in the pages
and the manifest must match the page background. Colour attributes in an inline
SVG are not read; the mark takes its colour from the stylesheet.
"""
import json
from pathlib import Path
import re
import sys

from stage_site import PAGES

CSS = 'style.css'
FONT_CSS = 'fonts/fonts.css'

# (token, minimum ratio against both --bg and --bg-surface)
FOREGROUNDS = (
    ('--fg', 7.0),
    ('--fg-strong', 7.0),
    ('--muted', 7.0),
    ('--accent', 7.0),
    ('--edge', 3.0),
)

BACKGROUNDS = ('--bg', '--bg-surface')

# Each palette layers its overrides on top of an earlier one, mirroring the
# cascade: a media block only restates the tokens it changes.
PALETTES = (
    ('dark', None, r':root\s*\{'),
    ('light', 'dark', r'@media \(prefers-color-scheme: light\)\s*\{\s*:root\s*\{'),
    ('dark + more contrast', 'dark', r'@media \(prefers-contrast: more\)\s*\{\s*:root\s*\{'),
    ('light + more contrast', 'light',
     r'@media \(prefers-contrast: more\) and \(prefers-color-scheme: light\)\s*\{\s*:root\s*\{'),
    ('print', 'dark', r'@media print\s*\{\s*:root\s*\{'),
)

ROOT_BLOCK = re.compile(r':root\s*\{([^}]*)\}')
TOKEN = re.compile(r'(--[\w-]+)\s*:\s*([^;}]+)')
DECLARATION = re.compile(r'([\w-]+)\s*:\s*([^;{}]*)(?=[;}])')
# Properties that can set a colour. Longhands such as border-radius cannot.
PAINTS = re.compile(r'(?:^all|color|background|border|border-(?:top|right|bottom|left)|'
                    r'border-(?:block|inline)(?:-start|-end)?|outline|fill|stroke|shadow|filter|'
                    r'decoration|emphasis|(?:^|column-|row-)rule|image|image-source|mask)$')
OPAQUE = re.compile(r'#(?:[0-9a-f]{3}){1,2}', re.I)
LITERAL = re.compile(r'#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\(', re.I)
# An image brings its own colours, whichever property it comes through.
IMAGE = re.compile(r'\b(?:url|image|image-set|cross-fade|element|paint|(?:\w+-)+gradient)\(', re.I)
# Words that bring in no colour of their own. "revert" would: the browser's blue for links.
KEYWORDS = set('''
    none auto inherit unset transparent currentcolor
    solid double dashed dotted thin medium thick inset
    underline overline line-through wavy calc min max clamp
'''.split())
# System colours follow the reader's own theme, so they belong in this block and nowhere else.
FORCED_COLOURS = re.compile(r'@media\s*(?:\w+\s+and\s*)?\(\s*forced-colors\s*:\s*active\s*\)(?:\s*and\s*\([^()]*\))*'
                            r'\s*\{(?:[^{}]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\})*\s*\}')
SYSTEM_COLOURS = re.compile(r'''(?<![\w-])(?:accentcolor(?:text)?|activetext|buttonborder|buttonface|buttontext|
    canvas(?:text)?|field(?:text)?|graytext|highlight(?:text)?|linktext|mark(?:text)?|
    selecteditem(?:text)?|visitedtext)(?![\w-])''', re.I | re.X)


def relative_luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
              for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(fg: str, bg: str) -> float:
    lighter, darker = sorted((relative_luminance(fg), relative_luminance(bg)),
                             reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def tokens_in_block(css: str, opening: str) -> tuple[dict, int]:
    """Pull `--token: value;` pairs out of the :root block that `opening`
    matches, reading up to the brace that closes it. Also return where the
    block's body starts, which identifies the block."""
    match = re.search(opening, css)
    if not match:
        raise LookupError(opening)
    body = css[match.end():css.index('}', match.end())]
    return dict(TOKEN.findall(body)), match.end()


def stray_colours(css: str, colours: set, checked_blocks: set) -> list[str]:
    """Find colours that the palettes above do not cover."""
    text = {token for token, minimum in FOREGROUNDS if minimum >= 7} | {'--bg'}
    # The checked blocks may define tokens; their other declarations count like any rule.
    rest = ROOT_BLOCK.sub(lambda m: TOKEN.sub('', m.group(0)) if m.start(1) in checked_blocks
                          else m.group(0), css)
    rest = FORCED_COLOURS.sub(lambda m: SYSTEM_COLOURS.sub('unset', m.group(0)), rest)
    failures = []
    for declared, value in DECLARATION.findall(rest):
        prop, where = declared.lower(), f'{CSS}: {declared}: {value.strip()}'
        is_text = prop in ('color', '-webkit-text-fill-color')
        if declared in colours:
            failures.append(f'{where} redefines a token outside the checked palettes')
        failures.extend(f'{where} contains the literal colour {literal}; use a token'
                        for literal in LITERAL.findall(value))
        if re.search('opacity|blend', prop):
            failures.append(f'{where} changes colours in a way this check cannot measure')
        if IMAGE.search(value):
            failures.append(f'{where} contains an image, a gradient or url(), whose colours this check cannot measure. '
                            'Fonts belong in fonts/fonts.css')
            continue
        if not PAINTS.search(prop):
            continue
        if set(re.findall(r'var\(\s*(--[\w-]+)', value, re.I)) - (text if is_text else colours):
            failures.append(f'{where} is not a palette token checked for this use')
        words = re.findall(r'(?<![\w#.-])[a-z][\w-]*',
                           re.sub(r'var\(\s*--[\w-]+|!\s*important', '', value.lower()))
        if unknown := set(words) - (KEYWORDS - {'transparent'} if is_text else KEYWORDS):
            failures.append(f'{where} contains {sorted(unknown)}; use a token. System colours belong in the '
                            'forced-colours block. A word that names no colour can join KEYWORDS in check_contrast.py')
    return failures


def theme_colours(resolved: dict) -> list[str]:
    """Compare the browser theme colours with the page background."""
    dark, light = (resolved[name]['--bg'].strip() for name in ('dark', 'light'))
    failures = []
    for page in PAGES:
        html = Path(page).read_text(encoding='utf-8')
        declared = dict(re.findall(
            r'<meta name="theme-color" media="\(prefers-color-scheme: (dark|light)\)" content="([^"]+)">', html))
        if declared != {'dark': dark, 'light': light}:
            failures.append(f'{page}: theme-color must be {dark} (dark) and {light} (light)')
    manifest = json.loads(Path('site.webmanifest').read_text(encoding='utf-8'))
    if {manifest.get('background_color'), manifest.get('theme_color')} != {dark}:
        failures.append(f'site.webmanifest: background_color and theme_color must be {dark}')
    return failures


def main() -> int:
    css, font_css = (re.sub(r'/\*.*?\*/', '', Path(name).read_text(encoding='utf-8'), flags=re.S)
                     for name in (CSS, FONT_CSS))
    if css.count('{') != css.count('}'):
        print(f'{CSS}: a brace is missing or left over, so browsers would drop or misread rules')
        return 1

    declared, resolved, failures, checked, blocks = {}, {}, [], 0, set()
    for name, _, opening in PALETTES:
        try:
            declared[name], block = tokens_in_block(css, opening)
            blocks.add(block)
        except LookupError as exc:
            failures.append(f'{CSS}: no :root block found for {name} ({exc})')
    # A colour token such as --line has no contrast budget, but it has to be opaque as well.
    colours = {token for token, _ in FOREGROUNDS} | set(BACKGROUNDS) | {
        token for tokens in declared.values() for token, value in tokens.items() if LITERAL.search(value)}

    for name, inherits, _ in PALETTES:
        if name not in declared:
            continue
        palette = resolved[name] = {**resolved.get(inherits, {}), **declared[name]}
        failures.extend(f'{name}: unsupported colour syntax for {token}; use #RGB or #RRGGBB'
                        for token, value in declared[name].items()
                        if token in colours and not OPAQUE.fullmatch(value.strip()))

        for fg_token, minimum in FOREGROUNDS:
            for bg_token in BACKGROUNDS:
                fg, bg = palette.get(fg_token), palette.get(bg_token)
                if fg is None or bg is None:
                    failures.append(
                        f'{name}: {fg_token} or {bg_token} is undefined')
                    continue
                fg, bg = fg.strip(), bg.strip()
                if not (OPAQUE.fullmatch(fg) and OPAQUE.fullmatch(bg)):
                    continue
                ratio = contrast(fg, bg)
                checked += 1
                if ratio < minimum:
                    failures.append(
                        f'{name}: {fg_token} ({fg}) on {bg_token} ({bg}) is '
                        f'{ratio:.2f}:1, below the {minimum}:1 budget')

    expected = len(PALETTES) * len(FOREGROUNDS) * len(BACKGROUNDS)
    if checked != expected:
        failures.append(f'Incomplete contrast checks: {checked} of {expected} pairs')
    failures.extend(stray_colours(css, colours, blocks))
    if re.sub(r'@font-face\s*\{[^{}]*\}', '', font_css).strip():
        failures.append(f'{FONT_CSS}: only @font-face rules belong here; styles go to {CSS}')
    if all('--bg' in resolved.get(name, {}) for name in ('dark', 'light')):
        failures.extend(theme_colours(resolved))
    if failures:
        print('\n'.join(failures))
        return 1
    print(f'Contrast budget met: {checked} token pairs across '
          f'{len(resolved)} palettes')
    return 0


if __name__ == '__main__':
    sys.exit(main())

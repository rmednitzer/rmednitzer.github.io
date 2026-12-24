# Set each statement against its evidence, in one layout without scripts

- Status: accepted when merged (prepared for the owner's review)
- Date: 2026-12-24
- Deciders: repository owner
- Extends ADR 0002, 0003, 0005, 0007 and 0010

## Context and problem statement

The profile makes one argument: working habits can be checked, because each one links
to public evidence. The previous layout presented principles, projects and interests as
similar cards, so that argument was not visible. A review also found measurable
defects: secondary text below the enhanced contrast ratio, a printed heading separated
from its section, an icon file with only a 16 px image, an inline script whose only
purpose was the footer year, and the hosting platform's generic error page.

## Considered options

1. Keep the cards and fix only the defects.
2. A picture-led page with pictograms or large hexagons.
3. An equipment-plate look with large colour fields.
4. Two columns joined by one vertical line: the statement on the left, what backs or
   limits it on the right.

Options 2 to 4 were built as working prototypes and compared with the previous page on
desktop, phone and paper, in both colour schemes.

## Decision outcome

Option 4. The layout itself carries the argument, so it needs no decoration.

- On wide screens and on paper, one line (the seam) runs from the mark in the header down
  the page. In "How I work" a node joins each habit to its evidence link, and on screen
  the line turns teal there.
- Every section uses the same two columns: heading or statement left, detail right. On
  narrow screens the columns stack, the line gives way, and the reading order stays the
  same.
- Teal is kept for the mark, for what a reader can act on, and for the parts that lead to
  something checkable: the line, its nodes and the rules above them.
- All text meets 7:1. Dark, light, higher contrast, forced colours and print are each
  designed, not derived.
- No JavaScript. The footers carry no year, so nothing goes stale on 1 January. The
  profile shows its review date instead.
- `404.html` is part of the site and uses the same policy and stylesheet.
- Link previews use `social-card.png`, which repeats existing wording only. Its source is
  `docs/design/social-card.html`. The JSON-LD image remains the portrait.

### Consequences

- Good: the strongest part of the profile, checkable evidence, is what a reader sees.
- Good: the page has no executable code to review or hash.
- Bad: the two columns need statements of similar weight. A long statement beside a
  short link leaves white space.
- Bad: the preview image has to be rendered again when the headline or focus line changes.
  The gate checks its presence and size, not its wording.

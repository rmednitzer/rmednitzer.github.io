# One plain page about the person

- Status: accepted when merged (prepared for the owner's review)
- Date: 2026-12-24
- Deciders: repository owner
- Supersedes ADR 0012

## Context and problem statement

ADR 0012 arranged the site around links from working habits to evidence in two project
repositories. The owner rejected that premise: this is a personal website, not
documentation of those projects.

## Decision outcome

The home page is a short introduction in plain paragraphs: portrait and contact, then
work, interests and lab.

- Projects are only named and linked. Their features, limits and status belong in their
  own repositories.
- All pages share one frame: a narrow column beside a wide one for the text. The second
  column appears once both fit at the reader's text size; paper keeps a single one.
- One typeface, Outfit. No cards, section navigation, decoration or separate preview
  image; link previews show the portrait.
- `index.md` carries the same text as the page, and the gate compares the two. `llms.txt`
  only links to the formats. `profile.json` holds facts about the person.
- Unchanged from ADR 0012: no JavaScript, text at 7:1 or better, separate styles for dark,
  light, higher contrast and print, and the site's own `404.html`.

### Consequences

- Good: the page is about the person and can be read in one go.
- Good: there is little left that can drift between the formats or go out of date.
- Bad: a reader who wants evidence of the working habits has to look in the repositories.

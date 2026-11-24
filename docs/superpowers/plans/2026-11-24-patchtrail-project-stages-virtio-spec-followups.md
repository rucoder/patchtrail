# patchtrail Plan 3: follow-ups

Open items from the task reviews and the final review of Plan 3 (per-project stages, lanes, process
notes, the virtio spec), 2026-11-24. The final review triaged every item below as "can wait"; the
ones it said to fix before merge were fixed in the final fix wave.

## Virtio spec trail

- **A ballot page that stays unreadable freezes the record.** A failure keeps the whole previous
  `process` record (by design), so if OASIS changes the page's wording for good, or the page goes
  away after the ballot closes but before ptl's last read, a later close, label or merge is not
  shown either. The run log says so on every run. Consider treating a known ballot whose closing
  date has passed as closed without reading the page again.
- **Two History lines for one event:** `turn` is flagged, so "ballot closed" comes with
  "turn: editor", and a stage change with "turn: nobody". On a followed patch History also says
  "turn: you".
- **Leaving virtio-spec, or unlinking the issue,** gives odd History lines ("issue #5 → #None",
  "issue –"), and a lore-only run after such a move carries `process` into the other project's
  state.
- **History says "ballot: 3929 → 3929"** when only a ballot's dates change.
- **Missing details from the design:** no "the reviewers" note on the Reviewed step (§8.3), and
  `ptl show` doesn't print the date the `Fixes:` reply was sent (§11).
- **The label** is the last matching label in GitHub's order, not the highest version.
- **The found commit's subject** is read twice (two git calls).
- **`ptl show` prints "issue #7 (None)"** when the issue state is unknown (after a failed first
  fetch).
- **Untested:** a ballot closed by date alone in `decide`; row precedence of commit plus closed.

## GitHub reader

- A `keep()` error escapes as KeyError, or a TypeError is reported as "bad JSON".
- `Retry-After` is ignored for secondary rate limits (the per-run refusal still stops requests).
- A same-host redirect drops the token, so a private repository would fail (the spec repository is
  public).
- `HTTPError` objects are not closed.
- Tests: an unclosed `db.connect` in `test_github.py`; `config.py` reads `github_token` twice.

## Parsing and process notes

- `revision_of` excludes only series roots, so a backport root posted under a series root would
  count as that series version (spec patches have no backports).
- `lore_msgids` keeps a `#fragment` or `?query` on a bare lore URL, and its `rstrip` may eat a
  trailing `)` or `]` of a Message-ID. Worst case: a false "links no revision" warning.
- `strptime("%b")` depends on the locale (Python stays in the C locale unless `setlocale` is
  called).
- `store.link_rows` repeats `links()`'s query; `LABEL` and `BALLOT_LINE` have no direct tests.
- `notes.sections()` detects code fences only at column 0.
- `ptl process` on a patch with no project prints "no process note for "; an unreadable user note
  gives a 500 from the API; the README says `ptl process` lists "projects that have a note" but it
  lists all of them.

## Snapshots, views and terminal

- An import cycle between `snapshot`, `render` and `projects.virtio_spec` is papered over with
  `from __future__ import annotations` in `render.py`.
- `views.card` reads `state["hint"]` where `.get` would be safer.
- Test gaps: `/api/projects` shape asserted for qemu only; `test_cli_read`'s spec fixture uses a
  partial `process` dict; unspecified renderings ("issue open", "vote requested: no") are untested.
- `steps[].title` is a new API field, mirrored in `web/src/types.ts`.

## Web page

- **Startup race:** if `/api/patches` answers before `/api/projects`, every project looks unknown
  for one round trip: a second `/api/projects` request, and a spec lane briefly shows mail-only
  columns.
- A failed reload for an unknown project is never retried.
- `lanes()` recomputes on every render (its memo depends on the current time).
- A `:` in a project name could collide in the fold keys.
- Server-built hrefs (issue, ballot, issue form) are not checked for `https:` (they are built from
  integers and `urlencode`).
- Markdown: the heading rule strips a trailing `#` ("C#" → "C"); section ids are bare slugs that
  can be empty or collide with other ids; "```sh" also closes a fence; the Process tab's test sets
  the route directly instead of going through `parseRoute`.

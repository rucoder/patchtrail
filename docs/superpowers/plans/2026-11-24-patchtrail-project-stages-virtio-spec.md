# patchtrail Plan 3: per-project stages, lanes, process notes and the virtio spec — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** each project declares its own stages; the board shows a lane per project; every project has
a Markdown process note; and a new `virtio-spec` project follows a spec patch through its GitHub
issue, the TC ballot, the editor's merge and the spec tag, saying whose turn it is.

**Architecture:**
- **Stages per project:** `Project` gains stage titles and two optional hooks:
  - `pick_stage` decides a patch's stage;
  - `step_notes` gives the notes for the panel's steps.
  Existing projects keep today's logic through the defaults.
- **The `process` record:**
  - A trail may add a `process` record to its fragment. The snapshot stores it, and its
    flagged keys mark the patch unread and become History lines.
  - The spec trail computes everything once per full fetch, including the stage floor, so
    `reevaluate` needs no network.
- **GitHub:** a small stdlib reader with ETag caching in the database (migration 004) and
  rate-limit handling. The ballot page is a separate fetch, allowed only for the exact OASIS URL
  pattern.
- **The page:** lanes replace the six fixed columns. A Process tab renders the note with an
  in-house Markdown subset that builds React elements, never HTML.

**Tech Stack:**
- Python ≥ 3.12, stdlib only (`urllib`, `html.parser`, `zoneinfo`), plus b4.
- React 18 / TypeScript 5 / Vite 5 / Vitest 2, unchanged.

**Spec:** `docs/superpowers/specs/2026-11-24-patchtrail-project-stages-virtio-spec-design.md`.
Read it first: it is the authority, and "§N" below means its sections. The main design
(`docs/superpowers/specs/2026-11-19-patchtrail-design.md`) and Plan 2
(`docs/superpowers/plans/2026-11-20-patchtrail-service-web.md`, API contract) describe the code as
it is.

**Branch:** `plan3-project-stages`, from `main`.

**Calls this plan makes where the spec leaves room (§17):**
- **Stage floor:** the spec trail stores the stage the process has reached (`stage_floor`) in the
  record. The spec project's `pick_stage` takes the highest of that floor, Reviewed when there
  are trailers, and Applied when the patch was marked applied by hand. This keeps `reevaluate`
  free of network calls.
- **Flagged keys:** only `issue`, `issue_state`, `label`, `body_names_latest`, `vote_requested`,
  `ballot`, `draft_tag` and `turn` mark a patch unread and make History lines.
  - The other stored keys are stored but not flagged:
    - `closed_by` is said by the `issue_state` line;
    - `issue_source`, `body_names_version`, `comments_seen` and `stage_floor` are bookkeeping;
    - `warning` and `texts` are derived.
  - This narrows §8.7's "every field except hint and texts", so that one event never makes two
    History lines.
- **The card's line:** the card shows the hint line only for patches whose state has a `process`
  record (`Card.process_hint`). Kernel cards look as they do today.
- **Fixture mails:** they are built with `tests/mails.make_mail` to mirror the real cases'
  relevant lines (subject, dates, `Fixes:` line). The GitHub JSON and the ballot HTML are
  captured from the real public pages. In every captured file, each address-like token is
  replaced by `addrN@example.org`, using the same N for the same token across files, and the
  mapping is never committed.
- **Comments:** a comment list is fetched only while no ballot is known, or when the issue's
  comment count differs from `comments_seen`.
- **The repository:** `GitTrail` learns several tag globs. The spec trail uses a `GitTrail`
  instance for the repository's fetch and its subject search.
- **The GitHub reader's cache:** it opens its own database connection.
- **Version:** 0.3.0.

## Global Constraints

- **Python and dependencies:**
  - Python ≥ 3.12. The only runtime dependency stays `b4>=0.13`.
  - No new JS dependency: the pinned list in `web/package.json` is unchanged.
- **ptl never posts.** It never creates or comments on a GitHub issue and never sends mail. The
  only GitHub requests are:
  - `GET https://api.github.com/repos/oasis-tcs/virtio-spec/issues/<n>`;
  - `GET https://api.github.com/repos/oasis-tcs/virtio-spec/issues/<n>/comments`.
- **Ballot pages:** fetched only when the URL fully matches
  `^https://groups\.oasis-open\.org/higherlogic/ws/public/ballot\?id=(\d+)$`.
- **Ballot results:**
  - Never inferred. No text ptl produces says a ballot "passed" or "failed".
  - An issue closed without a label matching `^virtio-v\d+\.\d+-cs\d+$` is never stage
    `merged`.
- **HTTP:**
  - User-Agent `patchtrail/<__version__>`, never the user's name or address.
  - `github_token` (config, optional) goes only into the `Authorization: Bearer` header. It is
    never written to the database, a log line or an exception message.
- **Detection:**
  - `virtio-comment@lists.linux.dev` → `virtio-spec`.
  - `virtio-dev@lists.linux.dev` → `virtio-spec` only when no other kernel-list address (any
    `@vger.kernel.org`, `@lists.infradead.org` or other `@lists.linux.dev`) is a recipient.
- **Existing patches:** the upgrade adds no snapshot, History line or unread mark to patches of
  other projects. A state without `process` must serialize exactly as before.
- **Mail and notes:** no `dangerouslySetInnerHTML`, `innerHTML`, `eval` or `new Function` in
  `web/src`. `tests/test_spdx.py::test_no_raw_html_in_web` must pass.
- **External links** on the page use `target="_blank" rel="noopener noreferrer"`.
- **Python tests stay hermetic** (the `hermetic` fixture patches `urllib.request.urlopen` to
  raise):
  - the GitHub reader, the ballot fetch and `VirtioSpecTrail` take an injectable `urlopen`;
  - git repositories are local `file://` fixtures.
- **Migrations:** one statement per line (`db._statements` splits per line).
- **SPDX headers** on every new `.py`, `.sql`, `.ts`, `.tsx` and `.css`. Process notes (`.md`
  under `src/patchtrail/data/process/`) carry none: they are data, shown verbatim.
- **Commits:** `git commit -s`; no hand-written Signed-off-by, no session or tool trailers. Never
  push.
- **Processes:**
  - Never use `pkill` in any form, `pgrep -f` or `nohup`.
  - Wait on your own PIDs, or use `run_in_background`.
- **Privacy:**
  - The user's own Message-ID and address never go into the repository (the repo is public).
  - The user's patch is checked by hand in Task 10.
- **Old scripts:** their files stay untouched (`~/bin/*`, `~/.config/{lkml,stable}-watch`,
  `~/.local/state/{lkml,stable}-watch`).

## Review Focus

1. **A kernel virtio driver patch to `virtualization@lists.linux.dev` with
   `virtio-dev@lists.linux.dev` in Cc stays `kernel`.** So does a patch to any other
   `lists.linux.dev` list. *Test: Task 4 `test_detect` cases.*
2. **The upgrade is silent for existing patches.** Fetching or reevaluating kernel, qemu,
   liburing, erofs-utils and grub patches records no new snapshot and marks nothing unread.
   *Tests: Task 1 `test_classic_state_golden`, `test_reevaluate_records_nothing_new`; Task 5
   `test_other_projects_unchanged_by_full_run`.*
3. **GitHub rate-limits or fails mid-run.** Each spec patch keeps its previous `process` record
   exactly, the run ends `ok`, and one log line names the reset time. No later patch in the
   run sends a request. *Tests: Task 2 `test_rate_limited_then_refuses`; Task 5
   `test_rate_limited_keeps_previous`.*
4. **Misleading GitHub content is never trusted:**
   - a `BALLOT CREATED AT URL:` comment pointing to another host is never fetched;
   - a ballot page titled for another issue is ignored;
   - the author's comment "The ballot has passed" is not a result;
   - a duplicate-closed issue is not Merged.
   *Tests: Task 5 `test_ballot_url_other_host_never_fetched`,
   `test_ballot_for_other_issue_ignored`; Task 4 `test_no_text_says_passed`,
   `test_closed_without_label_never_merged`.*
5. **The board doesn't jump.** The 30-second poll brings cards with new `changed_at` values, and
   the lane order stays as it was until a filter changes or the page reloads. *Test: Task 8
   `Board.test.tsx` "lane order stays across polls".*

---

## File map

```
src/patchtrail/projects/base.py        Project titles/pick_stage/step_notes; StageInput; PatchView.links, revision_of (Tasks 1, 3)
src/patchtrail/projects/__init__.py    registry: virtio-spec; detect_project rules (Task 4)
src/patchtrail/projects/gittrail.py    several tag globs; tags_containing() (Task 5)
src/patchtrail/projects/virtio_spec/   NEW package
    __init__.py                        SPEC_STAGES, TITLES, project descriptor
    signals.py                         pure parsing: issue refs, lore msgids, tags, ballot page (Task 3)
    process.py                         Facts, decide(), texts(), pick_stage(), step_notes() (Task 4)
    trail.py                           VirtioSpecTrail (Task 5)
src/patchtrail/projects/notes.py       NEW process-note lookup (Task 7)
src/patchtrail/data/process/*.md       NEW virtio-spec.md, kernel.md, mail-only.md, git.md (Task 7)
src/patchtrail/sources/github.py       NEW GitHub reader (Task 2)
src/patchtrail/schema/004_http_cache.sql  NEW (Task 2)
src/patchtrail/mail.py                 MailInfo.fixes_urls (Task 3)
src/patchtrail/snapshot.py             stage hook, process record in state/flags/changes (Task 1)
src/patchtrail/fetch.py                _load fills links/revision_of; _previous carries process (Tasks 1, 3)
src/patchtrail/store.py                link_rows() (Task 3)
src/patchtrail/views.py                projects(), card/detail additions (Tasks 1, 6, 7)
src/patchtrail/render.py               process change lines, spec_lines() (Task 6)
src/patchtrail/server.py               /api/projects, /api/projects/<name>/process (Tasks 1, 7)
src/patchtrail/cli.py                  ptl process; ls/show spec lines (Tasks 6, 7)
src/patchtrail/config.py, setup.py     github_token; commented template lines (Tasks 2, 10)
web/src/...                            types, api, lanes, Card, Overview, Process tab, markdown (Tasks 8, 9)
tests/ghfix.py, tests/specfix.py       NEW fakes: GitHub/ballot urlopen, synthetic spec repo
tests/data/virtio/                     NEW captured issue/comments JSON and ballot HTML (Task 3, 5)
```

## Contracts

**The `process` record** (`state["process"]`, only on spec patches; JSON-serializable):

```python
{
  "issue": int | None, "issue_source": "mail" | "link" | None,
  "issue_state": "open" | "closed" | None, "closed_by": str | None,   # GitHub login
  "label": str | None,                       # matching ^virtio-v\d+\.\d+-cs\d+$
  "body_names_latest": bool | None, "body_names_version": int | None,
  "vote_requested": bool,                    # an author's mail has the Fixes: line for `issue`
  "ballot": {"id": int, "opens": int | None, "closes": int | None, "closed": bool} | None,
  "draft_tag": str | None,                   # e.g. "v1.5-csd01"
  "turn": "you" | "tc" | "editor" | None,
  "stage_floor": str | None,                 # a SPEC_STAGES id or None
  "comments_seen": int | None,
  "warning": str | None,
  "texts": {"issue_title": str | None, "issue_body": str | None, "issue_form_url": str | None,
            "reply_to": str, "reply_text": str} | None,
}
```

`snapshot.PROCESS_FLAGS = ("issue", "issue_state", "label", "body_names_latest", "vote_requested",
"ballot", "draft_tag", "turn")`. The spec trail's hint goes in `fragment["hint"]`, as every trail's
does.

**Spec stages:**

```python
SPEC_STAGES = ("submitted", "reviewed", "vote_requested", "ballot", "merged", "applied", "released")
```

The titles are Submitted, Reviewed, Vote requested, Ballot, Merged, Applied and Released.

**API additions** (mirrored in `web/src/types.ts`):

```ts
type ProjectT = { name: string; stages: {id: string; title: string}[];
                  process: "shipped" | "user" | null };          // GET /api/projects -> {projects}
type Card = Card & { changed_at: number | null;                    // newest snapshot's taken_at
                     process_hint: string | null };                // hint when state has process
type ProcessT = { issue: number | null; issue_url: string | null;
  issue_state: "open" | "closed" | null; closed_by: string | null; label: string | null;
  vote_requested: boolean;
  ballot: {id: number; url: string; opens: number | null; closes: number | null; closed: boolean} | null;
  draft_tag: string | null; turn: "you" | "tc" | "editor" | null; warning: string | null;
  texts: {issue_title: string | null; issue_body: string | null; issue_form_url: string | null;
          reply_to: string; reply_text: string} | null };
type Detail = Detail & { process: ProcessT | null };
// GET /api/projects/<name>/process -> {project, source: "shipped"|"user", text, sections: string[]}; 404 if none
```

- **`your_turn` on a card:** `standing.kind == "your_turn"`, or `process.turn == "you"` when the
  patch's relation is `mine`.

---

### Task 1: Per-project stages and the generic `process` record

**Files:**
- Modify: `src/patchtrail/projects/base.py`, `src/patchtrail/projects/__init__.py`,
  `src/patchtrail/snapshot.py`, `src/patchtrail/fetch.py` (`_previous`, `_empty`),
  `src/patchtrail/views.py`, `src/patchtrail/server.py`, `src/patchtrail/render.py`
  (`change_line` fallback)
- Test: `tests/test_projects.py`, `tests/test_snapshot.py`, `tests/test_views.py`,
  `tests/test_server.py`, `tests/test_fetch.py`

**Interfaces:**
- **Produces:**
  - **`base.TITLES: dict[str, str]`:** the six classic ids mapped to their titles.
  - **`StageInput`:** a frozen dataclass with `standing: Standing`, `trailers: list[str]`,
    `commits: list[dict]`, `manual_applied: bool` and `fragment: dict`.
  - **`Project`** gains `titles: dict[str, str] | None = None`,
    `pick_stage: Callable[[StageInput], str] | None = None` and
    `step_notes: Callable[[dict], dict[str, str | None]] | None = None`.
    - **`Project.title(stage_id) -> str`:** the project's titles, then `TITLES`, then
      `id.replace("_", " ").capitalize()`.
  - **`snapshot.stage_of(project, standing, trailers, commits, manual_applied, fragment=None)
    -> str`:**
    - It delegates to `project.pick_stage` when set.
    - A returned id the project doesn't declare becomes `project.stages[0]`.
    - Otherwise today's logic is unchanged.
  - **`compose_state`:**
    - It passes the fragment to `stage_of`.
    - It adds `"process": dict(fragment["process"])` only when the fragment has a non-empty
      `process`.
  - **`snapshot.PROCESS_FLAGS`** (Contracts):
    - `flag_view` adds `"process": {k: p.get(k) for k in PROCESS_FLAGS}` only when the state
      has a `process`.
    - `changes()` emits `Change(f"process:{key}", old, new, True)` for each flagged key whose
      value differs. A missing record counts as all None and `vote_requested` False.
  - **`fetch._previous(view)`** carries the previous `process` when present.
  - **`views.projects(conn, paths) -> list[dict]`:** `ProjectT` without notes (`process: None`
    until Task 7), for the registry's projects plus every distinct `patches.project`, sorted by
    name.
  - **`views.card`:**
    - it adds `changed_at`;
    - it adds `process_hint` (the state's `hint` when the state has `process`, else None);
    - a stored stage the project doesn't declare is reported as `stages[0]`.
  - **`views._steps`** uses `project.step_notes(state)` when set, else today's notes.
  - **`GET /api/projects`** answers 200 `{projects: ProjectT[]}`.
  - **`render.change_line`** falls back to `f"{key}: {old} → {new}"` for `process:*` until
    Task 6.

- [ ] **Step 1: Write the failing tests**
  - `test_projects.py::test_titles`:
    - `get_project("kernel").title("released") == "Released"`;
    - a `Project("x", ("a_b",), None).title("a_b") == "A b"`.
  - `test_projects.py::test_pick_stage_hook`:
    - a project whose `pick_stage` returns `"b"` gives `stage_of(...) == "b"`;
    - a returned `"zzz"` gives `stages[0]`.
  - `test_snapshot.py::test_state_without_process_serializes_as_before`: `compose_state` with
    the classic fragment produces no `"process"` key, and `_dump` equals the dump of the same
    state built without this change (hard-code the expected key set:
    `{"stage","closed","closed_note","standing","trailers","mails","commits","branches","failed","hint","finished"}`).
  - `test_snapshot.py::test_process_flagged_keys`:
    - a change in `texts`, `warning` or `comments_seen` only gives `changes() == []`;
    - `issue` 1→2 gives `[Change("process:issue", 1, 2, True)]`;
    - `unread` follows the flagged change.
  - `test_snapshot.py::test_old_state_without_process`: an old state without the key compared
    with a new one without it gives no changes.
  - `test_views.py::test_card_unknown_stage_falls_back`, `test_card_changed_at`,
    `test_projects_list`:
    - kernel's stages are ids with titles;
    - a patch with project `foo-devel` lists `submitted`, `reviewed` and `accepted`.
  - `test_server.py::test_get_projects`: 200 and the shape above.
  - `test_snapshot.py::test_classic_state_golden`:
    - **Write this first, before changing any code.** Compose a kernel state and a qemu state
      from fixed mails and a fixed kernel fragment, and paste the current output as a literal
      JSON string in the test.
    - It must still pass after the change, so the upgrade can't alter a classic project's
      state.
  - `test_fetch.py::test_reevaluate_records_nothing_new`: for a kernel patch, a second
    `reevaluate(...)` returns None, and the recorded state has no `process` key.
- [ ] **Step 2: Run** `uv run pytest tests/test_projects.py tests/test_snapshot.py
  tests/test_views.py tests/test_server.py tests/test_fetch.py -q`. **Expected:** the new tests
  fail.
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Run** `uv run pytest -q`. **Expected:** all pass.
- [ ] **Step 5: Commit:** `git commit -s -m "stages per project; a trail's process record is stored, flagged and diffed"`

### Task 2: The GitHub reader

**Files:**
- Create: `src/patchtrail/sources/github.py`, `src/patchtrail/schema/004_http_cache.sql`,
  `tests/ghfix.py`, `tests/test_github.py`
- Modify: `src/patchtrail/config.py` (`github_token: str | None = None`; a non-string value is
  ignored)

**Interfaces:**
- **Produces:**
  - **Migration `004_http_cache.sql`:**
    `CREATE TABLE http_cache (url TEXT PRIMARY KEY, etag TEXT, data TEXT NOT NULL, fetched_at INTEGER NOT NULL);`
  - **`class GitHubError(Exception)`.**
  - **`class GitHubLimited(GitHubError)`,** with `reset_at: int`.
  - **`class GitHub(db_path, *, token=None, urlopen=None, now=time.time, timeout=30.0)`:**
    - It knows nothing about issues or the spec. It is the reader the later GitHub PR work
      reuses, so it is general from the start.
    - **`get(path: str, keep: Callable[[Any], Any], *, paginate: bool = False) -> Any`:**
      - The path must start with `/repos/` or `/search/`; anything else raises `ValueError`.
      - It sends `If-None-Match` with the stored ETag.
      - A 200 stores `json.dumps(keep(body))` and the ETag, and returns `keep(body)`.
      - A 304 returns the stored data.
      - Raises `GitHubLimited` or `GitHubError`.
      - **`paginate`:**
        - It adds `per_page=100`.
        - On a 200 of the first page, it follows each `Link: <…>; rel="next"` (only URLs on
          `https://api.github.com/`) and concatenates the JSON lists before `keep`.
        - The ETag is the first page's.
        - A 304 on the first page returns the stored data without fetching other pages.
    - **`requests: int`:** how many HTTP requests were made.
    - **`limited_until: dict[str, int]`:** keyed by rate-limit resource. Paths under
      `/search/` are `search`, everything else `core`, matching GitHub's
      `X-RateLimit-Resource`. A limit on one resource never blocks the other.
    - When `urlopen` is None, it resolves `urllib.request.urlopen` at call time, so the
      hermetic patch applies.
  - **Request headers:** `Accept: application/vnd.github+json`,
    `X-GitHub-Api-Version: 2022-11-28`, `User-Agent: patchtrail/<__version__>`, and
    `Authorization: Bearer <token>` only when a token is set.
  - **Rate limit:**
    - A 403 or 429 with `X-RateLimit-Remaining: 0`, or a body message containing
      "rate limit", raises `GitHubLimited(reset_at=int(X-RateLimit-Reset or now+3600))`.
    - Any answer with remaining `0` sets `limited_until[resource]` too.
    - While `now < limited_until[resource]`, `get` raises `GitHubLimited` without a request.
  - **Errors:** `URLError`, other HTTP errors and bad JSON raise `GitHubError` with the URL
    path and the status only.

- [ ] **Step 1: Write the failing tests** (`tests/ghfix.py`: `FakeUrlopen(routes)`).
  - **How the fake works:**
    - `routes` maps a full URL to a list of `(status, headers, body_bytes)` answers, used in
      order.
    - It records every request's URL and headers.
    - It raises `urllib.error.HTTPError` for status ≥ 400 and returns a response object
      otherwise, including 304 as an `HTTPError`, the way urllib does.
  - `test_first_get_stores_etag_and_kept_data`, `test_304_returns_cached`: the second request
    carries `If-None-Match: "e1"`, and the result equals the kept data.
  - `test_cache_survives_new_instance`.
  - `test_token_header_and_never_in_errors`: the header is `Bearer t0ken-xyz`, and a 500 raises
    `GitHubError` whose `str()` lacks `t0ken-xyz`.
  - `test_no_token_no_authorization`.
  - `test_user_agent_generic`: the User-Agent equals `f"patchtrail/{__version__}"`.
  - `test_rate_limited_then_refuses`:
    - a 403 with `X-RateLimit-Remaining: 0` and `X-RateLimit-Reset: 2000000000` raises
      `GitHubLimited` with `reset_at == 2000000000`;
    - the next `get` raises without a request (`requests` unchanged).
  - `test_remaining_zero_on_200_blocks_next`.
  - `test_search_limit_does_not_block_core`: a rate-limited `/search/issues` call leaves
    `/repos/...` calls working.
  - `test_paginates_link_next`:
    - three pages of 100, 100 and 5 comments make 205 items and 3 requests;
    - a `rel="next"` URL on another host is not followed;
    - a later 304 on page 1 makes 1 request and returns the 205.
  - `test_network_error_is_github_error`.
  - `test_path_must_be_repos_or_search`.
  - `test_config.py::test_github_token`: default None; read from TOML.
- [ ] **Step 2: Run** `uv run pytest tests/test_github.py tests/test_config.py -q`.
  **Expected:** they fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q`. **Expected:** all pass. The migration test in
  `test_db`/`test_store` (if any lists versions) is updated to 4.
- [ ] **Step 5: Commit:** `git commit -s -m "github: a read-only API reader with ETag cache and rate-limit handling"`

### Task 3: Spec signals: pure parsing

**Files:**
- Create: `src/patchtrail/projects/virtio_spec/__init__.py` (`SPEC_STAGES`, `SPEC_TITLES` only
  in this task), `src/patchtrail/projects/virtio_spec/signals.py`, `tests/test_virtio_signals.py`,
  `tests/data/virtio/ballot-3922.html`, `ballot-3926.html`, `ballot-3929.html`
- Modify: `src/patchtrail/mail.py`, `src/patchtrail/projects/base.py` (PatchView),
  `src/patchtrail/fetch.py` (`_load`), `src/patchtrail/store.py`

**Interfaces:**
- **Produces:**
  - **`MailInfo.fixes_urls: tuple[str, ...] = ()`:** every body line matching
    `^Fixes:\s*(https?://\S+)\s*$` (case-insensitive), in any mail, reply or not.
  - **`store.link_rows(conn, patch_id) -> list[tuple[str, int]]`:** `(url, added_at)` in
    insertion order.
  - **`PatchView`** gains:
    - `links: tuple[tuple[str, int], ...] = ()`;
    - `revision_of: dict[str, int]`, default empty: every stored mail's msgid mapped to the
      version of the series revision whose thread holds it, using `fetch._below` per revision.
    `fetch._load` fills both.
  - **In `signals.py`:**
    - `ISSUE_FIXES = re.compile(r"^https://github\.com/oasis-tcs/virtio-spec/issues/(\d+)$")`
      is applied to each `fixes_urls` entry.
    - `ISSUE_LINK` is the same pattern, allowing one trailing `/`.
    - `BALLOT_URL = re.compile(r"^https://groups\.oasis-open\.org/higherlogic/ws/public/ballot\?id=(\d+)$")`.
    - `BALLOT_LINE = re.compile(r"BALLOT CREATED AT URL:\s*(\S+)")`.
    - `LABEL = re.compile(r"^virtio-v\d+\.\d+-cs\d+$")`.
    - **`author_mails(view, mine) -> list[MailInfo]`:** mails from `view.author`, plus, when
      `view.relation == "mine"`, from any address in `mine` (§8.4).
    - **`issue_number(view, mine) -> tuple[int, str] | None`:** `(n, "mail"|"link")`.
      - The candidates are author mails' `Fixes:` issue URLs, dated by the mail's date, and
        `ISSUE_LINK` links, dated by `added_at`.
      - The newest wins, and on a tie the mail wins.
    - **`vote_requested(view, mine, issue) -> bool`.**
    - **`newest_version(view) -> int`:** the maximum of `revision_of`, or 1.
    - **`newest_revision_msgids(view, mine) -> set[str]`:** the newest revision's root, plus the
      author's non-reply mails in that revision.
    - **`lore_msgids(text) -> list[str]`:**
      - Message-IDs from lore URLs in the text, URL-decoded.
      - The forms are `https://lore.kernel.org/<list|all|r>/<msgid>[/...]` and
        `https://lore.kernel.org/<msgid>`.
    - **`body_revision(msgids, view, mine) -> tuple[bool, int | None]`:** whether the latest
      revision is named, and the highest version named.
    - **`maturity(tag) -> tuple[int, int, int, int] | None`:**
      - It accepts `v1.5-cs01` and `virtio-v1.1-csd01`.
      - The result is `(major, minor, rank, number)`, with ranks `wd`=0, `csd`=1, `csprd`=2,
        `cs`=3 and `os`=4. Other tags give None.
      - Before relying on it, run `git ls-remote --tags https://github.com/oasis-tcs/virtio-spec.git`
        once. Report in the task report any maturity outside these five.
    - **`released_and_draft(tags) -> tuple[str | None, str | None]`:** among the tags given
      (those containing the commit), the lowest by `maturity` with rank ≥ 3, and the lowest with
      rank < 3.
    - **`parse_eastern(text) -> int | None`:**
      - It parses `"Tue, May 12 2026 4:30 am Eastern Daylight Time"` or `… Eastern Standard
        Time`.
      - It uses `zoneinfo.ZoneInfo("America/New_York")` and returns epoch seconds.
    - **`parse_ballot(html) -> dict | None`:**
      - The result is `{"issue": int|None, "opens": int|None, "closes": int|None, "closed": bool}`.
      - The page is turned into text with `html.parser` (tags dropped, whitespace collapsed).
      - Title `Resolve Issue #(\d+):`, `Opening Date …`, `Closing Date …`, and
        `Ballot has closed.`.

- [ ] **Step 1: Capture the ballot fixtures.**
  - Fetch them with `curl -s -A 'patchtrail-tests'`, for example
    `'https://groups.oasis-open.org/higherlogic/ws/public/ballot?id=3922'`, and likewise 3926
    and 3929.
  - Replace address-like tokens as in "Calls" above, and save them under `tests/data/virtio/`.
- [ ] **Step 2: Write the failing tests** (`test_virtio_signals.py`; build mails with
  `tests/mails.make_mail` and views with the `view` fixture):
  - `test_fixes_urls_parsed`:
    - a body line `Fixes: https://github.com/oasis-tcs/virtio-spec/issues/246` is captured;
    - `Fixes: abcdef123456 ("x")` is not.
  - `test_issue_from_reply`: a #246-style vote-request reply from the author gives
    `(246, "mail")`.
  - `test_issue_from_commit_message`: the v6 patch mail of #248 carries the line → `(248, "mail")`.
  - `test_issue_from_link`, `test_issue_newest_wins` (both orders).
  - `test_other_sender_ignored`:
    - a third party's `Fixes:` line doesn't count;
    - the user's second address counts on a `mine` patch and not on a `following` one.
  - `test_lore_msgids_forms`:
    - `/all/`, `/virtio-comment/`, `/r/` and bare forms are found;
    - `%40` decodes to `@`.
  - `test_body_revision`: v2 named gives `(True, 2)`; only v1 named gives `(False, 1)`; nothing
    gives `(False, None)`.
  - `test_release_order`:
    - `released_and_draft(["v1.5-csd01", "v1.5-cs01"]) == ("v1.5-cs01", "v1.5-csd01")`;
    - `maturity("v1.4-cs01") > maturity("v1.4-csd01")`;
    - `maturity("virtio-v1.1-csd01") == (1, 1, 1, 1)`;
    - `maturity("liburing-2.5") is None`.
  - `test_parse_ballot_3922`:
    - `issue == 246`;
    - `opens == 1778574600` (2026-05-12 08:30 UTC);
    - `closes == 1779179400` (2026-05-19 08:30 UTC);
    - `closed is True`.
    - Both constants were checked with `date -ud` when the plan was written.
  - `test_parse_eastern_standard`: `"Tue, Dec 1 2026 4:30 am Eastern Standard Time"` gives
    `1796117400` (09:30 UTC).
  - `test_ballot_url_pattern`:
    - the exact URL matches;
    - `http://`, another host, `id=1&x=2`, a trailing `/` and `id=` with no digits don't.
- [ ] **Step 3: Run** `uv run pytest tests/test_virtio_signals.py -q`. **Expected:** they fail.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Run** `uv run pytest -q`. **Expected:** all pass.
- [ ] **Step 6: Commit:** `git commit -s -m "virtio-spec: parse issue references, lore links, spec tags and ballot pages"`

### Task 4: Spec decisions, texts, detection and the project

**Files:**
- Create: `src/patchtrail/projects/virtio_spec/process.py`, `tests/test_virtio_process.py`
- Modify: `src/patchtrail/projects/virtio_spec/__init__.py`, `src/patchtrail/projects/__init__.py`,
  `tests/test_projects.py`

**Interfaces:**
- **Consumes:** Task 1 (`StageInput`, `Project` hooks) and Task 3 (`signals`).
- **Produces:**
  - **`Facts`:** a frozen dataclass with these fields:
    - `issue: int|None`, `issue_source`, `issue_state`, `closed_by`, `label`;
    - `body_names_latest: bool|None`, `body_names_version: int|None`, `latest_version: int`;
    - `vote_requested: bool`, `ballot: dict|None`;
    - `commit: str|None` (the full sha on master), `release: str|None`, `draft_tag: str|None`;
    - `quiet_since: int` (the newest mail date in the newest revision's thread);
    - `settle_days: int`, `standing_kind: str`, `now: int`.
  - **`decide(f: Facts) -> dict`:** returns `{"row", "stage_floor", "turn", "hint", "warning"}`.
    - Go through §8.5's table top down; the first match wins.
    - The rows are `released`, `applied`, `merged`, `closed_ballot_no_label`, `closed_no_ballot`,
      `ballot_closed`, `ballot_open`, `vote_requested`, `issue_no_request`, `review_settled` and
      `in_review`.
    - **The floors:**

      | Rows | `stage_floor` |
      |---|---|
      | `released` | `released` |
      | `applied` | `applied` |
      | `merged` | `merged` |
      | `closed_ballot_no_label`, `ballot_closed`, `ballot_open` | `ballot` |
      | `closed_no_ballot`, `vote_requested`, `issue_no_request` | `vote_requested` |
      | `review_settled`, `in_review` | None |

    - **The hints,** exact strings. Dates use `render.day` / `render.day_time`, which are local
      time.

      | Row | Hint |
      |---|---|
      | `applied` | `f"merged as {sha[:12]}; targets {label}"`. Without a label: `f"merged as {sha[:12]}"`. With a draft, `f"; in draft {draft}"` is appended. |
      | `merged` | `f"editor closed #{n}; waiting for the commit on GitHub"` |
      | `closed_ballot_no_label` | `f"issue #{n} closed by {who} after ballot {id}, with no release label: read the issue"` |
      | `closed_no_ballot` | `f"issue #{n} closed without a ballot by {who}: read the issue"` |
      | `ballot_closed` | `f"ballot closed {day(closes)}; the result is not public. The editor merges in batches"` |
      | `ballot_open` | `f"ballot open until {day_time(closes)}"` |
      | `vote_requested` | `"waiting for a TC officer to create the ballot"` |
      | `issue_no_request` | `f"reply to v{latest_version} asking for a ballot, with the Fixes: line"` |
      | `review_settled` | `"if review has settled: open an issue, then ask for a ballot"` |
      | `released`, `in_review` | None |

    - **Turns:**
      - `merged` and `ballot_closed` → `editor`;
      - `ballot_open` and `vote_requested` → `tc`;
      - `closed_*`, `issue_no_request` and `review_settled` → `you`;
      - the others → None.
    - **The warning:** when an issue is known and open and `body_names_latest is False`:
      - with a version named: `f"issue #{n} links v{K}, latest is v{N}: edit the issue description"`;
      - with none named: `f"issue #{n} links no revision: edit the issue description"`;
      - in both cases `turn` becomes `you`.
  - **`texts(view, mine, issue: int | None, row: str) -> dict | None`:**
    - Rows `review_settled` and `issue_no_request` only; None otherwise.
    - **`issue_title`:** the subject without a leading `[...]` tag.
    - **`issue_body`:** the first non-empty paragraph of the newest root's body, then
      `"\n\nFix: https://lore.kernel.org/all/<root msgid>/"`.
    - **`issue_form_url`:**
      `"https://github.com/oasis-tcs/virtio-spec/issues/new?" + urlencode({"title":…,"body":…})`.
      - The three issue fields are None for `issue_no_request`.
    - **`reply_to`:** the newest root msgid.
    - **`reply_text`:** `"Could please open a voting ballot for these changes?\n\nFixes: https://github.com/oasis-tcs/virtio-spec/issues/<n or NNN>"`.
  - **`pick_stage(inp: StageInput) -> str`:** the highest, by `SPEC_STAGES` index, of:
    - `process.stage_floor`;
    - `reviewed` if there are trailers, else `submitted`;
    - `applied` if `manual_applied`.
  - **`step_notes(state) -> dict[str, str | None]`** (§8.3):
    - `vote_requested`: `"issue #N"`;
    - `ballot`: `f"ballot {id}, {day(opens)} to {day(closes)}"`, plus `", closed"`;
    - `merged`: `f"closed by {who}, targets {label}"`;
    - `applied`: the newest commit's short sha;
    - `released`: its release.
  - **`virtio_spec.PROJECT`:** `Project("virtio-spec", SPEC_STAGES, None, titles=SPEC_TITLES,
    pick_stage=pick_stage, step_notes=step_notes)`. Task 5 sets the trail. It is registered
    in `projects._REGISTRY`.
  - **`detect_project`:** the rules of Global Constraints, before the kernel rule.

- [ ] **Step 1: Write the failing tests** (`test_virtio_process.py`, with `Facts` built
  directly).
  - **One test per row**, asserting `row`, `stage_floor`, `turn` and the exact hint.
  - **The real cases:**
    - `test_case_246`: closed by `paravmellanox`, label `virtio-v1.5-cs01`, ballot 3922
      closed, commit found, no release → `applied`, hint
      `"merged as <sha12>; targets virtio-v1.5-cs01"`.
    - `test_case_249` and `test_case_239`: `ballot_closed`, `editor`.
    - `test_case_245`: closed by `mstsirkin`, no label, no ballot → `closed_no_ballot`, floor
      `vote_requested`.
    - `test_case_248`: issue from a mail, `vote_requested`, `tc`.
  - **The other cases:**
    - `test_link_only`: `issue_no_request`, `you`.
    - `test_warning_links_v1`: a v1 link with v2 latest gives the exact warning string and
      `you`.
    - `test_settle_7_days`: quiet 8 days gives `review_settled`. Quiet 6 days, or standing
      `your_turn`, gives `in_review`.
    - `test_closed_without_label_never_merged`: for every closed-issue combination without the
      label, `stage_floor != "merged"`.
    - `test_no_text_says_passed`: over every row's hint and warning, neither `"passed"` nor
      `"failed"` appears.
  - **`test_texts`:**
    - the title from `[PATCH v2] virtio-gpu: add X` is `virtio-gpu: add X`;
    - the body ends with the `Fix:` line;
    - the form URL decodes back to the title and body;
    - the reply text has `issues/NNN` when no issue is known.
  - **`test_pick_stage`:** a floor `ballot` with trailers gives `ballot`; no floor with
    trailers gives `reviewed`; `manual_applied` gives `applied`.
  - **`test_projects.py::test_detect`** adds these parametrized cases:
    - `("virtio-comment@lists.linux.dev",)` → `virtio-spec`;
    - `("virtio-dev@lists.linux.dev",)` → `virtio-spec`;
    - `("virtualization@lists.linux.dev", "virtio-dev@lists.linux.dev")` → `kernel`;
    - `("virtio-comment@lists.linux.dev", "virtualization@lists.linux.dev")` → `virtio-spec`;
    - `("linux-cxl@lists.linux.dev",)` → `kernel`.
  - **`test_projects.py::test_spec_project`:** stages and titles as in Contracts.
- [ ] **Step 2: Run** `uv run pytest tests/test_virtio_process.py tests/test_projects.py -q`.
  **Expected:** they fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q`. **Expected:** all pass.
- [ ] **Step 5: Commit:** `git commit -s -m "virtio-spec: stages, whose turn, hints, texts to paste; detection"`

### Task 5: The spec trail

**Files:**
- Create: `src/patchtrail/projects/virtio_spec/trail.py`, `tests/specfix.py`,
  `tests/test_virtio_trail.py`
- Create: `tests/data/virtio/issue-{246,249,239,245,248,250}.json`, `…-comments.json`
- Modify: `src/patchtrail/projects/gittrail.py`, `src/patchtrail/projects/virtio_spec/__init__.py`
  (set the trail factory), `tests/ghfix.py` (ballot routes)

**Interfaces:**
- **Consumes:** Tasks 1–4.
- **Produces:**
  - **`GitTrail(..., tags: str | tuple[str, ...] = "v*")`:** one fetch refspec per glob.
  - **`GitTrail.tags_containing(sha) -> list[str]`:** tag names without the ref prefix.
  - **`GitTrail.search(patch) -> str | None`:** today's subject-and-author search, made public.
  - **`VirtioSpecTrail(paths, cfg, *, github=None, urlopen=None, now=time.time)`:**
    - **The defaults:**
      - repository `https://github.com/oasis-tcs/virtio-spec.git`, branch `master`, tags
        `("v*", "virtio-v*")`;
      - the `cfg.projects["virtio-spec"]` keys `repo`, `branch` and `settle_days` (default 7)
        override them;
      - `github` defaults to `GitHub(paths.db, token=cfg.github_token, urlopen=urlopen)`.
    - **`prepare`:** fetches the repository through its `GitTrail`. A failure is logged as
      `GitTrail` does today.
    - **`evaluate(patch, progress) -> TrailResult`.** `fragment` is
      `{"commits", "branches": {}, "failed": {}, "hint", "process"}`, and the steps are:
      1. **Find the issue** with `signals.issue_number`.
      2. **Read the issue from GitHub,** unless the previous record has the same issue, closed,
         and a commit was found (`stage_floor` in `applied`/`released`). Use
         `get("/repos/oasis-tcs/virtio-spec/issues/<n>", keep=…)`, where `keep` returns
         `{"state", "closed_by" (login or None), "labels" (names matching LABEL), "comments"
         (count), "lore_msgids" (signals.lore_msgids(body))}`.
      3. **Read the comments** only when there is no previous ballot or
         `comments != comments_seen`.
         - Use `get(".../issues/<n>/comments", keep=…, paginate=True)`, so a ballot comment
           past the first page is seen.
         - `keep` returns the list of `BALLOT_LINE` URLs in order.
      4. **The ballot:**
         - Take the newest URL fully matching `BALLOT_URL`; never fetch any other.
         - Fetch the page with `urlopen(Request(url, headers={"User-Agent": …}), timeout=30)`
           when the id is new, or the previous ballot has `closed` False.
         - A page whose `issue` differs from `n` is ignored, with the log line
           `f"{name}: ballot {id} is for issue #{x}, not #{n}"`.
         - A parse or network failure keeps the previous ballot.
      5. **The commit:**
         - Stored commits first.
         - Otherwise `git log --format=%H --fixed-strings --grep=<Fixes line> upstream`,
           keeping only commits whose message has the line exactly (`^Fixes: <url>$`).
         - Otherwise `GitTrail.search`. A commit found is reported in `commits_found`.
      6. **Release:** `signals.released_and_draft(tags_containing(sha))`.
      7. **Decide:** build `Facts`, `decide()` and `texts()`, then assemble the Contracts
         record.
    - **On failure:**
      - `GitHubLimited` → log once per run `f"GitHub rate limit: resets at {render.day_time(reset_at)}"`;
      - `GitHubError` → log `f"{name}: GitHub: {e}"`;
      - either way, the issue fields, `comments_seen` and the ballot come from
        `patch.prev_state["process"]`.
      - After `GitHubLimited`, no further GitHub call is made in this run.

- [ ] **Step 1: Capture the GitHub fixtures.**
  - Fetch with `curl -s -H 'Accept: application/vnd.github+json' -A 'patchtrail-tests'`:
    - `https://api.github.com/repos/oasis-tcs/virtio-spec/issues/<n>`;
    - `…/issues/<n>/comments`;
    - for 246, 249, 239, 245, 248 and 250.
  - That is 12 requests, well within the 60 an hour.
  - Map addresses as in "Calls", and keep logins.
- [ ] **Step 2: Write `tests/specfix.py`.**
  - It makes a bare repository with `master`. Commits are authored by `Contributor
    <c@example.org>` and committed by `Editor <e@example.org>`.
  - **Commits:**
    - `virtio-gpu: add X`, with
      `Fixes: https://github.com/oasis-tcs/virtio-spec/issues/246` in its message;
    - a decoy whose message has `issues/2460`.
  - **Tags:**
    - before the fix: `v1.3-wd02`, `v1.4-csd01`, `v1.4-cs01` and `virtio-v1.1-csd01`;
    - optional `v1.5-csd01` and `v1.5-cs01` after it, from a parameter.
  - It returns `.url` (`file://`) and `.sha`.
- [ ] **Step 3: Write the failing tests** (`test_virtio_trail.py`; the GitHub and ballot answers
  come from `FakeUrlopen`; the mails from `make_mail`).
  - `test_case_246_applied`:
    - the record has issue 246, `closed`, `paravmellanox`, label `virtio-v1.5-cs01`, and a
      ballot with `id` 3922 and `closed` True;
    - the commit stage is `applied` and the hint is exact;
    - `compose_state(...)["stage"] == "applied"`.
  - `test_released_at_cs`: with the v1.5 tags, `released`, `release == "v1.5-cs01"`.
  - `test_draft_noted`: with only `v1.5-csd01`, `applied`, `draft_tag == "v1.5-csd01"`.
  - `test_case_249_ballot_closed`.
  - `test_case_245_closed_no_ballot`.
  - `test_case_248_vote_requested`.
  - `test_case_250_status_comments_no_ballot`.
  - `test_decoy_fixes_not_matched`: #246's commit is never taken for issue 2460, and the other
    way round.
  - `test_ballot_for_other_issue_ignored`.
  - `test_ballot_url_other_host_never_fetched`: a comment with
    `BALLOT CREATED AT URL: https://evil.example/ballot?id=1`; the fake asserts that URL is
    never requested.
  - `test_rate_limited_keeps_previous`:
    - two spec patches with previous records, and a 403 rate-limit answer;
    - both records equal the previous ones;
    - exactly one log line starts `GitHub rate limit: resets at`;
    - one request in total.
  - `test_not_asked_again_when_closed_and_applied`: zero requests.
  - `test_comments_only_when_count_changed`.
  - `test_ballot_page_not_fetched_after_closed`.
  - `test_end_to_end_and_reevaluate`:
    - `run_fetch` with a fake lore source and `trails={"virtio-spec": trail}`, for a patch
      sent to virtio-comment;
    - the project becomes `virtio-spec` and the snapshot holds the record;
    - then `fetch.reevaluate` with `urlopen` raising gives no new snapshot.
  - `test_other_projects_unchanged_by_full_run`:
    - a kernel patch and a virtio-spec patch;
    - two full `run_fetch` runs with a fake kernel trail that returns a fixed fragment;
    - the second run records no new snapshot for the kernel patch, and its state has no
      `process` key.
- [ ] **Step 4: Run** `uv run pytest tests/test_virtio_trail.py tests/test_gittrail.py -q`.
  **Expected:** the new tests fail.
- [ ] **Step 5: Implement.**
- [ ] **Step 6: Run** `uv run pytest -q`. **Expected:** all pass.
- [ ] **Step 7: Commit:** `git commit -s -m "virtio-spec: follow the issue, the ballot and the spec repository"`

### Task 6: Showing the process: History lines, `ptl ls`/`show`, cards and the detail

**Files:**
- Modify: `src/patchtrail/render.py`, `src/patchtrail/cli.py`, `src/patchtrail/views.py`,
  `src/patchtrail/snapshot.py` (`process_changed_at`)
- Test: `tests/test_render.py` (create if absent), `tests/test_cli_read.py`,
  `tests/test_views.py`

**Interfaces:**
- **Produces:**
  - **`render.change_line` for `process:*`,** exact strings. `state` gives `closed_by` and the
    ballot.

    | Change | Line |
    |---|---|
    | `issue` None→n | `f"issue #{n}"` |
    | `issue` a→b | `f"issue #{a} → #{b}"` |
    | `issue_state` →closed, with a ballot or label | `f"issue closed by {who}"` |
    | `issue_state` →closed, neither | `f"issue closed without a ballot by {who}"` |
    | `issue_state` →open | `"issue reopened"` |
    | `label` | `f"label {new}"` |
    | `ballot` new id | `f"ballot {id} created: {day(opens)} to {day(closes)}"` |
    | `ballot` closed False→True | `"ballot closed"` |
    | `vote_requested` True | `"vote requested (Fixes: reply sent)"` |
    | `body_names_latest` True | `"issue description links the latest revision"` |
    | `body_names_latest` False | `"issue description doesn't link the latest revision"` |
    | `draft_tag` | `f"in draft {new}"` |
    | `turn` | `f"turn: {name}"`, where `name` is `you`, `TC`, `editor` or `nobody` |

  - **`render.spec_lines(state, *, texts: bool) -> list[str]`:** indented like `kernel_lines`.
    - **Line 1:**
      - `f"    issue #{n} ({state})"`, or `"    no issue yet"`;
      - then `" · Fixes: reply sent"` or `" · no Fixes: reply yet"`;
      - then `f" · ballot {id} open until {day_time}"` or `f" · ballot {id} closed {day}"`;
      - then `f" · label {label}"`.
    - **Then** the warning, if any, then the hint.
    - **With `texts`:**
      - `"    issue to open:"`, the title and body indented 6 spaces, and `"    form: <url>"`;
      - `f"    reply to <{reply_to}>:"` and the reply text indented 6 spaces.
  - **`cmd_ls`** prints `spec_lines(state, texts=False)` for `virtio-spec`. **`ptl show`**
    prints `spec_lines(state, texts=True)` after the summary.
  - **`snapshot.process_changed_at(conn, patch_id) -> int | None`:** the `taken_at` of the
    newest snapshot whose flagged process view differs from the one before it.
  - **`views.card`:**
    - **`your_turn`** follows the Contracts rule.
    - **`idle`** for a patch whose state has `process`:
      - False when `issue_state == "open"`;
      - otherwise the existing rule, with "newest mail" replaced by the later of the newest
        mail and `process_changed_at`.
  - **`views.detail`** adds `process: ProcessT | None`:
    - `issue_url` is `https://github.com/oasis-tcs/virtio-spec/issues/<n>`;
    - `ballot.url` is the ballot URL.
  - **The steps** use `step_notes`.

- [ ] **Step 1: Write the failing tests**
  - Each `change_line` string above.
  - `test_cli_read.py::test_show_spec`: the issue line, the hint and the texts appear.
    `test_ls_spec_no_texts`.
  - `test_views.py`:
    - `test_card_your_turn_from_process` covers `mine` and `following`.
    - `test_card_idle_with_open_issue_false`.
    - `test_card_idle_after_process_change`: a closed issue with a process change 10 days ago
      is not idle; 200 days ago it is.
    - `test_detail_process`.
    - `test_steps_notes_spec`.
- [ ] **Step 2: Run** the three test files. **Expected:** they fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q`. **Expected:** all pass.
- [ ] **Step 5: Commit:** `git commit -s -m "show the spec process: History, ls/show, cards and detail"`

### Task 7: Process notes and `ptl process`

**Files:**
- Create: `src/patchtrail/projects/notes.py`, `src/patchtrail/data/process/virtio-spec.md`,
  `kernel.md`, `mail-only.md`, `git.md`, `tests/test_notes.py`
- Modify: `pyproject.toml` (package-data adds `"data/process/*.md"`), `src/patchtrail/cli.py`,
  `src/patchtrail/views.py` (`projects()` fills `process`), `src/patchtrail/server.py`

**Interfaces:**
- **Produces:**
  - **`notes.note_for(project: str, paths: Paths) -> tuple[str, str] | None`:** returns
    `(text, "user" | "shipped")`. It looks for, in order:
    1. `paths.home / "process" / f"{project}.md"`;
    2. the shipped `<project>.md`;
    3. `git.md` for a `GitTrail` project (`erofs-utils`, `liburing`);
    4. `mail-only.md` for a project with no trail.
    - Shipped files are read with `importlib.resources`.
  - **`notes.sections(text) -> list[str]`:** the titles of the `## ` headings, in order.
  - **`ptl process [NAME]`:**
    - With no NAME, it prints one line per project in `views.projects`, as `f"{name:<14} {source or 'none'}"`.
    - A NAME that is a project prints its note verbatim. Otherwise a patch NAME prints its
      project's note.
    - With neither, it raises `CliError(f"no project or patch named {NAME}")`.
  - **`GET /api/projects/<name>/process`:** 200 `{project, source, text, sections}`, or 404
    `{"error": "no process note for <name>"}`.
  - **The note files:**
    - The intro comes first, then one `## <Title>` section per stage title of every project
      that uses the file:
      - `virtio-spec.md`: the seven spec titles;
      - `kernel.md`: Submitted … Backports;
      - `mail-only.md`: Submitted, Reviewed, Accepted;
      - `git.md`: Submitted … Released.
    - **Content:**
      - `virtio-spec.md`: from §8.2, with who acts, the #236 template, the `Fixes:` reply, the
        ballot page's public and hidden parts, editor batching and tag maturity. It links
        `https://github.com/oasis-tcs/virtio-spec/blob/master/README.md` and `…/CONTRIBUTING.md`.
      - `kernel.md`: from the main design §6.
    - **Format:** plain Markdown only, within the Task 9 subset: headings, paragraphs, `-` and
      `1.` lists, fenced code, inline code, `**bold**`, `*em*` and `[text](https://…)` links.
      No HTML.

- [ ] **Step 1: Write the failing tests** (`test_notes.py`)
  - `test_user_note_wins`.
  - `test_fallbacks`: qemu → mail-only, liburing → git, `foo-devel` → mail-only, kernel →
    kernel.
  - `test_sections_cover_stages`: for each registry project and `foo-devel`, every
    `project.title(s)` is among `sections(note)`.
  - `test_notes_have_no_html`: no `<` followed by a letter or `/` outside code fences.
  - `test_cli_process_list_and_show`: a project name, a patch name, and an unknown name exits
    with the error.
  - `test_server.py::test_process_note` (200 and 404); `test_get_projects` sees `process`.
  - `test_spdx.py` is unaffected (`.md` is not checked).
- [ ] **Step 2: Run** `uv run pytest tests/test_notes.py tests/test_server.py -q`. **Expected:**
  they fail.
- [ ] **Step 3: Implement**, and write the four notes.
- [ ] **Step 4: Run** `uv run pytest -q`, then `d=$(mktemp -d) && uv build --wheel -o "$d" && unzip -l "$d"/*.whl`.
  **Expected:** all pass, and the wheel lists `patchtrail/data/process/virtio-spec.md`.
- [ ] **Step 5: Commit:** `git commit -s -m "process notes per project; ptl process and the API"`

### Task 8: The web page: lanes

**Files:**
- Modify: `web/src/types.ts`, `web/src/api.ts`, `web/src/App.tsx`, `web/src/lib/board.ts`,
  `web/src/components/Board.tsx`, `web/src/components/Card.tsx`, `web/src/styles.css`
- Test: `web/src/lib/board.test.ts`, `web/src/components/Board.test.tsx`,
  `web/src/components/Card.test.tsx`, `web/src/App.test.tsx`

**Interfaces:**
- **Consumes:** the API additions in Contracts.
- **Produces:**
  - **`getProjects(): Promise<{projects: ProjectT[]}>`.** App loads it on start. It loads again
    when a card names a project it doesn't know.
  - **`lanes(cards, projects, now, order: string[]) -> Lane[]`,** where
    `Lane = {project: string; columns: Column[]; total: number; unread: number}`:
    - **Columns:**
      - `Column` gains `title`.
      - A project's columns are its stages, in order, from `ProjectT`.
      - A project missing from `projects` gets `submitted`, `reviewed` and `accepted`.
      - A card whose stage its project doesn't declare goes in the first column.
    - **Inside a column:** order, idle and older folds as today (`columns()` logic, per lane).
    - **Lanes:** only for projects with at least one card, in the order of `order`. Projects
      missing from `order` come after it, by `laneOrder`.
  - **`laneOrder(cards) -> string[]`:** projects by max `changed_at`, descending, ties by name.
  - **The order in App:**
    - App keeps `order` in state, computed from the visible cards when they first arrive and
      whenever `filters` change.
    - A poll never recomputes it. A new project is appended.
  - **`Board`:**
    - **Lane header:** a `button` with `aria-expanded`, reading `"<project> · N"` and
      `" · M unread"` when M > 0.
    - **Lane folds:** a folded lane renders only its header. The fold state is kept in
      `localStorage["patchtrail.lanes"]`, wrapped in try/catch.
    - **Column folds:** the fold keys become `${project}:${stage}:${kind}` in
      `localStorage["patchtrail.folds"]`. Old keys are ignored.
    - **Layout:** each lane's columns scroll sideways.
    - **The project filter** leaves one lane.
  - **`Card`:**
    - a line `process_hint` (muted, ellipsised) when non-null;
    - chip class `v` for `virtio-spec`, with a colour in `styles.css`.

- [ ] **Step 1: Write the failing tests**
  - `board.test.ts`:
    - `lanes` gives two projects their own columns;
    - an unknown stage goes in the first column;
    - a missing project gets the mail-only columns;
    - folds per lane: an unread card never folds;
    - `laneOrder` by `changed_at`.
  - `Board.test.tsx`:
    - a lane fold toggles and persists under `patchtrail.lanes`;
    - the counts are shown;
    - **"lane order stays across polls":** re-render with new `changed_at` values and the same
      filters, and the order is unchanged; change a filter and it is recomputed.
  - `Card.test.tsx`: `process_hint` is shown; the `v` chip.
  - `App.test.tsx`: `/api/projects` is fetched once on start.
- [ ] **Step 2: Run** `cd web && npm test`. **Expected:** they fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm test && npm run build`. **Expected:** both pass.
- [ ] **Step 5: Commit:** `git commit -s -m "web: a lane per project with its own columns"`

### Task 9: The web page: the process block and the Process tab

**Files:**
- Create: `web/src/lib/markdown.ts`, `web/src/components/Markdown.tsx`,
  `web/src/components/Process.tsx`, `web/src/components/ProcessBlock.tsx` (each with a test)
- Modify: `web/src/lib/route.ts`, `web/src/components/Panel.tsx`,
  `web/src/components/Overview.tsx`, `web/src/api.ts`, `web/src/styles.css`

**Interfaces:**
- **Produces:**
  - **`parseMarkdown(text) -> Block[]`.**
    - Blocks: `heading{level 1–3, text}`, `para{inl}`, `list{ordered, items: Inline[][]}`,
      `code{text}`.
    - Inline: `text`, `code`, `strong`, `em`, and `link{href, children}`.
    - A link whose href isn't `http:` or `https:` becomes plain text. Anything else, including
      HTML, is literal text.
  - **`Markdown({text, highlight})`:**
    - It renders with React elements only.
    - Each `##` section is wrapped in a `section`, with `id` = a slug of the title.
    - The section whose title equals `highlight` gets class `cur`, and `scrollIntoView` runs on
      mount, guarded for jsdom.
    - Links open in a new tab with `rel="noopener noreferrer"`.
  - **The route:** the tab type gains `"process"`, for `/p/NAME/process`.
  - **`Panel`:**
    - It gets a Process tab after History.
    - **`Process`** calls `getProcess(card.project)` and shows "your own note" when
      `source == "user"`.
    - It highlights the project's title for `card.stage`.
    - On a 404 it shows "No process note for <project>".
  - **`ProcessBlock({process})`**, shown at the top of Overview when `d.process` is not null:
    - **Issue line:** `#N` linked to `issue_url`, the state, and "closed by X".
    - **Ballot line:** linked, with "open until …" or "closed …".
    - **Label and draft tag.**
    - **Warning:** in the bad tone.
    - **Hint.**
    - **Texts:**
      - "Open the issue form" links to `issue_form_url`;
      - the issue title and body in a selectable `pre`;
      - "Reply to <msgid>" with the reply text in a `pre`.
      - Copy buttons follow `Thread.tsx`'s pattern: shown only when
        `navigator.clipboard.writeText` exists, and the text stays selectable either way.

- [ ] **Step 1: Write the failing tests**
  - `markdown.test.ts`:
    - headings, both list kinds, fenced code and inline marks;
    - `[x](javascript:alert(1))` becomes the text `x`;
    - `<script>alert(1)</script>` stays literal text.
  - `Markdown.test.tsx`:
    - `<b>hi</b>` in a note shows as the literal text;
    - the `highlight` section has class `cur`;
    - links have `target` and `rel`.
  - `Process.test.tsx`:
    - routing to `/p/x/process` fetches `/api/projects/<project>/process`;
    - it shows the user-note label;
    - a 404 shows the message.
  - `ProcessBlock.test.tsx`:
    - the fields and links are present;
    - the warning has the bad class;
    - the texts appear;
    - with no clipboard, no Copy button is shown.
  - `route.test.ts`: `/p/a/process` round-trips.
- [ ] **Step 2: Run** `cd web && npm test`. **Expected:** they fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm test && npm run build && cd .. && uv run pytest tests/test_spdx.py -q`.
  **Expected:** all pass.
- [ ] **Step 5: Commit:** `git commit -s -m "web: the spec process block and the Process tab"`

### Task 10: Docs, config template, version, and acceptance on this machine

**Files:**
- Modify: `README.md`, `docs/agents.md`, `contrib/claude-skill/patchtrail-register/SKILL.md`,
  `src/patchtrail/setup.py` (template), `pyproject.toml` and `src/patchtrail/__init__.py`
  (0.3.0), `uv.lock`
- Create: `docs/superpowers/plans/2026-11-24-patchtrail-project-stages-virtio-spec-followups.md`
  (only if items were deferred)
- Test: `tests/test_setup.py`

**Interfaces:**
- **The config template** gains these lines, commented out:
  - `# github_token = "…"   # optional GitHub token; keep this file private (chmod 600)`;
  - a `# [projects.virtio-spec]` block with `# settle_days = 7`.
- **The README** gains:
  - the board's lanes;
  - `ptl process` and the `~/.patchtrail/process/<project>.md` override;
  - a "virtio spec patches" section: what ptl shows at each step, that it never posts,
    `ptl link NAME https://github.com/oasis-tcs/virtio-spec/issues/N`, `github_token` and
    `settle_days`.
- **The skill:** after a spec issue is opened, link it with `ptl link`.

- [ ] **Step 1: Write the failing test.** `test_setup.py::test_template_mentions_github_token`
  checks that both commented lines are present.
- [ ] **Step 2: Implement** the docs, the template and the version bump. Then run
  `uv run pytest -q` and `cd web && npm test`. **Expected:** all pass.
- [ ] **Step 3: Commit:** `git commit -s -m "docs and template for lanes, process notes and the virtio spec; 0.3.0"`
- [ ] **Step 4: Acceptance on this machine (§15).** The controller does this; it isn't a
  subagent step.
  1. Run `make install`, then `systemctl --user restart patchtrail`.
  2. Run `ptl fetch virtio-gpu-cursor-size`. Then:
     - `ptl show virtio-gpu-cursor-size` shows `virtio-spec · Submitted` (or Reviewed) and the
       issue line `no issue yet`;
     - `ptl ls` shows the kernel patches as before.
  3. Run `ptl process virtio-spec`.
  4. Check the page from the laptop (http://10.208.13.10:8470):
     - the lanes;
     - the spec lane's seven columns;
     - the Process tab at the current stage.
  5. Confirm with `ptl status` that no kernel patch turned unread.
  6. Report the results to the user.

# patchtrail: per-project stages, a lane per project, process notes and the virtio spec

Design, 2026-11-24. It extends `docs/superpowers/specs/2026-11-19-patchtrail-design.md` (the main
design; "§N" below means a section of it). The facts about the virtio spec process come from a
handoff the user's GUI project wrote on 2026-11-24 (`~/projects/gui/docs/patchtrail-virtio-spec-handoff.md`
on the user's machine). Each fact was checked against the spec repository, its GitHub issues, the
public ballot pages and lore. The parts a builder needs are repeated here.

## 1. Intent

The user sends patches to the virtio specification (`oasis-tcs/virtio-spec`) as well as to the
kernel, QEMU and others. A spec change does not follow the kernel's path. It is reviewed on a
mailing list, then a GitHub issue is opened, a vote is requested, a TC officer runs a ballot,
the editor merges it, and a later spec tag releases it. Today patchtrail files the user's first
spec patch (`virtio-gpu-cursor-size`) as a kernel patch, because virtio-comment is on
`lists.linux.dev`. It then shows "submitted · waiting for a reply", which says nothing about the
steps still ahead. The user had to ask what the steps were. patchtrail should show them, and say
whose turn each one is.

Three wishes came out of the conversation:

1. **Each project has its own set of stages** (the user chose this over squeezing the vote into
   the kernel-shaped ladder). The spec gets stages for the vote; the kernel keeps its own.
2. **The board shows a lane per project**, each lane with that project's own columns.
3. **Each project has a process description in Markdown** that the user can read in the terminal
   or on the page "if I forget".

The fourth wish, tracking GitHub pull requests such as `virtio-win/kvm-guest-drivers-windows#1735`
as items of their own, gets its own design later (§5.3). This design only makes sure the pieces
it builds (the GitHub reader, per-project stages, the lanes) are the ones that work will reuse.

## 2. Goals

- A `virtio-spec` project. Patches sent to virtio-comment or virtio-dev are filed in it, and
  everything else on `lists.linux.dev` stays `kernel`.
- **The spec trail follows a patch past the list.** Its stages are Submitted, Reviewed, Vote
  requested, Ballot, Merged, Applied and Released. It reads its signals from the thread's mails,
  the patch's links, the GitHub issue, the ballot page and the spec repository.
- **At each step it says whose turn it is and what to do next.** When it is the user's turn it
  gives ready-to-paste text, and it warns when the issue doesn't link the latest revision.
- **Every change in the issue or the ballot marks the patch unread and shows in History,** the
  same as a stage change does.
- **Per-project stages.** Each project declares its own ordered stages and decides which one a
  patch is in. The existing projects keep their current stage names and logic.
- **The board becomes a lane per project,** each lane with its project's own columns.
- **Process notes:** one Markdown file per project, read with `ptl process` or in a Process tab
  in the patch panel. The tab opens at the patch's current stage, and a file of the user's own
  replaces the shipped one.

## 3. Non-goals

- **ptl never posts, comments, opens an issue or sends a mail.** It shows the text to paste and,
  for the issue, a link to GitHub's new-issue form with the title and body filled in.
- **No ballot results:** they sit behind an OASIS login (§8.4). ptl never says a ballot passed or
  failed.
- **No GitHub PR tracking** in this design (§5.3), and no GitLab.
- **No change to how the kernel, git-trail and mail-only projects decide their stages.**

## 4. Anti-goals: failures even if it works

- **The user is misled about the vote:**
  - a ballot is shown as passed;
  - an issue closed without a ballot is shown as merged. Issue #245 was closed as a duplicate,
    with no label.
- **A kernel patch to another `@lists.linux.dev` list moves to `virtio-spec`.**
- **Existing patches change without cause:** this work adds History lines or unread marks to the
  kernel, qemu, liburing, erofs-utils or grub patches.
- **GitHub's limits break things:**
  - the 60 unauthenticated requests an hour run out, and a fetch fails or slows;
  - a rate-limit answer or a network error makes a patch lose its issue or ballot state, or
    flips it.
- **ptl fetches a URL it read from GitHub or a mail** other than the exact ballot-page pattern
  (§8.4).
- **The board jumps under the user's cursor** because lanes reorder on every 2-second or
  30-second poll.

## 5. Approaches considered

### 5.1 How the vote steps fit into stages

| Option | What it is | Outcome |
|---|---|---|
| A | Keep one shared ladder (submitted … released) with spec meanings, plus an "issue and ballot" record in the snapshot | Proposed by the controller; not chosen |
| B | Add a `vote` stage to the shared ladder, between reviewed and accepted | Changes the ladder every project shares; stored stage positions need care |
| **C** | **Each project declares its own stages and decides which one a patch is in** | **Chosen by the user** |

C also needs A's "issue and ballot" record. Within one stage, things still change (the ballot
opens and then closes; a release label is added), and those changes must mark the patch unread
(§8.7).

### 5.2 The board when projects have different stages

Mockups: `.superpowers/brainstorm/*/content/board-layouts.html` (not committed; described here).

| Option | What it is | Outcome |
|---|---|---|
| A | Shared broad columns for all projects; each card shows its own stage and step dots; the project filter switches to that project's exact columns | Not chosen |
| **B** | **A lane per project, each with its project's own columns; lanes fold** | **Chosen by the user** |
| C | No columns: one row per patch with its project's step bar, grouped by whose turn | Not chosen |

### 5.3 Scope: two kinds of GitHub link

The user separated two cases:

1. **The spec's GitHub issue** belongs to the patch: it is one step of the patch's process. It is
   shown on the patch's card and panel and is never an item of its own. This design covers it.
2. **A GitHub PR the user links to a patch** (for example #1735 on the spec patch) stays a plain
   link on that patch. The user also wants to track such PRs on their own, with their own card
   and trail. That work gets its own design, after this one. This design builds the GitHub
   reader (§9) so that work can use it unchanged, and the lanes give it a "github" lane.

## 6. Per-project stages

**Today:**
- `projects/base.py` has one global `STAGES` ladder. `MAIL_ONLY` and `GIT` are slices of it.
- `snapshot.stage_of` computes an index into that ladder, and a project's stages must be a
  subset of it.
- `views._steps` has notes for kernel stage names.
- The web page hard-codes six `COLUMNS` and their titles (`web/src/lib/board.ts`).

**After:**

- **A project declares its stages.** It gives an ordered list of `(id, title)` pairs and the
  function that picks a patch's stage from its standing, trailers, trail fragment and the
  changes made by hand.
  - The existing projects keep their ids (`submitted`, `reviewed`, `accepted`, `applied`,
    `released`, `backports`) and today's function, unchanged.
  - Stored snapshots therefore stay valid, with no data migration, and their History reads the
    same.
- **`virtio-spec` declares its own stages** (§8.3) and its own function, driven by its trail
  fragment.
- **Stage ids are only compared within a project.** Nothing may compare stages across projects
  by position.
- **The steps in the panel are per project.** `views._steps` builds them from the project's list,
  and the project supplies each step's note:
  - the kernel's notes stay as they are;
  - the spec's notes are in §8.3.
- **"Finished" means the project's last stage is reached and settled.** The rule that a
  `released` kernel patch with nothing for stable is finished stays the kernel's own rule.
- **If a patch moves to another project** (detection changes, as it will for
  `virtio-gpu-cursor-size`), a stored stage id the new project doesn't declare is shown as that
  project's first stage until the next snapshot. The next fetch records the right one.
- **The API gives each project's stages** with ids and titles, so the page needs no hard-coded
  list. Cards keep `stage` and `stages`, which are now ids that the project's titles name.

## 7. The board: a lane per project

- **One lane per project** that has a card in the current view (open, hidden or closed, and the
  unread and your-turn filters as today). A project with no visible card has no lane.
- **Columns:** each lane has its project's stages as columns, and every column is shown even
  when empty. A lane scrolls sideways when the window is too narrow.
- **Lane header:** the project name, the count of cards, and how many of them are unread. A
  click folds or unfolds the lane, and the fold state is remembered in the browser. A folded
  lane is one line.
- **Lane order:** the lane whose newest card changed most recently comes first.
  - A card changed when its newest snapshot was taken, so the API gives each card that time.
  - The order is computed when the page loads and when a filter changes, not on each poll, so
    the board doesn't jump.
- **Inside a column, nothing changes:**
  - card order is the same;
  - the "+N idle" and "+N older" folds work as they do;
  - unread cards never fold.
  - The fold keys become per lane, so `kernel:submitted:idle` and `qemu:submitted:idle` are
    remembered separately.
- **Idleness counts the issue and the ballot.**
  - A spec patch whose issue is open is never idle: #249 waited three months for the editor
    after its ballot.
  - Otherwise a spec patch is idle only if neither a mail nor a change to its `process` record
    happened within `idle_days`.
  - A `process` change's time comes from the snapshot history: when the stored record last
    differed from the snapshot before it. No issue timestamps are stored for this.
- **The project filter** shows only that project's lane.
- **Cards:** the card shows the project's stage title, and spec cards add one line (§8.6):
  "ballot open until 12-02", "your turn: reply with Fixes:", and so on.
- **Chips:** the `virtio-spec` chip gets its own colour. Unknown projects keep the neutral chip.

## 8. The `virtio-spec` project

### 8.1 Detection

- **`virtio-comment@lists.linux.dev` among the recipients means `virtio-spec`.**
- **`virtio-dev@lists.linux.dev` means `virtio-spec` only when no other kernel list is a
  recipient.** A kernel list is any `@vger.kernel.org`, `@lists.infradead.org` or other
  `@lists.linux.dev` address. Kernel virtio driver patches can be copied to virtio-dev next to
  `virtualization@lists.linux.dev` or dri-devel, and those must stay `kernel` (§4).
- Both rules come before the `@lists.linux.dev` kernel rule in `detect_project`. Every fetch runs
detection again unless the project was set by hand (`fetch.py`, in `threads`). So
`virtio-gpu-cursor-size` moves to `virtio-spec` on the first fetch after the change, with no
migration.

### 8.2 The process, in short

The full text goes in the project's process note (§10). The rules come from the spec repository's
`README.md` ("Use of github issues") and `CONTRIBUTING.md`.

1. **Post and review.** The patch goes to virtio-comment (or virtio-dev, not both). Review
   happens on the list only; the TC doesn't answer comments in GitHub issues. Each new revision
   is posted to the list.
2. **Open an issue** on `oasis-tcs/virtio-spec` once review has settled. The issue's
   description, not a comment, must link the latest revision in the list archive. The officers
   point to #236 as the template: a summary, then a line `Fix: <lore link>`.
3. **Ask for the vote:** reply to the patch on the list with this line on its own:
   `Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN`. The README's sentence for it is
   "Could please open a voting ballot for these changes?". The `Fixes:` line may instead be in the
   commit message of a newer revision; the DMB series has it in v5 and v6.
4. **A TC officer creates the ballot.** They comment `BALLOT CREATED AT URL: <ballot url>` on the
   issue and add the target release label (for example `virtio-v1.5-cs01`) the same day. The
   ballot runs for 7 days (only ballot 3922 was checked). TC members vote; a non-member
   contributor can't.
5. **The editor merges** the change and closes the issue, often in batches and sometimes late.
   The commit lands on `master` with the `Fixes:` line; its author is the contributor and its
   committer is the editor. The issue can close days before the commit reaches GitHub: #246
   closed on 05-21, and its commit was made on 06-01.
6. **A spec tag releases it.** Tags look like `v1.4-cs01`, `v1.4-csd01`, `v1.3-wd02`, and in older
   ones `virtio-v1.1-csd01`. Maturity runs `wd < csd < csprd < cs` within a version. `v1.4-cs01`
   was tagged the day #246's commit landed but doesn't contain it, so a change can stay "applied,
   targets 1.5" until a `v1.5-*` tag appears.

### 8.3 Stages

| Id | Title | Reached when | Step note in the panel |
|---|---|---|---|
| `submitted` | Submitted | posted | the date |
| `reviewed` | Reviewed | a `Reviewed-by` or `Acked-by` from someone else, as for every project today | the reviewers |
| `vote_requested` | Vote requested | an issue number is known (from a `Fixes:` mail or a link) | `issue #NNN` |
| `ballot` | Ballot | the issue has a ballot comment whose page names this issue | `ballot NNNN, <open> to <close>`, and "closed" once it has |
| `merged` | Merged | the issue is closed **and** carries the release label | `closed by <who>, targets <label>` |
| `applied` | Applied | the commit is on `master` | the short sha |
| `released` | Released | the commit is in a released tag (§8.4) | the tag |

**How the stage is picked:** go down the table from the bottom row and take the first one
reached. A stage the patch skipped shows as skipped, as today. For example, the commit can land
before anyone sees the issue close, and a patch can reach Vote requested without a
`Reviewed-by`.

### 8.4 The signals and where they come from

**Two terms used below:**
- **The author's mails** are the mails in any revision's thread, whether replies, cover letters
  or patch mails, sent from either of:
  - the address of the newest series revision's root (`PatchView.author`);
  - for a patch whose relation is `mine`, any of the user's own addresses (`my_addresses`).
- **The newest revision's mails** are the newest series revision's root (the cover letter when
  there is one) and the author's patch mails of that revision.

**1. The issue number.** The first that applies, newest first:
- **a mail line** `^Fixes:\s*https://github\.com/oasis-tcs/virtio-spec/issues/(\d+)\s*$` in one
  of the author's mails, read from the body (`mail.text_body`, as `fetch.py` already does for diff
  paths). It can be the vote-request reply, or a newer revision's commit message;
- **a link** on the patch, `https://github.com/oasis-tcs/virtio-spec/issues/NNN`, added with
  `ptl link` or the page. This lets the user attach the issue before sending the reply.

When several numbers are found, the one named most recently wins.

**2. The GitHub issue** (§9 for how it's fetched). `GET /repos/oasis-tcs/virtio-spec/issues/NNN`,
and `/comments` only when the issue's comment count changed since the last fetch or no ballot was
found yet.

| What | Where in the reply | Used for |
|---|---|---|
| state, `closed_by`, `closed_at` | the issue | Merged, and closed without a ballot |
| labels matching `^virtio-v\d+\.\d+-cs\d+$` | the issue | the target release |
| whether the body names the latest revision | the issue body | the warning in §8.6 |
| `BALLOT CREATED AT URL: (https://groups\.oasis-open\.org/higherlogic/ws/public/ballot\?id=\d+)` | the comments, by anyone | the ballot |

- **The label is not a result.** It is added the day the ballot is created, so it doesn't mean
  the ballot passed.
- **Comments are never read as review.** #250's author posts status updates as issue comments.
  Only the ballot line is extracted from comments.
- **Matching the latest revision is by Message-ID, not URL.** The body names the latest revision
  if it contains the Message-ID of any of the newest revision's mails, after URL decoding, under
  any lore URL form (`/all/`, `/virtio-comment/`, `/r/`). An older revision named instead gives
  the "links vK" form of the warning.

**3. The ballot page.** It is public HTML at the URL above. **ptl fetches only URLs that match
that pattern exactly.**
- **Title:** `Resolve Issue #NNN: <issue title>`. A ballot whose title names another issue is
  ignored and logged, which also guards against a stray or copied comment.
- **Dates:** `Opening Date …` and `Closing Date …` are full timestamps with a named US Eastern
  zone. Ballot 3922's page (fetched 2026-11-24) reads
  `Opening Date Tue, May 12 2026 4:30 am Eastern Daylight Time Closing Date Tue, May 19 2026
  4:30 am Eastern Daylight Time`.
  - Parse them in `America/New_York` (stdlib `zoneinfo`), accepting both "Eastern Daylight Time"
    and "Eastern Standard Time", and store them as epoch seconds.
  - "Open" and "closed" are decided by comparing with now to the minute. Dates are shown in the
    user's local time.
  - A date that doesn't parse is logged, and that ballot keeps its previous stored dates.
  - Ballot 3922's page is the fixture.
- **`Ballot has closed.`** appears once it has closed.
- **Results:** `No Access` / `View Voting Results...`. They sit behind a login and are never read.
- **When to fetch:** the page is fetched while its closing date is in the future, and once more
  after it. After that the stored dates are used.
- **Unverified:** the open-state wording was never seen, because no ballot was open on 2026-11-24.
  Use the dates and the "closed" line; don't depend on any other open-state text.

**4. The spec repository:** `https://github.com/oasis-tcs/virtio-spec.git`, branch `master`, and
tags `v*` and `virtio-v*`. It is fetched like a `GitTrail` repository (one bare clone under
`~/.patchtrail/git/`).
- **Applied:**
  - first choice: a commit on `master` whose message has
    `Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN` (`git log --grep`);
  - otherwise the `GitTrail` subject-and-author search. The author stays the contributor.
- **Released:** the oldest tag that contains the commit and whose maturity is `cs` or later.
  - Sort tags by version, then by maturity (`wd < csd < csprd < cs`, and anything the repository
    shows after `cs`). Plain `versionsort` can put `cs01` before `csd01`.
  - A `wd`, `csd` or `csprd` tag that already contains the commit is shown as a note ("in draft
    v1.5-csd01"), but the stage stays Applied.

### 8.5 Whose turn, and the hint

Evaluate top down and stop at the first row that matches. "You" means the patch's author when
that is one of the user's addresses. On a followed patch, "your turn" never shows, as today.

| State | Condition | Stage | Turn | Hint |
|---|---|---|---|---|
| released | commit in a released tag | Released | — | — |
| applied | commit on `master` | Applied | — | "merged as <sha>; targets <label>" (and the draft note) |
| merged | issue closed with the release label | Merged | editor | "editor closed #NNN; waiting for the commit on GitHub" |
| closed after a ballot, no label | issue closed, ballot found, no release label | Ballot | you | "issue #NNN closed by <who> after ballot NNNN, with no release label: read the issue" |
| closed, no ballot | issue closed, no ballot comment, no label | Vote requested | you | "issue #NNN closed without a ballot by <who>: read the issue" |
| ballot closed | ballot found, now ≥ closing date, issue open | Ballot | editor | "ballot closed <date>; the result is not public. The editor merges in batches" |
| ballot open | ballot found, now < closing date | Ballot | TC | "ballot open until <date>" |
| vote requested | issue known, a `Fixes:` mail sent, no ballot | Vote requested | TC | "waiting for a TC officer to create the ballot" |
| issue, no request | issue known only from a link, no `Fixes:` mail | Vote requested | you | "reply to <latest revision> asking for a ballot, with the `Fixes:` line" + text (§8.6) |
| review settled | no issue; the thread's standing is not "your turn"; no mail for `settle_days` | Submitted or Reviewed | you | "if review has settled: open an issue, then ask for a ballot" + text (§8.6) |
| in review | otherwise | Submitted or Reviewed | as the mail standing says | as today |

- **Mail standing still wins when someone replies.** If someone replied and the thread's standing
  is "your turn", the card says so, whatever the process row says.
- **The card's "your turn"** is true if the mail standing says so or the process row says "you".
  The "Your turn" filter uses the same rule.
- **An issue closed without the release label is never Merged,** whoever closed it (§4).
- **`settle_days`** defaults to 7, set as `[projects.virtio-spec] settle_days`. The README sets no
  waiting period.
  - "No mail for `settle_days`" counts every mail in the newest revision's thread, the user's
    own included.
  - A new revision restarts the count.

### 8.6 Text to paste, and the warning

**Open an issue** (rows "review settled" and, if no issue is known yet, "closed, no ballot"):
- **Title:** the patch's subject without its `[PATCH …]` prefix.
- **Body:** the first paragraph of the newest revision's commit message as the summary, a blank
  line, then `Fix: <lore URL of the newest revision>`.
- **A link** to `https://github.com/oasis-tcs/virtio-spec/issues/new` with `title` and `body`
  filled in, so the user only has to check and submit. Then they add the issue to the patch with
  `ptl link`, or by the `Fixes:` reply, which ptl reads.

**Ask for the vote** (rows "issue, no request" and "review settled"):
- the Message-ID to reply to (the newest revision's root);
- the reply text: the README's sentence and the `Fixes:` line on its own.

**Warning,** in every state with a known, open issue: if the issue body doesn't name the newest
revision (§8.4), show "issue #NNN links vK, latest is vN: edit the issue description" (or "links
no revision"), and make it the user's turn. The README makes this a MUST, and the officers asked
for it on #239, #249 and #235 before creating the ballot.

**Where it shows:**
- **The terminal:** `ptl show` prints the hint, the warning and the texts.
- **The page:** the Overview tab shows the same, each text with a Copy button and the issue form
  as a link. The card shows only the one-line hint.

### 8.7 What the snapshot stores

The spec trail's fragment gains a `process` record. Only the fields below are stored: never issue
bodies or comment text.

```
process:
  issue: NNN | null
  issue_source: "mail" | "link" | null
  issue_state: "open" | "closed" | null
  closed_by: login | null
  label: "virtio-v1.5-cs01" | null
  body_names_latest: true | false | null
  vote_requested: true | false          # a Fixes: mail from the author exists
  ballot: { id, opens, closes, closed: bool } | null
  draft_tag: "v1.5-csd01" | null
  turn: "you" | "tc" | "editor" | null
  hint, texts (as in §8.5 and §8.6)
```

- **Unread and History:** the snapshot's flagged view (`snapshot.flag_view`) takes every field
  above except `hint` and `texts`. `snapshot.changes` reports each field that changed, and
  `render.change_line` turns it into a History line, for example:
  - "issue #252 opened";
  - "ballot 3931 created: 12-02 to 12-09";
  - "ballot closed";
  - "label virtio-v1.5-cs01";
  - "issue closed by paravmellanox";
  - "issue closed without a ballot by mstsirkin".
- **Other projects:** a state without `process` compares equal to one with an empty `process`.
  The change must not record a new snapshot, add a History line or mark anything unread for
  patches of other projects (§4).
- **No network:** `fetch.reevaluate` (used by actions such as hide or close) reuses the stored
  `process` record, as it reuses the rest of the last fragment.

### 8.8 Network budget and failures

- **What is fetched:** GitHub is asked only about issues whose number is known. Once an issue is
  closed and its commit is on `master`, it isn't asked again. Each request is conditional (§9).
- **What a run costs:** a spec patch with an open issue costs one request, and two when its
  comment count changed. A typical run fits easily in 60 an hour, even with several spec patches
  and runs every 3 hours plus a manual "Fetch now".
- **On failure** (rate limited, 5xx, network down, ballot page unreachable):
  - the patch keeps its previous `process` record unchanged, as trails already do on failure;
  - the run log gets one line, such as "GitHub rate limit: resets at 14:05";
  - the run doesn't fail.
- **Once rate-limited,** GitHub isn't asked again in that run.

## 9. The GitHub reader

A small module of its own, for example `sources/github.py`. It is written for the spec trail now
and for the GitHub PR source later.

- **Requests:** stdlib `urllib`; no new runtime dependency. `Accept:
  application/vnd.github+json`. A generic `User-Agent` such as `patchtrail/<version>`, never the
  user's name or address.
- **Token:** `github_token` in `config.toml` (optional, top level). When set, it goes in an
  `Authorization` header and raises the limit to 5000 an hour. The README says to keep the file
  private (mode 600). A token is never written to the database, the run log or an error message.
- **Conditional requests:** each answer's `ETag` is kept, and the next request for the same URL
  sends `If-None-Match`. A `304` reuses the stored answer.
  - The cache lives in the database, so it survives restarts. This needs a new table and
    migration `004`.
  - Only the parts of each answer that ptl uses are cached, not whole bodies. The builder picks
    the table's shape.
- **Rate limit:** `X-RateLimit-Remaining` and `X-RateLimit-Reset` are read on every answer. At 0,
  or on a `403` or `429` that says rate limit, the reader refuses further requests until the reset
  time and says so.
- **Timeouts:** each request has a timeout (the same order as lore's).
- **Ready for PR projects** (added 2026-11-24, after the user noted that projects working only
  in GitHub PRs will reuse it):
  - **Paths:** any path under `/repos/` or `/search/`.
  - **Pagination:** it follows `Link: rel="next"`. Spec issues need this too, because comments
    come 30 to a page and a ballot comment can be on page 2.
  - **Rate limits:** tracked per resource (`core`, `search`), so a search limit never blocks
    issue or PR lookups.
- **Testing:** the reader is a class that takes an `urlopen`-like callable, the same way
  `KernelTrail` does, so tests never touch the network.

## 10. Process notes

- **Files:** one Markdown file per project, shipped in the package (for example
  `src/patchtrail/data/process/<project>.md`). It holds:
  - `virtio-spec`: the process of §8.2 in full. It covers who does each step, the issue template,
    the `Fixes:` reply, what the ballot page shows and hides, editor batching, and tag maturity,
    with links to the spec repository's README and CONTRIBUTING.
  - `kernel`: §6 of the main design in the user's terms. It covers maintainer tree → linux-next
    → mainline → stable, `Cc: stable` and `Fixes:`, the stable queue, FAILED mails and backports
    by hand.
  - A generic one for mail-only projects (qemu, grub and unknown lists). It covers posting,
    review trailers and the maintainer's "applied".
  - A generic one for git-trail projects (liburing, erofs-utils). It covers the same, plus "found
    in the repository" and the release tag.
- **Sections follow the stages:** each stage has a section whose heading is the stage's title
  (`## Vote requested`). Text before the first stage section is an introduction.
- **Your own version:** a file `~/.patchtrail/process/<project>.md` (under `PATCHTRAIL_HOME`)
  replaces the shipped one for that project. An upgrade never touches it.
- **The terminal:** `ptl process` reads the note.
  - `ptl process virtio-spec`, or `ptl process virtio-gpu-cursor-size`: a patch name resolves to
    its project.
  - It prints the Markdown as it is.
  - `ptl process` with no argument lists the projects that have a note, and whether it is the
    shipped one or the user's.
- **The page:** a Process tab in the patch panel, next to Overview, Thread and History. Deep
  link: `/p/NAME/process`.
  - It shows the project's note and scrolls to the section of the patch's current stage, with
    that section highlighted.
  - The Markdown is turned into React elements, never into raw HTML: the page's existing
    no-raw-HTML test still holds. It needs only headings, paragraphs, lists, code blocks, inline
    code, emphasis and links, and links open in a new tab.
  - It is the builder's call whether a small renderer for that subset or a library that builds
    React elements with raw HTML switched off does the work. Either way, no HTML in a note is
    ever rendered.
- **The API:** the note's text and where it came from (shipped or the user's), and the stage
  sections it has.

## 11. The terminal

- **`ptl show NAME`** for a spec patch prints the stage, the process block, the hint, the warning
  and the texts to paste. For example:
  ```
  virtio-gpu-cursor-size  [PATCH] virtio-gpu: add VIRTIO_GPU_F_CURSOR_SIZE
                          virtio-spec · vote requested · waiting for a TC officer to create the ballot
      issue #252 (open) · Fixes: reply sent 2026-12-03
  ```
- **`ptl ls` and `ptl status`:** the stage title of the patch's project.
- **`ptl process`:** as in §10.

## 12. The API and the page

The builder names the endpoints and fields. The contract:

- **Projects:** each project's id, its stages (ids and titles), and whether it has a process
  note.
- **Cards** add:
  - `changed_at`: when their newest snapshot was taken;
  - the one-line process hint;
  - `your_turn` with the rule of §8.5.
- **The detail** adds:
  - the `process` record;
  - the texts to paste;
  - the warning;
  - steps built from the project's stages, with the notes of §8.3.
- **A project's process note:** the text and its source (§10).
- **The board:** lanes (§7).
- **The panel:**
  - Overview gets the process block for spec patches: issue, ballot, label, the hint, the
    warning, the texts with Copy buttons, and the issue-form link;
  - the Process tab is new.
- **External links** (the issue, the ballot page, the issue form) open in a new tab with
  `rel="noopener noreferrer"`.

## 13. Config

New keys, all optional:

```toml
github_token = "ghp_…"            # §9; keep config.toml mode 600

[projects.virtio-spec]
settle_days = 7                   # §8.5
repo = "https://github.com/oasis-tcs/virtio-spec.git"   # like the other git projects
branch = "master"
```

`ptl setup` writes them commented out, like the other optional keys.

## 14. Tests and fixtures

- **The cases come from the handoff:**
  - It holds real, public cases with the Message-IDs, ballot ids and commits. Capture each one
    once as a fixture: the lore thread, the GitHub issue and comments JSON, the ballot page HTML,
    and enough of the spec repository's history and tags.
  - **Replace every mail address in the captured mails with an `example.org` one.**
  - **The user's own patch is not a committed fixture,** because its Message-ID carries the
    user's address. It is checked by hand on the user's machine (§15).

| Case | Expected |
|---|---|
| #246: full lifecycle, ballot 3922 (closed), label `virtio-v1.5-cs01`, issue closed by the editor, commit `bb1dd2e` with `Fixes:`, no `v1.5` tag | Applied, "targets virtio-v1.5-cs01"; not Released |
| #249: ballot 3929 closed, issue still open, author commented "The ballot has passed" | Ballot, closed; never "passed" |
| #239: officer asked to rewrite the description; ballot 3926 | Ballot, closed |
| #245: closed by `mstsirkin` as a duplicate, no label, no ballot | "closed without a ballot", not Merged |
| #248: `Fixes:` in the v6 commit message, no comments on the issue | Vote requested, TC's turn |
| #250: status comments by the author | no ballot, no review read from them |
| a synthetic patch with only a `ptl link` to its issue | Vote requested, your turn, reply text shown |
| a synthetic patch with an issue whose body links v1 when v2 exists | the warning |
| a synthetic patch quiet for 8 days, no issue | the "open an issue" hint and texts |
| a kernel patch to `linux-cxl@lists.linux.dev` (or any other `lists.linux.dev` list) | still `kernel` |
| a kernel patch to `virtualization@lists.linux.dev` with `virtio-dev@lists.linux.dev` in Cc | still `kernel` |
| a patch to `virtio-dev@lists.linux.dev` alone, or to virtio-comment with any Cc | `virtio-spec` |
| issue closed after a ballot, no release label | Ballot, "closed … with no release label", your turn; not Merged |
| ballot dates in Eastern Standard and Eastern Daylight Time | parsed to the right epoch seconds |
| GitHub answers 403 rate limit, then 304 | previous record kept; one log line; 304 reuses the cache |
| a ballot comment whose page names another issue | ignored, logged |
| a ballot URL on another host or path | never fetched |
| tags `v1.5-csd01` and `v1.5-cs01` both containing the commit | Released at `v1.5-cs01`; the draft noted |
| existing kernel and qemu snapshots before and after the change | no new snapshot, no History line, no unread mark |

**The page's tests:**
- the lanes: their order, folds and per-lane fold keys, and the project filter;
- the Process tab: it opens at the current section, and the no-raw-HTML test covers it;
- the Copy buttons and the issue-form link.

## 15. Acceptance

**On the user's machine:**
- After one fetch, `ptl show virtio-gpu-cursor-size` shows project `virtio-spec` and stage
  Submitted (or Reviewed), in review. Once review is quiet for `settle_days`, it shows the "open
  an issue" hint with the texts.
- **The board:**
  - it shows a lane per project;
  - the spec lane has the seven spec columns;
  - the kernel lane looks as the board does today.
- `ptl process virtio-spec` and the Process tab show the spec note, the tab opening at the
  current stage.

**In the tests:** every case in §14 gives the state listed there.

**Kernel patches:** patches sent to other `@lists.linux.dev` lists are still `kernel`, and no
existing patch gains a History line or an unread mark from the upgrade.

## 16. Decided in the conversation

**By the user:**
- **Stages:** each project has its own stages (§5.1 C).
- **Board:** a lane per project (§5.2 B).
- **Process notes:** as Markdown, readable in the terminal and on the page.
- **GitHub links:** the spec issue belongs to the patch. GitHub PRs are tracked on their own,
  later, in their own design (§5.3).

**Proposed by the controller, which the user accepted when they said "looks right":**
- **Spec stages:** the list in §8.3.
- **Released:** means a `cs` tag; draft tags are a note.
- **The hint:** `settle_days` is 7.
- **Text to paste:** ready-to-paste texts and a prefilled issue-form link; ptl never posts.
- **Unread:** issue and ballot changes mark the patch unread and show in History.
- **GitHub requests:** only known issues, conditional requests, and an optional token.
- **Lanes:** ordered by their newest change, with folds remembered.
- **Your own process note** replaces the shipped one.

**The controller's own calls, made while writing this:**
- **Ballot check:** a ballot counts only if its page names the issue, and only the exact ballot
  URL pattern is fetched (§8.4).
- **Revision match:** "names the latest revision" is matched by Message-ID (§8.4).
- **Lane order:** computed on load and on a filter change, not on each poll (§7).
- **Idleness:** an open spec issue is never idle, and issue or ballot changes count as activity
  (§7).
- **Fixtures:** addresses are replaced with `example.org`, and the user's own patch is not a
  fixture (§14).
- **No new runtime dependency** for GitHub or Markdown (§9, §10).

**The controller's calls after the builder check:**
- **virtio-dev:** a patch on virtio-dev counts as spec only when no other kernel list is a
  recipient (§8.1).
- **Whose mails count:** the author's mails are those from the newest revision's author address,
  plus the user's own addresses on the user's patches. The "latest revision" check accepts any of
  the newest revision's mails (§8.4).
- **Ballot dates:** they are Eastern-time timestamps, parsed with `zoneinfo` (§8.4).
- **A closed issue with no release label** is never Merged, and a closed issue with a ballot but
  no label gets its own row (§8.5).
- **`settle_days`** counts any mail, and a new revision restarts it (§8.5).
- **Idleness** uses the snapshot history for `process` changes (§7).

## 17. Left to the builder

- Module, endpoint and field names; the cache table's shape.
- How a project declares its stage function, as long as the existing projects' logic and
  stored stage ids are unchanged (§6).
- The Markdown renderer (§10), within the no-raw-HTML rule.
- The exact History wording for process changes, in the style of today's `change_line`.
- Card and lane styling, in the style of the current page.
- The contents of the process notes: write them from §8.2 and the main design's §6. The user
  reviews them.

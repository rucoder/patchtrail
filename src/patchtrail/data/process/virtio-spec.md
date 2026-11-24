# The virtio specification process

Changes to the virtio specification are patches to the spec's text. They go through the mailing
list first, then through a GitHub issue and a TC ballot, and an editor merges them. The rules come
from the spec repository's README ("Use of github issues") and CONTRIBUTING:

- [README.md](https://github.com/oasis-tcs/virtio-spec/blob/master/README.md)
- [CONTRIBUTING.md](https://github.com/oasis-tcs/virtio-spec/blob/master/CONTRIBUTING.md)

The seven stages below are the steps in order. Several of them wait on someone else; patchtrail
shows whose turn it is, and when it is yours it shows a hint and the text to paste.

## Submitted

You post the patch to virtio-comment, or to virtio-dev, but not to both. Each new revision is
posted to the list as well.

- Who acts: you, then the reviewers.
- Your turn: when a reviewer answers, reply on the list and post a new revision if it is needed.
- patchtrail shows: the patch as waiting for a reply or for review. The card moves on when
  review is settled and an issue is opened.

## Reviewed

Review happens on the list only. The TC does not answer comments in GitHub issues, so do not
take review there.

- Who acts: the reviewers, and you answering them.
- Your turn: once review has settled, open an issue on `oasis-tcs/virtio-spec` (next stage).
- patchtrail shows: the review mails of the thread, and the hint to open an issue when no issue
  is linked yet.

## Vote requested

Two steps come before the TC can vote.

1. Open an issue on `oasis-tcs/virtio-spec`. The issue's description, not a comment, must link
   the latest revision in the list archive. The officers point to issue 236 as the template: a
   summary, then a line with the lore link.

   ```
   <a summary of the change>

   Fix: <lore link of the latest revision>
   ```

2. Ask for the vote by replying to the patch on the list. Put this line on its own:

   ```
   Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN
   ```

   The README's sentence for the reply is "Could please open a voting ballot for these changes?".
   The `Fixes:` line may instead be in the commit message of a newer revision.

- Who acts: you.
- Your turn: when there is no issue yet, or no `Fixes:` line for it.
- patchtrail shows: the issue it found (from your mail, or from a link on the patch), whether
  the issue body names your latest revision, and the title, body and reply to paste.

## Ballot

A TC officer creates the ballot. They comment `BALLOT CREATED AT URL:` and the ballot's address on the issue
and add the target release label (for example `virtio-v1.5-cs01`), usually the same day. The
ballot has run for 7 days in the one case checked. TC members vote; a contributor who is not a
member cannot.

- Who acts: the TC.
- Your turn: never; wait.
- patchtrail shows: the ballot with its opening and closing dates, when the ballot page gives
  them. The ballot result is not public, so patchtrail never says how it went.
  The release label means nothing about the vote: it is added when the ballot is created.

## Merged

The editor merges the change and closes the issue, often in batches and sometimes late. The
commit lands on `master` with the `Fixes:` line; its author is you and its committer is the
editor. The issue can close days before the commit reaches GitHub.

- Who acts: the editor.
- Your turn: never; wait. If a closed issue has no commit for a long time, ask the editor.
- patchtrail shows: the stage Merged when the editor has closed the issue and it carries the
  release label. The label alone means nothing, because it is added when the ballot is created.
  An issue can also close without a ballot, for example as a duplicate; that is not Merged.
  The ballot result itself is never public.

## Applied

The commit is on `master` of the spec repository.

- Who acts: nobody; this is a state.
- Your turn: not unless something is wrong.
- patchtrail shows: the commit found in the repository, and the release the label targets. A
  change can stay applied, targeting a release, until a tag of that release appears.

## Released

A spec tag releases the change. Tags look like `v1.4-cs01`, `v1.4-csd01` and `v1.3-wd02`; older
ones look like `virtio-v1.1-csd01`. Maturity within a version runs `wd < csd < csprd < cs`.
patchtrail counts a `cs` tag as released.

A tag can be made the day a commit lands without containing it: `v1.4-cs01` was tagged the day
one commit landed and does not contain it. So a change stays applied until a tag of the release it
targets contains the commit.

- Who acts: the editor, by tagging.
- Your turn: never.
- patchtrail shows: the oldest tag that contains the commit and whose maturity is `cs` or later.
  A `wd`, `csd` or `csprd` tag that already contains the commit is shown only as a note ("in
  draft ...") and the stage stays Applied.

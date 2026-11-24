# The kernel process

A kernel patch goes through a maintainer's tree, linux-next and mainline, and then, if it is a
fix, into the stable trees. patchtrail follows it through all of them. The stages are the steps in
order; the last one is a table with one row per stable branch.

## Submitted

You post the patch to the list and the maintainers.

- Who acts: you, then the reviewers.
- Your turn: when someone replied. patchtrail marks the card "your turn" in red when the
  last mail is a reply to you.
- patchtrail shows: whose turn it is: waiting for a reply since a date (your mail is last),
  waiting for the maintainer (the last mail carries a Reviewed-by, Acked-by or Tested-by), or
  who replied and when.

## Reviewed

Someone has given a `Reviewed-by`, `Acked-by` or `Tested-by` tag.

- Who acts: the reviewers; the maintainer next.
- Your turn: when a reviewer asks for a change, send a new revision. A new revision supersedes
  the old one.
- patchtrail shows: the review trailers received (`ptl trailers NAME`).

## Accepted

The maintainer has applied the patch to their tree.

- Who acts: the maintainer.
- Your turn: never; wait.
- patchtrail finds it by itself. The commit comes from the "Applied ... commit:" lines of the
  maintainer's reply (b4's thank-you format). When no reply names a commit, it searches
  linux-next and mainline for a commit with the patch's subject and author, dated after the
  patch was posted. It looks in linux-next first, then in the `T:` trees that MAINTAINERS lists
  for the touched files.
- A series has one commit per patch. The card shows the least advanced of them, for example
  "1 of 2 in mainline". A commit that leaves the maintainer tree and linux-next before it
  reaches mainline is flagged as "dropped from the tree?".
- To say it by hand, `ptl mark-applied NAME [COMMIT]`.

## Applied

The commit is in mainline.

- Who acts: nobody; the commit reaches mainline from the maintainer's tree.
- Your turn: never.
- patchtrail shows: the commit, and the mainline tag it is in.

## Released

The commit is in a release. patchtrail finds the first release tag that contains it by a binary
search over the release tags, never by `git describe --contains`.

- Who acts: nobody.
- Your turn: for a fix, see the next stage.
- patchtrail shows: the first release containing the commit. A commit with neither `Cc: stable`
  nor a `Fixes:` line stops here, with the hint "not tagged for stable: ask
  stable@vger.kernel.org". `ptl follow --stable NAME` forces the stable trail.

## Backports

Stable picks up accepted fixes that carry `Cc: stable` or a `Fixes:` line. The stable check
starts as soon as a commit is known, before mainline. For each maintained stable and longterm
branch patchtrail asks:

- Does the branch have the bug, that is, the `Fixes:` commit or a backport of it found through
  "commit X upstream"? With no `Fixes:` line every branch counts as affected.
- Does it have the fix, and from which release? Is the fix queued in stable-queue?
- Does the fix apply? On a conflict, patchtrail blames the fix's hunks and reports whether the
  commits it lacks are marked for stable.

The state of each branch is one of: not affected, applies, applies after queued patches,
conflict, backport sent, queued, released, FAILED mail, won't backport.

- Who acts: the stable maintainers queue and release the fix. A FAILED mail is a mail from the
  stable list saying the patch failed to apply to a stable branch; you answer it with a backport.
- Your turn: send the backport by hand. `ptl backport NAME SERIES` makes a worktree, applies the
  queued patches that touch the same files and cherry-picks the fix with `-x`; you resolve the
  conflicts and send it. To give a branch up, `ptl skip NAME SERIES`.
- Your own backport is attached to the original patch's branch row. A mail counts as one when its
  body says "commit SHA upstream" or "[ Upstream commit SHA ]", or its subject has a `[PATCH X.Y.y]`
  prefix.
- The stage is finished when every branch is released, not affected or won't backport.

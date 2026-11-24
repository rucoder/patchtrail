# The process for a project with a git tree

This is the generic note for a project whose repository patchtrail reads: liburing and
erofs-utils. The patch goes by mail, and patchtrail then looks for it in the project's branch and
for the release tag that contains it.

## Submitted

You post the patch to the list, and each new revision after it.

- Who acts: you, then the reviewers.
- Your turn: when someone replied to you.
- patchtrail shows: whose turn it is: waiting for a reply since a date, or who replied and
  when. A newer revision of the same patch supersedes the old one.

## Reviewed

Someone has given a `Reviewed-by`, `Acked-by` or `Tested-by` tag.

- Who acts: the reviewers; the maintainer next.
- Your turn: when a reviewer asks for a change, send a new revision.
- patchtrail shows: the tags received (`ptl trailers NAME`).

## Accepted

The maintainer says the patch is applied, in a reply on the thread.

- Who acts: the maintainer.
- Your turn: never; wait.
- patchtrail shows: "APPLIED by" the maintainer, and the date.

## Applied

The commit is found in the project's repository, on the branch patchtrail follows.

- Who acts: nobody; this is a state.
- Your turn: not unless something is wrong. If the maintainer applied it with no reply,
  `ptl mark-applied NAME [COMMIT]` sets it by hand.
- patchtrail shows: the commit and the branch.

## Released

A release tag contains the commit.

- Who acts: the maintainer, by tagging.
- Your turn: never.
- patchtrail shows: the first release tag that contains the commit.

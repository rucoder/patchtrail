# The process for a project that works by mail

This is the generic note for a project patchtrail follows by its mailing list only: qemu, grub
and any list it does not know. patchtrail sees the thread and not the project's repository, so
the last stage it can place is Accepted.

## Submitted

You post the patch to the list, and each new revision after it.

- Who acts: you, then the reviewers.
- Your turn: when someone replied to you.
- patchtrail shows: whose turn it is: waiting for a reply since a date, or who replied and
  when. A newer revision of the same patch supersedes the old one.

## Reviewed

Someone has given a `Reviewed-by`, `Acked-by` or `Tested-by` tag.

- Who acts: the reviewers; the maintainer next.
- Your turn: when a reviewer asks for a change, send a new revision. Carry the tags you got
  into it.
- patchtrail shows: the tags received (`ptl trailers NAME`).

## Accepted

The maintainer says the patch is applied, in a reply on the thread.

- Who acts: the maintainer.
- Your turn: never; wait. If the maintainer applies without replying, say so by hand with
  `ptl mark-applied NAME`.
- patchtrail shows: "APPLIED by" the maintainer, and the date.

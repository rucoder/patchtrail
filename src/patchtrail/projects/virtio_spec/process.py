# SPDX-License-Identifier: Apache-2.0
"""Whose turn it is on a virtio-spec patch, the hint to show, and the texts to paste.

Nothing here infers a ballot result: the TC publishes none, so no text says one passed or
failed."""

import re
import urllib.parse
from dataclasses import dataclass

from patchtrail import render
from patchtrail.projects.base import PatchView, StageInput
from patchtrail.projects.virtio_spec import SPEC_STAGES

_ISSUES = "https://github.com/oasis-tcs/virtio-spec/issues"
_FLOORS = {"released": "released", "applied": "applied", "merged": "merged",
           "closed_ballot_no_label": "ballot", "ballot_closed": "ballot", "ballot_open": "ballot",
           "closed_no_ballot": "vote_requested", "vote_requested": "vote_requested",
           "issue_no_request": "vote_requested"}
_TURNS = {"merged": "editor", "ballot_closed": "editor", "ballot_open": "tc", "vote_requested": "tc",
          "closed_ballot_no_label": "you", "closed_no_ballot": "you", "issue_no_request": "you",
          "review_settled": "you"}


@dataclass(frozen=True)
class Facts:
    issue: int | None = None
    issue_source: str | None = None
    issue_state: str | None = None
    closed_by: str | None = None
    label: str | None = None
    body_names_latest: bool | None = None
    body_names_version: int | None = None
    latest_version: int = 1
    vote_requested: bool = False
    ballot: dict | None = None
    commit: str | None = None           # full sha on master
    release: str | None = None
    draft_tag: str | None = None
    quiet_since: int = 0                # newest mail date in the newest revision's thread
    settle_days: int = 7
    standing_kind: str = "none"
    now: int = 0


def _row(f: Facts) -> str:
    closed = f.issue_state == "closed"
    if f.commit and f.release:
        return "released"
    if f.commit:
        return "applied"
    if closed and f.label:
        return "merged"
    if closed:
        return "closed_ballot_no_label" if f.ballot else "closed_no_ballot"
    if f.ballot:
        closes = f.ballot.get("closes")
        if f.ballot.get("closed") or (closes and f.now >= closes):
            return "ballot_closed"
        return "ballot_open"
    if f.issue is not None:
        return "vote_requested" if f.vote_requested else "issue_no_request"
    if f.standing_kind != "your_turn" and f.now - f.quiet_since >= f.settle_days * 86400:
        return "review_settled"
    return "in_review"


def _hint(row: str, f: Facts) -> str | None:
    n = f.issue
    if row == "applied":
        hint = f"merged as {f.commit[:12]}"
        if f.label:
            hint += f"; targets {f.label}"
        if f.draft_tag:
            hint += f"; in draft {f.draft_tag}"
        return hint
    if row == "merged":
        return f"editor closed #{n}; waiting for the commit on GitHub"
    who = f.closed_by or "someone"          # GitHub's closed_by can be null
    if row == "closed_ballot_no_label":
        return (f"issue #{n} closed by {who} after ballot {f.ballot['id']}, "
                "with no release label: read the issue")
    if row == "closed_no_ballot":
        return f"issue #{n} closed without a ballot by {who}: read the issue"
    if row == "ballot_closed":
        closes = f.ballot.get("closes")
        when = f" {render.day(closes)}" if closes is not None else ", dates unknown"
        return f"ballot closed{when}; the result is not public. The editor merges in batches"
    if row == "ballot_open":
        closes = f.ballot.get("closes")
        return (f"ballot open until {render.day_time(closes)}" if closes is not None
                else "ballot open, dates unknown")
    if row == "vote_requested":
        return "waiting for a TC officer to create the ballot"
    if row == "issue_no_request":
        return f"reply to v{f.latest_version} asking for a ballot, with the Fixes: line"
    if row == "review_settled":
        return "if review has settled: open an issue, then ask for a ballot"
    return None


def _warning(f: Facts) -> str | None:
    if f.issue is None or f.issue_state != "open" or f.body_names_latest is not False:
        return None
    if f.body_names_version is not None:
        return (f"issue #{f.issue} links v{f.body_names_version}, latest is "
                f"v{f.latest_version}: edit the issue description")
    return f"issue #{f.issue} links no revision: edit the issue description"


def decide(f: Facts) -> dict:
    row = _row(f)
    warning = _warning(f)
    return {"row": row, "stage_floor": _FLOORS.get(row), "hint": _hint(row, f),
            "turn": "you" if warning else _TURNS.get(row), "warning": warning}


def texts(view: PatchView, mine: frozenset[str], issue: int | None, row: str) -> dict | None:
    """The text to paste for the rows that ask the user to act. `mine` is the caller's
    addresses; the newest revision is already resolved on the view."""
    if row not in ("review_settled", "issue_no_request") or not view.newest_root:
        return None
    title = body = form = None
    if row == "review_settled":
        title = re.sub(r"^(?:\s*\[[^\]]*\])+\s*", "", view.subject)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", view.newest_root_body) if p.strip()]
        summary = paragraphs[0] if paragraphs else ""
        body = f"{summary}\n\nFix: https://lore.kernel.org/all/{view.newest_root}/"
        form = f"{_ISSUES}/new?" + urllib.parse.urlencode({"title": title, "body": body})
    return {"issue_title": title, "issue_body": body, "issue_form_url": form,
            "reply_to": view.newest_root,
            "reply_text": "Could please open a voting ballot for these changes?\n\n"
                          f"Fixes: {_ISSUES}/{issue if issue is not None else 'NNN'}"}


def pick_stage(inp: StageInput) -> str:
    floor = (inp.fragment.get("process") or {}).get("stage_floor")
    picks = ["reviewed" if inp.trailers else "submitted"]
    if floor:
        picks.append(floor)
    if inp.manual_applied:
        picks.append("applied")
    return max(picks, key=SPEC_STAGES.index)


def step_notes(state: dict) -> dict[str, str | None]:
    p = state.get("process") or {}
    commits = state.get("commits") or []
    notes: dict[str, str | None] = {}
    if p.get("issue") is not None:
        notes["vote_requested"] = f"issue #{p['issue']}"
    if b := p.get("ballot"):
        notes["ballot"] = (f"ballot {b['id']}, {render.ballot_dates(b)}"
                           + (", closed" if b.get("closed") else ""))
    if p.get("label") and p.get("closed_by"):
        notes["merged"] = f"closed by {p['closed_by']}, targets {p['label']}"
    if commits:
        notes["applied"] = commits[-1]["sha"][:12]
        if rel := next((c["release"] for c in commits if c.get("release")), None):
            notes["released"] = rel
    return notes

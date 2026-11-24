# SPDX-License-Identifier: Apache-2.0
import urllib.parse

import pytest

from patchtrail import render
from patchtrail.mail import Standing
from patchtrail.projects import StageInput
from patchtrail.projects.virtio_spec.process import Facts, decide, pick_stage, step_notes, texts

NOW = 1_800_000_000
DAY = 86400
SHA = "0123456789abcdef0123456789abcdef01234567"
LABEL = "virtio-v1.5-cs01"
BALLOT = {"id": 3922, "opens": NOW - 20 * DAY, "closes": NOW - 10 * DAY, "closed": True}
OPEN_BALLOT = {"id": 3950, "opens": NOW - DAY, "closes": NOW + 5 * DAY, "closed": False}


def facts(**kw):
    base = dict(issue=None, issue_source=None, issue_state=None, closed_by=None, label=None,
                body_names_latest=None, body_names_version=None, latest_version=2,
                vote_requested=False, ballot=None, commit=None, release=None, draft_tag=None,
                quiet_since=NOW - DAY, settle_days=7, standing_kind="waiting", now=NOW)
    base.update(kw)
    return Facts(**base)


def check(f, row, floor, turn, hint):
    d = decide(f)
    assert (d["row"], d["stage_floor"], d["turn"], d["hint"]) == (row, floor, turn, hint)
    return d


def test_released():
    check(facts(issue=1, commit=SHA, release="v1.5-cs01"), "released", "released", None, None)


def test_applied():
    check(facts(issue=1, commit=SHA, label=LABEL), "applied", "applied", None,
          f"merged as {SHA[:12]}; targets {LABEL}")
    check(facts(issue=1, commit=SHA), "applied", "applied", None, f"merged as {SHA[:12]}")
    check(facts(issue=1, commit=SHA, label=LABEL, draft_tag="v1.5-csd01"), "applied", "applied",
          None, f"merged as {SHA[:12]}; targets {LABEL}; in draft v1.5-csd01")


def test_merged():
    check(facts(issue=7, issue_state="closed", label=LABEL, ballot=BALLOT), "merged", "merged",
          "editor", "editor closed #7; waiting for the commit on GitHub")


def test_closed_ballot_no_label():
    check(facts(issue=7, issue_state="closed", closed_by="bob", ballot=BALLOT),
          "closed_ballot_no_label", "ballot", "you",
          "issue #7 closed by bob after ballot 3922, with no release label: read the issue")


def test_closed_no_ballot():
    check(facts(issue=7, issue_state="closed", closed_by="bob"), "closed_no_ballot",
          "vote_requested", "you", "issue #7 closed without a ballot by bob: read the issue")


def test_closed_by_unknown():
    # GitHub's closed_by can be null: the hint says "someone", never "None".
    check(facts(issue=7, issue_state="closed"), "closed_no_ballot", "vote_requested", "you",
          "issue #7 closed without a ballot by someone: read the issue")
    check(facts(issue=7, issue_state="closed", ballot=BALLOT), "closed_ballot_no_label",
          "ballot", "you",
          "issue #7 closed by someone after ballot 3922, with no release label: read the issue")


def test_ballot_dates_unknown():
    # A ballot whose page gave no dates says so, never a date of its own.
    unknown = {"id": 3950, "opens": None, "closes": None, "closed": False}
    check(facts(issue=7, issue_state="open", ballot=unknown), "ballot_open", "ballot", "tc",
          "ballot open, dates unknown")
    check(facts(issue=7, issue_state="open", ballot={**unknown, "closed": True}),
          "ballot_closed", "ballot", "editor",
          "ballot closed, dates unknown; the result is not public. The editor merges in batches")
    assert step_notes({"process": {"ballot": {**unknown, "closed": True}}})["ballot"] == \
        "ballot 3950, dates unknown, closed"
    assert step_notes({"process": {"ballot": {**unknown, "opens": NOW}}})["ballot"] == \
        "ballot 3950, dates unknown"


def test_ballot_closed():
    check(facts(issue=7, issue_state="open", ballot=BALLOT), "ballot_closed", "ballot", "editor",
          f"ballot closed {render.day(BALLOT['closes'])}; the result is not public. "
          "The editor merges in batches")


def test_ballot_open():
    check(facts(issue=7, issue_state="open", ballot=OPEN_BALLOT), "ballot_open", "ballot", "tc",
          f"ballot open until {render.day_time(OPEN_BALLOT['closes'])}")


def test_vote_requested():
    check(facts(issue=7, issue_state="open", vote_requested=True), "vote_requested",
          "vote_requested", "tc", "waiting for a TC officer to create the ballot")


def test_link_only():
    check(facts(issue=7, issue_source="link", issue_state="open", latest_version=3),
          "issue_no_request", "vote_requested", "you",
          "reply to v3 asking for a ballot, with the Fixes: line")


def test_review_settled_and_in_review():
    check(facts(quiet_since=NOW - 8 * DAY), "review_settled", None, "you",
          "if review has settled: open an issue, then ask for a ballot")
    check(facts(quiet_since=NOW - 6 * DAY), "in_review", None, None, None)
    check(facts(quiet_since=NOW - 8 * DAY, standing_kind="your_turn"), "in_review", None,
          None, None)


def test_case_246():
    check(facts(issue=246, issue_state="closed", closed_by="paravmellanox", label=LABEL,
                ballot=BALLOT, commit=SHA), "applied", "applied", None,
          f"merged as {SHA[:12]}; targets virtio-v1.5-cs01")


@pytest.mark.parametrize("n", [249, 239])
def test_case_ballot_closed(n):
    d = decide(facts(issue=n, issue_state="open", ballot=BALLOT, vote_requested=True))
    assert (d["row"], d["turn"]) == ("ballot_closed", "editor")


def test_case_245():
    d = decide(facts(issue=245, issue_state="closed", closed_by="mstsirkin",
                     vote_requested=True))
    assert (d["row"], d["stage_floor"]) == ("closed_no_ballot", "vote_requested")


def test_case_248():
    d = decide(facts(issue=248, issue_source="mail", issue_state="open", vote_requested=True))
    assert (d["row"], d["turn"]) == ("vote_requested", "tc")


def test_warning_links_v1():
    d = decide(facts(issue=7, issue_state="open", vote_requested=True, body_names_latest=False,
                     body_names_version=1, latest_version=2))
    assert d["warning"] == "issue #7 links v1, latest is v2: edit the issue description"
    assert d["turn"] == "you"
    assert d["row"] == "vote_requested"


def test_warning_links_none():
    d = decide(facts(issue=7, issue_state="open", ballot=OPEN_BALLOT, body_names_latest=False))
    assert d["warning"] == "issue #7 links no revision: edit the issue description"
    assert d["turn"] == "you"


def test_no_warning_when_closed_or_ok():
    assert decide(facts(issue=7, issue_state="closed", body_names_latest=False))["warning"] is None
    assert decide(facts(issue=7, issue_state="open", body_names_latest=True))["warning"] is None
    assert decide(facts(issue=7, issue_state="open"))["warning"] is None


def test_settle_7_days():
    assert decide(facts(quiet_since=NOW - 8 * DAY))["row"] == "review_settled"
    assert decide(facts(quiet_since=NOW - 6 * DAY))["row"] == "in_review"
    assert decide(facts(quiet_since=NOW - 8 * DAY, standing_kind="your_turn"))["row"] \
        == "in_review"


def test_closed_without_label_never_merged():
    for ballot in (None, BALLOT, OPEN_BALLOT):
        for vr in (False, True):
            for src in ("mail", "link"):
                d = decide(facts(issue=7, issue_source=src, issue_state="closed",
                                 closed_by="x", ballot=ballot, vote_requested=vr))
                assert d["stage_floor"] != "merged" and d["row"] != "merged"


def test_no_text_says_passed():
    cases = [facts(issue=1, commit=SHA, release="r"), facts(issue=1, commit=SHA, label=LABEL),
             facts(issue=7, issue_state="closed", label=LABEL),
             facts(issue=7, issue_state="closed", closed_by="b", ballot=BALLOT),
             facts(issue=7, issue_state="closed", closed_by="b"),
             facts(issue=7, issue_state="open", ballot=BALLOT),
             facts(issue=7, issue_state="open", ballot=OPEN_BALLOT),
             facts(issue=7, issue_state="open", vote_requested=True),
             facts(issue=7, issue_state="open"),
             facts(quiet_since=0), facts(),
             facts(issue=7, issue_state="open", body_names_latest=False, body_names_version=1)]
    seen = set()
    for f in cases:
        d = decide(f)
        seen.add(d["row"])
        for s in (d["hint"], d["warning"]):
            assert s is None or ("passed" not in s and "failed" not in s)
    assert len(seen) == 11


def test_texts(view):
    v = view(subject="[PATCH v2] virtio-gpu: add X", newest_root="root@x",
             newest_root_body="\n\nAdd the X feature\nto the gpu.\n\nMore detail.\n")
    t = texts(v, frozenset(), None, "review_settled")
    assert t["issue_title"] == "virtio-gpu: add X"
    assert t["issue_body"] == ("Add the X feature\nto the gpu."
                               "\n\nFix: https://lore.kernel.org/all/root@x/")
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(t["issue_form_url"]).query)
    assert t["issue_form_url"].startswith(
        "https://github.com/oasis-tcs/virtio-spec/issues/new?")
    assert q["title"] == [t["issue_title"]] and q["body"] == [t["issue_body"]]
    assert t["reply_to"] == "root@x"
    assert t["reply_text"] == ("Could please open a voting ballot for these changes?\n\n"
                               "Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN")


def test_texts_issue_no_request(view):
    v = view(subject="[PATCH] x", newest_root="root@x", newest_root_body="b")
    t = texts(v, frozenset(), 12, "issue_no_request")
    assert t["issue_title"] is t["issue_body"] is t["issue_form_url"] is None
    assert t["reply_text"].endswith("/issues/12")
    assert texts(v, frozenset(), 12, "in_review") is None


def inp(floor=None, trailers=(), manual=False):
    frag = {"process": {"stage_floor": floor}} if floor else {}
    return StageInput(Standing("none"), list(trailers), [], manual, frag)


def test_pick_stage():
    assert pick_stage(inp("ballot", ["Reviewed-by: x"])) == "ballot"
    assert pick_stage(inp(None, ["Reviewed-by: x"])) == "reviewed"
    assert pick_stage(inp()) == "submitted"
    assert pick_stage(inp(None, [], manual=True)) == "applied"
    assert pick_stage(inp("released", [], manual=True)) == "released"


def test_step_notes():
    state = {"process": {"issue": 7, "label": LABEL, "closed_by": "bob",
                         "ballot": {"id": 3922, "opens": NOW - 20 * DAY,
                                    "closes": NOW - 10 * DAY, "closed": True}},
             "commits": [{"sha": SHA, "release": "v1.5-cs01"}]}
    n = step_notes(state)
    assert n["vote_requested"] == "issue #7"
    assert n["ballot"] == (f"ballot 3922, {render.day(NOW - 20 * DAY)} to "
                           f"{render.day(NOW - 10 * DAY)}, closed")
    assert n["merged"] == f"closed by bob, targets {LABEL}"
    assert n["applied"] == SHA[:12]
    assert n["released"] == "v1.5-cs01"
    assert step_notes({"commits": []}) == {}

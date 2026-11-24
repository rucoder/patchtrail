# SPDX-License-Identifier: Apache-2.0
"""The spec trail against the captured GitHub issues and ballot pages and a local spec
repository. Mails mirror the real cases' relevant lines; every request goes to FakeUrlopen."""
import email
import email.utils
import io
import json
import urllib.error
import urllib.parse
import urllib.request
import urllib.response
from pathlib import Path

import pytest
from conftest import NullProgress, epoch
from ghfix import FakeUrlopen
from mails import make_mail
from specfix import make_spec_fixture

from patchtrail import __version__, render, snapshot, store
from patchtrail.config import load_config, paths
from patchtrail.fetch import reevaluate, run_fetch
from patchtrail.mail import Standing, parse_mail
from patchtrail.projects import get_project
from patchtrail.projects.base import Trail, TrailResult
from patchtrail.projects.virtio_spec.trail import VirtioSpecTrail
from patchtrail.snapshot import compose_state
from patchtrail.sources.base import Source
from patchtrail.sources.lore import Entry

DATA = Path(__file__).parent / "data" / "virtio"
API = "https://api.github.com/repos/oasis-tcs/virtio-spec/issues"
ISSUE = "https://github.com/oasis-tcs/virtio-spec/issues/{}"
BALLOT = "https://groups.oasis-open.org/higherlogic/ws/public/ballot?id={}"
NOW = epoch("2026-11-24")
LABEL = "virtio-v1.5-cs01"
SUBJECT = "[PATCH v3] virtio-gpu: add X"
B3922 = {"id": 3922, "opens": 1778574600, "closes": 1779179400, "closed": True}
B3929 = {"id": 3929, "opens": 1785835800, "closes": 1786440600, "closed": True}
B3926 = {"id": 3926, "opens": 1779956100, "closes": 1780560900, "closed": True}
REAL_BUILD_OPENER = urllib.request.build_opener     # before the hermetic fixture blocks it


@pytest.fixture(scope="module")
def spec(tmp_path_factory):
    return make_spec_fixture(tmp_path_factory.mktemp("spec"))


def data(name: str) -> bytes:
    return (DATA / name).read_bytes()


def issue_json(n: int, **changes) -> bytes:
    return json.dumps({**json.loads(data(f"issue-{n}.json")), **changes}).encode()


def comments_json(*bodies: str) -> bytes:
    return json.dumps([{"user": {"login": "someone"}, "body": b} for b in bodies]).encode()


def gh(n: int, *, issue: bytes | None = None, comments: bytes | None = None,
       ballots=()) -> dict:
    """Routes for issue n, its comments and ballot pages, from the captured fixtures."""
    routes = {
        f"{API}/{n}": [(200, {"ETag": f'"i{n}"'},
                        issue if issue is not None else data(f"issue-{n}.json"))],
        f"{API}/{n}/comments?per_page=100": [
            (200, {}, comments if comments is not None else data(f"issue-{n}-comments.json"))],
    }
    for b in ballots:
        routes[BALLOT.format(b)] = [(200, {"Content-Type": "text/html"}, data(f"ballot-{b}.html"))]
    return routes


def urls(n: int) -> list[str]:
    return [f"{API}/{n}", f"{API}/{n}/comments?per_page=100"]


def mail(msgid, date, *, subject=SUBJECT, body="", reply_to=None,
         frm="Contributor <c@example.org>"):
    return parse_mail(make_mail(msgid, frm=frm, subject=f"Re: {subject}" if reply_to else subject,
                                date=date, in_reply_to=reply_to, body=body,
                                to="virtio-comment@lists.linux.dev"))


def patch(view, n=None, *, root="addr1@example.org", version=3, how="reply", subject=SUBJECT,
          older=None, links=(), prev=None, commits=(), name="p",
          date="Thu, 16 Apr 2026 16:52:56 +0000"):
    """A followed spec patch by Contributor: its newest revision `version` rooted at `root`,
    the Fixes: line for issue n in a reply asking for the vote (how="reply") or in the
    commit message (how="commit"), and an older revision (msgid, version) if given."""
    fixes = f"\n\nFixes: {ISSUE.format(n)}" if n is not None else ""
    body = "Add X to the GPU device." + (fixes if how == "commit" else "") + "\n---\n"
    mails = [mail(root, date, subject=subject, body=body)]
    if n is not None and how == "reply":
        mails.append(mail(f"vote-{root}", "Fri, 08 May 2026 10:00:00 +0000", subject=subject,
                          reply_to=root, body="Could please open a voting ballot for these "
                                              f"changes?{fixes}\n"))
    revision_of = {m.msgid: version for m in mails}
    if older:
        mails.insert(0, mail(older[0], "Thu, 02 Jul 2026 04:00:06 +0000", subject=subject,
                             body="first version\n---\n"))
        revision_of[older[0]] = older[1]
    return view(name=name, relation="following", project="virtio-spec", mails=mails,
                posted_at=mails[-1].date, subject=subject, author="c@example.org",
                commits=[{"sha": s, "subject": t, "source": src} for s, t, src in commits],
                links=tuple(links), revision_of=revision_of, newest_root=root,
                newest_root_body=body, prev_state={"process": prev} if prev else None)


def p249(view, **kw):
    """A patch for issue #249, whose description links its newest revision."""
    return patch(view, 249, root="addr3@example.org",
                 subject="[PATCH v2] virtio-hab: reserve ID 51", **kw)


class Log(NullProgress):
    def __init__(self):
        self.lines = []

    def log(self, line):
        self.lines.append(line)


def trail_for(spec, routes=None, *, f=None, never=(), **over):
    cfg = load_config(paths())
    cfg.projects["virtio-spec"] = {"repo": spec.url, **over}
    f = f if f is not None else FakeUrlopen(routes or {}, never=never)
    return VirtioSpecTrail(paths(), cfg, urlopen=f, now=lambda: NOW), f


def run(t, *views):
    log = Log()
    t.prepare(list(views), log)
    return [t.evaluate(v, log) for v in views], log


def stage(v, r) -> str:
    return compose(v, r)["stage"]


def compose(v, r) -> dict:
    return compose_state(project=get_project("virtio-spec"), standing=Standing("waiting_reply"),
                         mails=v.mails, fragment=r.fragment, manual_applied=False, closed=None,
                         closed_note=None)


def record(**kw) -> dict:
    base = {"issue": None, "issue_source": None, "issue_state": None, "closed_by": None,
            "label": None, "body_names_latest": None, "body_names_version": None,
            "vote_requested": False, "ballot": None, "draft_tag": None, "turn": None,
            "stage_floor": None, "comments_seen": None, "warning": None, "texts": None}
    base.update(kw)
    return base


def upstream(sha, subject="virtio-gpu: add X", stage="applied", release=None):
    return {"sha": sha, "subject": subject, "where": "upstream", "stage": stage,
            "release": release, "stable": False, "cc": None, "fixes": []}


# --- the cases ------------------------------------------------------------------

def test_case_246_applied(spec, view):
    t, f = trail_for(spec, gh(246, ballots=[3922]))
    v = patch(view, 246)
    (r,), log = run(t, v)
    assert r.fragment["process"] == record(
        issue=246, issue_source="mail", issue_state="closed", closed_by="paravmellanox",
        label=LABEL, body_names_latest=True, body_names_version=3, vote_requested=True,
        ballot=B3922, stage_floor="applied", comments_seen=1)
    assert r.fragment["commits"] == [upstream(spec.sha)]
    assert (r.fragment["branches"], r.fragment["failed"]) == ({}, {})
    assert r.fragment["hint"] == f"merged as {spec.sha[:12]}; targets virtio-v1.5-cs01"
    assert r.commits_found == [(spec.sha, "virtio-gpu: add X", "search")]
    assert stage(v, r) == "applied"
    assert f.urls == [*urls(246), BALLOT.format(3922)]
    assert log.lines == []


def test_released_at_cs(tmp_path, view):
    later = make_spec_fixture(tmp_path / "spec15", later=("v1.5-csd01", "v1.5-cs01"))
    t, _ = trail_for(later, gh(246, ballots=[3922]))
    v = patch(view, 246)
    (r,), _ = run(t, v)
    assert r.fragment["commits"] == [upstream(later.sha, stage="released", release="v1.5-cs01")]
    p = r.fragment["process"]
    assert (p["stage_floor"], p["draft_tag"], p["turn"]) == ("released", "v1.5-csd01", None)
    assert r.fragment["hint"] is None
    assert stage(v, r) == "released"


def test_draft_noted(tmp_path, view):
    draft = make_spec_fixture(tmp_path / "spec15d", later=("v1.5-csd01",))
    t, _ = trail_for(draft, gh(246, ballots=[3922]))
    v = patch(view, 246)
    (r,), _ = run(t, v)
    assert r.fragment["commits"] == [upstream(draft.sha)]
    assert r.fragment["process"]["draft_tag"] == "v1.5-csd01"
    assert r.fragment["hint"] == (f"merged as {draft.sha[:12]}; targets virtio-v1.5-cs01; "
                                  "in draft v1.5-csd01")
    assert stage(v, r) == "applied"


def _ballot_closed(spec, view, n, ballot, root):
    t, f = trail_for(spec, gh(n, ballots=[ballot["id"]]))
    v = patch(view, n, root=root, version=2, subject="[PATCH v2] gpu: add missing listings")
    (r,), _ = run(t, v)
    p = r.fragment["process"]
    assert p == record(issue=n, issue_source="mail", issue_state="open", label=LABEL,
                       body_names_latest=True, body_names_version=2, vote_requested=True,
                       ballot=ballot, turn="editor", stage_floor="ballot",
                       comments_seen=json.loads(data(f"issue-{n}.json"))["comments"])
    assert r.fragment["hint"] == (f"ballot closed {render.day(ballot['closes'])}; the result is "
                                  "not public. The editor merges in batches")
    assert r.fragment["commits"] == [] and r.commits_found == []
    assert stage(v, r) == "ballot"
    assert "pass" not in json.dumps(r.fragment).lower()          # never a result
    assert f.urls == [*urls(n), BALLOT.format(ballot["id"])]


def test_case_249_ballot_closed(spec, view):
    # The author commented "The ballot has passed."; ptl never says so.
    _ballot_closed(spec, view, 249, B3929, "addr3@example.org")


def test_case_239_ballot_closed(spec, view):
    _ballot_closed(spec, view, 239, B3926, "addr2@example.org")


def test_case_245_closed_no_ballot(spec, view):
    t, f = trail_for(spec, gh(245))
    v = patch(view, 245, subject="[PATCH] balloon: describe PAGE_POISON")
    (r,), _ = run(t, v)
    assert r.fragment["process"] == record(
        issue=245, issue_source="mail", issue_state="closed", closed_by="mstsirkin",
        body_names_latest=False, vote_requested=True, turn="you",
        stage_floor="vote_requested", comments_seen=1)
    assert r.fragment["hint"] == "issue #245 closed without a ballot by mstsirkin: read the issue"
    assert stage(v, r) == "vote_requested"
    assert f.urls == urls(245)


def test_case_248_vote_requested(spec, view):
    t, f = trail_for(spec, gh(248))
    v = patch(view, 248, root="addr5@example.org", version=6, how="commit",
              subject="[PATCH v6] virtio: add VIRTIO_F_DMB", date="Mon, 02 Nov 2026 10:00:00 +0000")
    (r,), _ = run(t, v)
    assert r.fragment["process"] == record(
        issue=248, issue_source="mail", issue_state="open", body_names_latest=True,
        body_names_version=6, vote_requested=True, turn="tc", stage_floor="vote_requested",
        comments_seen=0)
    assert r.fragment["hint"] == "waiting for a TC officer to create the ballot"
    assert stage(v, r) == "vote_requested"
    assert f.urls == urls(248)


def test_issue_body_links_an_older_revision(spec, view):
    # #248's description links the first posting; the Fixes: line is in v6.
    t, _ = trail_for(spec, gh(248))
    v = patch(view, 248, root="v6@example.org", version=6, how="commit",
              older=("addr5@example.org", 1), subject="[PATCH v6] virtio: add VIRTIO_F_DMB",
              date="Mon, 02 Nov 2026 10:00:00 +0000")
    (r,), _ = run(t, v)
    p = r.fragment["process"]
    assert (p["body_names_latest"], p["body_names_version"]) == (False, 1)
    assert p["warning"] == "issue #248 links v1, latest is v6: edit the issue description"
    assert p["turn"] == "you"


def test_case_250_status_comments_no_ballot(spec, view):
    # Known from a `ptl link` only; the author's status comments are not review.
    t, f = trail_for(spec, gh(250))
    v = patch(view, root="addr9@example.org", version=3, older=("addr6@example.org", 1),
              subject="[RFC PATCH v3] add VIRTIO_F_DEVICE_READY",
              date="Mon, 16 Nov 2026 06:00:00 +0000",
              links=((ISSUE.format(250), epoch("2026-11-20")),))
    (r,), _ = run(t, v)
    p = r.fragment["process"]
    assert (p["issue"], p["issue_source"], p["issue_state"]) == (250, "link", "open")
    assert (p["ballot"], p["vote_requested"], p["comments_seen"]) == (None, False, 2)
    assert p["stage_floor"] == "vote_requested" and p["turn"] == "you"
    assert r.fragment["hint"] == "reply to v3 asking for a ballot, with the Fixes: line"
    assert p["texts"]["reply_to"] == "addr9@example.org"
    assert p["texts"]["reply_text"].endswith(f"Fixes: {ISSUE.format(250)}")
    state = compose(v, r)
    assert state["trailers"] == [] and state["stage"] == "vote_requested"
    assert "Parav" not in json.dumps(r.fragment)             # no comment text is stored
    assert f.urls == urls(250)


def test_commit_found_by_subject_without_issue(spec, view):
    t, f = trail_for(spec)
    v = patch(view, date="Sat, 30 May 2026 10:00:00 +0000")
    (r,), _ = run(t, v)
    assert r.fragment["commits"] == [upstream(spec.sha)]
    assert r.fragment["process"]["issue"] is None
    assert r.fragment["process"]["stage_floor"] == "applied"
    assert f.urls == []                          # GitHub is asked only about known issues


def test_quiet_patch_settles(spec, view):
    def quiet(**over):
        t, f = trail_for(spec, **over)
        v = patch(view, subject="[PATCH v2] virtio-blk: describe Z",
                  date=email.utils.formatdate(NOW - 8 * 86400))
        (r,), _ = run(t, v)
        assert f.urls == []
        return r

    settled = quiet()
    assert settled.fragment["hint"] == "if review has settled: open an issue, then ask for a ballot"
    p = settled.fragment["process"]
    assert p["turn"] == "you" and p["stage_floor"] is None
    assert p["texts"]["issue_title"] == "virtio-blk: describe Z"
    assert p["texts"]["issue_body"].endswith("Fix: https://lore.kernel.org/all/addr1@example.org/")
    longer = quiet(settle_days=10)
    assert longer.fragment["hint"] is None and longer.fragment["process"]["texts"] is None


def test_decoy_fixes_not_matched(spec, view):
    t, _ = trail_for(spec)                       # GitHub answers 404: the commits still count
    other = "[PATCH] virtio: unrelated subject"
    (r246, r2460, r24), log = run(t, patch(view, 246, subject=other, name="a"),
                                  patch(view, 2460, subject=other, name="b"),
                                  patch(view, 24, subject=other, name="c"))
    assert [c["sha"] for c in r246.fragment["commits"]] == [spec.sha]
    assert [c["sha"] for c in r2460.fragment["commits"]] == [spec.decoy]
    assert r24.fragment["commits"] == []
    assert any(line.startswith("a: GitHub: ") for line in log.lines)


# --- the ballot -------------------------------------------------------------------

def test_ballot_for_other_issue_ignored(spec, view):
    t, f = trail_for(spec, {**gh(249, comments=comments_json(
        f"BALLOT CREATED AT URL: {BALLOT.format(3922)}")), **gh(246, ballots=[3922])})
    (r,), log = run(t, p249(view))
    p = r.fragment["process"]
    assert p["ballot"] is None and p["stage_floor"] == "vote_requested" and p["turn"] == "tc"
    assert "p: ballot 3922 is for issue #246, not #249" in log.lines
    assert f.urls == [*urls(249), BALLOT.format(3922)]


def test_ballot_url_other_host_never_fetched(spec, view):
    bad = ["https://evil.example/ballot?id=1",
           "http://groups.oasis-open.org/higherlogic/ws/public/ballot?id=2",
           "https://groups.oasis-open.org.evil.example/higherlogic/ws/public/ballot?id=3",
           "https://groups.oasis-open.org/higherlogic/ws/public/ballot?id=4&next=/x",
           "https://groups.oasis-open.org/higherlogic/ws/public/other?id=5"]
    comments = comments_json(f"BALLOT CREATED AT URL: {BALLOT.format(3929)}",
                             *(f"BALLOT CREATED AT URL: {u}" for u in bad))
    t, f = trail_for(spec, gh(249, comments=comments, ballots=[3929]), never=bad)
    (r,), _ = run(t, p249(view))
    assert r.fragment["process"]["ballot"] == B3929          # the newest URL that matches
    assert f.urls == [*urls(249), BALLOT.format(3929)]
    assert not set(bad) & set(f.urls)


def test_ballot_page_not_fetched_after_closed(spec, view):
    t, _ = trail_for(spec, gh(249, ballots=[3929]))
    (r,), _ = run(t, p249(view))
    prev = r.fragment["process"]
    open_before = {**prev, "ballot": {**B3929, "closed": False}}
    t2, f2 = trail_for(spec, gh(249, ballots=[3929]))
    (r2,), _ = run(t2, p249(view, prev=open_before))
    assert f2.urls == [f"{API}/249", BALLOT.format(3929)]    # still open last time: fetched
    assert r2.fragment["process"]["ballot"] == B3929
    t3, f3 = trail_for(spec, gh(249, ballots=[3929]))
    (r3,), _ = run(t3, p249(view, prev=prev))
    assert f3.urls == [f"{API}/249"]
    assert r3.fragment["process"] == prev


def test_ballot_closed_by_date_and_fetch_failure(spec, view):
    t, _ = trail_for(spec, gh(249, ballots=[3929]))
    (r,), _ = run(t, p249(view))
    was_open = {"id": 3929, "opens": 1785835800, "closes": NOW + 86400, "closed": False}
    prev = {**r.fragment["process"], "ballot": was_open}
    down = {**gh(249), BALLOT.format(3929): [urllib.error.URLError("down")]}
    t2, f2 = trail_for(spec, down)
    (r2,), log = run(t2, p249(view, prev=prev))
    assert r2.fragment["process"]["ballot"] == was_open      # kept as it was
    assert r2.fragment["hint"] == f"ballot open until {render.day_time(NOW + 86400)}"
    assert [line for line in log.lines if "ballot 3929" in line] == \
        ["p: ballot 3929: cannot fetch the page: URLError"]
    # A page without the closing line, fetched after its closing date: closed by the date.
    html = data("ballot-3929.html").replace(b"Ballot has closed.", b"")
    page = {**gh(249), BALLOT.format(3929): [(200, {}, html)]}
    t3, _ = trail_for(spec, page)
    (r3,), _ = run(t3, p249(view,
                             prev={**prev, "ballot": {**B3929, "closed": False}}))
    assert r3.fragment["process"]["ballot"] == B3929


@pytest.mark.parametrize("answer", [urllib.error.URLError("down"),
                                    (200, {}, b"<html><body>Sign in</body></html>")],
                         ids=["unreachable", "unreadable"])
def test_ballot_page_failure_keeps_comments_seen(spec, view, answer):
    # An older ballot is known; a new ballot comment arrives but its page fails: the comment
    # count stays at the old one, so the next run reads the comments again.
    t, _ = trail_for(spec, gh(249, ballots=[3929]))
    (r,), _ = run(t, p249(view))
    old = {"id": 3900, "opens": 1, "closes": 2, "closed": True}
    prev = {**r.fragment["process"], "ballot": old, "comments_seen": 3}
    t2, f2 = trail_for(spec, {**gh(249), BALLOT.format(3929): [answer]})
    (r2,), log = run(t2, p249(view, prev=prev))
    assert f2.urls == [*urls(249), BALLOT.format(3929)]
    p2 = r2.fragment["process"]
    assert (p2["ballot"], p2["comments_seen"]) == (old, 3)
    assert [line for line in log.lines if line.startswith("p: ballot 3929: ")]
    t3, f3 = trail_for(spec, gh(249, ballots=[3929]))
    (r3,), _ = run(t3, p249(view, prev=p2))
    assert f3.urls == [*urls(249), BALLOT.format(3929)]
    assert (r3.fragment["process"]["ballot"], r3.fragment["process"]["comments_seen"]) == (B3929, 4)


@pytest.mark.parametrize("location", [
    "https://evil.example/ballot?id=3929",
    "http://groups.oasis-open.org/higherlogic/ws/public/ballot?id=3929",
    "https://groups.oasis-open.org/higherlogic/ws/public/ballot?id=1",
    "/higherlogic/ws/public/ballot?id=3929&next=x",
])
def test_ballot_redirect_elsewhere_not_followed(spec, view, location):
    target = urllib.parse.urljoin(BALLOT.format(3929), location)
    moved = (302, {"Location": location}, b"")
    t, f = trail_for(spec, {**gh(249), BALLOT.format(3929): [moved]}, never=[target])
    (r,), log = run(t, p249(view))
    assert f.urls == [*urls(249), BALLOT.format(3929)]
    p = r.fragment["process"]
    assert (p["ballot"], p["comments_seen"]) == (None, None)
    assert "p: ballot 3929: redirected to another page, not followed" in log.lines


def test_ballot_redirect_to_its_own_page_followed(spec, view):
    moved = (302, {"Location": "/higherlogic/ws/public/ballot?id=3929"}, b"")
    page = (200, {}, data("ballot-3929.html"))
    t, f = trail_for(spec, {**gh(249), BALLOT.format(3929): [moved, page]})
    (r,), _ = run(t, p249(view))
    assert f.urls == [*urls(249), BALLOT.format(3929), BALLOT.format(3929)]
    assert r.fragment["process"]["ballot"] == B3929
    loop = {**gh(249), BALLOT.format(3929): [(301, {"Location": BALLOT.format(3929)}, b"")]}
    t2, f2 = trail_for(spec, loop)
    (r2,), log = run(t2, p249(view))
    assert r2.fragment["process"]["ballot"] is None
    assert f2.urls.count(BALLOT.format(3929)) == 3
    assert "p: ballot 3929: too many redirects" in log.lines


def test_default_opener_never_follows_a_redirect(monkeypatch):
    """The opener used without an injected urlopen hands a redirect back, unfollowed."""
    from patchtrail.projects.virtio_spec.trail import _open

    seen = []

    class Moved(urllib.request.BaseHandler):
        handler_order = 100                     # before the real HTTPS handler

        def https_open(self, req):
            seen.append(req.full_url)
            head = email.message_from_string("Location: https://evil.example/x\n\n")
            resp = urllib.response.addinfourl(io.BytesIO(b""), head, req.full_url, 302)
            resp.msg = "Found"
            return resp

    monkeypatch.setattr(urllib.request, "build_opener",
                        lambda *handlers: REAL_BUILD_OPENER(Moved(), *handlers))
    with pytest.raises(urllib.error.HTTPError) as e:
        _open(urllib.request.Request(BALLOT.format(3929)), timeout=30)
    assert e.value.code == 302 and seen == [BALLOT.format(3929)]


# --- the network budget ----------------------------------------------------------

LIMITED = (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(NOW + 3600)},
           b'{"message": "API rate limit exceeded"}')


def test_rate_limited_keeps_previous(spec, view):
    t, _ = trail_for(spec, {**gh(249, ballots=[3929]), **gh(239, ballots=[3926])})
    views = (lambda prev=(None, None): (
        p249(view, name="a", prev=prev[0]),
        patch(view, 239, root="addr2@example.org", name="b", prev=prev[1])))
    (r1, r2), _ = run(t, *views())
    before = (r1.fragment["process"], r2.fragment["process"])
    f = FakeUrlopen({f"{API}/249": [LIMITED], f"{API}/239": [LIMITED]})
    t2, _ = trail_for(spec, f=f)
    (s1, s2), log = run(t2, *views(before))
    assert (s1.fragment["process"], s2.fragment["process"]) == before
    assert [line for line in log.lines if line.startswith("GitHub rate limit: resets at")] == \
        [f"GitHub rate limit: resets at {render.day_time(NOW + 3600)}"]
    assert len(f.urls) == 1


def test_github_error_keeps_previous(spec, view):
    t, _ = trail_for(spec, gh(249, ballots=[3929]))
    (r,), _ = run(t, p249(view))
    t2, f2 = trail_for(spec, {f"{API}/249": [(502, {}, b"bad gateway")]})
    (r2,), log = run(t2, p249(view, prev=r.fragment["process"]))
    assert r2.fragment["process"] == r.fragment["process"]
    assert log.lines == ["p: GitHub: GitHub answered 502: /repos/oasis-tcs/virtio-spec/issues/249"]
    assert f2.urls == [f"{API}/249"]


@pytest.mark.parametrize("variant", ["comments-502", "last-request-of-the-hour"])
def test_comments_failure_keeps_previous(spec, view, variant):
    # Before: the issue was open with no comments. Now it is closed with a ballot comment,
    # but the comments cannot be read: nothing of the new answer is taken.
    empty = gh(249, issue=issue_json(249, comments=0), comments=b"[]")
    t, _ = trail_for(spec, empty)
    (r,), _ = run(t, p249(view))
    prev = r.fragment["process"]
    assert (prev["issue_state"], prev["ballot"], prev["comments_seen"]) == ("open", None, 0)
    closed = issue_json(249, state="closed", closed_by={"login": "paravmellanox"})
    if variant == "comments-502":
        issue_head, comments = {}, [(502, {}, b"bad gateway")]
    else:
        issue_head = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(NOW + 3600)}
        comments = [(200, {}, data("issue-249-comments.json"))]
    f = FakeUrlopen({f"{API}/249": [(200, issue_head, closed)],
                     f"{API}/249/comments?per_page=100": comments})
    t2, _ = trail_for(spec, f=f)
    (r2,), log = run(t2, p249(view, prev=prev))
    assert r2.fragment["process"] == prev
    assert r2.fragment["hint"] == r.fragment["hint"]
    if variant == "comments-502":
        assert f.urls == urls(249)
        assert log.lines == ["p: GitHub: GitHub answered 502: "
                             "/repos/oasis-tcs/virtio-spec/issues/249/comments"]
    else:
        assert f.urls == [f"{API}/249"]                  # the reader refuses the second
        assert log.lines == [f"GitHub rate limit: resets at {render.day_time(NOW + 3600)}"]


def _reworded(html: bytes) -> bytes:
    """Ballot 3929's page after OASIS changed its wording: no title or dates ptl can read."""
    for old, new in ((b"Resolve Issue #249:", b"Resolve issue 249 -"),
                     (b"Opening Date", b"Opens"), (b"Closing Date", b"Closes")):
        html = html.replace(old, new)
    return html


@pytest.mark.parametrize("answer", [(500, {}, b"server error"),
                                    (200, {}, _reworded(data("ballot-3929.html")))],
                         ids=["page-500", "page-reworded"])
def test_ballot_page_failure_keeps_previous_issue(spec, view, answer):
    # Before: #249 open, no comments. Now it is closed with no release label and has a
    # ballot comment, but the ballot's page cannot be read: the record stays the previous
    # one, and nothing says "closed without a ballot".
    empty = gh(249, issue=issue_json(249, comments=0), comments=b"[]")
    t, _ = trail_for(spec, empty)
    (r,), _ = run(t, p249(view))
    prev = r.fragment["process"]
    assert (prev["issue_state"], prev["ballot"], prev["comments_seen"]) == ("open", None, 0)
    closed = issue_json(249, state="closed", closed_by={"login": "paravmellanox"}, labels=[])
    t2, f2 = trail_for(spec, {**gh(249, issue=closed), BALLOT.format(3929): [answer]})
    (r2,), log = run(t2, p249(view, prev=prev))
    assert f2.urls == [*urls(249), BALLOT.format(3929)]
    assert r2.fragment["process"] == prev
    assert r2.fragment["hint"] == r.fragment["hint"]
    assert "without a ballot" not in json.dumps(r2.fragment)
    assert [line for line in log.lines if line.startswith("p: ballot 3929: ")]


def test_ballot_dates_unknown(spec, view):
    # The title still names #249 but the dates cannot be read: the ballot is known, its
    # dates are not, and no hint shows a made-up date.
    html = data("ballot-3929.html").replace(b"Opening Date", b"Opens").replace(
        b"Closing Date", b"Closes").replace(b"Ballot has closed.", b"")
    t, _ = trail_for(spec, {**gh(249), BALLOT.format(3929): [(200, {}, html)]})
    (r,), log = run(t, p249(view))
    p = r.fragment["process"]
    assert p["ballot"] == {"id": 3929, "opens": None, "closes": None, "closed": False}
    assert r.fragment["hint"] == "ballot open, dates unknown"
    assert "p: ballot 3929: cannot read its dates" in log.lines
    closed = issue_json(249, state="closed", closed_by={"login": "paravmellanox"}, labels=[])
    t2, _ = trail_for(spec, {**gh(249, issue=closed), BALLOT.format(3929): [(200, {}, html)]})
    (r2,), _ = run(t2, p249(view))
    assert r2.fragment["hint"] == ("issue #249 closed by paravmellanox after ballot 3929, "
                                   "with no release label: read the issue")


def test_not_asked_again_when_closed_and_applied(spec, view):
    t, _ = trail_for(spec, gh(246, ballots=[3922]))
    (r,), _ = run(t, patch(view, 246))
    t2, f2 = trail_for(spec)
    (r2,), _ = run(t2, patch(view, 246, prev=r.fragment["process"], commits=r.commits_found))
    assert f2.urls == []
    assert r2.fragment == r.fragment and r2.commits_found == []


def test_comments_only_when_count_changed(spec, view):
    t, f = trail_for(spec, gh(249, ballots=[3929]))
    (r,), _ = run(t, p249(view))
    assert f.urls == [*urls(249), BALLOT.format(3929)]
    prev = r.fragment["process"]
    t2, f2 = trail_for(spec, gh(249, ballots=[3929]))
    (r2,), _ = run(t2, p249(view, prev=prev))
    assert f2.urls == [f"{API}/249"] and r2.fragment["process"] == prev
    more = issue_json(249, comments=5)
    t3, f3 = trail_for(spec, gh(249, issue=more, ballots=[3929]))
    (r3,), _ = run(t3, p249(view, prev=prev))
    assert f3.urls == urls(249)
    assert r3.fragment["process"] == {**prev, "comments_seen": 5}


def test_token_only_to_github(spec, view):
    cfg = load_config(paths())
    cfg.projects["virtio-spec"] = {"repo": spec.url}
    cfg.github_token = "t0ken-xyz"
    f = FakeUrlopen(gh(246, ballots=[3922]))
    t = VirtioSpecTrail(paths(), cfg, urlopen=f, now=lambda: NOW)
    (r,), log = run(t, patch(view, 246))
    sent = dict(zip(f.urls, f.headers))
    assert sent[f"{API}/246"]["authorization"] == "Bearer t0ken-xyz"
    ballot = sent[BALLOT.format(3922)]
    assert "authorization" not in ballot and ballot["user-agent"] == f"patchtrail/{__version__}"
    assert "t0ken" not in json.dumps(r.fragment) + "".join(log.lines)


def test_token_with_newline_never_logged(spec, view):
    # A token with a line break, set without the config's check: http.client refuses the
    # header and says its value; the trail's log and record never do.
    cfg = load_config(paths())
    cfg.projects["virtio-spec"] = {"repo": spec.url}
    cfg.github_token = "ghp_SECRET\n"

    def strict(req, timeout=None):
        for _, v in req.header_items():
            if "\n" in v:
                raise ValueError(f"Invalid header value {v.encode()!r}")
        raise AssertionError("not reached")

    t = VirtioSpecTrail(paths(), cfg, urlopen=strict, now=lambda: NOW)
    (r,), log = run(t, p249(view))
    assert log.lines == ["p: GitHub: GitHub request failed: "
                         "/repos/oasis-tcs/virtio-spec/issues/249: ValueError"]
    assert "SECRET" not in json.dumps(r.fragment) + "".join(log.lines)


def test_factory_defaults_and_overrides():
    cfg = load_config(paths())
    t = get_project("virtio-spec").trail(paths(), cfg)
    assert isinstance(t, VirtioSpecTrail)
    assert (t.git.url, t.git.branch, t.git.tags, t.settle_days) == (
        "https://github.com/oasis-tcs/virtio-spec.git", "master", ("v*", "virtio-v*"), 7)
    cfg.projects["virtio-spec"] = {"repo": "file:///x", "branch": "main", "settle_days": 3}
    t = get_project("virtio-spec").trail(paths(), cfg)
    assert (t.git.url, t.git.branch, t.settle_days) == ("file:///x", "main", 3)


# --- through a fetch run ------------------------------------------------------------

class FakeSource(Source):
    def __init__(self, threads, entries):
        self.threads, self.entries = threads, entries

    def fetch(self, root_msgid):
        return self.threads[root_msgid]

    def discover(self, addresses, since):
        return list(self.entries)


class FixedTrail(Trail):
    def prepare(self, patches, progress):
        pass

    def evaluate(self, patch, progress):
        return TrailResult(fragment={"commits": [], "branches": {}, "failed": {},
                                     "hint": "a fixed hint"})


def _spec_thread():
    root = make_mail("addr1@example.org", subject=SUBJECT, to="virtio-comment@lists.linux.dev",
                     date="Thu, 16 Apr 2026 16:52:56 +0000", body="Add X.\n---\n")
    vote = make_mail("vote@example.org", subject=f"Re: {SUBJECT}", in_reply_to="addr1@example.org",
                     to="virtio-comment@lists.linux.dev", date="Fri, 08 May 2026 10:00:00 +0000",
                     body="Could please open a voting ballot for these changes?\n\n"
                          f"Fixes: {ISSUE.format(246)}\n")
    entry = Entry("addr1@example.org", SUBJECT, "me@example.org", "2026-04-16T16:52:56Z", False,
                  "https://lore.kernel.org/all/addr1@example.org/")
    return {"addr1@example.org": [root, vote]}, entry


def _setup(spec):
    p = paths()
    p.home.mkdir(parents=True, exist_ok=True)
    cfg = load_config(p)
    cfg.projects["virtio-spec"] = {"repo": spec.url}
    return p, cfg


def _snapshots(conn, pid):
    return conn.execute("SELECT count(*) FROM snapshots WHERE patch_id=?", (pid,)).fetchone()[0]


def test_end_to_end_and_reevaluate(spec, conn):
    p, cfg = _setup(spec)
    threads, entry = _spec_thread()
    f = FakeUrlopen(gh(246, ballots=[3922]))
    trail = VirtioSpecTrail(p, cfg, urlopen=f, now=lambda: NOW)
    run_fetch(p, cfg, "cli", source=FakeSource(threads, [entry]),
              trails={"virtio-spec": trail}, search=lambda *a, **k: [], now=lambda: NOW)
    row = store.list_patches(conn)[0]
    assert row["project"] == "virtio-spec"
    snap, _, state = snapshot.latest(conn, row["id"])
    assert state["stage"] == "applied"
    assert state["process"]["issue"] == 246 and state["process"]["ballot"] == B3922
    assert state["process"]["vote_requested"] and state["process"]["body_names_latest"]
    assert [c["sha"] for c in store.commits(conn, row["id"])] == [spec.sha]
    # No network (the hermetic fixture's urlopen raises): the stored record is reused.
    assert reevaluate(conn, p, cfg, row["id"]) is None
    assert snapshot.latest(conn, row["id"])[0] == snap


def test_other_projects_unchanged_by_full_run(spec, conn):
    p, cfg = _setup(spec)
    threads, entry = _spec_thread()
    threads["k@example.org"] = [make_mail("k@example.org", subject="[PATCH] io: fix a leak",
                                          to="linux-kernel@vger.kernel.org")]
    kernel = Entry("k@example.org", "[PATCH] io: fix a leak", "me@example.org",
                   "2026-11-11T16:27:05Z", False, "https://lore.kernel.org/all/k@example.org/")
    source = FakeSource(threads, [entry, kernel])
    f = FakeUrlopen(gh(246, ballots=[3922]))
    trails = {"kernel": FixedTrail(), "virtio-spec": VirtioSpecTrail(p, cfg, urlopen=f,
                                                                     now=lambda: NOW)}
    run_fetch(p, cfg, "schedule", source=source, trails=trails, search=lambda *a, **k: [],
              now=lambda: NOW)
    rows = {r["project"]: r["id"] for r in store.list_patches(conn)}
    assert set(rows) == {"kernel", "virtio-spec"}
    counts = {k: _snapshots(conn, pid) for k, pid in rows.items()}
    run_fetch(p, cfg, "schedule", source=source, trails=trails, search=lambda *a, **k: [],
              now=lambda: NOW + 3600)
    assert {k: _snapshots(conn, pid) for k, pid in rows.items()} == counts
    state = snapshot.latest(conn, rows["kernel"])[2]
    assert "process" not in state and state["hint"] == "a fixed hint"
    assert "process" in snapshot.latest(conn, rows["virtio-spec"])[2]


def test_add_then_full_fetch_marks_nothing_unread(spec, conn):
    # `ptl add` on a spec patch still in review: the lore-only run records the first
    # snapshot, read; the first full fetch adds a process record whose flagged fields are
    # all empty. Nothing is unread and nothing shows as a change.
    from patchtrail import actions

    p, cfg = _setup(spec)
    cfg.addresses = ["me@example.org"]
    when = email.utils.formatdate(NOW - 86400)
    threads = {"addr1@example.org": [make_mail(
        "addr1@example.org", frm="Me <me@example.org>", subject=SUBJECT,
        to="virtio-comment@lists.linux.dev", date=when, body="Add X.\n---\n")]}
    row, _ = actions.register(conn, name="p", msgid="addr1@example.org", now=NOW - 60)
    conn.commit()
    source = FakeSource(threads, [])
    run_fetch(p, cfg, "cli", source=source, trails={}, search=lambda *a, **k: [],
              now=lambda: NOW, patch_names=["p"], discover_new=False, lore_only=True)
    first = snapshot.latest(conn, row["id"])
    assert first is not None and "process" not in first[2]
    assert not snapshot.unread(conn, row["id"])
    f = FakeUrlopen({})
    trail = VirtioSpecTrail(p, cfg, urlopen=f, now=lambda: NOW)
    run_fetch(p, cfg, "schedule", source=source, trails={"virtio-spec": trail},
              search=lambda *a, **k: [], now=lambda: NOW + 60)
    state = snapshot.latest(conn, row["id"])[2]
    assert state["process"]["issue"] is None and state["process"]["turn"] is None
    assert f.urls == []
    assert not snapshot.unread(conn, row["id"])
    assert snapshot.since_read(conn, row["id"])[1] == []

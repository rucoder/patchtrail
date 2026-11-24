# SPDX-License-Identifier: Apache-2.0
from patchtrail import store
from patchtrail.mail import MailInfo, Standing
from patchtrail.projects import get_project
from patchtrail.snapshot import (Change, changes, compose_state, history, latest, mark_read, mark_unread,
                                 record, since_read, stage_of, unread, _dump, flag_view)


def st(**kw):
    base = dict(
        stage="submitted", closed=None, closed_note=None,
        standing={"kind": "waiting_reply", "who": "", "since": 0,
                  "text": "waiting for a reply since 2026-11-11"},
        trailers=[], mails=["a"], commits=[], branches={}, failed={}, hint=None,
        finished=False)
    base.update(kw)
    return base


def test_record_only_on_change(conn):
    pid = store.add_patch(conn, "p", now=1)
    assert record(conn, pid, st(stage="submitted"), now=10) is not None
    assert record(conn, pid, st(stage="submitted"), now=20) is None
    assert record(conn, pid, st(stage="accepted"), now=30) is not None


def test_detail_change_does_not_flag(conn):
    pid = store.add_patch(conn, "p", now=1)
    a = st(branches={"6.6": {"0659e44ce739": {"state": "applies_after_queue", "tag": None, "detail": ["after 2 queued"]}}})
    b = st(branches={"6.6": {"0659e44ce739": {"state": "applies_after_queue", "tag": None, "detail": ["after 3 queued"]}}})
    record(conn, pid, a, now=1); mark_read(conn, pid)
    record(conn, pid, b, now=2)
    assert not unread(conn, pid)
    assert [c.flags for c in history(conn, pid)[0][1]] == [False]


def test_read_unread_cycle(conn):
    pid = store.add_patch(conn, "p", now=1)
    record(conn, pid, st(stage="submitted"), now=1); mark_read(conn, pid)
    record(conn, pid, st(stage="accepted", mails=["a", "b"]), now=2)
    when, ch = since_read(conn, pid)
    assert unread(conn, pid) and when == 1
    assert [(c.field, c.old, c.new, c.flags) for c in ch] == [("stage", "submitted", "accepted", True),
                                                              ("mail", None, ["b"], True)]
    mark_read(conn, pid); assert not unread(conn, pid)
    mark_unread(conn, pid); assert unread(conn, pid)
    assert since_read(conn, pid)[0] == 1          # the old reference is back


def test_mark_unread_without_change_still_flags(conn):
    pid = store.add_patch(conn, "p", now=1)
    record(conn, pid, st(), now=1); mark_read(conn, pid)
    mark_unread(conn, pid)
    assert unread(conn, pid)


def test_stage_of_caps_and_least_advanced():
    k, g = get_project("kernel"), get_project("grub")
    s = Standing("applied", "Jens Axboe", 0, ())
    two = [{"stage": "released", "stable": False}, {"stage": "accepted", "stable": False}]
    assert stage_of(k, s, [], two, False) == "accepted"
    assert stage_of(k, s, [], [{"stage": "released", "stable": True}], False) == "backports"
    assert stage_of(g, s, [], [], True) == "accepted"          # grub stops at accepted


def test_first_snapshot_read_when_requested(conn):
    pid = store.add_patch(conn, "p", now=1)
    store.set_field(conn, pid, "read_on_first_snapshot", 1)
    record(conn, pid, st(), now=1)
    assert not unread(conn, pid)


def test_changes_first_snapshot_is_empty_and_latest():
    assert changes(None, st()) == []


def test_changes_commit_and_standing_and_failed():
    c = {"sha": "a" * 40, "stage": "accepted", "release": None, "where": "next"}
    a = st(commits=[c])
    b = st(commits=[dict(c, stage="released", release="v7.0", where="missing")],
           standing={"kind": "applied", "who": "J", "since": 5, "text": "APPLIED by J"},
           failed={"6.1": {"date": "d", "url": "u"}})
    got = [(x.field, x.old, x.new, x.flags) for x in changes(a, b)]
    assert got == [("standing", "waiting for a reply since 2026-11-11", "APPLIED by J", True),
                   ("commit:" + "a" * 12, "accepted ", "released v7.0 missing", True),
                   ("failed:6.1", None, "d", True)]


def test_standing_text_only_does_not_flag():
    s2 = {"kind": "waiting_reply", "who": "", "since": 0, "text": "waiting for a reply since 2026-11-12"}
    assert [c.flags for c in changes(st(), st(standing=s2))] == [False]


def test_latest(conn):
    pid = store.add_patch(conn, "p", now=1)
    assert latest(conn, pid) is None
    record(conn, pid, st(), now=7)
    i, at, state = latest(conn, pid)
    assert at == 7 and state == st()


def test_trailers_stay_when_the_patch_is_applied():               # final review M1
    from mails import make_mail

    from patchtrail.mail import parse_mail, standing
    from patchtrail.render import change_line
    me = frozenset({"me@example.org"})
    root = parse_mail(make_mail("r@x", date="Mon, 09 Nov 2026 10:00:00 +0000"))
    rb = parse_mail(make_mail("a@x", frm="Rev <rev@k.org>", subject="Re: [PATCH] fix io",
                              in_reply_to="r@x", date="Tue, 10 Nov 2026 10:00:00 +0000",
                              body="Reviewed-by: Rev <rev@k.org>\n"))
    ty = parse_mail(make_mail("t@x", frm="Maint <m@k.org>", subject="Re: [PATCH] fix io",
                              in_reply_to="r@x", date="Wed, 11 Nov 2026 10:00:00 +0000",
                              body="Applied, thanks!\n"))

    def state(mails):
        s = standing(mails, me)
        return compose_state(project=get_project("kernel"), standing=s, mails=mails, fragment={},
                             manual_applied=False, closed=None, closed_note=None)
    reviewed, applied = state([root, rb]), state([root, rb, ty])
    assert applied["standing"]["text"] == "APPLIED by Maint, 2026-11-11"
    assert applied["trailers"] == reviewed["trailers"] == ["Reviewed-by Rev"]
    assert [c.field for c in changes(reviewed, applied)] == ["stage", "standing", "mail"]
    assert all(not change_line(None, c).startswith("trailers") for c in changes(reviewed, applied)
               if c.field != "mail")


def _mi(msgid):
    return MailInfo(msgid, None, 0, "A", "a@x", "s", False, (), False, (), None, ())


_GOLD_FRAGMENT = {
    "commits": [{"sha": "0659e44ce739" + "0" * 28, "subject": "io_uring: fix", "where": "upstream",
                 "stage": "released", "release": "v7.3", "cc": None, "fixes": [], "stable": True}],
    "branches": {"6.6": {"0659e44ce739": {"state": "queued", "tag": None, "detail": ["queued"],
                                          "prereqs": []}}},
    "failed": {}, "hint": "a hint"}
_GOLD_KERNEL = (
    '{"branches": {"6.6": {"0659e44ce739": {"detail": ["queued"], "prereqs": [], "state": '
    '"queued", "tag": null}}}, "closed": null, "closed_note": null, "commits": [{"cc": null, '
    '"fixes": [], "release": "v7.3", "sha": "0659e44ce7390000000000000000000000000000", '
    '"stable": true, "stage": "released", "subject": "io_uring: fix", "where": "upstream"}], '
    '"failed": {}, "finished": false, "hint": "a hint", "mails": ["a", "b"], "stage": '
    '"backports", "standing": {"kind": "applied", "since": 1000, "text": "APPLIED by Jens '
    'Axboe, 1970-01-01", "who": "Jens Axboe"}, "trailers": ["Reviewed-by: X"]}')
_GOLD_QEMU = (
    '{"branches": {}, "closed": null, "closed_note": null, "commits": [], "failed": {}, '
    '"finished": true, "hint": null, "mails": ["a", "b"], "stage": "accepted", "standing": '
    '{"kind": "applied", "since": 1000, "text": "APPLIED by Jens Axboe, 1970-01-01", "who": '
    '"Jens Axboe"}, "trailers": ["Reviewed-by: X"]}')


def test_classic_state_golden():
    s = Standing("applied", "Jens Axboe", 1000, ("Reviewed-by: X",))
    empty = {"commits": [], "branches": {}, "failed": {}, "hint": None}
    for name, frag, gold in (("kernel", _GOLD_FRAGMENT, _GOLD_KERNEL), ("qemu", empty, _GOLD_QEMU)):
        state = compose_state(project=get_project(name), standing=s,
                              mails=[_mi("b"), _mi("a")], fragment=frag, manual_applied=False,
                              closed=None, closed_note=None)
        assert _dump(state) == gold


def test_state_without_process_serializes_as_before():
    state = compose_state(project=get_project("kernel"), standing=Standing("waiting_reply", "", 5),
                          mails=[_mi("a")], fragment={"commits": [], "branches": {}, "failed": {},
                                                      "hint": None},
                          manual_applied=False, closed=None, closed_note=None)
    assert set(state) == {"stage", "closed", "closed_note", "standing", "trailers", "mails",
                          "commits", "branches", "failed", "hint", "finished"}
    frag = {"commits": [], "branches": {}, "failed": {}, "hint": None, "process": {}}
    again = compose_state(project=get_project("kernel"), standing=Standing("waiting_reply", "", 5),
                          mails=[_mi("a")], fragment=frag, manual_applied=False, closed=None,
                          closed_note=None)
    assert _dump(again) == _dump(state)


def _proc(**kw):
    base = {"issue": None, "issue_state": None, "label": None, "body_names_latest": None,
            "vote_requested": False, "ballot": None, "draft_tag": None, "turn": None,
            "texts": {"reply_text": "a"}, "warning": None, "comments_seen": 0}
    base.update(kw)
    return base


def test_process_flagged_keys(conn):
    old = st(process=_proc(issue=1))
    quiet = st(process=_proc(issue=1, texts={"reply_text": "b"}, warning="w", comments_seen=3))
    assert changes(old, quiet) == []
    assert flag_view(old) == flag_view(quiet)
    pid = store.add_patch(conn, "p", now=1)
    record(conn, pid, old, now=1); mark_read(conn, pid)
    record(conn, pid, quiet, now=2)
    assert not unread(conn, pid)                  # texts, warning, comments_seen: no flag
    assert changes(old, st(process=_proc(issue=2))) == [Change("process:issue", 1, 2, True)]
    assert flag_view(old) != flag_view(st(process=_proc(issue=2)))
    record(conn, pid, st(process=_proc(issue=2)), now=3)
    assert unread(conn, pid)


def test_empty_process_compares_equal_to_none(conn):
    # §8.7: a state without process compares equal to one whose flagged fields are empty,
    # and vote_requested None reads as False.
    assert flag_view(st()) == flag_view(st(process=_proc())) == flag_view(st(process={}))
    assert flag_view(st(process=_proc(vote_requested=None))) == flag_view(st(process=_proc()))
    assert changes(st(), st(process=_proc(vote_requested=None))) == []
    assert flag_view(st()) != flag_view(st(process=_proc(vote_requested=True)))
    assert flag_view(st()) != flag_view(st(process=_proc(turn="you")))
    # `ptl add`: the lore-only run records the first snapshot, read; the first full fetch
    # adds a process record with nothing in it.
    pid = store.add_patch(conn, "p", now=1)
    store.set_field(conn, pid, "read_on_first_snapshot", 1)
    record(conn, pid, st(), now=1)
    assert not unread(conn, pid)
    assert record(conn, pid, st(process=_proc(vote_requested=None)), now=2) is not None
    assert not unread(conn, pid)
    assert since_read(conn, pid)[1] == []


def test_old_state_without_process():
    assert changes(st(), st()) == []
    new = st(process=_proc(issue=4))
    assert changes(st(), new) == [Change("process:issue", None, 4, True)]


def test_pick_stage_in_compose_state():
    from patchtrail.projects import Project
    proj = Project("x", ("a", "b"), None, pick_stage=lambda i: "b" if i.fragment.get("go") else "a")
    kw = dict(project=proj, standing=Standing("waiting_reply", "", 5), mails=[_mi("a")],
              manual_applied=False, closed=None, closed_note=None)
    base = {"commits": [], "branches": {}, "failed": {}, "hint": None}
    assert compose_state(fragment={**base, "go": 1, "process": {"issue": 3}}, **kw)["process"] \
        == {"issue": 3}
    assert compose_state(fragment=base, **kw)["stage"] == "a"

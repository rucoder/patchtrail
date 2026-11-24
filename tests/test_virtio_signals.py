# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from mails import make_mail
from patchtrail.mail import parse_mail
from patchtrail.projects.virtio_spec.signals import (
    BALLOT_URL, ISSUE_FIXES, body_revision, issue_number, lore_msgids, maturity,
    parse_ballot, parse_eastern, released_and_draft, vote_requested, newest_revision_msgids)

DATA = Path(__file__).parent / "data" / "virtio"
ME = "me@example.org"
MINE = frozenset({ME, "me2@example.org"})
URL = "https://github.com/oasis-tcs/virtio-spec/issues/{}"


def mail(msgid, body="", frm=f"Me <{ME}>", subject="[PATCH] x", date="Wed, 11 Nov 2026 16:27:05 +0000",
         **kw):
    return parse_mail(make_mail(msgid, frm=frm, subject=subject, body=body, date=date, **kw))


def test_fixes_urls_parsed():
    m = mail("a@x", body=f"msg\n\nFixes: {URL.format(246)}\nFixes: abcdef123456 (\"x\")\n"
                         f"> Fixes: {URL.format(1)}\n")
    assert m.fixes_urls == (URL.format(246),)
    assert mail("b@x", subject="Re: x", body=f"fixes:  {URL.format(5)}  \n").fixes_urls \
        == (URL.format(5),)


def test_issue_from_reply(view):
    r = mail("r@x", subject="Re: [PATCH] x", body=f"Fixes: {URL.format(246)}\n",
             in_reply_to="p@x")
    assert issue_number(view(mails=[r]), MINE) == (246, "mail")


def test_issue_from_commit_message(view):
    p = mail("p@x", subject="[PATCH v6] x", body=f"commit msg\n\nFixes: {URL.format(248)}\n---\n")
    assert issue_number(view(mails=[p]), MINE) == (248, "mail")


def test_issue_from_link(view):
    v = view(links=((URL.format(7) + "/", 5), ("https://example.org/issues/9", 9)))
    assert issue_number(v, MINE) == (7, "link")
    assert issue_number(view(), MINE) is None


def test_issue_newest_wins(view):
    m = mail("p@x", body=f"Fixes: {URL.format(1)}\n")          # Nov 11 2026 = 1794414425
    older_link = view(mails=[m], links=((URL.format(2), m.date - 1),))
    assert issue_number(older_link, MINE) == (1, "mail")
    newer_link = view(mails=[m], links=((URL.format(2), m.date + 1),))
    assert issue_number(newer_link, MINE) == (2, "link")
    tie = view(mails=[m], links=((URL.format(2), m.date),))
    assert issue_number(tie, MINE) == (1, "mail")


def test_other_sender_ignored(view):
    third = mail("t@x", frm="Other <o@example.org>", body=f"Fixes: {URL.format(9)}\n")
    assert issue_number(view(mails=[third]), MINE) is None
    second = mail("s@x", frm="Me2 <me2@example.org>", body=f"Fixes: {URL.format(9)}\n")
    assert issue_number(view(mails=[second], relation="mine"), MINE) == (9, "mail")
    assert issue_number(view(mails=[second], relation="following"), MINE) is None
    assert vote_requested(view(mails=[second], relation="mine"), MINE, 9)
    assert not vote_requested(view(mails=[second], relation="following"), MINE, 9)
    assert not vote_requested(view(mails=[third]), MINE, 9)
    assert not vote_requested(view(mails=[second]), MINE, None)


def test_issue_patterns():
    assert ISSUE_FIXES.match(URL.format(3))
    assert not ISSUE_FIXES.match(URL.format(3) + "/")
    assert not ISSUE_FIXES.match("http://github.com/oasis-tcs/virtio-spec/issues/3")


def test_lore_msgids_forms():
    text = ("see https://lore.kernel.org/all/a1@x.org/ and "
            "(https://lore.kernel.org/virtio-comment/b2%40x.org/T/#m1), "
            "https://lore.kernel.org/r/c3@x.org\nhttps://lore.kernel.org/d4@x.org/raw "
            "https://lore.kernel.org/virtio-dev/e5@x.org>")
    assert lore_msgids(text) == ["a1@x.org", "b2@x.org", "c3@x.org", "d4@x.org", "e5@x.org"]
    assert lore_msgids("https://lore.kernel.org/virtio-comment/") == []


def thread(view):
    v1 = mail("v1@x", subject="[PATCH 0/1] x")
    v1b = mail("v1b@x", subject="[PATCH 1/1] x", in_reply_to="v1@x")
    v2 = mail("v2@x", subject="[PATCH v2] x")
    v2r = mail("v2r@x", subject="Re: [PATCH v2] x", in_reply_to="v2@x")
    v2o = mail("v2o@x", frm="O <o@example.org>", subject="[PATCH v2] y", in_reply_to="v2@x")
    return view(mails=[v1, v1b, v2, v2r, v2o], newest_root="v2@x",
                revision_of={"v1@x": 1, "v1b@x": 1, "v2@x": 2, "v2r@x": 2, "v2o@x": 2})


def test_newest_revision_msgids(view):
    assert newest_revision_msgids(thread(view), MINE) == {"v2@x"}
    v = thread(view)
    extra = mail("v2c@x", subject="[PATCH v2 1/2] x", in_reply_to="v2@x")
    v.mails.append(extra)
    v.revision_of["v2c@x"] = 2
    assert newest_revision_msgids(v, MINE) == {"v2@x", "v2c@x"}


def test_body_revision(view):
    v = thread(view)
    assert body_revision(["v2@x"], v, MINE) == (True, 2)
    assert body_revision(["v1@x"], v, MINE) == (False, 1)
    assert body_revision(["v1@x", "v2@x"], v, MINE) == (True, 2)
    assert body_revision([], v, MINE) == (False, None)
    assert body_revision(["zz@x"], v, MINE) == (False, None)


def test_release_order():
    assert released_and_draft(["v1.5-csd01", "v1.5-cs01"]) == ("v1.5-cs01", "v1.5-csd01")
    assert released_and_draft(["v1.5-cs02", "v1.4-cs01", "junk"]) == ("v1.4-cs01", None)
    assert released_and_draft([]) == (None, None)
    assert maturity("v1.4-cs01") > maturity("v1.4-csd01")
    assert maturity("virtio-v1.1-csd01") == (1, 1, 1, 1)
    assert maturity("v1.0-csprd05") == (1, 0, 2, 5)
    assert maturity("liburing-2.5") is None


def test_parse_ballot_3922():
    got = parse_ballot((DATA / "ballot-3922.html").read_text())
    assert got == {"issue": 246, "opens": 1778574600, "closes": 1779179400, "closed": True}


def test_other_ballots_parse():
    assert parse_ballot((DATA / "ballot-3926.html").read_text())["issue"] == 239
    assert parse_ballot((DATA / "ballot-3929.html").read_text())["issue"] == 249
    assert parse_ballot("<html><body>nothing</body></html>") is None


def test_parse_eastern_standard():
    assert parse_eastern("Tue, Dec 1 2026 4:30 am Eastern Standard Time") == 1796117400
    assert parse_eastern("Tue, May 12 2026 4:30 am Eastern Daylight Time") == 1778574600
    assert parse_eastern("soon") is None


def test_ballot_url_pattern():
    ok = "https://groups.oasis-open.org/higherlogic/ws/public/ballot?id=3922"
    assert BALLOT_URL.match(ok)
    for bad in (ok.replace("https", "http"), ok.replace("groups.", "evil."), ok + "&x=2",
                ok + "/", ok[:-4]):
        assert not BALLOT_URL.match(bad), bad

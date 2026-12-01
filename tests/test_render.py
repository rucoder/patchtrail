# SPDX-License-Identifier: Apache-2.0
import pytest
from conftest import epoch

from patchtrail import render, snapshot


def line(conn, field, old, new, state=None):
    return render.change_line(conn, snapshot.Change("process:" + field, old, new, True),
                              state={"process": state or {}})


@pytest.mark.parametrize("field,old,new,state,want", [
    ("issue", None, 7, None, "issue #7"),
    ("issue", 7, 9, None, "issue #7 → #9"),
    ("issue_state", "open", "closed", {"closed_by": "mst", "label": "virtio-v1.4-cs01"},
     "issue closed by mst"),
    ("issue_state", "open", "closed", {"closed_by": "mst", "ballot": {"id": 4}},
     "issue closed by mst"),
    ("issue_state", "open", "closed", {"closed_by": "mst"}, "issue closed without a ballot by mst"),
    ("issue_state", "closed", "open", None, "issue reopened"),
    ("label", None, "virtio-v1.4-cs01", None, "label virtio-v1.4-cs01"),
    ("ballot", None, {"id": 4, "opens": epoch("2026-11-01"), "closes": epoch("2026-11-08"),
                      "closed": False}, None, "ballot 4 created: 2026-11-01 to 2026-11-08"),
    ("ballot", None, {"id": 4, "opens": None, "closes": None, "closed": False}, None,
     "ballot 4 created: dates unknown"),
    ("ballot", {"id": 4, "closed": False}, {"id": 4, "closed": True}, None, "ballot closed"),
    ("vote_requested", False, True, None, "vote requested (Fixes: reply sent)"),
    ("body_names_latest", False, True, None, "issue description links the latest revision"),
    ("body_names_latest", True, False, None,
     "issue description doesn't link the latest revision"),
    ("draft_tag", None, "v1.5-csd01", None, "in draft v1.5-csd01"),
    ("turn", None, "you", None, "turn: you"),
    ("turn", "you", "tc", None, "turn: TC"),
    ("turn", "tc", "editor", None, "turn: editor"),
    ("turn", "editor", None, None, "turn: nobody"),
])
def test_process_change_lines(conn, field, old, new, state, want):
    assert line(conn, field, old, new, state) == want


def spec_state(**kw):
    p = {"issue": 7, "issue_state": "open", "vote_requested": False, "ballot": None,
         "label": None, "warning": None, "texts": None}
    p.update(kw)
    return {"process": p, "hint": None}


def test_spec_lines_first_line():
    assert render.spec_lines({"process": {"issue": None, "vote_requested": False,
                                          "ballot": None, "label": None, "warning": None,
                                          "texts": None}, "hint": None}, texts=False) \
        == ["    no issue yet · no Fixes: reply yet"]
    st = spec_state(vote_requested=True, label="virtio-v1.4-cs01", issue_state="closed",
                    ballot={"id": 4, "opens": 1, "closes": epoch("2026-11-08") + 3600,
                            "closed": False})
    st["hint"] = "wait"
    assert render.spec_lines(st, texts=False) == [
        "    issue #7 (closed) · Fixes: reply sent · ballot 4 open until 2026-11-08 01:00"
        " · label virtio-v1.4-cs01", "    wait"]
    st = spec_state(ballot={"id": 4, "opens": 1, "closes": epoch("2026-11-08"), "closed": True},
                    warning="careful")
    assert render.spec_lines(st, texts=False)[0].endswith("ballot 4 closed 2026-11-08")
    assert render.spec_lines(st, texts=False)[1] == "    careful"


def test_spec_lines_texts():
    st = spec_state(texts={"issue_title": "T", "issue_body": "b1\nb2", "issue_form_url": "http://f",
                           "reply_to": "a@x", "reply_text": "Fixes: x\ny"})
    out = render.spec_lines(st, texts=True)
    assert out[1:] == ["    process suggestion (nothing has been sent):",
                       "    step 1: open an issue on GitHub with this title and text,"
                       " or use the form link:",
                       "      T", "      b1", "      b2", "    form: http://f",
                       "    step 2: once the issue exists, reply to your patch <a@x> with:",
                       "      Fixes: x", "      y"]
    assert len(render.spec_lines(st, texts=False)) == 1


def test_spec_lines_texts_reply_only_with_placeholder():
    st = spec_state(texts={"issue_title": None, "issue_body": None, "issue_form_url": None,
                           "reply_to": "a@x",
                           "reply_text": "Could please open a voting ballot for these changes?\n\n"
                                         "Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN"})
    out = render.spec_lines(st, texts=True)
    assert out[1:] == ["    process suggestion (nothing has been sent):",
                       "    next: reply to your patch <a@x> with:",
                       "      Could please open a voting ballot for these changes?", "      ",
                       "      Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN",
                       "      (NNN: the issue's number)"]


def test_spec_lines_ballot_dates_unknown():
    unknown = {"id": 4, "opens": None, "closes": None, "closed": False}
    assert render.spec_lines(spec_state(ballot=unknown), texts=False)[0].endswith(
        "ballot 4 open, dates unknown")
    assert render.spec_lines(spec_state(ballot={**unknown, "closed": True}),
                             texts=False)[0].endswith("ballot 4 closed, dates unknown")

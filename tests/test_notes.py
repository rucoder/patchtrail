# SPDX-License-Identifier: Apache-2.0
import re

import pytest

from patchtrail.cli import CliError, main
from patchtrail.config import paths
from patchtrail.projects import get_project, registered
from patchtrail.projects import notes


def test_user_note_wins():
    p = paths()
    (p.home / "process").mkdir(parents=True)
    (p.home / "process" / "kernel.md").write_text("# mine\n\n## Submitted\n")
    assert notes.note_for("kernel", p) == ("# mine\n\n## Submitted\n", "user")
    assert notes.note_for("qemu", p)[1] == "shipped"


def test_fallbacks():
    p = paths()
    shipped = lambda n: notes.note_for(n, p)[0]       # noqa: E731
    assert shipped("qemu") == shipped("foo-devel") == shipped("grub")
    assert shipped("liburing") == shipped("erofs-utils")
    assert shipped("liburing") != shipped("qemu")
    assert "## Backports" in shipped("kernel")
    assert "## Ballot" in shipped("virtio-spec")
    assert all(notes.note_for(n, p)[1] == "shipped"
               for n in ("kernel", "qemu", "liburing", "virtio-spec", "foo-devel"))


def test_no_note_for_an_unsafe_name():
    assert notes.note_for("../etc/passwd", paths()) is None
    assert notes.note_for("", paths()) is None


def test_sections():
    assert notes.sections("intro\n\n## A\ntext\n```\n## not\n```\n### sub\n## B b\n") == ["A", "B b"]


@pytest.mark.parametrize("name", [*registered(), "foo-devel"])
def test_sections_cover_stages(name):
    text, _ = notes.note_for(name, paths())
    have = notes.sections(text)
    project = get_project(name)
    assert all(project.title(s) in have for s in project.stages), (name, have)
    assert not text.startswith("##")                    # an introduction comes first


@pytest.mark.parametrize("name", ["kernel", "qemu", "liburing", "virtio-spec"])
def test_notes_have_no_html(name):
    text, _ = notes.note_for(name, paths())
    outside = re.sub(r"```.*?```", "", text, flags=re.S)
    assert not re.search(r"<[A-Za-z/!]", outside)


def test_virtio_note_content():
    text, _ = notes.note_for("virtio-spec", paths())
    for s in ("https://github.com/oasis-tcs/virtio-spec/blob/master/README.md",
              "https://github.com/oasis-tcs/virtio-spec/blob/master/CONTRIBUTING.md",
              "Could please open a voting ballot for these changes?",
              "Fixes: https://github.com/oasis-tcs/virtio-spec/issues/NNN",
              "Fix: <lore link of the latest revision>", "wd < csd < csprd < cs"):
        assert s in text


def test_cli_process_list_and_show(populated, capsys):
    assert main(["process"]) == 0
    out = capsys.readouterr().out
    assert f"{'virtio-spec':<14} shipped" in out and f"{'kernel':<14} shipped" in out
    assert main(["process", "virtio-spec"]) == 0
    assert capsys.readouterr().out == notes.note_for("virtio-spec", paths())[0]
    assert main(["process", "iowq-cpuset"]) == 0
    assert capsys.readouterr().out == notes.note_for("kernel", paths())[0]
    assert main(["process", "nonesuch"]) == 1
    assert "ptl: no project or patch named nonesuch" in capsys.readouterr().err

# SPDX-License-Identifier: Apache-2.0
"""A small virtio-spec repository for the spec trail's tests, bare and served over file://.

master, oldest first; every commit authored by Contributor and committed by Editor:
  init                     virtio-v1.1-csd01
  draft 1.3                v1.3-wd02
  draft 1.4                v1.4-csd01
  release 1.4              v1.4-cs01
  virtio-gpu: add X        Fixes: .../issues/246            (sha)
  virtio-net: clarify Y    Fixes: .../issues/2460           (decoy)
  one commit per `later` tag, each tagged with it (e.g. v1.5-csd01, v1.5-cs01)
"""

from dataclasses import dataclass
from pathlib import Path

from gitfix import _Builder

CONTRIBUTOR = ("Contributor", "c@example.org")
EDITOR = ("Editor", "e@example.org")
FIXES = "Fixes: https://github.com/oasis-tcs/virtio-spec/issues/{}"


@dataclass
class SpecFixture:
    url: str
    sha: str        # virtio-gpu: add X, for issue 246
    decoy: str      # virtio-net: clarify Y, for issue 2460


def make_spec_fixture(tmp: Path, later: tuple[str, ...] = ()) -> SpecFixture:
    tmp.mkdir(parents=True, exist_ok=True)
    b = _Builder(tmp)
    work = b.init(tmp / "spec-work")

    def commit(msg: str, date: str, tag: str | None = None) -> str:
        with (work / "content.tex").open("a") as f:
            f.write(msg.splitlines()[0] + "\n")
        b.git(work, "add", "content.tex")
        stamp = {"GIT_AUTHOR_NAME": CONTRIBUTOR[0], "GIT_AUTHOR_EMAIL": CONTRIBUTOR[1],
                 "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_NAME": EDITOR[0],
                 "GIT_COMMITTER_EMAIL": EDITOR[1], "GIT_COMMITTER_DATE": date}
        b.git(work, "commit", "-q", "-m", msg, env=stamp)
        if tag:
            b.git(work, "tag", tag)
        return b.git(work, "rev-parse", "HEAD")

    commit("init", "2025-01-10T12:00:00Z", "virtio-v1.1-csd01")
    commit("draft 1.3", "2025-06-01T12:00:00Z", "v1.3-wd02")
    commit("draft 1.4", "2025-09-01T12:00:00Z", "v1.4-csd01")
    commit("release 1.4", "2026-06-01T08:00:00Z", "v1.4-cs01")
    sha = commit("virtio-gpu: add X\n\nAdd X to the GPU device.\n\n"
                 f"{FIXES.format(246)}\nSigned-off-by: Contributor <c@example.org>",
                 "2026-06-01T12:00:00Z")
    decoy = commit("virtio-net: clarify Y\n\nSay what Y means.\n\n"
                   f"{FIXES.format(2460)}\nSigned-off-by: Contributor <c@example.org>",
                   "2026-06-02T12:00:00Z")
    for i, tag in enumerate(later):
        commit(f"later {tag}", f"2026-{9 + i:02d}-01T12:00:00Z", tag)
    bare = tmp / "virtio-spec.git"
    b.git(tmp, "clone", "-q", "--bare", str(work), str(bare))
    return SpecFixture(url=bare.as_uri(), sha=sha, decoy=decoy)

# SPDX-License-Identifier: Apache-2.0
import pytest

from patchtrail.projects import STAGES, detect_project, get_project, registered


@pytest.mark.parametrize("lists,subject,want", [
    (("qemu-devel@nongnu.org",), "[PATCH v2] vfio/igd: x", "qemu"),
    (("grub-devel@gnu.org",), "[PATCH] tpm: x", "grub"),
    (("linux-erofs@lists.ozlabs.org",), "[PATCH v2] erofs-utils: lib: x", "erofs-utils"),
    (("linux-erofs@lists.ozlabs.org",), "[PATCH] erofs: fix y", "kernel"),
    (("io-uring@vger.kernel.org",), "[PATCH liburing] test/iowq-cpuset: x", "liburing"),
    (("io-uring@vger.kernel.org", "linux-kernel@vger.kernel.org"), "[PATCH] io_uring/io-wq: x", "kernel"),
    (("netdev@vger.kernel.org", "linux-arm-kernel@lists.infradead.org"), "[PATCH] net: x", "kernel"),
    (("someone@example.org",), "[PATCH] x", "unknown"),
    (("virtio-comment@lists.linux.dev",), "[PATCH] x", "virtio-spec"),
    (("virtio-dev@lists.linux.dev",), "[PATCH] x", "virtio-spec"),
    (("virtualization@lists.linux.dev", "virtio-dev@lists.linux.dev"), "[PATCH] x", "kernel"),
    (("virtio-comment@lists.linux.dev", "virtualization@lists.linux.dev"), "[PATCH] x",
     "virtio-spec"),
    (("linux-cxl@lists.linux.dev",), "[PATCH] x", "kernel"),
    # §8.1: a kernel virtio driver patch copied to dri-devel and virtio-dev stays kernel.
    (("dri-devel@lists.freedesktop.org", "virtio-dev@lists.linux.dev"), "[PATCH] drm/virtio: x",
     "kernel"),
    (("virtio-dev@lists.linux.dev", "DRI-devel@lists.freedesktop.org"), "[PATCH] x", "kernel"),
    # The general kernel rule is unchanged: freedesktop lists alone are no kernel list.
    (("dri-devel@lists.freedesktop.org",), "[PATCH] drm: x", "dri-devel"),
    (("virtio-comment@lists.linux.dev", "dri-devel@lists.freedesktop.org"), "[PATCH] x",
     "virtio-spec"),
])
def test_detect(lists, subject, want):
    assert detect_project(lists, subject) == want


def test_detect_fallback_local_part():
    assert detect_project(("foo-devel@example.org",), "[PATCH] x") == "foo-devel"
    assert detect_project(("dev@lists.example.org",), "[PATCH] x") == "dev"


def test_stages():
    assert get_project("kernel").stages == STAGES
    assert get_project("grub").stages == ("submitted", "reviewed", "accepted")
    assert get_project("liburing").stages[-1] == "released"
    assert get_project("whatever").trail is None
    assert get_project("unknown").stages == STAGES[:3]
    assert get_project("kernel").trail is not None
    assert get_project("erofs-utils").trail is not None


def test_titles():
    from patchtrail.projects import Project
    assert get_project("kernel").title("released") == "Released"
    assert Project("x", ("a_b",), None).title("a_b") == "A b"
    assert Project("x", ("a_b",), None, titles={"a_b": "Ab!"}).title("a_b") == "Ab!"


def test_pick_stage_hook():
    from patchtrail.mail import Standing
    from patchtrail.projects import Project
    from patchtrail.snapshot import stage_of
    s = Standing("waiting_reply", "", 0)
    p = Project("x", ("a", "b"), None, pick_stage=lambda i: "b")
    assert stage_of(p, s, [], [], False) == "b"
    p = Project("x", ("a", "b"), None, pick_stage=lambda i: "zzz")
    assert stage_of(p, s, [], [], False) == "a"


def test_spec_project():
    p = get_project("virtio-spec")
    assert p.stages == ("submitted", "reviewed", "vote_requested", "ballot", "merged", "applied",
                        "released")
    assert [p.title(s) for s in p.stages] == ["Submitted", "Reviewed", "Vote requested", "Ballot",
                                              "Merged", "Applied", "Released"]
    assert "virtio-spec" in registered()

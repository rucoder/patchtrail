# SPDX-License-Identifier: Apache-2.0
"""The virtio-spec project: a spec patch followed through its GitHub issue, the TC ballot
and the spec repository."""

SPEC_STAGES = ("submitted", "reviewed", "vote_requested", "ballot", "merged", "applied",
               "released")
SPEC_TITLES = {"submitted": "Submitted", "reviewed": "Reviewed",
               "vote_requested": "Vote requested", "ballot": "Ballot", "merged": "Merged",
               "applied": "Applied", "released": "Released"}

from patchtrail.config import Config, Paths  # noqa: E402
from patchtrail.projects.base import Project, Trail  # noqa: E402
from patchtrail.projects.virtio_spec.process import pick_stage, step_notes  # noqa: E402


def _trail(paths: Paths, cfg: Config) -> Trail:
    from patchtrail.projects.virtio_spec.trail import VirtioSpecTrail
    return VirtioSpecTrail(paths, cfg)


PROJECT = Project("virtio-spec", SPEC_STAGES, _trail, titles=SPEC_TITLES, pick_stage=pick_stage,
                  step_notes=step_notes)

# SPDX-License-Identifier: Apache-2.0
"""The virtio-spec project: a spec patch followed through its GitHub issue, the TC ballot
and the spec repository."""

SPEC_STAGES = ("submitted", "reviewed", "vote_requested", "ballot", "merged", "applied",
               "released")
SPEC_TITLES = {"submitted": "Submitted", "reviewed": "Reviewed",
               "vote_requested": "Vote requested", "ballot": "Ballot", "merged": "Merged",
               "applied": "Applied", "released": "Released"}

from patchtrail.projects.base import Project  # noqa: E402
from patchtrail.projects.virtio_spec.process import pick_stage, step_notes  # noqa: E402

# Task 5 sets the trail.
PROJECT = Project("virtio-spec", SPEC_STAGES, None, titles=SPEC_TITLES, pick_stage=pick_stage,
                  step_notes=step_notes)

# SPDX-License-Identifier: Apache-2.0
"""Stages, the data a trail reads and returns, and the Project descriptor."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from patchtrail.config import Config, Paths
from patchtrail.mail import MailInfo, Standing

STAGES = ("submitted", "reviewed", "accepted", "applied", "released", "backports")
MAIL_ONLY = STAGES[:3]
GIT = STAGES[:5]
TITLES = {"submitted": "Submitted", "reviewed": "Reviewed", "accepted": "Accepted",
          "applied": "Applied", "released": "Released", "backports": "Backports"}


@dataclass
class PatchView:
    id: str
    name: str
    relation: str
    project: str
    mails: list[MailInfo]
    posted_at: int
    subject: str
    author: str
    commits: list[dict]
    force_stable: bool
    skips: frozenset[str]
    manual_applied: bool
    backports: dict[str, list[str]]
    tree: tuple[str, str] | None = None
    tree_source: str | None = None
    prev_state: dict | None = None
    files: tuple[str, ...] = ()       # paths of the `+++ b/` lines of the patch mails
    links: tuple[tuple[str, int], ...] = ()    # (url, added_at), in insertion order
    revision_of: dict[str, int] = field(default_factory=dict)  # msgid -> series version
    newest_root: str | None = None    # root msgid of the newest series revision
    newest_root_body: str = ""        # its text body ("" if not stored)


@dataclass
class TrailResult:
    commits_found: list[tuple[str, str, str]] = field(default_factory=list)
    tree: tuple[str, str] | None = None
    fragment: dict = field(default_factory=dict)
    replaced: dict[str, str] = field(default_factory=dict)   # old full sha -> rebased commit


class Progress(Protocol):
    def phase(self, name: str, steps: int | None = None) -> None: ...
    def step(self, label: str) -> None: ...
    def log(self, line: str) -> None: ...


class Trail(ABC):
    @abstractmethod
    def prepare(self, patches: list[PatchView], progress: Progress) -> None:
        """Fetch repos once per run."""

    @abstractmethod
    def evaluate(self, patch: PatchView, progress: Progress) -> TrailResult:
        """Follow one patch past the mailing list."""


@dataclass(frozen=True)
class StageInput:
    """What a project's pick_stage reads to place a patch."""
    standing: Standing
    trailers: list[str]
    commits: list[dict]
    manual_applied: bool
    fragment: dict


@dataclass(frozen=True)
class Project:
    name: str
    stages: tuple[str, ...]
    trail: Callable[[Paths, Config], Trail] | None
    titles: dict[str, str] | None = None
    pick_stage: Callable[[StageInput], str] | None = None
    step_notes: Callable[[dict], dict[str, str | None]] | None = None

    def title(self, stage_id: str) -> str:
        return ((self.titles or {}).get(stage_id) or TITLES.get(stage_id)
                or stage_id.replace("_", " ").capitalize())

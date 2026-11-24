# SPDX-License-Identifier: Apache-2.0
"""Process notes: a Markdown file per project that says how the project's process goes."""
import re
from importlib import resources

from patchtrail.config import Paths
from patchtrail.projects import DEFAULT_GIT, get_project

_SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _shipped(name: str) -> str | None:
    f = resources.files("patchtrail") / "data" / "process" / f"{name}.md"
    return f.read_text(encoding="utf-8") if f.is_file() else None


def note_for(project: str, paths: Paths) -> tuple[str, str] | None:
    """(text, "user" | "shipped"): the user's file, the project's own, or a generic one."""
    if not _SAFE.fullmatch(project):
        return None
    mine = paths.home / "process" / f"{project}.md"
    if mine.is_file():
        return mine.read_text(encoding="utf-8"), "user"
    text = _shipped(project)
    if text is None and project in DEFAULT_GIT:
        text = _shipped("git")
    if text is None and get_project(project).trail is None:
        text = _shipped("mail-only")
    return (text, "shipped") if text is not None else None


def sections(text: str) -> list[str]:
    """The titles of the `## ` headings, outside code fences."""
    out, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            out.append(line[3:].strip())
    return out

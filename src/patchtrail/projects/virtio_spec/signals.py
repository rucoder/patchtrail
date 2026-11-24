# SPDX-License-Identifier: Apache-2.0
"""Pure parsing for the virtio-spec trail: issue references, lore links, spec tags and
ballot pages. Nothing here touches the network or the database."""

import re
import urllib.parse
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from patchtrail.mail import MailInfo
from patchtrail.projects.base import PatchView

_ISSUE = r"https://github\.com/oasis-tcs/virtio-spec/issues/(\d+)"
ISSUE_FIXES = re.compile(rf"^{_ISSUE}$")
ISSUE_LINK = re.compile(rf"^{_ISSUE}/?$")
BALLOT_URL = re.compile(
    r"^https://groups\.oasis-open\.org/higherlogic/ws/public/ballot\?id=(\d+)$")
BALLOT_LINE = re.compile(r"BALLOT CREATED AT URL:\s*(\S+)")
LABEL = re.compile(r"^virtio-v\d+\.\d+-cs\d+$")

_LORE = re.compile(r"https://lore\.kernel\.org/([^\s<>\"']+)")
_RANKS = {"wd": 0, "csd": 1, "csprd": 2, "cs": 3, "os": 4}
_TAG = re.compile(r"^(?:virtio-)?v(\d+)\.(\d+)-(wd|csd|csprd|cs|os)(\d+)$")
_EASTERN = re.compile(r"(?:\w+,\s+)?([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{4})\s+(\d{1,2}):(\d{2})\s+"
                      r"([ap]m)\s+Eastern\s+(?:Daylight|Standard)\s+Time", re.IGNORECASE)


def author_mails(view: PatchView, mine: frozenset[str]) -> list[MailInfo]:
    """Mails from the patch's author, and on a patch of mine from any address of mine."""
    senders = {view.author} if view.author else set()
    if view.relation == "mine":
        senders |= set(mine)
    return [m for m in view.mails if m.from_addr in senders]


def issue_number(view: PatchView, mine: frozenset[str]) -> tuple[int, str] | None:
    """The newest issue reference: an author's `Fixes:` line (dated by the mail) or a
    link (dated by when it was added). On a tie the mail wins."""
    found: list[tuple[int, int, int, str]] = []     # (when, mail first, number, source)
    for m in author_mails(view, mine):
        for url in m.fixes_urls:
            if hit := ISSUE_FIXES.match(url):
                found.append((m.date, 1, int(hit.group(1)), "mail"))
    for url, added_at in view.links:
        if hit := ISSUE_LINK.match(url):
            found.append((added_at, 0, int(hit.group(1)), "link"))
    if not found:
        return None
    best = max(found, key=lambda f: (f[0], f[1]))
    return best[2], best[3]


def vote_requested(view: PatchView, mine: frozenset[str], issue: int | None) -> bool:
    """An author's mail has the `Fixes:` line for this issue."""
    if issue is None:
        return False
    for m in author_mails(view, mine):
        for url in m.fixes_urls:
            hit = ISSUE_FIXES.match(url)
            if hit and int(hit.group(1)) == issue:
                return True
    return False


def newest_version(view: PatchView) -> int:
    return max(view.revision_of.values(), default=1)


def newest_revision_msgids(view: PatchView, mine: frozenset[str]) -> set[str]:
    """The newest revision's root, plus the author's non-reply mails in that revision."""
    version = newest_version(view)
    out = {view.newest_root} if view.newest_root else set()
    for m in author_mails(view, mine):
        if not m.is_reply and view.revision_of.get(m.msgid) == version:
            out.add(m.msgid)
    return out


def lore_msgids(text: str) -> list[str]:
    """Message-IDs of the lore URLs in the text, URL-decoded: lore.kernel.org/<list|all|r>/
    <msgid>[/...] and lore.kernel.org/<msgid>."""
    out = []
    for hit in _LORE.finditer(text):
        parts = [urllib.parse.unquote(p) for p in hit.group(1).split("/")]
        msgid = parts[0] if "@" in parts[0] else (parts[1] if len(parts) > 1 else "")
        msgid = msgid.rstrip(".,;:)]>")
        if "@" in msgid:
            out.append(msgid)
    return out


def body_revision(msgids: list[str], view: PatchView,
                  mine: frozenset[str]) -> tuple[bool, int | None]:
    """Whether the latest revision is named by these Message-IDs, and the highest version
    named."""
    versions = [view.revision_of[m] for m in msgids if m in view.revision_of]
    latest = bool(set(msgids) & newest_revision_msgids(view, mine))
    return latest, max(versions, default=None)


def maturity(tag: str) -> tuple[int, int, int, int] | None:
    hit = _TAG.match(tag)
    if not hit:
        return None
    return int(hit.group(1)), int(hit.group(2)), _RANKS[hit.group(3)], int(hit.group(4))


def released_and_draft(tags) -> tuple[str | None, str | None]:
    """Of the tags that contain the commit: the lowest release (cs or os) and the lowest
    draft (wd, csd, csprd)."""
    rated = sorted(((maturity(t), t) for t in tags if maturity(t)))
    released = next((t for k, t in rated if k[2] >= 3), None)
    draft = next((t for k, t in rated if k[2] < 3), None)
    return released, draft


def parse_eastern(text: str) -> int | None:
    """Epoch seconds of "Tue, May 12 2026 4:30 am Eastern Daylight Time" (or Standard)."""
    hit = _EASTERN.search(text)
    if not hit:
        return None
    mon, day, year, hour, minute, ampm = hit.groups()
    try:
        when = datetime.strptime(f"{mon.title()} {day} {year} {hour}:{minute} {ampm.upper()}",
                                 "%b %d %Y %I:%M %p")
    except ValueError:
        return None
    return int(when.replace(tzinfo=ZoneInfo("America/New_York")).timestamp())


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def parse_ballot(html: str) -> dict | None:
    """Issue, opening and closing time and closed-ness of an OASIS ballot page; None when
    the page is not a "Resolve Issue" ballot."""
    parser = _Text()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    title = re.search(r"Resolve Issue #(\d+):", text)
    opens = re.search(r"Opening Date\s+(.*?)\s+Closing Date", text)
    closes = re.search(r"Closing Date\s+(.{0,80})", text)
    if not (title or opens or closes):
        return None
    return {"issue": int(title.group(1)) if title else None,
            "opens": parse_eastern(opens.group(1)) if opens else None,
            "closes": parse_eastern(closes.group(1)) if closes else None,
            "closed": "Ballot has closed." in text}

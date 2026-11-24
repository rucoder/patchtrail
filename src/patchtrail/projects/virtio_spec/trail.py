# SPDX-License-Identifier: Apache-2.0
"""The virtio-spec trail: a spec patch's GitHub issue, the TC ballot named on the issue and
the commit on the spec repository's master, turned into the `process` record.

It requests nothing but GET .../issues/<n> and .../issues/<n>/comments on api.github.com,
through the GitHub reader (the only holder of the token), and ballot pages whose URL fully
matches signals.BALLOT_URL, following a redirect only to the same ballot's page. A failure
keeps what the previous record knew."""

import http.client
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from patchtrail import __version__, render
from patchtrail.config import Config, Paths, my_addresses
from patchtrail.mail import MailInfo, standing
from patchtrail.projects.base import PatchView, Progress, Trail, TrailResult
from patchtrail.projects.gittrail import UPSTREAM, GitTrail
from patchtrail.projects.virtio_spec import signals
from patchtrail.projects.virtio_spec.process import Facts, decide, texts
from patchtrail.sources.github import GitHub, GitHubError, GitHubLimited

REPO = "https://github.com/oasis-tcs/virtio-spec.git"
ISSUES = "/repos/oasis-tcs/virtio-spec/issues"
ISSUE_URL = "https://github.com/oasis-tcs/virtio-spec/issues/{}"
BALLOT_PAGE = "https://groups.oasis-open.org/higherlogic/ws/public/ballot?id={}"
# What the record keeps from the issue itself.
_ISSUE_FIELDS = ("issue_state", "closed_by", "label", "body_names_latest", "body_names_version")
_REDIRECTS = (301, 302, 303, 307, 308)
_MAX_REQUESTS = 3           # per ballot page, redirects included


class _Refused(Exception):
    """A ballot page redirected where the trail does not go."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the 3xx comes back as an HTTPError, for _page to judge."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open(req: urllib.request.Request, timeout: float):
    """urlopen without redirects, for ballot pages."""
    return urllib.request.build_opener(_NoRedirect()).open(req, timeout=timeout)


def _keep_issue(issue: dict) -> dict:
    """The parts of an issue the trail uses: never its text."""
    names = [lab.get("name") if isinstance(lab, dict) else lab for lab in issue.get("labels") or []]
    closer = issue.get("closed_by")
    return {"state": issue.get("state"),
            "closed_by": closer.get("login") if isinstance(closer, dict) else None,
            "labels": [n for n in names if isinstance(n, str) and signals.LABEL.fullmatch(n)],
            "comments": issue.get("comments") or 0,
            "lore_msgids": signals.lore_msgids(issue.get("body") or "")}


def _keep_ballots(comments: list) -> list[str]:
    """The URLs of the `BALLOT CREATED AT URL:` lines, oldest comment first."""
    return [url for c in comments if isinstance(c, dict)
            for url in signals.BALLOT_LINE.findall(c.get("body") or "")]


class VirtioSpecTrail(Trail):
    def __init__(self, paths: Paths, cfg: Config, *, github: GitHub | None = None, urlopen=None,
                 now=time.time):
        over = cfg.projects.get("virtio-spec", {})
        self.git = GitTrail(paths, cfg, "virtio-spec", repo=REPO, branch="master",
                            tags=("v*", "virtio-v*"))
        self.settle_days = int(over.get("settle_days", 7))
        self.github = github if github is not None else GitHub(
            paths.db, token=cfg.github_token, urlopen=urlopen, now=now)
        self.urlopen = urlopen
        self.now = now
        self.mine = my_addresses(cfg)
        self._limited = False       # GitHub said "rate limit" in this run: ask no more

    def prepare(self, patches: list[PatchView], progress: Progress) -> None:
        self._limited = False
        self.git.prepare(patches, progress)

    def evaluate(self, patch: PatchView, progress: Progress) -> TrailResult:
        now = int(self.now())
        found = signals.issue_number(patch, self.mine)
        n, source = found if found else (None, None)
        prev = (patch.prev_state or {}).get("process") or {}
        same = prev if n is not None and prev.get("issue") == n else {}
        fields = {k: same.get(k) for k in _ISSUE_FIELDS}
        seen, ballot = same.get("comments_seen"), same.get("ballot")
        if n is not None:
            fields, seen, ballot = self._issue(patch, n, same, progress, now)
        result = TrailResult()
        commits, commit, release, draft = self._commits(patch, n, result)
        thread = self._newest_thread(patch)
        facts = Facts(
            issue=n, issue_source=source, **fields,
            latest_version=signals.newest_version(patch),
            vote_requested=signals.vote_requested(patch, self.mine, n), ballot=ballot,
            commit=commit, release=release, draft_tag=draft,
            quiet_since=max([m.date for m in thread] + [patch.posted_at]),
            settle_days=self.settle_days,
            standing_kind=standing(thread, self.mine,
                                   following=patch.relation == "following").kind,
            now=now)
        d = decide(facts)
        process = {"issue": n, "issue_source": source, **fields,
                   "vote_requested": facts.vote_requested, "ballot": ballot, "draft_tag": draft,
                   "turn": d["turn"], "stage_floor": d["stage_floor"], "comments_seen": seen,
                   "warning": d["warning"], "texts": texts(patch, self.mine, n, d["row"])}
        result.fragment = {"commits": commits, "branches": {}, "failed": {}, "hint": d["hint"],
                           "process": process}
        return result

    # --- GitHub and the ballot ------------------------------------------------

    def _issue(self, patch: PatchView, n: int, same: dict, progress: Progress,
               now: int) -> tuple[dict, int | None, dict | None]:
        """The issue's fields, the comment count seen and the ballot. Whatever GitHub does
        not answer comes from the previous record of the same issue."""
        fields = {k: same.get(k) for k in _ISSUE_FIELDS}
        seen, ballot = same.get("comments_seen"), same.get("ballot")
        if same.get("issue_state") == "closed" and same.get("stage_floor") in ("applied",
                                                                              "released"):
            return fields, seen, self._ballot(patch, n, [], ballot, progress, now)[0]
        if self._limited:
            return fields, seen, ballot
        # Nothing of GitHub's answers is taken unless both requests that are needed
        # succeed: half an answer could say "closed without a ballot" while one exists.
        try:
            got = self.github.get(f"{ISSUES}/{n}", _keep_issue)
            urls: list[str] = []
            if ballot is None or got["comments"] != seen:
                urls = self.github.get(f"{ISSUES}/{n}/comments", _keep_ballots, paginate=True)
        except GitHubLimited as e:
            self._limited = True
            progress.log(f"GitHub rate limit: resets at {render.day_time(e.reset_at)}")
            return fields, seen, ballot
        except GitHubError as e:
            progress.log(f"{patch.name}: GitHub: {e}")
            return fields, seen, ballot
        new_ballot, read = self._ballot(patch, n, urls, ballot, progress, now)
        if not read:
            # A ballot page that failed is half an answer too: the fresh issue fields
            # without the ballot could say "closed without a ballot". The record stays the
            # previous one, and the count where it was, so the next run reads the comments
            # again and finds the ballot's URL.
            return fields, seen, ballot
        latest, version = signals.body_revision(got["lore_msgids"], patch, self.mine)
        fields = {"issue_state": got["state"], "closed_by": got["closed_by"],
                  "label": got["labels"][-1] if got["labels"] else None,
                  "body_names_latest": latest, "body_names_version": version}
        return fields, got["comments"], new_ballot

    def _ballot(self, patch: PatchView, n: int, urls: list[str], prev: dict | None,
                progress: Progress, now: int) -> tuple[dict | None, bool]:
        """The ballot of the newest URL that fully matches BALLOT_URL, else the previous
        one, and False when its page was needed but could not be fetched or read. The page
        is read while the ballot is new or was open; a page that fails, or that names
        another issue, leaves the previous ballot."""
        ids = [int(m.group(1)) for url in urls if (m := signals.BALLOT_URL.fullmatch(url))]
        bid = ids[-1] if ids else (prev or {}).get("id")
        if bid is None:
            return prev, True
        if prev and prev.get("id") == bid and prev.get("closed"):
            return prev, True
        try:
            page = signals.parse_ballot(self._page(bid))
        except _Refused as e:
            progress.log(f"{patch.name}: ballot {bid}: {e}")
            return prev, False
        except (OSError, http.client.HTTPException) as e:
            progress.log(f"{patch.name}: ballot {bid}: cannot fetch the page: {type(e).__name__}")
            return prev, False
        if page is None or page["issue"] is None:
            progress.log(f"{patch.name}: ballot {bid}: cannot read the page")
            return prev, False
        if page["issue"] != n:
            progress.log(f"{patch.name}: ballot {bid} is for issue #{page['issue']}, not #{n}")
            return prev, True
        old = prev if prev and prev.get("id") == bid else {}
        if page["opens"] is None or page["closes"] is None:
            progress.log(f"{patch.name}: ballot {bid}: cannot read its dates")
        opens = page["opens"] if page["opens"] is not None else old.get("opens")
        closes = page["closes"] if page["closes"] is not None else old.get("closes")
        # Read once more after the closing date, then no more: closed by the page's
        # "Ballot has closed." or by the date.
        closed = page["closed"] or (closes is not None and now >= closes)
        return {"id": bid, "opens": opens, "closes": closes, "closed": closed}, True

    def _page(self, bid: int) -> str:
        """The text of ballot bid's page. A redirect is followed only when it leads to
        this ballot's page again (BALLOT_URL, same id); any other raises _Refused."""
        opener = self.urlopen or _open
        url = BALLOT_PAGE.format(bid)
        for _ in range(_MAX_REQUESTS):
            req = urllib.request.Request(url, headers={"User-Agent": f"patchtrail/{__version__}"})
            try:
                with opener(req, timeout=30) as r:
                    return r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code not in _REDIRECTS:
                    raise
                url = urllib.parse.urljoin(url, (e.headers or {}).get("Location") or "")
                e.close()
            hit = signals.BALLOT_URL.fullmatch(url)
            if not hit or int(hit.group(1)) != bid:
                raise _Refused("redirected to another page, not followed")
        raise _Refused("too many redirects")

    # --- the spec repository --------------------------------------------------

    def _commits(self, patch: PatchView, n: int | None,
                 result: TrailResult) -> tuple[list[dict], str | None, str | None, str | None]:
        """The fragment's commits, and the full sha, release tag and draft tag of the
        newest one on master."""
        repo = self.git.repo
        if not repo.path.is_dir():
            return [], None, None, None
        known = [(c["sha"], c.get("subject") or "") for c in patch.commits]
        if not known:
            sha = (self._fixes_commit(n) if n is not None else None) or self.git.search(patch)
            if sha:
                subject = repo.run("log", "-1", "--format=%s", sha).strip()
                result.commits_found.append((sha, subject, "search"))
                known = [(sha, subject)]
        commits: list[dict] = []
        commit = release = draft = None
        for sha, subject in known:
            full = repo.resolve(sha)
            if not full or not repo.is_ancestor(full, UPSTREAM):
                commits.append({"sha": sha, "subject": subject, "where": "missing",
                                "stage": "accepted", "release": None, "stable": False,
                                "cc": None, "fixes": []})
                continue
            commit = full
            release, draft = signals.released_and_draft(self.git.tags_containing(full))
            commits.append({"sha": full, "subject": repo.run("log", "-1", "--format=%s",
                                                             full).strip(),
                            "where": "upstream", "stage": "released" if release else "applied",
                            "release": release, "stable": False, "cc": None, "fixes": []})
        return commits, commit, release, draft

    def _fixes_commit(self, n: int) -> str | None:
        """The newest commit on master whose message has the line `Fixes: <issue n>`."""
        repo = self.git.repo
        if not repo.resolve(UPSTREAM):
            return None
        line = f"Fixes: {ISSUE_URL.format(n)}"
        out = repo.run("log", "--fixed-strings", f"--grep={line}", "--format=%x01%H%x00%B",
                       UPSTREAM, "--")
        exact = re.compile(rf"^{re.escape(line)}$", re.MULTILINE)
        for entry in out.split("\x01")[1:]:
            sha, _, message = entry.partition("\x00")
            if exact.search(message):
                return sha
        return None

    @staticmethod
    def _newest_thread(patch: PatchView) -> list[MailInfo]:
        """The mails of the newest revision's thread; every mail when the revisions are
        not known."""
        version = signals.newest_version(patch)
        return [m for m in patch.mails if patch.revision_of.get(m.msgid) == version] \
            or patch.mails

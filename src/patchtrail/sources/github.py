# SPDX-License-Identifier: Apache-2.0
"""A read-only GitHub REST reader with an ETag cache and rate-limit handling. It never posts."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from patchtrail import __version__, db

API = "https://api.github.com"
MAX_PAGES = 50
_NEXT = re.compile(r'<([^>]*)>\s*;\s*rel="next"')


class GitHubError(Exception):
    pass


class GitHubLimited(GitHubError):
    def __init__(self, message: str, reset_at: int):
        super().__init__(message)
        self.reset_at = reset_at


def _resource(path: str) -> str:
    return "search" if path.startswith("/search/") else "core"


class GitHub:
    def __init__(self, db_path: Path, *, token: str | None = None, urlopen=None,
                 now: Callable[[], float] = time.time, timeout: float = 30.0):
        self.db_path = db_path
        self._token = token or None
        self._urlopen = urlopen
        self._now = now
        self.timeout = timeout
        self.requests = 0
        self.limited_until: dict[str, int] = {}

    def _request(self, url: str, path: str, etag: str | None):
        """One request: (status, headers, body bytes). 304 is returned, not raised."""
        resource = _resource(path)
        until = self.limited_until.get(resource, 0)
        if self._now() < until:
            raise GitHubLimited(f"GitHub {resource} rate limit: {path}", until)
        headers = {"Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": f"patchtrail/{__version__}"}
        if etag:
            headers["If-None-Match"] = etag
        req = urllib.request.Request(url, headers=headers)
        if self._token:
            # urllib copies req.headers onto a redirect but not the unredirected ones:
            # the token never follows a redirect to another host.
            req.add_unredirected_header("Authorization", f"Bearer {self._token}")
        opener = self._urlopen or urllib.request.urlopen
        self.requests += 1
        failed = None
        try:
            with opener(req, timeout=self.timeout) as r:
                status, hdrs, body = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            status, hdrs = e.code, e.headers
            try:
                body = e.read()
            except Exception:
                body = b""
        except AssertionError:
            raise               # a bug or a test's tripwire, not a failed request
        except Exception as e:
            # Only the type: a message can quote a header, the token's included
            # (http.client's "Invalid header value b'Bearer ...'").
            failed = type(e).__name__
        if failed:
            # Raised here, not in the handler, so the original is not even its context.
            raise GitHubError(f"GitHub request failed: {path}: {failed}")
        remaining = hdrs.get("X-RateLimit-Remaining")
        try:
            reset = int(hdrs.get("X-RateLimit-Reset") or self._now() + 3600)
        except ValueError:
            reset = int(self._now()) + 3600
        if remaining is not None and remaining.strip() == "0":
            self.limited_until[resource] = reset
        if status in (403, 429) and (
                (remaining is not None and remaining.strip() == "0")
                or b"rate limit" in body.lower()):
            self.limited_until[resource] = reset
            raise GitHubLimited(f"GitHub {resource} rate limit: {path}", reset)
        if status not in (200, 304):
            raise GitHubError(f"GitHub answered {status}: {path}")
        return status, hdrs, body

    def get(self, path: str, keep: Callable[[Any], Any], *, paginate: bool = False) -> Any:
        if not (path.startswith("/repos/") or path.startswith("/search/")):
            raise ValueError(f"not a /repos/ or /search/ path: {path}")
        url = API + path
        if paginate:
            url += ("&" if "?" in path else "?") + "per_page=100"
        conn = db.connect(self.db_path)
        try:
            row = conn.execute("SELECT etag, data FROM http_cache WHERE url=?",
                               (url,)).fetchone()
            cached = json.loads(row["data"]) if row else None
            # Only page 1's ETag is known: a list that came from several pages can change
            # on page 2 while page 1 still answers 304, so it is refetched whole.
            etag = row["etag"] if row and cached["pages"] == 1 else None
            status, hdrs, body = self._request(url, path, etag)
            if status == 304:
                if row is None:
                    raise GitHubError(f"GitHub answered 304 without a cache: {path}")
                return cached["kept"]
            etag = hdrs.get("ETag")
            try:
                parsed = json.loads(body)
                pages = 1
                if paginate:
                    nxt = _NEXT.search(hdrs.get("Link") or "")
                    while nxt:
                        link = nxt.group(1)
                        if not link.startswith(API + "/"):
                            break
                        if pages >= MAX_PAGES:
                            raise GitHubError(f"too many pages: {path}")
                        pages += 1
                        lpath = urllib.parse.urlsplit(link)
                        _, h2, b2 = self._request(link, lpath.path, None)
                        parsed = parsed + json.loads(b2)
                        nxt = _NEXT.search(h2.get("Link") or "")
                kept = keep(parsed)
                data = json.dumps({"pages": pages, "kept": kept})
            except GitHubError:
                raise
            except (ValueError, TypeError) as e:
                raise GitHubError(f"GitHub sent bad JSON: {path}: "
                                  f"{type(e).__name__}") from None
            conn.execute("INSERT OR REPLACE INTO http_cache(url, etag, data, fetched_at) "
                         "VALUES (?, ?, ?, ?)", (url, etag, data, int(self._now())))
            conn.commit()
            return kept
        finally:
            conn.close()

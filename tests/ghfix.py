# SPDX-License-Identifier: Apache-2.0
"""A fake urlopen keyed by full URL, for the GitHub reader and anything else fetched by URL
(the spec trail's ballot pages, for one)."""
import io
import urllib.error


class FakeResponse:
    def __init__(self, status, headers, body):
        self.status = status
        self.headers = headers
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeUrlopen:
    """routes: full URL -> list of answers, given in order (the last one repeats). An answer
    is (status, headers, body_bytes), or an exception to raise, such as a URLError for a
    network failure. A URL not routed answers 404. Requesting a URL in `never` fails the
    test. Every request's URL and headers are recorded."""

    def __init__(self, routes, *, never=()):
        self.routes = {u: list(a) for u, a in routes.items()}
        self.never = set(never)
        self.urls = []
        self.headers = []

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.urls.append(url)
        self.headers.append({k.lower(): v for k, v in req.header_items()})
        if url in self.never:
            raise AssertionError(f"requested a URL that must never be fetched: {url}")
        if url not in self.routes:
            raise urllib.error.HTTPError(url, 404, "not found", {}, io.BytesIO(b"{}"))
        answers = self.routes[url]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, BaseException):
            raise answer
        status, headers, body = answer
        if status >= 300:
            raise urllib.error.HTTPError(url, status, "status", headers, io.BytesIO(body))
        return FakeResponse(status, headers, body)

# SPDX-License-Identifier: Apache-2.0
"""A fake urlopen keyed by full URL, for the GitHub reader and anything else fetched by URL."""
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
    """routes: full URL -> list of (status, headers, body_bytes), answered in order (the last
    one repeats). Every request's URL and headers are recorded."""

    def __init__(self, routes):
        self.routes = {u: list(a) for u, a in routes.items()}
        self.urls = []
        self.headers = []

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.urls.append(url)
        self.headers.append({k.lower(): v for k, v in req.header_items()})
        if url not in self.routes:
            raise urllib.error.HTTPError(url, 404, "not found", {}, io.BytesIO(b"{}"))
        answers = self.routes[url]
        status, headers, body = answers.pop(0) if len(answers) > 1 else answers[0]
        if status >= 300:
            raise urllib.error.HTTPError(url, status, "status", headers, io.BytesIO(body))
        return FakeResponse(status, headers, body)

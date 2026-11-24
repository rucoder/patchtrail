# SPDX-License-Identifier: Apache-2.0
import http.client
import json
import urllib.error

import pytest
from ghfix import FakeUrlopen

from patchtrail import __version__
from patchtrail.sources.github import GitHub, GitHubError, GitHubLimited

BASE = "https://api.github.com"
ISSUE = "/repos/o/r/issues/1"
URL = BASE + ISSUE


def body(obj):
    return json.dumps(obj).encode()


def gh(tmp_path, routes, **kw):
    f = FakeUrlopen(routes)
    return GitHub(tmp_path / "c.db", urlopen=f, **kw), f


def keep_title(b):
    return {"title": b["title"]}


def test_first_get_stores_etag_and_kept_data(tmp_path):
    g, f = gh(tmp_path, {URL: [(200, {"ETag": '"e1"'}, body({"title": "t", "x": 1}))]})
    assert g.get(ISSUE, keep_title) == {"title": "t"}
    assert g.requests == 1 and "if-none-match" not in f.headers[0]
    from patchtrail import db
    row = db.connect(tmp_path / "c.db").execute("SELECT etag, data FROM http_cache").fetchone()
    assert row["etag"] == '"e1"' and json.loads(row["data"]) == {"pages": 1, "kept": {"title": "t"}}


def test_304_returns_cached(tmp_path):
    g, f = gh(tmp_path, {URL: [(200, {"ETag": '"e1"'}, body({"title": "t"})),
                               (304, {}, b"")]})
    first = g.get(ISSUE, keep_title)
    assert g.get(ISSUE, keep_title) == first
    assert f.headers[1]["if-none-match"] == '"e1"'


def test_cache_survives_new_instance(tmp_path):
    g, _ = gh(tmp_path, {URL: [(200, {"ETag": '"e1"'}, body({"title": "t"}))]})
    g.get(ISSUE, keep_title)
    g2, f2 = gh(tmp_path, {URL: [(304, {}, b"")]})
    assert g2.get(ISSUE, keep_title) == {"title": "t"}
    assert f2.headers[0]["if-none-match"] == '"e1"'


def test_token_header_and_never_in_errors(tmp_path):
    g, f = gh(tmp_path, {URL: [(500, {}, b"boom")]}, token="t0ken-xyz")
    with pytest.raises(GitHubError) as e:
        g.get(ISSUE, keep_title)
    assert f.headers[0]["authorization"] == "Bearer t0ken-xyz"
    assert "t0ken-xyz" not in str(e.value) and "500" in str(e.value)
    assert ISSUE in str(e.value)


def test_no_token_no_authorization(tmp_path):
    g, f = gh(tmp_path, {URL: [(200, {}, body({"title": "t"}))]})
    g.get(ISSUE, keep_title)
    assert "authorization" not in f.headers[0]
    assert f.headers[0]["accept"] == "application/vnd.github+json"
    assert f.headers[0]["x-github-api-version"] == "2022-11-28"


def test_user_agent_generic(tmp_path):
    g, f = gh(tmp_path, {URL: [(200, {}, body({"title": "t"}))]})
    g.get(ISSUE, keep_title)
    assert f.headers[0]["user-agent"] == f"patchtrail/{__version__}"


def test_rate_limited_then_refuses(tmp_path):
    h = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "2000000000"}
    g, f = gh(tmp_path, {URL: [(403, h, b"{}")]}, now=lambda: 1000)
    with pytest.raises(GitHubLimited) as e:
        g.get(ISSUE, keep_title)
    assert e.value.reset_at == 2000000000
    n = g.requests
    with pytest.raises(GitHubLimited):
        g.get(ISSUE, keep_title)
    assert g.requests == n


def test_rate_limit_message_without_headers(tmp_path):
    g, _ = gh(tmp_path, {URL: [(403, {}, b'{"message": "API rate limit exceeded"}')]},
              now=lambda: 1000)
    with pytest.raises(GitHubLimited) as e:
        g.get(ISSUE, keep_title)
    assert e.value.reset_at == 1000 + 3600


def test_remaining_zero_on_200_blocks_next(tmp_path):
    h = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "2000000000"}
    g, _ = gh(tmp_path, {URL: [(200, h, body({"title": "t"}))]}, now=lambda: 1000)
    assert g.get(ISSUE, keep_title) == {"title": "t"}
    assert g.limited_until == {"core": 2000000000}
    with pytest.raises(GitHubLimited):
        g.get(ISSUE, keep_title)
    assert g.requests == 1


def test_search_limit_does_not_block_core(tmp_path):
    h = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "2000000000"}
    g, _ = gh(tmp_path, {BASE + "/search/issues?q=x": [(403, h, b"{}")],
                          URL: [(200, {}, body({"title": "t"}))]}, now=lambda: 1000)
    with pytest.raises(GitHubLimited):
        g.get("/search/issues?q=x", lambda b: b)
    assert g.limited_until == {"search": 2000000000}
    assert g.get(ISSUE, keep_title) == {"title": "t"}


def _pages(c, sizes, first_etag='"p1"'):
    """Routes for a list of len(sizes) pages; the first page answers 200 then 304."""
    u = [BASE + c + "?per_page=100"] + [BASE + c + f"?per_page=100&page={n}"
                                         for n in range(2, len(sizes) + 1)]
    routes = {}
    for i, url in enumerate(u):
        h = {"Link": f'<{u[i + 1]}>; rel="next"'} if i + 1 < len(u) else {}
        if i == 0:
            h["ETag"] = first_etag
        routes[url] = [(200, h, body([{"i": j} for j in range(sizes[i])]))]
    return u, routes


def test_paginates_link_next(tmp_path):
    c = "/repos/o/r/issues/1/comments"
    u, routes = _pages(c, [100, 100, 5])
    g, f = gh(tmp_path, routes)
    assert len(g.get(c, lambda b: b, paginate=True)) == 205
    assert g.requests == 3 and f.urls == u


def test_paginated_single_page_304(tmp_path):
    c = "/repos/o/r/issues/1/comments"
    u, routes = _pages(c, [5])
    routes[u[0]].append((304, {}, b""))
    g, f = gh(tmp_path, routes)
    assert len(g.get(c, lambda b: b, paginate=True)) == 5
    assert len(g.get(c, lambda b: b, paginate=True)) == 5 and g.requests == 2
    assert f.headers[1]["if-none-match"] == '"p1"'


def test_paginated_multi_page_refetches(tmp_path):
    c = "/repos/o/r/issues/1/comments"
    u, routes = _pages(c, [100, 5])
    g, f = gh(tmp_path, routes)
    assert len(g.get(c, lambda b: b, paginate=True)) == 105
    u2, routes2 = _pages(c, [100, 6])
    g2 = GitHub(tmp_path / "c.db", urlopen=(f2 := FakeUrlopen(routes2)))
    assert len(g2.get(c, lambda b: b, paginate=True)) == 106
    assert g2.requests == 2 and all("if-none-match" not in h for h in f2.headers)


def test_page_cap(tmp_path):
    c = "/repos/o/r/issues/1/comments"
    u, routes = _pages(c, [1] * 52)
    g, f = gh(tmp_path, routes)
    with pytest.raises(GitHubError, match="too many pages"):
        g.get(c, lambda b: b, paginate=True)
    assert g.requests == 50


def test_redirect_never_carries_token(tmp_path):
    # urllib copies Request.headers onto a redirect but not the unredirected ones.
    seen = []

    def opener(req, timeout=None):
        seen.append(req)
        raise urllib.error.HTTPError(req.full_url, 302, "found",
                                     {"Location": "https://evil.example/x"}, None)

    g = GitHub(tmp_path / "c.db", token="t0ken-xyz", urlopen=opener)
    with pytest.raises(GitHubError):
        g.get(ISSUE, keep_title)
    assert "Authorization" not in seen[0].headers
    assert seen[0].unredirected_hdrs["Authorization"] == "Bearer t0ken-xyz"
    assert len(seen) == 1


def test_pagination_ignores_other_hosts(tmp_path):
    c = "/repos/o/r/issues/1/comments"
    u1 = BASE + c + "?per_page=100"
    g, f = gh(tmp_path, {u1: [(200, {"Link": '<https://evil.example/x>; rel="next"'},
                               body([1, 2]))]})
    assert g.get(c, lambda b: b, paginate=True) == [1, 2] and f.urls == [u1]


def test_network_error_is_github_error(tmp_path):
    def boom(req, timeout=None):
        raise urllib.error.URLError("no route to t0ken-xyz")

    g = GitHub(tmp_path / "c.db", token="t0ken-xyz", urlopen=boom)
    with pytest.raises(GitHubError) as e:
        g.get(ISSUE, keep_title)
    assert "t0ken-xyz" not in str(e.value)


def strict_headers(req, timeout=None):
    """Like http.client: a header value with CR or LF is refused, the value in the message."""
    for k, v in req.header_items():
        if "\n" in v or "\r" in v:
            raise ValueError(f"Invalid header value {v.encode()!r}")
    raise AssertionError("not reached")


def test_token_with_newline_never_in_errors(tmp_path):
    g = GitHub(tmp_path / "c.db", token="ghp_SECRET\n", urlopen=strict_headers)
    with pytest.raises(GitHubError) as e:
        g.get(ISSUE, keep_title)
    text = str(e.value) + repr(e.value) + str(e.value.__cause__) + str(e.value.__context__)
    assert "SECRET" not in text
    assert str(e.value) == f"GitHub request failed: {ISSUE}: ValueError"


@pytest.mark.parametrize("exc", [http.client.IncompleteRead(b"partial t0ken-xyz"),
                                 http.client.BadStatusLine("t0ken-xyz")],
                         ids=["IncompleteRead", "BadStatusLine"])
def test_http_client_errors_are_github_errors(tmp_path, exc):
    class Broken:
        status, headers = 200, {}

        def read(self):
            raise exc

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    g = GitHub(tmp_path / "c.db", token="t0ken-xyz", urlopen=lambda req, timeout=None: Broken())
    with pytest.raises(GitHubError) as e:
        g.get(ISSUE, keep_title)
    assert str(e.value) == f"GitHub request failed: {ISSUE}: {type(exc).__name__}"
    assert "t0ken" not in str(e.value) and e.value.__cause__ is None


def test_bad_json_is_github_error(tmp_path):
    g, _ = gh(tmp_path, {URL: [(200, {}, b"not json")]})
    with pytest.raises(GitHubError):
        g.get(ISSUE, keep_title)


def test_default_urlopen_is_hermetic(tmp_path):
    with pytest.raises(AssertionError, match="network in tests"):
        GitHub(tmp_path / "c.db").get(ISSUE, keep_title)


def test_path_must_be_repos_or_search(tmp_path):
    g, f = gh(tmp_path, {})
    for p in ("/user", "repos/o/r", "https://api.github.com/repos/o/r"):
        with pytest.raises(ValueError):
            g.get(p, lambda b: b)
    assert f.urls == []

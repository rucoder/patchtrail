-- SPDX-License-Identifier: Apache-2.0
CREATE TABLE http_cache (url TEXT PRIMARY KEY, etag TEXT, data TEXT NOT NULL, fetched_at INTEGER NOT NULL);

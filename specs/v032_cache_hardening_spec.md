# v0.3.2 — cache hardening delta spec

Two correctness fixes on top of `v0_3_cache_architecture.md` (§6 `purge()`,
§9 error handling). No schema change, no public API change, no new
dependencies.

## 1. `purge()` keeps `series_meta` for empty covered windows

An empty fetched window (weekend/holiday for a daily series) is a real,
stored answer: a `fetched_windows` row with zero `observations` rows.
`put_observations` stores its `series_meta` like any other fetch, and
`series_meta` exists to preserve `result.metadata` on cache hits.

**Change:** the orphan predicate in `Cache.purge()` treats `fetched_windows`
as coverage too. `series_meta` is deleted only when the series has **zero
observations AND zero fetched_windows** rows:

- Fresh/stale empty window ⇒ metadata survives a `purge()`; `load()` returns
  `metadata` with empty `observations`.
- Window older than `max_purge_age` ⇒ `fetched_windows` rows are deleted
  first in the same transaction, so its metadata is orphaned and removed.

Supersedes the "series with 0 observations" wording in
`v0_3_cache_architecture.md` §6.

## 2. `load()` wraps corrupt `series_meta.metadata` JSON

`Cache.load()` parses `series_meta.metadata` with `json.loads`. A corrupt
row must surface as `BcchCacheError` (the §9 error contract for cache
reads), never a raw `json.JSONDecodeError`.

**Change:** catch `json.JSONDecodeError` around the metadata parse and raise
`BcchCacheError` with the standard "cache read failed for {code}
[{desde}..{hasta}]" prefix, chaining the original error.

## Test contract (in `tests/test_cache.py`)

- `TestPurge::test_purge_keeps_metadata_for_empty_covered_window`
- `TestPurge::test_purge_drops_metadata_of_purged_empty_window`
- `TestErrors::test_corrupt_series_metadata_raises_cache_error`

Existing tests are unchanged; the suite must stay green (452 tests).

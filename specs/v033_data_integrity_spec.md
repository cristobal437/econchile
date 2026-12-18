# v0.3.3 — Data integrity and offline reliability

No changes to the public API, runtime dependencies or SQLite schema v1.

## 01. Walkthrough

Use a shared temporary database for the walkthrough clients, never the user's
cache. Benchmark two normal reads on a cold window: one HTTP call, one cache
hit. `use_cache=False` still bypasses reads and writes. Running the demo must
leave unrelated observations, metadata and coverage untouched.

## 02. Validate before caching

Require a list-valued `Series.Obs`. An explicit `[]` is valid; an absent
field or invalid observation date is a `ParsingError`. Compare the returned
`seriesId` with the requested BCCh code, ignoring case and surrounding
whitespace. Reject unrelated IDs, including on raw-code requests. Surface
these failures through `BcchApiError` without writing a window, metadata or
observations. `OfflineClient` falls back to the last usable data.

## 03. Refresh a complete window

A valid response with both bounds replaces the cached observations for that
series in the inclusive interval. Ignore observations outside the interval
when writing a bounded response. Delete and insert in the existing transaction
with metadata and coverage. Empty responses remove old points but still cover
the window. ND remains a row with a null value. Preserve other series, outside
dates and unbounded incremental upserts. A failed write rolls back all changes.

## 04. Freshness

Fresh means age <= `ttl_seconds`. When including stale data, use the greater
of `ttl_seconds` and `max_stale_age` for both observations and windows. The
seven-day default never shortens the fresh TTL. Purge policy is unchanged.
Test explicitly aged rows, including a 30-day TTL and an eight-day-old fetch.

## 05. Chart examples

Both offline period parsers accept `sep` and `sept`, preserve all 112 periods
(including 28 Septembers) in the bundled quarterly CSV and reject invalid
periods. Test without matplotlib or network access.

## 06. Offline documentation

Document that `stale` describes age and `missing_dates` only reports boundary
gaps. Even `[]` can hide an interior gap. Use `OfflineClient(strict=True)` to
require complete window coverage. Explain the effect of a long TTL.

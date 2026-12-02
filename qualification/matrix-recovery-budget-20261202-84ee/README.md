# Matrix recovery test respects cooperative pass budgets

The Windows CI job recorded in validation.json passed 33 tests and failed
bad_event_is_delayed_durably_while_next_event_progresses. The test expected both
inbox entries to finish in one recovery pass. Production recovery may legally
yield after its 250 ms cooperative budget, including after durably deferring
the first entry. The tested source blob is identical on the original CI source
head and the main commit used here.

## Change

The fault bridge now accepts a delay before returning its transient error.
This test uses 300 ms to exercise the legitimate yield deterministically,
continues recovery passes under one bounded 20-second test watchdog, and
accumulates their reports. It asserts that a yield actually occurred, exactly
one bad event was deferred, nothing was quarantined, and only the good event
was queued with exactly one admission. The original close/reopen assertions
still require the bad event to remain pending and deferred before its retry.

Only the test file changes. The production 250 ms budget, retry schedule,
durable store, and separate budget test remain unchanged.

## Validation and retained failures

- Original Windows CI failure: raw original-windows-ci.log.gz; the complete
  job log is retained, including the actual failed assertion.
- First local build: exit 101 because the sparse checkout omitted the original
  docs/modules/MODULES.json compile-time fixture. native-tests.log.gz retains
  this environment failure; it is not counted as a product regression.
- Restore original pinned docs fixtures without changing the candidate, then
  run just test -p codex-hepta-matrixd --test-threads 4: 43 passed, 0 skipped.
  The test execution summary is 12.507 seconds; this is not a training metric.
- Run scoped just fix, then just fmt, then git diff --check: all exit 0.
  Existing dependency and workspace warnings are retained; no warning-free
  strict Clippy result is claimed. No tests were rerun after final fix/fmt.
- The final test source SHA-256 equals the tested source SHA-256; see
  source-hashes.json. The actual final diff contains this one test file.

Earlier checkout preparation attempts also remain in the owned durable job
archive: 1a23514a198-50d7-1c6a encountered a missing promised Git object;
1a23516e592-50d7-1ca1 reached its 60-second checkout deadline. Neither executed
the package tests. The later isolated worktree and original fixture restore
resolved those preparation errors.

## Scope

This establishes the stated default Linux package result and fixes an invalid
single-pass timing assumption. It does not claim a Windows rerun passed,
enable the real-synapse-e2e feature, prove live Synapse behavior, or establish
main-branch acceptance. Required CI remains a separate gate.

raw-log-manifest.json records original and compressed log sizes and SHA-256.
SHA256SUMS covers the retained evidence files.

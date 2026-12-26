# Independent evidence harness v2

The first pure10 attempt remains FAILED: after six complete case returns and 49
true checks, its 180-second cooperative boundary was reached. A successful new
attempt performs ten newly paid case executions, including six already performed
in the original prefix: sixteen across both producers. The earlier, different
pure8 profile is not replayed.

## Exact preserved scope

The four writer/reader/Meter cores and n4_fraction remain byte-for-byte v1. The
five case-implementation functions, all expected counters/checks/errors, genuine
4-MiB + 4-MiB and 9-MiB payloads, case order, 32-MiB per-case caps, 180/240/300
limits, CPU/memory/disk/ZIP bounds and actual filesystem are unchanged. The source
manifest records exact comparisons. No tmpfs, reduced payload, added model call,
automatic retry or increased deadline is used.

## Originals are independent of the tested ACK

Immediately after a function returns, immutable byte payloads append to BYTES.raw
and typed metadata appends to RETURNS.jsonl. Each complete append has an offset,
length and SHA256. Repeated payloads are freshly hashed and reference their saved
immutable segment. Tuple/list identity, dict key order, float hex/F64 words,
NumPy dtype/shape/C-order bytes and exception originals are preserved. No mutable
caller object is saved for later serialization.

Append completion is not durable ACK. Under this explicitly pure-fixture profile,
local computation may continue with appended originals. At case end, including
an unexpected exception or expired work boundary, both files are independently
fsynced, closed and completely read back; every indexed segment is checked and
the directory is synced. Only a successful close permits accepting the case and
starting the next one. Any failed write, fsync, close, readback or directory sync
preserves the observed prefix and makes the case fail, with no close retry. The
independent channel never calls or patches the tested grouped writer.

Checks may be computed after the return's append. The case assertion and success
adoption occur only after complete independent close. The consumer verifies the
full files, segments, typed record sequence/labels, byte references, lengths,
SHA256 and EOF. An incomplete tail cannot be passed. The tested writer retains
its original group ACK, cache/frontier and close/failure rules.

## One full report and separate timing

One canonical RETURN_BEFORE_ASSERT.json is written, fsynced and read back. The
caller verifies those same bytes rather than synchronizing another full copy.
The final CASE_REPORT_INDEX and HARNESS_TIMING are attempted separately on both
success and failure; a finalization error keeps the whole run failed. A keeper
failure is explicit in the full case report whenever that independent outer
report channel remains writable. Impossible preservation is never called ACK.

New timing separates metadata JSON encoding (excluding plain traversal), append,
file fsync/close/readback, directory sync, report write/fsync/readback and caller
read-only verification. Tested writer timing is unchanged. The old independent
evidence fsync latency was not timed; its 112 file synchronizations and 12 report
synchronizations in six cases are source-derived counts. Neither those counts
nor wall minus CPU uniquely assigns the unmeasured residual time. This change
reduces synchronous evidence files, without predicting deadline success.

## Final adoption

All ten new cases and exact counters/checks, source/environment-after identity,
the single-report index, both complete archives, child/process exit0 and actual
complete/durable normal exit0 are required. Five expected tested-recorder
failures remain failures inside the qualification. Later Dense/Encoder consumers
must separately compare actual normal job, offsets, EOF and both streams to the
status byte counts; the generic helper's previously noted log-consistency limit
does not authorize adoption from a marker alone.

# Predeclared follow-up: buffer journal writes, preserve durable ordering

This follow-up is declared after the primary numerical/quality experiment and
before modifying or measuring the buffered implementation. The primary results
and source snapshot remain immutable. It investigates the concrete observation
that the primary learned path spends substantial time in routing and journal
creation, while `serde_json::to_writer` writes directly to `File`.

Only journal buffering changes: wrap the journal in a 65,536-byte `BufWriter`,
explicitly flush it, synchronize the underlying file and its parent directory,
then execute selected heads. The imported native route module, head models,
cross-fit assignments, development choices, full60-class output, query bytes,
bindings and child evaluation logic remain exactly the same. No model or
router parameter is tuned from test results. The adopted model remains pooled.

Compare both preserved binaries contemporaneously on three modes: pooled,
learned_lazy and learned_eager. Run six buffered-binary failure/binding controls
first. Run one warm-up of all six binary/mode combinations, then five cyclic
measured repetitions in the frozen base order:

1. unbuffered pooled
2. buffered pooled
3. unbuffered learned_lazy
4. buffered learned_lazy
5. unbuffered learned_eager
6. buffered learned_eager

Rotate that order by the repetition index, exactly as in the primary protocol.
Retain all timing observations and raw outputs/journals. Use the original
runner's `invoke` function for identical wall/CPU/byte accounting. Require all
rows, selected action digests, counters and journal hashes to match between
binary versions for each corresponding mode. Require lazy/eager selected rows
and journal hashes to match within each version. Pooled has no journal and
serves as a contemporaneous check on environment variability.

This is a bounded execution optimization. It cannot reverse the earlier
development-only adoption decision, improve the reported model quality, prove
network savings or demonstrate foundation-model training. Do not interpret
head-call counts as filesystem write-call counts: this experiment does not
instrument system calls. Buffering is visible in the source; wall and CPU
differences remain empirical with all repetitions and concurrent-workload
caveats retained.

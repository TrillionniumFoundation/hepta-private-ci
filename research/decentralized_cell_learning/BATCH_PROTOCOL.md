# Shared-query batch transport comparison

This protocol is fixed before running the new batch executable. Preserve all
eight original single-head qualification receipts and their timings. Use exactly
the same 114 demonstrations, four 16/16/16/12 output blocks and 3,504 supplied
feature queries. Compare centralized and four-language non-IID input layouts.

The batch request contains four original head-fitting requests without embedded
queries and one common `query_features_q24` array. It does not share or change
training moments across contracts. Each query is encoded once for all four heads
through the supplied-feature driver, then every head is evaluated. This driver
does not execute the original learned encoder.

For each layout, compare three transport strategies:

1. Four original subprocess calls in sequence.
2. Four original subprocess calls concurrently, with four Python worker threads.
3. One shared-query batch subprocess.

Freeze common primitive observations in memory once for all strategies. During
each measurement, build JSON, invoke the process or processes, then parse replies.
Record these phases separately, request/reply byte counts, and their combined
wall duration. Common observation preparation is measured once and disclosed.
Native phase durations and counters remain separate; they overlap subprocess wall
time and must not be counted twice. Parallel process wall time is elapsed time,
not the sum of per-process latencies or CPU consumption.

Use one warm-up per strategy and layout, followed by three interleaved repetitions.
Rotate strategy order for each repetition and retain every timing. No timing is
discarded for being slow. Compare each head's coefficients, bias and every Q24
query score with the original primary receipt for that layout. Require exact
agreement. Batch counters must report 3,504 encoder invocations and 14,016 head
evaluations. A semantic mismatch or nonzero exit is retained and fails the run.

Save executable SHA256 values and one full compressed reply receipt per strategy
and layout; preserve compact per-repetition costs and semantic digests for all
runs. Report actual results without extrapolating the supplied-feature driver's
savings to learned-encoder latency, network transport or foundation-model training.

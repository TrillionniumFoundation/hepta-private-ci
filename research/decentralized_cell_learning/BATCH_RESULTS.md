# Shared-query batching: measured transport result

All predeclared comparisons pass. Centralized and non-IID fitting use the same
114 admitted observations and four action heads as the original qualification.
Every coefficient, digest and Q24 score for all 3,504 queries matches its original
primary receipt exactly. The batch executable reports 3,504 actual encoder-driver
invocations and 14,016 successful head evaluations per call. The four original
processes execute 14,016 encoder-driver calls by their source loop structure.

## Measured costs

The table shows the median combined JSON construction, subprocess and reply-parsing
wall time over three interleaved repetitions after one warm-up, in milliseconds.
All repetitions, including slower observations, remain in the result file.

| Input layout | Four sequential processes | Four parallel processes | One shared-query batch |
| --- | ---: | ---: | ---: |
| Centralized | 379.519 | 321.410 | 208.328 |
| Four non-IID shards | 286.656 | 184.660 | 164.057 |

The measured batch/parallel comparison therefore gives ratios of 1.54 and 1.13
for the old parallel duration divided by the batch duration. The batch process
alone is not always faster: in the non-IID comparison, its process median is
95.999 ms, versus 94.865 ms for the four concurrent processes. Reduced JSON
construction accounts for much of that layout's combined improvement.

| Layout and strategy | JSON construction ms | Process wall ms | JSON parsing ms |
| --- | ---: | ---: | ---: |
| Centralized, four parallel | 107.404 | 166.197 | 47.801 |
| Centralized, batch | 28.031 | 143.642 | 47.262 |
| Non-IID, four parallel | 75.538 | 94.865 | 26.697 |
| Non-IID, batch | 22.878 | 95.999 | 26.192 |

Individual phase medians need not sum to the median of combined durations. Native
aggregation, fitting and query measurements are also recorded, but overlap the
process wall duration. In the parallel strategy, the sum of internal per-process
query durations is not elapsed end-to-end latency or measured CPU usage.

Centralized request bytes fall from 7,628,772 to 2,154,639, a 71.7564% reduction.
Non-IID request counts are 7,628,796 and 2,154,663. Reply bytes remain about 1.304 MB
because every head still returns every score. The native batch query phase is
63.300 ms centralized and 49.726 ms non-IID. Head-evaluation count is unchanged;
only query wrapping/encoding is shared.

## Scope and accounting

Common preparation took 219.753 ms and is outside each transport repetition. It
includes binary hashing, loading/checking the frozen fixture, quantization,
constructing primitive observations and loading original reference receipts.
Both compared strategies reuse those same prepared primitives. The entire
qualification took 10.142 seconds, including warm-ups, semantic comparisons and
receipt persistence. There are six warm-ups, eighteen measured strategy runs and
72 actual subprocess invocations across both layouts.

This is a new within-run comparison. Its timing must not be mixed with the original
eight-call experiment, whose Python object-construction boundary and host load
differ. The original single-head receipts remain unchanged. Shared-host variation
is visible even between the two input layouts; no stable production throughput or
tail-latency guarantee is inferred from three repetitions.

The shared driver passes through already supplied features. It does not run the
original learned encoder, regenerate teacher responses, transfer requests across
a network or train a foundation model. The experiment demonstrates an actual
reduction in repeated local transport and wrapping work, with unchanged numerical
outputs. It does not establish a fourfold learned-encoder speedup.

## Reproduce

```bash
python3 -B research/decentralized_cell_learning/batch_comparison.py \
  --single /path/to/head_ridge_fit \
  --batch /path/to/head_ridge_batch
```

The single executable SHA256 is
`9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890`;
the batch executable SHA256 is
`5c235a2a70f5732450e8bf51d4afb23301cfa20e4c50466c4e51bbddf63b32b0`.
`BATCH_PROTOCOL.md` records the protocol fixed before execution.
`results/batch_comparison.json` records every duration, exact-match checks,
request/semantic hashes and binary provenance. Six full compressed receipts,
one for each strategy/layout, are in `results/batch_native/`; repeated runs
retain their timings and semantic digests. Nonzero exits or mismatches would fail
qualification and preserve the failed receipt rather than silently changing the
input or numerical contract.

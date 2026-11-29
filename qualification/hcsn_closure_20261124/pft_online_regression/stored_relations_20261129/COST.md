# Follow-up cost of the stored-relation checks

These observations follow the 41-control correctness record in `OBSERVATION.json`. That earlier record and its archive remain unchanged. The old #7333 timings remain bound to their original cache source; they are not reassigned to the stronger read path.

## Fixed inputs and source

All runs used the same 192-row, four-batch historical **training-only** packet file, SHA256 `bdb9575e6e4a00a97256b8d6b607bda129c8097266b1d6fa89dac9a5dd761c68`. The IDs remain `shard-0` through `shard-3`. No held-out data or quality threshold was changed.

- Current cache with directory checks: Git blob `cf71c99185265145bf671c11ae69273f0fbf072e`.
- Earlier cache without directory checks: `e209c8a2893f900ac5d37045b66c7382f571772d`.
- Original implementation without a snapshot cache: `4d925307ba62634cdf70902288738fe2cac8f623`.
- Unchanged benchmark/replay/summary source: `7c3e670d6b11c69fa883a3b08c26f0f921c03629`.
- New paired experiment runner: `6ff2d005f392d61f0f58c127af66683ffdf55563`; its full executed source is retained in the paired archive.
- Runtime: Python 3.12.14, NumPy 2.3.5, one BLAS/OMP thread, Linux x86_64.

Each comparison uses five alternating two-arm trials and ten unchanged reads per trial, for both supplied and reverse insertion order and both direct calls and loopback TCP. Append medians are over five four-snapshot sequence totals; unchanged-read medians use the fifty reads, which are grouped within those five trials. Counters run separately, without timing instrumentation around numerical functions.

## Current code against the original implementation

These within-run ratios use the original benchmark entrypoint without modifying its mandatory original-source pin. Each value is **original time / current time**; above one means the current code is faster.

| Case | Append snapshot sequence ratio | Unchanged read ratio |
| --- | ---: | ---: |
| Direct, supplied order | 1.63456× | 7.71890× |
| Direct, reverse order | 0.84347× | 7.76757× |
| TCP, supplied order | 1.48189× | 5.08870× |
| TCP, reverse order | 0.87480× | 4.60293× |

Reverse append remains slower than the original implementation: **18.56% direct and 14.31% TCP**. These timers include the complete directory scan in the current source.

## Directly paired cost of adding the directory checks

A separate runner invokes the exact unchanged replay/summary functions, checks all source identities before timed replay, and directly alternates the earlier-cache and current-cache arms. Each ratio here is **current time / earlier-cache time**; above one means additional cost.

| Case | Earlier → current append sequence | Cost ratio | Earlier → current unchanged read | Cost ratio |
| --- | ---: | ---: | ---: | ---: |
| Direct, supplied order | 9.510 → 10.990 ms | 1.15560× | 0.346 → 0.915 ms | 2.64603× |
| Direct, reverse order | 19.313 → 21.175 ms | 1.09640× | 0.353 → 0.916 ms | 2.59633× |
| TCP, supplied order | 12.794 → 13.698 ms | 1.07064× | 0.970 → 1.534 ms | 1.58084× |
| TCP, reverse order | 22.055 → 38.072 ms | 1.72619× | 0.929 → 2.037 ms | 2.19209× |

The direct warm-read cost rises by **2.64603×** in supplied order and **2.59633×** in reverse order. The paired TCP reverse append observation is **72.62% slower**, and is retained without exclusion. These are five-trial local observations; the raw trials remain available, and no workload-general timing guarantee is inferred.

The first archive also retains separate fresh earlier-cache/original-implementation runs. Cross-run ratios from those runs are not presented as directly paired effects: their original-implementation medians vary between runs.

## Cache ablation with the same relation checks

The paired runner loads the identical current source into an isolated experiment module and sets only `SNAPSHOT_CACHE_MAX_BATCHES=0`, preventing retention. It preserves all directory, packet, rank, PSD, finite-value and solve checks. Production source and defaults are unchanged.

Each ratio below is **same-checks no-retention time / normal cached time**.

| Case | Append snapshot sequence ratio | Unchanged read ratio |
| --- | ---: | ---: |
| Direct, supplied order | 1.816707× | 8.01487× |
| Direct, reverse order | 0.937702× | 7.94931× |
| TCP, supplied order | 1.578388× | 4.65188× |
| TCP, reverse order | 0.985779× | 5.19066× |

The cache still reduces repeated-read time in this same-function comparison. Reverse append remains **6.64% slower directly and 1.44% slower over TCP** than the no-retention arm. The directory check is kept in both arms; no check is removed to recover an earlier ratio.

## Complete evidence and interpretation

[Original-entrypoint cost archive](original-driver-cost-evidence.tar.gz): 347,116 bytes, 24 members, SHA256 `4b24709307403aeb6bb8cd2e5b6726cc80250416af8cd2cf27638448bac9bb60`. All 23 indexed member hashes were verified. It retains four new runs, full results/input, command records and exact source copies.

[Directly paired and same-checks ablation archive](paired-cost-evidence.tar.gz): 143,729 bytes, 12 members, SHA256 `2b40b4764f0f12a06ddf5a7b006703dcb4d6c1e90e90517317f087ff9811b2ab`. All 11 indexed member hashes were verified. It includes the full runner, all five trials, untimed counters, source copies and input.

All corresponding candidate and weight fingerprints, and applicable direct aggregate byte fingerprints, agree. The paired experiment completed in 6.883979 seconds within its separately declared main clock, with checked source files unchanged.

The measured boundary remains `snapshot()` or the complete loopback snapshot RPC. It excludes imports, packet admission, database creation and service startup/shutdown; admission and runner-main clocks are retained separately. These results quantify the cost of stronger stored-relation checks and the remaining reuse benefit on this fixture. They do not qualify full training, BP replacement, model-quality gains, independent operators, real-user utility, FinalUse or consensus credit.

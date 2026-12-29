# Four-case hybrid continuation after the first storage failure

## The original execution remains failed

The original five-case suite was frozen at
`a2f3700444d108bf8695edfcc5173deef398cb1c` and run once.
Its first integer-reference serial child performed 256 transitions, then
failed when publishing a 1,111,113-byte semantic control object above the
existing 1 MiB limit. The other four children were unattempted and actual
native invocations were zero. The failed suite, failed child, original
EVENTS, original source and all costs remain in evidence commit
`bebf34de351fa113a855fcdc52ee2267b2c662b6`.

`NATIVE_CONTINUATION.json` prospectively registers only those four remaining
cases. The old serial reference is never rerun. A successful continuation
would have a distinct status and would not make the original suite pass.

## Storage correction and data-only recovery

Commit `585b7226dff9d942b586d7b02cee598ee6aaa815` adds bounded semantic
shards, publishes the index last, and adapts trace readback. It preserves
the original 1 MiB control limit, original EVENTS bounds, all numerical
code, sampling, thresholds, clock logic and cost counters. Each shard is
at most 128 KiB, the logical payload and total shards are each bounded by
32 MiB, and the original 2,048-entry cap remains. Entries are accumulated
within those bounds before publication; this is not a live-streaming claim.

The recovery module independently projects the original EVENTS into the
same complete 644-entry logical object. It verifies the original archive
SHA and complete inventory, every original source file, frozen event
counts and hash chain, separate old state reads, parameter clocks,
untouched coordinates, returned and independently expected values,
fixed-point request/return chains, recorded finite gates and original
failure status. Full bytes and object equality against the original
postrun diagnostic are an additional check. No Cell, exponential,
reference backend or native call occurs during this recovery.

Every original source file except the two reviewed storage publication /
readback helpers must remain byte-identical: 33 of the original 35 files.
The new package binds all sources, including those two helpers and new
storage/recovery/continuation files, to its exact Git commit before and
after execution. The original failed archive is read-only input.

## The four children and work denominators

The new run uses fresh child processes, in this order:

| Child | Scheduler | Main local pairs | Native scalar calls | Fixed-point host local evaluations |
| --- | --- | ---: | ---: | ---: |
| Integer reference | Atomic batch, B=2 | 256 | 0 | 1,024 |
| Existing native renewal | Serial, B=1 | 256 | 512 | 1,024 |
| Existing native renewal | Atomic batch, B=2 | 256 | 512 | 1,024 |
| Separate unavailable-worker probe | Atomic batch, B=2 | 0 main | 2 probe | 0 |

Every new main case starts the originally registered initial state.
The reference serial terminal state is comparison data, not initialization.
All original horizons, delay patterns, 64 manual nonzero bias edits,
128 Picard steps per endpoint, aggregate rejection probes, error budgets
and finite/terminal gates are unchanged. Atomic batch computes workers
sequentially and publishes once; it does not establish physical parallelism.

The remaining host counts are 3,072 fixed-point evaluations, 256 reference
backend pair evaluations and 768 independent expected-value pair
evaluations: 4,096 counted host local evaluator calls. Original failed
serial work contributes 1,024 + 256 + 256 = 1,536. Combined accounting is
4,096 fixed-point, 512 reference backend and 1,024 independent expected
evaluations, totaling 5,632. Inline owner arithmetic, oracle interval
work, recovery and storage remain in measured phase/total costs; these
integer-evaluator counts are not all arithmetic operations.

The native total is exactly 1,024 main scalar calls plus a separately
reported two-call failed-batch probe. The probe preserves old
state/clock/versions/history and publishes only poison after worker 0
returns and worker 1 is unavailable before FFI. It is not a native trap.

## Execution, stopping and comparisons

After the independent source review and exact source-package check, run:

```sh
python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.run_state_router_continuation \
  --source-commit EXACT_NEW_SOURCE_COMMIT \
  --failed-bundle /absolute/path/HYBRID_FAILED_EXECUTION.zip \
  --output /fresh/continuation-directory
```

The driver first publishes a plan and performs data-only recovery into a
separate fresh directory. It never invokes the old five-case driver.
After native serial, it compares every logical field to recovered old
serial data. After native batch, it compares every field to the new batch
reference. Raw owner/timing/source metadata is retained separately.

Any child, qualifier or full-trace comparison failure stops immediately.
Partial output, original state publication, prefixes, cost and uncertain
internal work remain available; pending children are listed explicitly.
There is no automatic retry, replacement, increased iteration cap or
relaxed threshold. Each child retains the original 600-second timeout.

A complete run produces `CONTINUATION.json`; failure produces
`CONTINUATION_FAILURE.json`. Both preserve
`original_suite_passed=false`. Neither recovery nor this typed operator
test measures semantic learning, creates learned foundation-model
weights, demonstrates training speedup or compiles a new native kernel.

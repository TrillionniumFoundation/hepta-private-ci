# Frozen qualification protocol: direct-row P15 SSE intervals V1

**Current status: source only. No new compiler, interval calculation, optimization, target, or model has run.** Actual runtime and launchers will be frozen and reviewed separately before execution.

## Fixed inputs and objective

Use the 47-file input closure at
`/private/tmp/hepta-p15-interval-sse-d01ae8c518bc-v1/input-bundle-v1/`.

`INPUT_MANIFEST.json`: 17,388 bytes; SHA256 `6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5`.
Preparation job `1a29f00c05f-d253-c12f` exited 0. It copied 46 data/provenance files, 2,548,431 bytes, plus the manifest; zero compiler/model/solver/target calls.

Each of four row files is exactly 2,560 rows × 24 binary64 words: 23 original physical X+Z features followed by the original physical target. Each of sixteen actual QR coefficient files is 184 bytes. Keep all original values; do not read QR's scaled/projected intermediate arrays as raw observations. The accompanying theory specifies the original integer-coordinate scaling identity.

Retain all sixteen previous exact actual-theta SSE records, four selections and original QR/exact/CE provenance. The selected masks stay 3/3/2/3 for Cells 4/5/6/7. No new selection, feature generation, target construction, solve, or model construction is permitted.

## Core and IEEE profile

`source-v1/interval_sse_v1.rs` performs outward direct-row residual/square/sum arithmetic. It reads the saved coefficients; it never reads the exact oracle SSE. It only accepts x86_64 little-endian Linux, strict binary64, nearest-even, gradual underflow, DAZ/FTZ disabled, and masked FP exceptions. Ten actual FP environment observations and four fixed diagnostic probes are recorded. Runtime observations supplement the strict-evaluation assumption; they do not formally prove all hardware behavior.

Frozen compile choices: Rust 1.95.0, edition 2021, opt-level 3, codegen-units 1. No fast-math, target-native, alternate contraction or reassociation flags. Use a fresh std-only build directory; do not read, clone, restore or rebuild a retired Cargo target.

CLI:

```
interval_sse_v1 INPUT_BUNDLE/rows INPUT_BUNDLE/coefficients NEW_NATIVE_OUTPUT
```

On success, native output has exactly 34 regular files: sixteen `mask_N.bounds.f64le`, sixteen face JSON files, `RESULT.json`, and `STAGES.json`. Each bounds file is exactly two little-endian f64 words: lower then upper. JSON also records words as hexadecimal strings. Do not transport these words through JavaScript Number.

`COMPLETE_INTERVAL_BOUNDS` requires all actual counts in `EXECUTION_PLAN_V1.json`. Every nonfinite input/result/endpoint, reversed interval, unexpected extent, IEEE control change, incomplete row or output failure rejects. There is no jitter, adaptive precision, gain clamp, tolerance change or automatic retry. Stage `Instant` records are wall time only.

## Independent endpoint comparison

```
python3 -B source-v1/check_interval_sse_v1.py INPUT_BUNDLE NATIVE_OUTPUT NEW_CHECKER_OUTPUT 6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5
```

Python optimized mode is rejected. Conditions use explicit branches. The checker validates the complete frozen input closure, exactly 34 native files, all native coverage counters, actual FP observations, actual coefficient bits and raw/JSON endpoint equality. It does not recompute dense moments.

Each of 16 faces must have finite ordered nonnegative endpoints enclosing its previously saved exact actual-theta SSE. Active gain words and feasibility classes must be unchanged. The four **previously selected** actual feasible vectors must have interval upper strictly below their old exact 8D lower bound. Reusing that bound is not recomputing it. Do not reselect a face to obtain a pass.

Completion requires 16 face comparisons, 4 strict selected-bound checks, 368 decoded coefficients and 32 exact endpoint conversions, and final identity rereads. Preserve all partial files even if `RESULT.faces` or `RESULT.cells` is incomplete. Original exact rank/residual/face qualification remains a separate completed event.

## Proposed bounded execution, not yet launched

Compile once: CPU affinity 0, CPUQuota 100%, nice 19, MemoryMax 512 MiB, address-space limit 512 MiB; CPU 60 s, wall 90 s, outer 105 s. Compiler artifacts at most 8 MiB each, total new output 32 MiB; scientific JSON/log files remain at most 4 MiB each. Exact compiler executable, libraries, environment and source pins must be recorded before invocation.

Qualification once: one core child followed by one checker child, sequentially on CPU 0; CPU 60 s / wall 90 s / outer 105 s, the same 512 MiB limits, 4 MiB per output and 16 MiB total. No overlapping scientific CPU0 event. If the core fails, do not fabricate a checker result or rerun. Keep all process receipts, partial files, errors and work prefixes.

Record separately: core child CPU/wall/RSS; original-byte and IEEE qualification; sixteen saved-exact-value comparisons; parent validation and complete managed-event CPU/wall/memory. Outer `wait4` costs include child serialization/sync omitted from inner stage timestamps. Do not label cgroup `memory.peak` as RSS or add subitems twice. Compile cost is separate. Compared algorithms can have different inputs/work scopes; no unqualified speed claim follows from just the core timing.

## Meaning of success

Success is a conservative SSE check on the original exposed panel, without changed coefficient bytes. The separately completed 96-forward native CE result is retained for the same model/input; no new CE evidence is generated. This check grants no current model execution, installation, export, adoption or payment capability and establishes no new blind confirmation or foundation-model result.

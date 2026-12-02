# Bound canonical Neuron export qualification

Base: `b3c4790a8589c054bb62aa6796d662447db9b6cb` (PR #7949).

The canonical export now requires a persisted V2 runtime binding, a completed
witness commit, and a current independent witness equal to the journal anchor.
It verifies the committed native configuration, predecessor and replayed
projection count before publishing the V1 checkpoint DTO. The former raw public
helper is crate-private and consumes the bound identity. V1 wire encodings and
checkpoint digests are unchanged; the projection count is private replay context.

## Original failures and fixed result

- Original base plus the first five regression tests: **0 passed / 5 failed**.
  Both configured nextest attempts failed. These are behavioral failures, not a
  compiler-only demonstration. See `hepta-pouw-runtime-84ee-original-tests-e2.log.gz`.
- An earlier harness compile failure caused by an ambiguous `assert_eq` import
  is retained separately in `hepta-pouw-runtime-84ee-original-tests.log.gz` and is
  not counted as a product counterexample.
- Final source before required fix/fmt: `just test -p codex-hepta-neuron`:
  **166 passed / 0 failed / 0 skipped**. Six runtime export tests plus one
  protocol identity test were added to the 159-test base.
- Then `just fix -p codex-hepta-neuron`, `just fmt`, and `git diff --check`
  exited zero. No tests were rerun after fix/fmt, following repository guidance.
  Tested and final source SHA-256 maps preserve this distinction. Fix reported
  a pre-existing type-complexity warning in `runtime_bound_tests.rs`; no strict
  warning-free Clippy claim is made.

Test host: the configured Linux `desktop` operator, isolated checkout
`/home/qian-qi/hepta-pouw-runtime-84ee`, isolated target
`/home/qian-qi/hepta-pouw-runtime-84ee-target`.

Durable execution records:

| Stage | Job ID |
| --- | --- |
| Original five regressions | `1a235038051-50d7-1b09` |
| Fixed full package tests | `1a23505ec41-50d7-1b32` |
| Required fix/fmt | `1a235073bbe-50d7-1b55` |

The fixed test log SHA-256 is
`2c77b7dc3f660da547a8bdecb3d7d931488cc98a21826bf44274a3c6f27a591b`.
Logs are stored as lossless gzip; the log hash above is the uncompressed hash.
`SHA256SUMS.json` covers every stored evidence file in this directory.

## Scope

This closes a runtime publication boundary: legacy numeric journals cannot be
relabelled as a canonical identity; pending, absent, stale or changed witness
state cannot authorize export; forged predecessor/count and stale tick results
are rejected. Saturation context survives rollover and cold recovery.

The DTO can still be manually constructed. This API does not sign arbitrary DTOs,
provide atomicity across independent writers, grant FinalUse, authorize rewards,
or establish scientific learning benefit. It observes the independent witness
at export time; later witness changes remain possible. The removed public helper
is an intentional Rust source API tightening, not a wire migration.

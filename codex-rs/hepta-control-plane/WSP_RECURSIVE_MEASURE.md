# Complete-path recursive Q32 measurement

This module evaluates a declared finite complete-path measure for parent and candidate values. It preserves the recursive clipped utility on each path before taking the weighted expectation. Root-level results remain available so a positive pooled mean cannot hide a harmed root.

## Contract

The separately versioned `hepta.wsp.complete-path-root.q32.v1` contract leaves the existing HWPSME02 measurement unchanged. It accepts at most 512 roots, 4,096 paired paths and 65,536 arm events; each path contains 1–512 events. Conditional path masses share an exact denominator, and positive integer root weights form an explicitly registered measure. The mass bounds are 2^24.

Aggregation retains exact i128 weighted numerators. Directed lower and upper Q32 bands are applied after aggregation. Parent–candidate differences are formed before rounding. Shards must cover each original root/path pair exactly once and retain the same context, law and cost bindings.

The context binds owner, objective, coefficients, units, law, coupling, models and System/Domain/Agent/Episode hierarchy. Missing owner or price registrations reject. Scenario cost assumptions remain labeled as assumptions; a declared ledger does not establish an externally measured net benefit.

The HIA full-path and single-step entries have different identities. Single-step input rejects longer paths. An owner-port observation must match the exact input digest and numeric wire response. The trait and its tests do not authenticate a real native execution.

## Actual verification

Base: `TrillionniumFoundation/hepta-private-ci@8ff72549f6972c29fa4466e1b77be918ad353b83`.

The complete isolated checkout contained 18,380 tracked files and no missing paths. Rust 1.96.0 and the repository CI-pinned cargo-nextest 0.9.103 were used.

- `just fmt` completed before the package tests.
- `just test -p codex-hepta-control-plane --locked`: exit 0; 222 tests passed across two binaries, 0 skipped. This includes all 19 new behavioral recursive-measure tests. The observed command took 169.177 seconds including compilation; test execution took 1.037 seconds.
- `just fix -p codex-hepta-control-plane --locked`: exit 0, 100.644 seconds. It removed two last-use clones in tests. All production source bytes remained identical to the tested bytes. Per repository guidance, tests were not rerun after this fix.
- Cargo.lock remained unchanged. Clippy still reported existing dependency/control-runtime warnings and one nonblocking `cloned_ref_to_slice_refs` suggestion in the new tests.

The commit sequence separates types/context binding, owner/scalar binding, exact aggregation, initial aggregation tests, and remaining boundary/owner tests. Only the complete combined source was compiled and tested; intermediate commits are review stages, not separately executed results.

Actual logs and immutable source manifests are retained in the research repository:
[WSP recursive measurement evidence](https://github.com/TrillionniumFoundation/heptatrader/tree/b1f0db62ee16c9e9f2603f7e1174227e727cc62f/research/weight_space_programming/wsp_research_5177/offline_continuation_v384/resumed_v388/v451_recursive_measure).

## Native integration boundary

The original installed HIA owner rejected the proposed buffer workload at `hia_context` with `E_HIA_SCHEMA`: its workload.v1 accepts scalar arguments. That attempt performed zero native executions and acquired zero leases. Its rejection is retained as evidence. The newer dual-buffer memory/arithmetic proof work is separate and is not installed or qualified by this module.

This layer grants no execution or adoption authority. Native authenticity, population validity, global NDU improvement, measured end-to-end cost advantage and prospective model quality remain unqualified until their corresponding evidence exists. No trading service, training HOLD, live model or scientific evaluation window is changed.

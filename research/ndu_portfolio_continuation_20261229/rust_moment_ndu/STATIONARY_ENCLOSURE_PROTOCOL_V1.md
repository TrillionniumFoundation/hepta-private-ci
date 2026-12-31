# Complete finite-model NDU error qualification, frozen protocol V1

This is a new qualification, not a reinterpretation of the failed stationary V1 run. The earlier 77 Rust tests passed; its independent SciPy check failed on 48/576 statuses, all status 5 in models 12, 13 and 14 (19/13/16 respectively). All failed points were admissible and their largest equation residual was 4.163336342344337e-17. The original status gate and failed artifacts remain unchanged.

## Immutable inputs and dependency gates

Reuse the exact original INPUTS.json, 20,921 bytes, SHA256 `2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e`, and original RUST_OUTPUT.tsv, 40,513 bytes, SHA256 `e9d69a5764074c169b356bbf340d5181bd5a638322b828c0fc6d783d8e938f04`. No new states, actions, reward samples or model selection. Eighteen four-state/two-action models, including deterministic, sparse and 1e-9 rare-outcome laws.

Dependencies are the already frozen scalar point solver, monotone-range V2 admission, scalar outward enclosure and stationary solver. Only a new child module and public re-exports are added to the stationary interface. Freeze all formatted sources, dependency identities, test/probe/reference/protocol files before execution. Run scoped `just test`, scoped `just fix` and a probe build; preserve every failure. No repeated tests solely because format/fix ran. No production policy activation.

## New native calculations

For each fixed model, run the stationary solver once with at most 1,000 sweeps and observed tolerance 1e-11. The point-solve work budget is 1,000,000 operations and 2 seconds per model. For each model evaluate exactly three cases: (0) returned value and policy; (1) the same value with all four binary action choices flipped; (2) an all-zero value anchor with case 0's policy. Each independent enclosure call has a cumulative 100,000-operation budget and 2-second deadline across all actions and all scalar point/interval computations. These are explicitly separate calls, not a claimed common budget across cases.

The new case-0 value vector and policy must exactly match the original retained V1 F64 output. The profile's V2 admission changes its identity and conservative contraction constant, not the equation or action laws. Emit 54 rows with the declared 74-field schema, including all eight action intervals, point roots and absolute error bounds, Bellman/policy intervals, complete value and policy-loss bounds, and cumulative work counts. The probe subprocess limit is 20 seconds.

## Independent reference algorithm

Use Python Decimal with 100 digits and exact `Decimal.from_float` conversion of input F64 words. For every one of 18×16 fixed policies solve the four coupled equations from both initial vectors 0 and −M/2: 576 solves, no Rust initial values. Use analytic Jacobians, partial-pivot Gaussian elimination, Newton with projection to the declared value domain, at most 40 steps and at most 25 backtracking scales per step. Accept only if the actual coupled-equation infinity residual is at most 1e-80. Initializations must agree within 1e-65.

For the 3 linear zero-risk models independently solve all 48 policy systems in exact Fraction arithmetic and require exact zero algebraic residual; each Decimal solution must agree with the rational solution within 1e-65. The second reference is a mathematical algorithm change justified by the observed failure mode; it neither ignores SciPy's old status nor changes the old result.

For scalar action comparisons use direct Decimal exp/ln/sqrt and 300 bracketed bisections on [-M,0], independently of Rust's point solver and positive-series enclosure. Cases 0 and 1 share identical anchors, so reuse their independent action roots. The comparison allowance is 1e-65, far below the expected binary64 interval widths. Decimal comparison is independent numerical validation, not a machine proof of the Decimal implementation.

## Prespecified checks

For all 54 cases check every action interval and scalar point error, Bellman and selected-policy intervals, optimal-value intervals, contraction upper bound, complete Bellman residual, selected-policy residual, greedy gap, value error and policy-loss upper bound. Exact finite-policy enumeration provides the independent optimal and selected-policy values. Bounds must remain between zero and M. All 18 normal cases must additionally have both complete value and policy-loss bounds at most 1e-8, preventing a vacuous domain-width result from passing. Deliberately wrong policies remain in the result even when their actual loss is large.

The same 576 reference solves also recheck the original retained output once. Keep original value/policy comparison tolerance 2e-9, Bellman/action/expression tolerance 2e-11, observed residual tolerance 1e-11, exact recorded F64 residual/history association, status, history length and conditional-bound comparison rules. The original V1 run remains failed; the new high-precision recheck gets a separate explicitly named outcome. No rerun of its 77 tests or original Rust probe is needed for this read-only recheck.

## Resources and records

One CPU affinity, 512 MiB address-space limit, 120-second total science deadline; no optimizer or training steps. Resource settings are read back before scientific imports. Record exact interpreter, source and binary identities, all inputs, raw probe stdout/stderr, Decimal root records, exact rational cross-checks, per-case comparisons, original-output recheck, partial files and any exception. Source and input identities are checked again afterward. An exception, timeout, missing case or failed comparison is a failed qualification; thresholds and case sets are not changed after seeing results.

Publication separates the original failed run, the new complete numerical bounds, and the new high-precision comparison of retained outputs. Neither result asserts that a learned multimodal world model is correct, that continuous-time HJB has been solved, or that neural weights globally maximize NDU.

# Exact ridge FTRL: finite arithmetic results

## Actual result

The single pre-reviewed invocation completed successfully: eight controls passed, with 84 entered and completed exact Fraction linear solves and 65 direct objective evaluations. The original operator job is 1a2bdb2782b-49c7-aef5, exit 0. It was not repeated.

These are finite algebra checks. There were zero model predictions, provider calls, Rust builds, real user tasks or production adoption events. In particular, 84 solves are not 84 production learning updates: they include full-prefix reference solves and inverse-column solves used to check the identities.

| Control | Scope | Exact solves | Objective evaluations |
|---|---|---:|---:|
| F01 | Prior inverse and minimum-value increment | 4 | 2 |
| F02 | Multi-output prefixes and zero weight | 9 | 5 |
| F03 | Regret identity and determinant product | 9 | 7 |
| F04 | Q12/Q24 scaling | 14 | 8 |
| F05 | Retained-anchor deployment gap | 17 | 9 |
| F06 | Quantization counterexample | 17 | 25 |
| F07 | Same final statistics, different ordering | 10 | 6 |
| F08 | Removal violates the append-only premise | 4 | 3 |

The general theorem remains a proof in DERIVATION_V1.md; finite enumeration is not a proof for arbitrary dimensions or data. PROTOCOL_V1.json retains the original pre-execution literals and limits. Its prospective status is part of the immutable registration, while run-v1/FINISH.json records the actual later result.

## Quantization result and its limit

F06 reproduced the predeclared exact arithmetic example with Q=4096. Eight targets alternate 5Q/4 and -Q/4 at the fixed feature [0,Q]. The hypothetical post-label quantized bias words alternate 1 and 0. Each actual integer objective comparison improves the complete anchored ridge objective by Q²/2 or Q².

The resulting hypothetical prequential loss is 209,715,200 raw squared-output units. The zero-head comparator loss is 109,051,904. Their difference is 100,663,296 = 6Q². It exceeds the naive transfer of the exact learner's log-determinant bound, as certified without numerical logarithms in the proof.

This is not a Rust Memory artifact execution or an actual serving-owner update. The result demonstrates why the signed prediction-deviation term cannot be dropped merely because quantization succeeds and the integer fit objective improves. A separate native prequential control needs its own prospective source, genuine prediction-before-label ordering and actual readouts.

F07 independently retained two target orders with identical final S, B and objective constant but prequential losses 4 and 5. Consequently final statistics or post-label candidate journals cannot reconstruct task-arrival performance.

## Evidence and cost

ORIGINAL_EVIDENCE.zip retains the original registered source/protocol, all eight result files, all complete per-control prefix streams, original operator stdout/stderr, source-review anchors and this readback's source and records. MEMBER_MANIFEST.json binds every retained member. The collector reads the original files and verifies hashes, result/counter agreement and the contiguous 84 entry/completion pairs; it does not solve another numerical problem or rerun a control.

The observed main arithmetic operation took 308599958 ns of wall time, 0.011552999999999994 user CPU seconds and 0.004954 system CPU seconds. These measurements exclude interpreter startup and exit. They include the operation's arithmetic and evidence writes and are not a model-training, optimization or speed-comparison result.

All original source bytes remain bound separately from any later repository formatting. No control is to be rerun merely after formatting. The current R09–R12 Rust benchmark remains post-label same-sample fitting with a fixed generation-one active artifact; this arithmetic evidence does not turn it into an online regret experiment.

Actual independent label/outcome validity, source-use grants, real adopted generation and later provider consumption remain separate requirements.

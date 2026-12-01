# Original Cauchy encoder qualification evidence

The frozen Rust and HIA implementations returned exactly matching features in
the first actual numerical execution. The current HIA implementation did not
show a time advantage. This directory preserves both original source epochs,
including the earlier failure before any build or numerical execution.

## Source and execution custody

| Role                                                                                                 | Exact identity                                                                                                      |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Protocol freeze, PR [#7777](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7777)    | `45f0a6017294b0e4e5242247e168b1d14862c195`                                                                          |
| Original Rust workspace                                                                              | `af4784cdbdc057e9664c48dc3033f961f758d154`                                                                          |
| HIA compiler and native runner                                                                       | `TrillionniumFoundation/Hepta@f33d8da316de8fdf27b504371f1a5310997ff548`                                             |
| Qualified executor, PR [#7786](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7786) | `06995255253d5829130f410a6344937b2006e504`                                                                          |
| Original successful run / job                                                                        | [46583946632](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46583946632) / `142425109432` |
| Earlier preflight run / job                                                                          | [46583514258](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46583514258) / `142423651000` |

The original archives are retained byte for byte, without repacking. The first
contains 395 members and 394 manifest entries; the successful archive contains
768 members and 767 manifest entries. Every original member size and SHA-256
was checked, with no missing, extra or mismatched member.

| File                         |     Bytes | SHA-256                                                            |
| ---------------------------- | --------: | ------------------------------------------------------------------ |
| `ORIGINAL_PRECHECK.zip`      | 1,237,317 | `37a17aa5852283eba0c820f0d917c8de9ecc7d22ed18e2318a90a239bbfe55eb` |
| `ORIGINAL_QUALIFICATION.zip` | 3,947,889 | `a09602ef2d386b292c94f8c17711b249ca4f845dddb04216efad291fd079b884` |

`PROVENANCE.json` also pins both complete original job logs. The archive asset
exceptions name exactly these two paths; the repository's 512,000-byte default
and existing checker/workflows remain unchanged.

The first source epoch `a5e971e` stopped at the research format check with empty
`counts_completed`. It did not build Rust, fetch/build HIA, run unit controls or
execute numerical cases. The qualification directory uses Rustfmt's default
edition 2021, while injection into the original workspace uses edition 2024;
their function-import ordering differed. The correction used the same fully
qualified function call and retained access to the freeze ancestor. No
arithmetic, input, control or budget changed. The old failure is retained.

## What the successful original run established

The inputs are the unchanged first 64 training-prefix vectors and four fixed
synthetic vectors. Prefix batches contain 1, 8, 32 and 64 rows; the synthetic
batch contains four rows. These total 109 row positions in one pass, including
repeated training-prefix positions. Each implementation made 763 positive
physical forwards: 109 cold, 109 warmup and 545 warm measured forwards.

Rust retained all 763 full output records. Native HIA retained 6,976 complete
feature words in each of the cold and warm snapshot phases; its source-pinned
child compared the full-buffer digest on every warmup/measured iteration and
reported no mismatch. Both snapshot phases matched every corresponding Rust
word, native input/feature digest, encoder identity, generation and ordering.
The native arithmetic itself does not authenticate these identities; the
frozen ingress and actual byte readback supply that research binding.

All fixed controls passed: 10 actual native SIGABRT refusals, 8 real owner
refusals, 8 ingress refusals, 3 canonical-artifact refusals and 3 frozen unit
controls. The late invalid-pixel case retained exactly the first complete
Rust-equal row and untouched remaining fill bytes, without accepting the batch.
The original crate ran **239 tests, 239 passed, zero skipped, zero retries**.
Tests preceded scoped fix and both workspace format commands. All three source
trees remained clean, and no tests followed fix or format.

The fixed pixel-Q24 lattice permits exact cancellation of `2^40` from squared
distances and the median scale. With `Q = 2^24`, integer scale `S` and distance
`D`, the output is `floor(Q*S/(S+D))`. The positive denominator is at most 32768
and numerator at most `2^38`, so admitted checked-i64 evaluation agrees with the
original positive-i128 floor. This conclusion is limited to the frozen lattice
and representation; it does not extend to arbitrary Q24 vectors.

## Observed costs and their limits

Warm phase values below are total measured time divided by the five measured
repetitions and row count. The one warmup is excluded from these kernel/owner
figures and remains included in the separate process costs.

| Batch       | HIA FFI µs/vector | Rust Driver µs/vector | Rust full owner µs/vector |
| ----------- | ----------------: | --------------------: | ------------------------: |
| Training 1  |          117.1742 |               13.4852 |                   15.4428 |
| Training 8  |          112.1202 |               13.4876 |                   15.8661 |
| Training 32 |          112.7552 |               13.7699 |                   15.9918 |
| Training 64 |          112.5841 |               14.1535 |                   16.3686 |
| Synthetic 4 |          113.8409 |               13.8764 |                   15.9456 |

For the 64-row warm phase, native outer wall time was 140.294156 ms and child
CPU was 136.905 ms. Rust outer wall time was 63.994420 ms and child CPU was
33.455 ms. Both contain one warmup plus five measured passes. Native FFI timing
excludes child startup, mappings, buffer reset and hashing. Rust owner timing
includes validation, feature hashing and shared feature construction; Driver
timing records the original arithmetic. These scopes differ. The observations
provide no HIA time advantage in this configuration and no statistical speedup
claim; they are not a general comparison of all compiler configurations.

The original Rust workspace release build took 26.931761401 s wall and
40.661557 s child CPU. HIA verification, direct emission and linkage took
0.122630420 s wall, 0.082007 s Python CPU and 0.012966 s linker-child CPU. A full
Rust workspace compilation and the already loaded Python HIA compiler's one
Core build are different preparation scopes; their ratio is not a training
speedup. The HIA artifact is 17,856 bytes with 6,756 bytes of machine text.

The qualification runner reached its success marker in 57.927233441 s, using
0.639263 s own CPU and 85.065038 s child CPU, including repository gates. That
marker precedes final diff capture, manifest writing and artifact upload. CI
checkout/tool installation is outside its clock, and checkout CPU was not
measured. All cold/warm observations and raw component costs remain in
`RECOVERY_RESULT.json` and the original archive. No CellHead was evaluated.

## Recovery without executing a model

Run `python3 -B qualification/hia-cauchy-evidence-20261201-fadf/recover_verify.py`.
The standard-library verifier checks both archives/logs, all 1,161 original
manifest entries, source and executable identities, complete numerical
readback, control outcomes, counters and tool ordering. It performs no build,
model execution, data draw, fitting or final scoring. The retained
`RECOVERY_RESULT.json` is an actual successful invocation, not a proposed check.

This closes the source-bound numerical execution stage for this operator. It
does not establish general backpropagation replacement, learned circuits,
cross-teacher model synthesis, production backend adoption or useful-work
reward authority. The original frozen experiment and qualified source are not
modified by this evidence-only branch.

# Exact-source full-phase replay plan

Prepared 2026-12-04 (America/New_York). Authorization: current research continuation; execute only after the distinct reset-mixture task has confirmed real CUDA computation, reached terminal status, and had its artifacts collected. No historical request is resumed or resubmitted.

## Frozen source and identity

- Local source: `/tmp/hcsn_20261204/cloud/fullphase_65003_benchmark.py`.
- Original size: 452624 bytes.
- SHA256: `8842d2a7864199d5f37dd19da57cd12b7a32815d5eca6c3dbaf14d0b30de1f18`.
- Proposed new task: `hcsn-fullphase-recovery-65003-20261204-v1`.
- Fixed provider/account: Kaggle / qiqian, selected only following actual CUDA success on the preceding, separately authorized scientific task.
- Requested accelerator: T4. No CPU fallback; no account rotation.
- Timeout: original 600 seconds, not enlarged.
- Artifacts: original `result.json` and `predictions.npz`, collect cap 67108864 bytes.
- Network disabled; private notebook. Embedded public PenDigits development data; no private research inputs beyond this user-authorized implementation.

The exact source binds **one seed, 65003**, and eight arms. It does not execute all three seeds, and one successful replay cannot be reported as a completed 24-run study. The original 65017 source has a different hash; the 65029 source has not yet been recovered or executed in this continuation.

## Original study contract recovered from executable source

The packaged META binds original protocol SHA256 `8fcfd3eb6f2a2ffaa0f8a4d40f879e21c6d0c0ec75614069669dc76f1649e584`, the historical input archive SHA256 `1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`, all fixture-array hashes, and the exact three module hashes. Original prose protocol bytes were not recovered from the published PR; the complete executed source, its metadata, embedded data, operators and checks were recovered and independently hashed. This document states the recovered executable contract, not a claimed verbatim copy of that prose protocol.

- Same official training partition: 7494 examples, split into fixed 6744 fitting and 750 validation rows.
- Same historical official test cohort: 3498 examples. It was exposed in prior research and is a development benchmark, not a new holdout.
- Same fit-only normalization and exact retained split indices.
- Eight arms: plain_exact, plain_RK4, additive_native_RK4, price_conjugate_exact, plain_exact_short, plain_exact_even, tanh_tied_bias, tanh_full_bias.
- Circle width 24, two-dimensional phase messages; tanh width 37.
- 2194 parameters except tanh_full_bias with 2230; this difference is explicit.
- Adam learning rate .003, 128 updates, batch size 192, gradient-norm clip 1.0; all arms use ordinary BP.
- Shared precomputed minibatch draws, generated from seed+200000; constructors cannot change explicitly shared initialization.
- Validation checkpoints 0,16,32,64,96,128; thresholds .80 and .85 fixed in advance. No early-stopping/selection of test-favored checkpoints.
- Official test only at update 128. Failed gates and incomplete arms are retained.
- FP32 learning, TF32 disabled. Fixed token duration 1.1107207345395915, native rate .9411729963487588, 23 RK4 substeps. Final same-weight 46-substep checks remain in place.

## Required device and budget gates

The unchanged source checks CUDA availability before loading the training tensors and never falls back to CPU. Actual-device preflight performs a CUDA matrix product with expected scalar 10416, records device and framework versions, and checks the price tables, inverse table, canonical flow, gradients and all models on the actual device. The priced flow remains a QIF-conjugate alternative, not an exact solver for the old additive-price ODE.

Synthetic timing uses no dataset labels: batch 192 and sequence length 8; five optimizer updates per arm with the first two discarded as warm-up; a 512-example inference timing. It estimates 128 updates plus six validation checkpoints, final test and the RK4 half-step verification. The unchanged gate is

`2 * sum(per_arm_estimated_runtime) + 60 < 600 seconds`.

If it fails, the source emits `PREFLIGHT_ONLY_BUDGET_INSUFFICIENT` and returns before training. This is a refusal under the original budget, not an accuracy result. The estimate is not a deterministic deadline guarantee; a provider timeout remains a real incomplete run. No threshold, source, learning budget, resolution or assertion is relaxed.

## Evidence handling

The two original attempts (sunfo seed65003 and tomas seed65017) ended provider ERROR with CUDA unavailable. Their exact SHA-verified logs and the device-only CPU-environment diagnostic remain in the repository's reports/historical_fullphase directory. A successful future qiqian replay will not erase or relabel those failures, and does not retrospectively explain their cause.

All new control requests use stable unique operation keys and keep the same new task/provider/account identities after possible dispatch. Record the T4 plan, normalized provider accelerator/image intent, actual CUDA work, each terminal result, artifact digest and resource disposition. Returned artifacts may exceed the repository's single-blob size limit; preserve full originals and use the repository's existing lossless chunking/manifest convention if needed, rather than changing that gate.


# Adapted Torch-only CPU qualification

## Observed result

**49/49 checks passed** on CPU, with a terminal runtime state of `succeeded`, exit code `0`, no timeout, no retry and zero stderr bytes. The full 34,129-byte original stdout was collected with continuous byte cursors and matched the SHA-256 of the remote result file. No numerical test was rerun while packaging this evidence.

This is **adapted Torch-only verification**, not unchanged execution of the original four SciPy-dependent `unittest` methods. It does not execute the HX renewal, theta memory or HX readout qualifiers. GitHub Actions run [52471737049](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52471737049) remained `queued` with no conclusion or artifacts at `2026-12-29 07:32:08 UTC`; no CI completion is claimed.

The frozen source commit is [`1466940fc26191200410096cf40a2a9f9c02e963`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1466940fc26191200410096cf40a2a9f9c02e963). The actual environment was Python **3.12.3**, NumPy **2.3.5**, Torch **2.9.1+cpu**, one Torch CPU thread. This differs from the queued CI workflow's Torch **2.7.1** pin. No package was installed or replaced, and SciPy was not imported remotely.

## Coverage and tolerances

| Check group | Count | Maximum observed absolute difference | Declared condition |
|---|---:|---:|---|
| F32 five-coefficient maps and four invariant-box vertices | 15 | 4.6913534168524507e-08 | `rtol=2e-6, atol=2e-6` |
| F64 five-coefficient maps and four invariant-box vertices | 15 | 1.7208456881689926e-15 | `rtol=2e-11, atol=2e-11` |
| F64 Jacobian vs independent Torch matrix exponential | 7 | 2.9420910152566648e-15 | `rtol=2e-5, atol=8e-8` |
| F64 complete 2×2 Hessian vs independent Torch matrix exponential | 7 | 1.1967871138551800e-11 | `rtol=2e-5, atol=8e-8` |
| Long-interval `gradcheck` and `gradgradcheck` | 2 | Both returned true | `eps=2e-5, atol=2e-8, rtol=2e-5` |
| Extreme-duration finite value/Jacobian/Hessian, F32 and F64 | 2 | All entries finite | `drive_pre=-4`, `time_pre=0.2`, duration range `[1e18,1e20]` |
| Deliberately incorrect coefficient rejected by comparator | 1 | Injected error `0.01` rejected | F64 comparison above |

The 15 fixed coefficient references are the Cartesian product of durations `0.05, 1, 100, 1000, 10000` and drives `-4, 0, 4`. Each case checks all five coefficients. The extreme-duration cases use the actual sigmoid-selected duration inside `[1e18,1e20]`; they check finiteness and do not claim matrix-exponential accuracy at the endpoint `1e20` or over every input in that range.

Jacobian and Hessian checks concern the declared weighted scalar of the five coefficients, with weights `[0.3,-0.7,1.1,2.3,-1.9]`, differentiated with respect to `(drive_pre,time_pre)`. They cover seven F64 points, including the equal-rate crossing and both neighboring sides, plus a long interval. The matrix-exponential path shares the actual channel function but independently integrates its generator; this does not separately certify all channel formulas or every network parameter derivative. The two finite-difference checks operate on the full five-coefficient vector over duration bounds `[800,1200]`.

## Frozen SciPy reference construction

`REFERENCE.json` contains all 15 F64 generator matrices and coefficient arrays, the exact comparison thresholds, the equal-rate crossing and the derivative cases. Local Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0 evaluated the explicit pinned scalar channel law and then `scipy.linalg.expm(generator * duration)`. It did not call the production affine integrator or import Torch. The crossing is `0.1513016244843296`.

For each F32 case, the runner rounds each frozen F64 reference coefficient once to F32. It compares the actual F32 result both to that rounded reference and, after promoting the actual result to F64, to the original unrounded F64 reference. Both checks use `rtol=atol=2e-6`; the reference-cast error is recorded separately. F64 references are used directly for F64 cases. No threshold was changed after execution.

`reference_builder.executed.py` is the exact historical generator source, whose SHA is recorded in the reference. Its source-extraction preamble uses the original audit workspace and is retained as provenance. Public replay uses the self-contained frozen bundle described below and does not depend on that workspace or regenerate references.

## Reproduce in an existing environment

Use an existing Python 3.12 environment with NumPy and Torch. To match the recorded run, use the versions above. No SciPy installation is needed for replay.

```bash
python3.12 replay.py --output /tmp/hcsn-torch-replay-new
```

The output directory must be absent and its parent must already exist. The helper verifies the frozen bundle SHA, materializes exact model/config/test source bytes, runner, reference and manifest into the new directory, then executes the runner with the selected interpreter, one CPU thread and a 180-second timeout. An explicit interpreter can be supplied with `--python /absolute/path/to/python`. The runner requires Python 3.12 and exits nonzero if setup fails, any check fails or the complete expected set of 49 checks is missing.

For source preparation without numerical execution, add `--prepare-only`. This helper was syntax-checked during packaging; it was not used to repeat the already completed numerical run.

`BUNDLE.json` is self-contained and carries the original source paths plus exact file SHA values. `runner.py`, `REFERENCE.json` and `MANIFEST.json` outside the bundle are byte-identical review copies. The original `test_long_duration.py` is included for identity and comparison only; it is not imported or executed by this adapted runner.

## Evidence files and redaction

- `RESULTS.json`: all 49 original check records, full values, tolerances, environment, hashes and result counters.
- `stdout.log`: the complete output, including all check records. Its numerical contents are identical to `RESULTS.json`.
- `stderr.log`: complete empty stderr.
- `EXECUTION.json`: terminal runtime state, continuous log byte offsets, full-output and durability flags, raw and public result SHA values, source binding and the separate queued CI snapshot.
- `MANIFEST.json`, `REFERENCE.json`, `runner.py`, `BUNDLE.json`: frozen replay inputs.
- `SHA256SUMS`: byte identities of this public evidence package.

Only the host account prefix in `environment.python_executable` was replaced with `/home/<operator>` in the public result/stdout. Every check, failure field, numerical value and explicit rejection control is retained. Internal launch nonces and unrelated runtime handles are omitted from the execution receipt.

The unredacted remote result and complete stdout SHA was `773f58b1a5c1fe5db8a403bc7d4579ce3a8927fc9c7fedacebd9fa1a02a44261`. The public result/stdout SHA is `124f419f38ecdaf7a088b75363cf0b08cf17401f3f734cf3da6a9e0dd3fcc895`. The difference is solely the declared path-prefix redaction, which was verified to leave the entire `checks` array unchanged.

The runner SHA is `c82b1b65803f5b40064d4664c7a44b2f450f0e53f4b2f9c0aceacf6fefd74ae1`; the frozen reference SHA is `de45aaeda4db2b89a5373cdbb357ef557d34b1bf5c6ad0a064decc516f19598b`. The actual model SHA is `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`.

## Interpretation

These bounded checks establish actual Torch execution of the long-duration stabilization and its stated numerical derivative controls on the pinned source. They do not establish unchanged CI success, GPU behavior, a rebound HIA profile, multimodal quality, all-time mathematical correctness, or a training-speed advantage. The script body took approximately `1.521728` seconds including imports; transport and queue time are excluded, and this is not a benchmark against another architecture or training method.

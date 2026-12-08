# Independent verification of the post-fit affine edits

`verify_postfit.py` completed successfully on the saved artifacts. It replayed
all **60 FP32 candidate heads** on the original validation membership, checked
the minimum serialized validation-MSE choice for every encoder, and replayed
all **15 selected test predictors**. Maximum disagreement with saved validation
and test logits was exactly zero in the executing FP64 NumPy environment.
Every stored weight and bias had the declared shape, finite values and FP32
dtype. No candidate, body, label or saved result was changed; no head was fitted
again. The verification result and its source hash are in
`postfit_results/POSTFIT_VERIFICATION.json`.

The feature function is the existing independent NumPy implementation. This
verification reuses it; it is not a third independent body implementation. The
same pass also applied the original stored heads to the replayed test features
and compared with the original CUDA predictions: maximum logit difference was
`1.07173e-5`, with **zero changed original decisions** across all fifteen models.

## What the edit changed

All rows below average the three fixed seeds. These are descriptive results on
the already inspected benchmark, not a new held-out confirmation.

| Body | Original accuracy | Edited accuracy | Original CE | Edited CE |
|---|---:|---:|---:|---:|
| Phase | 67.38% | 80.51% | 1.2089 | 1.8434 |
| Leaky | 68.62% | 82.01% | 1.1763 | 1.8432 |
| Surrogate LIF | 66.62% | 70.20% | 1.0500 | 1.9672 |
| Transformer | 93.54% | 87.24% | 0.2454 | 1.7843 |
| MLP | 95.25% | 93.15% | 0.2273 | 1.7075 |

The phase body's frozen features support a much better classifier than its
original sixty-epoch head delivered. This is evidence about readout fitting and
the available features, not evidence that the phase body was trained without
BP. Leaky, Transformer and MLP comparisons remain in the table, including
degradation. All five edited families have worse cross-entropy: the new head
optimizes squared one-hot error with ridge, a different objective and score
scale from the original CE head.

Every phase and leaky selection used `lambda=1e-6`; every surrogate-LIF selection
used `0.01`; every Transformer selection used `0.0001`. MLP selected
`0.0001, 1e-6, 0.0001` in ascending seed order. The verifier recalculated the
four validation losses from each serialized head and used the earliest
minimum, without consulting test outcomes.

The new process reports 2.636 seconds of whole CPU time, covering all fifteen
models and sixty solves; its named inner categories sum to approximately 2.065
seconds. The original body-and-head training records total approximately
66.596 seconds on the earlier GPU run and remain explicitly attached to the
edits. Different devices and stages are identified; this is not a ratio proving
faster end-to-end encoder training.

## Artifact and numerical limits

The source seal binds the post-fit protocol, scientific script, NumPy forward
implementation, selected-model archive and original UCI bytes. The candidate
seal binds all sixty heads and the pre-test selection records. The result
links that seal and the test prediction archive. The verifier requires the
complete artifact matrices and checks that every pre-test record field is
unchanged in the reported result. Before/after hashes confirm read-only use.

The original `results/RESULT.json` and `results/test_predictions.npz` were not
included in the post-fit source seal. Their current hashes are recorded by
this verifier, their original accuracy is independently reconstructed, and the
old predictions are checked against the sealed model bodies. This does not
retroactively create an earlier hash or external timestamp attestation for
those dependencies. Runtime receipts remain the separate execution evidence.

Only the new FP32 heads were archived; the pre-serialization FP64 solution was
not. Without refitting, its exact original coefficients and exact reported
serialization gap cannot be reconstructed. Instead, the verifier uses each
FP32 coefficient's round-to-nearest interval to bound the possible validation
logit change and original training objective, and checks the stored head's
stationarity residual against the corresponding quantization envelope. All
sixty candidates satisfy these checks. The largest stored KKT component is
`7.35e-6`; the largest allowed original-objective difference is `4.64e-5`.
These are real-arithmetic envelopes with an explicit `3e-10` numerical budget,
not an outward-rounded interval certificate or a claim that stored FP32 heads
are the exact FP64 minimizers.

The first verification attempt stopped because comparing CUDA's original
FP32 mean accuracy with the exact FP64 fraction under a guessed `3e-8` budget
failed for one row by `3.19e-8`. That attempt is retained in
`postfit_results/POSTFIT_VERIFICATION_INITIAL_FAILURE.json`. The verifier was
corrected to reproduce the original count times the FP32 reciprocal exactly;
all fifteen original accuracy records then matched bit for bit. No candidate,
test score, or data was changed, and the verification tolerance was not widened.

## Reproduce

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  python verify_postfit.py --data /absolute/path/to/pendigits.zip
```

The command writes a new verification record only after every check passes.
It never invokes an optimizer, least-squares fit, or candidate-writing code.

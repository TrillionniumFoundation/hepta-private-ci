# Independent readout/trainer review before freeze

The exact four working-copy identities reviewed are in `REVIEW_IDENTITIES.json`; this is not a cloud execution or an approval to adopt a model. The six captured NumPy tests passed in this independent review (full output retained), and the three Python modules parsed successfully. No Torch module or training script was executed.

## Mathematics and implementation

For population-centered/scaled training features Z, the stored covariance and feature/label cross-moment produce `(Z^T Z/N + lambda I) W = Z^T(Y-mean_y)/N`. This is the stated **mean sum-of-class squared error plus lambda times squared Frobenius norm**. The bias is unpenalized and equals the training label mean; the scale floor is 1e-6. The raw surrogate formula is the same quadratic objective before its penalty term. Exact observed constant columns have zero centered covariance/cross moments, so the pre-freeze repair removes a floating cancellation artifact without changing the declared mathematical estimator.

The independent augmented least-squares test includes a separate bias column and `sqrt(N*lambda) I` penalty rows; it does not call the production normal-equation construction. Additional tests cover batching, exact constant-column behavior, Fraction active-set/KKT projection, projection distance and permutation behavior, uniform Brier/NLL, illegal labels and nonfinite input, and a separate bincount bigram reference. These establish the declared finite numerical cases, not arbitrary-feature numerical stability.

The sorted simplex projection and fixed delta=1e-6 uniform mixture implement the stated probability map. The projection renormalizes only after its probability-sum tolerance check. The post-projection probability model is a distinct function family from full-parameter softmax BP. The protocol already states that difference, the different regularizers/precision, and unequal hyperparameter candidate counts.

## Trainer control flow

The actual source creates all three models anew per seed, asserts exact state-dictionary identity and shares the same recorded window arrays. The sampler ledger records actual RNG draws and verifies each input/target window against chapter bytes. Training counts are update exposures, not independent observations.

The zero-BP arm disables every parameter's gradient, extracts the actual `hidden` output under no_grad, and checks unchanged full state hashes and absent gradients. BP arms call backward exactly 100 times, require embedding/body/decoder gradients and use nonfinite-rejecting gradient clipping. Checkpoint selections use validation Brier only.

The test batches are constructed **after all four seeds and all methods have finished selection**. Test models are independently recreated and loaded from their own recorded checkpoints with file and tensor identity checks. No trained BP state flows into the ridge encoder. Reading the complete source book and chapter identity manifest during setup is not described as a new blind test; the already-seen within-book exploratory status is explicit.

The ridge selection timing includes feature extraction, statistics, all five solves and validations, and checkpoint save. BP timing includes all updates, validations and checkpoint saves. Initializations, shared data preparation, cold reload and test inference are separate recorded components; downstream end-to-end cost claims must include the applicable components, not just the solve timer. Per-seed partial records and the exception/finally path preserve completed work and failure stage. No full-workload timing or 600-second success is inferred from this source review.

## Pre-freeze finding requiring an evidence-contract correction

The inspected protocol promises privately retained **per-example outputs**, but the inspected `Metrics.add` stores only aggregated values and a digest; the inspected trainer does not persist the per-target Brier/NLL sequence. This is an evidence-retention mismatch, not a disagreement with the ridge formula.

The owner acknowledged the issue and plans compact test target/prediction/Brier/NLL/correctness/chunk arrays for selected checkpoints (12 neural arms + 4 matched-window bigrams + one shared full-train bigram), while keeping validation candidates at aggregate+digest scope. Such a change needs its own exact-byte review; it is not claimed implemented or tested by the six-test snapshot here. Retaining all 256 probabilities is unnecessary for this limited correction and would risk the artifact size contract.

No source under `natural-text-zero-bp-review/` was edited by this reviewer. The first review-receipt builder had a local Path-indexing typo after the tests; its test logs and explicit recovery record are preserved. The corrected read-only receipt builder reran the same captured six tests and exited zero. That operational issue did not run or alter the scientific experiment.

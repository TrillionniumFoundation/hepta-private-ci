# Fixed-hidden ridge readout diagnostic

**Preparation only: no real-audio ridge fit or new development evaluation has run under this protocol.** This diagnostic was designed after the stage-one and stage-two development results were observed. Those same development splits therefore remain exploratory; they are not an independent test.

The question is whether the existing 12-dimensional population readout contains usable digit information that the short-budget joint optimizer did not extract through its original head. For each fixed seed `271`, `577`, and `911`, exactly two hidden states are admitted: the original seeded initialization and that seed's already sealed final stage-two checkpoint. Both receive the same fixed supervised ridge procedure. There is no feature, seed, head, regularization, or endpoint search. Historical test inputs are neither included nor admitted.

## Exact operation

The model remains the fixed waveform frontend, learned encoder architecture, complete two-layer density/age/boundary population, analytic C/h readout, and original linear head. This pass freezes all 174 encoder/controller raw parameter slots. It **replaces all 130 existing head slots**, including the original random head of `initial_hidden`; `stage2_hidden` likewise has its previously trained head replaced. Per-group canonical array hashes verify that every hidden value and dtype remains unchanged.

Input normalization is the exact sealed stage-two 16-band calibration normalizer, with its original floor `1e-6`. It is independently recomputed from the combined 300 old-calibration and 480 new-calibration records and required to match. This is separate from the following readout-feature normalization, which is fitted anew on the 780 calibration feature rows for each fixed hidden state.

For feature matrix F, its calibration component mean μ and population standard deviation s with floor `1e-8`, set Z = (F − μ) / s. With Y the ten-class one-hot matrix and calibration mean ȳ, the single fixed solve is

```text
min_A  (1/n) || Z A − (Y − ȳ) ||_F² + 0.001 ||A||_F²
```

The implementation uses one Cholesky factorization of `Z.T @ Z / n + 0.001 I` and two triangular solves. The intercept is unpenalized. Standardization is folded back into the original head:

```text
head_weight = A / s[:, None]
head_bias   = ȳ − μ @ head_weight
```

Thus future inference needs neither an additional feature-normalization layer nor a changed model structure. The folded and standardized scores are checked on every scored panel. All 304 raw parameters remain in the original checkpoint schema. The output values are real classification scores, not guaranteed probabilities; softmax cross-entropy is reported, but is not the objective fitted by this diagnostic.

This is supervised, label-target linear regression. It uses no BP within this head-only pass, but it is **not the strict WeightCode main protocol** and does not make the previously trained hidden representation BP-free. The direct solve also does not prove that arbitrary full-network training can be compiled analytically.

## Data order and failure behavior

Each seed has a separate scientific invocation. Both candidates use only old/new calibration features and labels. Their full checkpoints, base snapshots, ridge coefficients/statistics, calibration features, normalizer, and source/native identities are sealed before either development panel is decoded. A missing seal, a one-candidate seal, or a changed sealed checkpoint rejects development access.

Development arrays are decoded once per panel after the complete two-candidate seal; both candidates are scored once on each panel. Calibration predictions reuse the already computed calibration features, and their score metadata explicitly says so. Complete feature rows, logits, labels, speakers, and record identifiers are retained for independent recount. No candidate is substituted after seeing a score or numerical failure.

The fixed fine-grid diagnostic uses the first eight old-calibration and first eight new-calibration records, without their labels. It runs for both sealed heads, using the existing 64-active-cell/120-age-bin fine reference. It reports the inherited continuous numerical limits, logit RMS difference, and argmax disagreement. A potentially large folded head can amplify an otherwise small feature discretization difference. The reported exact-arithmetic bound is `logit_RMS <= sqrt(12/10) * feature_RMS * ||head_weight||₂`; observed floating-point discrepancies are retained separately.

**Legacy-field clarification:** `numerical_checks.fixed_mesh.limits` copies the old stage-one mesh limit object, including its old `initial_failure` text. That text is not an instruction to execute an extra initial fine-grid gate in this diagnostic. The new `fixed_mesh.timing` field and this runner govern execution: the one fixed mesh diagnostic per candidate runs after both candidates are sealed, and does not select, retune, or replace either candidate. There is no additional pre-fit fine-grid run.

Source/role mismatches, invalid inputs, nonfinite arithmetic, failed factorization, failed fold equivalence, or numerical exceptions produce a failure receipt with the current phase, candidate/panel, actual CPU/wall, and retained checkpoint inventory. Completed predictions and seals remain on disk. A failed factorization does not trigger another regularization value or a least-squares fallback. An existing output directory is rejected without overwriting its evidence. Storage failures cannot guarantee a writable receipt.

## Costs and interpretation

Only the original three-helper C backend is used. The newly developed complete-step C implementation is not imported or substituted. Every seed includes a fresh compilation, with compiler child CPU, loading, input/model preparation, all feature construction, one solve per hidden state, artifact I/O, scoring, and both fixed mesh diagnostics accounted separately. The complete workflow clock includes parent and reaped child CPU, including imports after its initial clocks; interpreter startup before the clocks and final clock serialization are excluded.

The stage-two-hidden result carries its seed's **actual preceding stage-two fit CPU and complete workflow CPU/wall**. Earlier stage-one workflow cost is retained as already-spent development evidence, while being distinguished from a weight dependency: stage two was separately initialized, rather than continuing the stage-one weights. Initial-hidden does not inherit BP-trained weights, but this does not erase the research and model-design costs already incurred. A millisecond-scale linear solve alone cannot establish an end-to-end training-time advantage.

The interpretation is deliberately limited:

- Improvement over the old head on the same fixed hidden representation would support a readout-optimization or conditioning explanation, subject to the changed head objective and this fixed ridge regularization.
- Poor calibration performance would show a limitation of this fixed regularized linear readout on these particular hidden features. It would not prove that no other representation, nonlinear readout, or full-network training could succeed.
- High calibration accuracy with weak development accuracy would reveal a generalization issue in this setting, rather than establishing successful replacement of joint training.
- Comparing initialized-hidden and stage-two-hidden under the same ridge rule helps separate their available readout information. The already observed development data and three fixed seeds do not constitute a fresh generalization benchmark.

The report retains raw and standardized feature spectra **and the actual regularized system's condition number**. In exact arithmetic each standardized column has variance at most one, so the regularized Gram condition number is at most `(12 + 0.001) / 0.001 = 12001`. A poorly conditioned unregularized design is not described as failure of this positive-regularized solve. The folded head can still amplify perturbations through small original feature scales; the conditioning bound does not remove that risk.

## Preparation evidence

[SYNTHETIC_VALIDATION.json](SYNTHETIC_VALIDATION.json) records two independent augmented least-squares checks with an unpenalized intercept. Ordinary features and rank-deficient/constant/near-zero-variance features both passed. The largest scaled coefficient discrepancy was `8.1401e-15`; the largest folded-score discrepancy on separate synthetic rows was `3.9486e-16`. Direct folded and standardized ridge objectives agreed at reported double precision. Hidden-byte identity and 174/130 parameter counts passed.

Synthetic failure checks covered invalid feature/label inputs, failed factorization without fallback, premature or tampered development access, invalid-seed and source-mismatch driver receipts, preservation of an existing output, and compiler nonzero/timeout evidence. They decoded no real audio arrays, invoked no native model or actual compiler, and performed no real-audio fit. Their utility cost, including imports, was 2.131555 parent CPU seconds and 0.588415 wall seconds; it is preparation cost, not model-training performance.

## Prepared execution interface

The overlay is combined with the unchanged original four-input mother archive by its exact SHA, preserving relative names and prohibiting source overwrites. Its builder verifies member identities and original input bytes without decoding arrays. `SOURCE_MANIFEST.json` binds the executed legacy, helper, and new source roles; the broader `DELIVERY_MANIFEST.json` also binds reviews, validation, protocol, transport builder, and all prior scientific records.

After root review, immutable publication, and an explicit scientific greenlight, the fixed invocation form is:

```bash
python -B audio_population/head_ridge_diagnostic/run_head_ridge.py \
  --seed 271 --data inputs --output /tmp/new-ridge-output \
  --build /tmp/new-ridge-native
```

The seed is restricted to the fixed set, with all three intended to run in their declared order. This preparation document does not authorize or report any of those scientific executions.

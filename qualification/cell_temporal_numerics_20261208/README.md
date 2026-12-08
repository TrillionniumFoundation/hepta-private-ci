# Stable coarsened NLL for the actual temporal kernels

Base: `bd2442cc15755eb5c79178181706693a638e3a9d`. This is a numerical correctness repair to the checked-in PRED-1 Model and its CfC subclass. It changes neither their recurrence equations nor the Adam update rule, ownership, activation, evaluation thresholds or available cell lineages.

## Reproduced failures

The fixed plan was written before the first probe. Each probe calls the real model's forward and backward path with zero model tensors except the final logits bias. The scalar oracle is independent of the implementation.

| Input and label | Original result | Correct result after repair |
| --- | --- | --- |
| Logits `[40, 0]`, first category allowed | Loss 0; bias gradient `[0, +4.248354255291589e-18]` | Loss `4.248354255291589e-18`; equal negative/positive gradients |
| Logits `[1e16 + 4, 1e16]`, first category allowed | Loss 0 although the representable margin is 4 | Loss `0.018149927917809738` |
| Two identical rows with finite weights `[1e308, 1e308]` | Weight sum overflows; loss and all gradients become zero | Loss `0.6931471805599453`; bias gradient `[-0.5, 0.5]` |

Read-only caller review then found that CfC overrides `loss_and_grads` and duplicated the original formula. `PLAN_CFC_EXTENSION.json` records that discovery before its three matching probes. The same failures reproduced in the actual CfC implementation. The final repair shares the loss and logit derivative through one private inherited helper; the two recurrent backward passes remain separate.

## Equivalent objective and derivative

Let A be the nonempty set of allowed categories, B its complement, and

`a = log(sum(exp(z_i), i in A))`, `b = log(sum(exp(z_i), i in B))`.

The original coarsened negative log likelihood is exactly

`L = log(exp(a) + exp(b)) - a = softplus(b - a)`.

Writing `q = sigmoid(b - a)`, its derivative is `-q * softmax_A(z)` on A and `+q * softmax_B(z)` on B. This avoids subtracting nearly equal probabilities. The code first subtracts the common maximum logit before either log mass is formed, avoiding loss of a representable margin under a large common offset. For an all-allowed label, B is empty, `b = -inf`, `q = 0`, and both loss and gradients are exactly zero; the disallowed conditional distribution is never evaluated for that row.

The sample weights are divided by their positive finite maximum before summation. This preserves their relative contributions while avoiding overflow of their sum. Invalid shapes, negative/nonfinite weights and all-zero weights are still rejected.

This is a finite-precision improvement, not a claim that every finite float input can be optimized. Differences between opposite near-maximum floats can overflow, very small relative weights can underflow, and the existing `fit_step` nonfinite gate remains necessary. Historical training trajectories can differ in their low bits under the corrected arithmetic. Previously recorded experiments remain evidence for their original source hashes.

## Actual validation and costs

- Four new PRED-1 regressions failed against the original source: 4 tests, 4 assertion failures, zero errors, 7 forward/loss calls and no fit calls.
- The first PRED-1 repair passed the original six tests and four new regressions: 10/10. This intermediate validation and its formatter result are retained as `v1_*`; they are not claimed to cover the later shared-helper refactor.
- Final source passed 14/14: those ten tests plus the existing three real Cell/SQLite/temporal integration tests and a CfC numerical regression. The existing tests include every-parameter finite-difference BPTT, training, all-allowed no-information behavior, checkpoint and optimizer continuation, real mixed-population execution, and exact SQLite replay.
- Final test wall time was `0.672643723` seconds inside the instrumented runner (`0.809286454` seconds for its command). Final calls were 426 Model and 6 CfC `fit_step` calls, all returned; these are attempted/returned method calls, not a claim of 432 nonzero optimizer updates. The intermediate 10-test stage separately made 414 `fit_step` calls. All are regression validation, not independent task-efficacy samples.
- Final tests made 965 Model and 134 CfC forward calls, with the exact per-method counts and source hashes in `final_tests.json`. One expected rejected loss call and four expected duplicate-save rejections are preserved in those counters.
- Each fixed three-probe invocation made three model constructions, forward calls and backward calls, with zero fit calls. PRED-1 before/first-after, CfC before/final-after are separately recorded; they are not pooled as independent experimental replicates.
- The actual repository formatter, exact base inputs, original scripts lockfile and frozen-artifact policy ran after each implementation stage. Final `just fmt` returned 0 in `0.236393186` seconds and left all four changed files byte-identical. No behavior test was rerun after final formatting. This was a changed-source gate in an isolated checkout, not whole-repository formatting or hosted CI.

Validation used Python 3.12.16 and NumPy 2.3.5 in the local analysis environment. This small numerical regression does not use or count as a Colab/Kaggle training campaign. The separately ongoing real-encoder work has its own provider and computation accounting.

## Evidence and reproduction

`originals.tar.gz` retains the frozen plans, probe and test runners, original and final implementation bytes, intermediate source versions, all stdout-equivalent test logs, fixed-probe JSON, formatter results and source manifests. The compact JSON results beside this document are copies for review. The archive's SHA-256 and exact bytes are listed in `SOURCE_MANIFEST.json`.

The probe runner expects the archived layout, with checked source under `repo/scripts`. Run `python3 probe.py RESULT.json` for PRED-1 or add `cfc` for the CfC path. `python3 run_tests.py RESULT` runs the final 14-test suite and records method-call counts. These commands execute validation again; reading the saved results does not.

`TemporalKernel.UPSTREAM_COMMIT` remains the historical PRED-1 origin, not a claim that the amended trainer is byte-identical to that origin. Use this repair's source manifest and commit for the actual training implementation. No historical qualification bundle was changed or promoted, and CfC's separate registry/admission and official-framework-parity work remains open.

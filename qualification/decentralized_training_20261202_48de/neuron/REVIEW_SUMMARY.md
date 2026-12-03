# Independent review of cumulative Q24 and solver comparison

## Accepted after source inspection and rerun

The cumulative residual has the correct Q24 scale: `R = Q B - A W_raw`, and `(A + dA) dW_raw = R + Q dB - dA W_raw`. The exact affine gap is the completed-square numerator divided by `Q^4`. Round the final absolute weight, not the increment. The 64-epoch Fraction rerun passed; retaining the residual matches the cumulative solve every epoch, while discarding it changes the published Q24 coefficients in 61 epochs, by at most two raw units.

The truncation tail is valid for the stated bounded successful-head comparison class: one-hot target, native output bounded by 8 in real units, and affine/native difference below `1/Q` give `18/Q + 1/Q^2` per output. The bound does not establish native execution, native overflow safety, a larger accepted V1 dataset, or task usefulness.

Adam calibration uses the separate seed 480000 and final training gap only. The four fixed evaluation seeds and heldout labels do not select learning rates or stopping. The free exact spectrum and correctness oracle are outside method clocks and proxy counts, as the method names and revised report state. Iterative methods retain FP64 master parameters; Adam also retains optimizer state. This is not recovery from published Q24 parameters alone.

## Corrected confound

The original comparison gave cumulative sufficient statistics only to the direct methods. The revised original script adds `moments_accelerated_gradient_free_spectrum` with the same Gram/RHS update and objective. This separates statistical reuse from solver selection.

The new method charges 11,424 products per epoch for statistics, 2,244 per accelerated step, 106 steps, total 249,288 under the 250,000 cap. Its final gaps are 3.5013290187180246e-6 through 1.2936288754872294e-5, compared with 0.5539767951994463 through 0.8132936679764953 for the original raw-data gradient baseline. Its final accuracy equals the direct solve for each of the four seeds. Direct solving remains more accurate for this quadratic and uses fewer proxy products, but the original full gap cannot be attributed to removing gradients.

A single revised full run, including calibration and oracles, took 0.189011164 seconds wall and 0.188831402 seconds process CPU. No general timing advantage or statistical task-quality improvement follows from these four one-shot fixtures.

## Corrected finite-to-int64 guard

The v1 `freeze()` casts a huge finite float before range checking. Both ±1e12 can cast to INT64_MIN, whose NumPy absolute value overflows, bypassing the range check. The revised function checks the rounded float against ±8Q before the cast. All existing fixture outputs remain unchanged.

`review_solver_controls.py` compares the archived v1 and current implementation against an independent Python-integer rounding reference on six cases, validates 64 exact dyadic raw-vs-moment gradient identities, checks all 256 preserved v1 epoch results excluding timing, and recomputes the new budget formula. All controls passed. These controls validate only this Python reference; they do not claim the native Rust profile had this bug.

## Integration

Apply `MOMENT_GRADIENT_REVIEW.patch` to update the existing script and report. Add the following new files beside them: `epoch_solver_budget_v1.py`, `review_solver_controls.py`, `EPOCH_SOLVER_BUDGET_WITH_MOMENT_GRADIENT.json`, `BEFORE_AFTER_COMPARISON.json`, `FREEZE_RANGE_REVIEW.json`, and `SOLVER_REVIEW_CONTROLS.json`. Keep the existing `EPOCH_SOLVER_BUDGET.json` v1 receipt unchanged. This review directory contains its identical copy for portable controls. The new main script SHA-256 is `9b77574b138cd79614b64362c88f4437d440509d3fd57913b7344d480c6a3084`; the v1 script SHA-256 is `085db6bf8c449bcfc0e0377613af9da9a9a9291e2a880a187a795997c955bf36`.

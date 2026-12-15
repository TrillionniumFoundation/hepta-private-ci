# Matched readout fitting on actual FP32 features

Declared 2026-12-05 after the primary, FP64 readout controls and first precision
diagnosis were visible. This is a new, explicitly changed numerical prior;
none of its results replace the earlier fixed candidates or protocols.

## Question and fixed candidates

Compare `hcsn`, `generic_rewards`, `generic_force` and `tanh_state_matched`
using their original saved initial hidden weights for model seeds
65201/65203/65209. Keep every architecture, fixed geometry, 8-cell recurrence,
reset/delay rule, 40-step task and original 128 training/64 validation rows.
Do not modify `model.py`, `experiment.py` or the qualified FP32 backend.
Check original initial arrays against the pinned initializer, then quantize
the hidden arrays once to FP32. Run the actual `Network32` recurrence on FP32
inputs; casting FP64 features at the end is not equivalent and is not used.
Fixed geometry is constructed by the original offline model and stored FP32.

Extract 24 final features for every arm. No direct query input, interactions,
extra feature dimensions, hidden fitting or gradient optimizer is allowed.
The original model's unused head is replaced by zeros during feature-only
inference; it has no path into any hidden update. The candidate's final head
is applied only after the declared normalization below.

## Train-only normalization and accounting

Compute each training feature's mean and population standard deviation (ddof=0)
in FP64 from the actual FP32 training features. Serialize both statistics to
FP32. An exactly zero standard deviation is replaced by one before storage;
there is no other variance floor or data-dependent tuning. Require stored
statistics to be finite and scales positive. Validation and evaluation use
those training statistics without refitting.

The actual inference feature is

    z32 = (features32 - center32) / scale32

with subtraction and division performed in FP32. The runtime prediction is
`z32 @ weight32 + intercept32`, also FP32. There are 25 supervised fitted
head scalars, **plus 48 stored training-derived normalization statistics**,
plus 240 fixed hidden scalars: 313 scalar values in the candidate arrays,
excluding shared geometry constants. This is not a claim of only 25 total
stored parameters. No feature column is removed, including zero-variance ones.

## One matched grid, chosen using actual FP32 validation

Use the ordered ridge grid `[0,1e-12,1e-10,1e-8,1e-6,1e-4,1e-2,1]` for all
twelve seed/architecture candidates. Unlike the older sum-SSE grid, this
new standardized design minimizes

    mean_i (z_i @ weight + intercept - target_i)^2 + lambda * ||weight||^2.

The intercept is unpenalized. Solve in FP64 on exactly the stored `z32`
values with SVD-based `numpy.linalg.lstsq(rcond=None)` on the augmented
system `[design; sqrt(n*lambda)*diag(1,...,1,0)]`. No separate truncated-SVD
grid, alternative solver or additional regularization search is allowed.
Lambda zero uses the solver's numerical minimum-norm solution.

After each solve serialize all 25 coefficients to FP32. Evaluate training
and validation predictions with the actual FP32 normalization and head
arithmetic. Loss is measured against the original FP64 labels in FP64; label
measurement precision does not change prediction arithmetic. Select the first
strict minimum of actual FP32 validation MSE in the stated grid. A nonfinite
serialized head/prediction is retained and marked ineligible; if no finite
grid candidate remains, stop without constructing a replacement. Solver or
state-invariant exceptions also stop and leave the partial run.

Retain all eight FP64 solutions and FP32 heads, train/validation predictions,
training losses before/after quantization, actual FP32 validation losses,
singular spectra, ranks, conditions,
normal-equation residuals, normalization statistics, dtypes and timings.
Serialize and hash all twelve selected candidates and their fit archives,
then write a complete candidate seal before generating any new population.
The fit phase never accesses original test arrays or fresh evaluation arrays.

## One separate fresh evaluation phase

After verifying all source, primary-data, fit and candidate identities, create
an exclusive fresh-data-access marker and only then generate these populations:

| Model seed | ID RNG seed | OOD RNG seed | Episodes per population |
|---|---|---|---:|
| 65201 | 65421 | 75421 | 1024 |
| 65203 | 65423 | 75423 | 1024 |
| 65209 | 65429 | 75429 | 1024 |

Use the unmodified original generator. OOD multiplies only message input
channels 0 and 2 and the original target by 1.5. Masks, queries, waiting
intervals and sequence length are unchanged. All four architectures see the
same six newly generated populations. No scores from these populations can
select a lambda, change a normalization, modify a candidate or trigger a retry.

Save the original FP64 inputs/targets, rounded FP32 inputs, all 24 selected
candidate predictions, raw FP32 final features, normalized FP32 features,
first-four final states, identities, dtypes and measurements. Probability
arms must conserve mass within 1e-4 and have minimum state at least -1e-7,
without clipping or renormalizing. The backend asserts actual FP32 rates,
solves, states, hidden features and input operations, while this runner also
asserts FP32 normalization and head predictions.

## Execution and interpretation

Use one BLAS/OpenMP numerical thread on the current CPU. Rotate the fixed arm
order by model-seed index. Record source/backend identities before fitting,
including all inherited physical-source dependencies. Do not overwrite an
existing fit directory or data-access marker. A resource recovery, if needed,
requires a separate explicit record, unchanged candidates and preserved failure.

Count model setup, FP32 feature extraction, training statistics, normalization,
all eight head solves and validation predictions, serialization, fresh-data
generation and full evaluation separately. Report whole phases after imports;
development, imports/startup and copying/publishing are outside those timers.

This tests a matched FP32 implementation and a fixed-feature supervised readout
procedure on a small synthetic task. Train-only scaling changes the ridge prior
and adds stored statistics; it is not just the earlier candidate at a different
precision. It does not train the hidden representation or establish a universal
replacement of BP. Report all architectures and seeds, even when worse. The
same new synthetic populations are shared controls, not independent evidence
for each architecture. No subsequent search on their scores belongs to this run.

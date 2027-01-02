# Frozen-candidate precision and fresh synthetic evaluation

Written 2026-12-05 after the supplementary head controls and query-interaction
diagnostic were inspected. Their tiny FP64 errors came with large coefficients
and ill-conditioned features. This experiment tests those fixed candidates;
it performs no refit, lambda selection, hidden edit or architecture search.

## Candidates and observations

Include all nine `readout_controls/control_run` candidates and all 18
`query_interaction/query_run` candidates. Duplicate/near-identical constructions
remain identified and are not treated as independent replications. Keep every
candidate and every precision outcome, including large errors or nonfinite
failures. The prepared bundle pins the original source, data and candidate seals.

For each fixed head record max absolute coefficient, Euclidean norm, the full
singular spectrum of its **training** design matrix, 2-norm condition number
and numerical effective rank at NumPy's default least-squares cutoff. No new
validation data or result changes the candidate. The spectral analysis is a
numerical diagnosis, not extra parameter fitting.

## Three precision conditions

1. `float64`: original hidden weights, fixed geometry, recurrence, final features
   and selected readout all in FP64.
2. `head_float32`: use the same FP64 features, serialize only the selected
   affine-head coefficients to FP32, then cast those values back to FP64 for
   accumulation. This isolates head-weight quantization and is not a full
   FP32 inference claim.
3. `full_float32`: input, hidden weights, initial state, stored geometry and
   feature constants, every recurrent intermediate, feature extraction,
   readout coefficients and accumulation all use FP32. The independent
   subclass checks actual dtypes of rates/solves/states/features/predictions;
   casting an FP64 output alone is forbidden.

Fixed financial geometry and tanh constants are constructed from the same
original model and serialized to FP32 once, as fixed inference tables. This
does not claim that the offline financial-contract root was solved in FP32.
The original `model.py` is not modified. Labels remain their original FP64
values in error measurements, so full-FP32 input rounding is included.

Before fresh evaluation, check the FP32 subclass on the four existing gradient
qualification episodes (seed 65199), recording output/feature error relative
to FP64 and verifying every declared dtype. Check eight FP32 tridiagonal
solves against FP64 dense solves of the same rounded matrices. Report all
probability-state drift; the predeclared diagnostic FP32 mass tolerance is
1e-4 and minimum-state tolerance is -1e-7, without clipping or renormalizing.
Passing these tolerances is distinct from accurate amplified head predictions.

## Fresh data, generated after all candidates are sealed

Map model seeds 65201/65203/65209 to fresh ID data seeds
65321/65323/65329, each with 1024 independent episodes from the original
40-step generator. Use separate OOD seeds 75321/75323/75329, also 1024 each;
multiply message channels a and b and their target by 1.5, changing their
range from [-1,1] to [-1.5,1.5]. Presence masks, query, waiting intervals and
all other generation rules remain unchanged. ID and OOD are independent
synthetic populations with these predeclared meanings.

No fresh inputs or targets are generated during candidate preparation.
Write a complete candidate/source seal, then run evaluation as a separate
phase with an exclusive data-access marker. Save all six generated datasets
and their SHA256, all predictions and MSEs, precision differences, state
invariants and actual wall times. Every fixed candidate sees the same data
as its comparators. These new episodes are fresh to this continuation but
remain a small synthetic benchmark with task-specific prior design choices.

## Accounting and claims

Cache shared hidden features for candidates with identical hidden weights.
Charge each actual encoder computation once; separately report readout
arithmetic, serialization and whole phase time after imports. Run one
BLAS/OpenMP numerical thread on the current CPU. No GPU, native Rust,
production adoption or universal low-precision stability is asserted.

A failed FP32 result remains a deployment blocker even if FP64 test error is
small. A successful new synthetic score is reported for the exact frozen
candidate and task; there is no subsequent selection of a preferred method
using this fresh cohort within this experiment.

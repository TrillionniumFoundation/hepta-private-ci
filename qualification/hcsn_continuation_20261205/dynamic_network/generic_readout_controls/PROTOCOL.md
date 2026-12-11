# Post-primary frozen generic-feature readout controls

Written on 2026-12-05 after the primary five-arm experiment and the HCSN
readout controls were observed, and before this supplementary fit or evaluation.
The original fixed lambda=.01 was diagnosed as suppressing small-amplitude
information. This is a declared follow-up to that observation, not an
independently preregistered primary experiment. No new result can change the
grid, architecture, hidden parameters, data seeds or evaluation rule below.

## Question and parity

Does the same affine-head procedure work with the two generic representations?
Use `generic_rewards` and `generic_force` from the unmodified `model.py`, with
the exact `initial_*` arrays saved by each original task-run arm for model seeds
65201, 65203 and 65209. Verify bitwise equality to the pinned initialization.
The first arm retains price-derived force but uses rewards x/M and (x/M)^2;
the second uses force H=x and these generic rewards. Both keep the original
26 active states, two delay states, eight cells, input/recurrent connections,
feature units, reset law and initial probability state. Neither changes any
hidden weight in this experiment. Each head has 24 coefficients and one
unpenalized intercept, exactly 25 fitted scalars.

Use only the saved original 128 training and 64 validation episodes per seed
to fit and select. Do not read the original test arrays in either phase. Do not
augment, standardize, whiten, center or rescale the 24 final features. The
feature-family comparison matches the HCSN readout control's grid and solver;
it does not remove the prior architecture choices or claim equal research cost.

## Six candidates, fitted and sealed before fresh data

For each of the six seed/architecture pairs extract training and validation
features once using FP64. For each lambda in ordered [0,1e-5,1e-3,.01,1], solve

    sum_i (feature_i @ w + intercept - target_i)^2 + lambda * ||w||^2.

Use `numpy.linalg.lstsq(..., rcond=None)` on the SVD-based augmented least-squares
system [design; sqrt(lambda)*diag(1,...,1,0)], with zero appended targets.
The zero-lambda case uses the solver's numerical minimum-norm least-squares
solution. The intercept is not penalized. Choose the first strict minimum of
validation half-MSE in this fixed grid. No hidden optimizer is run.

Retain every lambda's weights, training and validation predictions, objective,
normal-equation residual, singular spectrum, effective rank, condition number,
fit and validation times. Also retain the original training design's spectrum,
condition, features, hidden arrays and selected head norm. Nonfinite values
stop the phase and leave its partial artifacts; no retry or alternate solver
is selected from their outcomes. Poor but finite candidates are retained.

The fit phase verifies all primary source/data/model identities and seals its
own protocol, executable source and imported physical dependencies. Serialize
all six selected candidates, their feature/grid archives and the fit report,
then write one complete candidate seal. Do not generate any fresh episode in
the fit phase. Exclusive output creation prevents overwriting a prior phase.

## Fresh FP64 evaluation, no new fitting or selection

A separate evaluate invocation verifies the complete source, primary-data,
fit and candidate seals, then writes an exclusive fresh-data-access marker.
Only after that marker generate the following six populations using the
unmodified `experiment.data(seed, count)` function:

| Model seed | Fresh ID seed | Fresh OOD seed | Episodes per population |
|---|---|---|---:|
| 65201 | 65321 | 75321 | 1024 |
| 65203 | 65323 | 75323 | 1024 |
| 65209 | 65329 | 75329 | 1024 |

For OOD, multiply only input message channels 0 and 2 and their target by 1.5.
Presence masks, queries, waiting times and the 40-step schedule are unchanged.
Thus the message range changes from [-1,1] to [-1.5,1.5]. These meanings and
seeds match the separate frozen-candidate precision experiment. Each generic
candidate uses the same population as the corresponding HCSN/tanh comparator.
The fresh cohorts are independent RNG draws; they remain synthetic and the
task itself has been used during architecture development.

Evaluate all six selected candidates in FP64 on both ID and OOD. Save all six
datasets, full selected-candidate predictions, 24 final features, probability
invariants, MSE, state and parameter counts, timing, NPZ identity and raw-array
identities. Do not evaluate nonselected lambdas on fresh data. There is no
selection, refit or architecture change from these scores. No original test
score is recomputed or included as a fresh observation.

## Accounting and interpretation

Use one numerical BLAS/OpenMP thread on the current CPU. Report model setup,
feature extraction, head fitting, validation, serialization, fresh-data
generation and evaluation separately, as well as total phase wall time after
imports. Imports/startup and method development are outside those timers.
No GPU execution, full FP32 stability, production adoption, whole-network
training replacement or multimodal superiority is asserted.

Compare frozen HCSN and generic families only under this identical head,
information and fresh-population contract. All seeds, lambdas and failures
remain visible. Large coefficients or poor conditioning remain material even
when FP64 MSE is small; low-precision behavior is outside this experiment.

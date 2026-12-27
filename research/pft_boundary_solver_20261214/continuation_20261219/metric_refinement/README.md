# Fixed-Q refinement of the frozen Q-ray candidate

This preregistered experiment starts from the **ideal F64 delta** in the fixed
`Q_parent_gradient_RAY_CANDIDATE.npz`. It asks whether at most eight fixed-Q
steps can reduce the numerical constrained optimality bound to `1e-10` in the
**128 × 846 writable head subspace**. All 50,304 vocabulary classes remain in the
softmax denominator and calibration comparisons. This delivery contains only
synthetic execution evidence.

## Fixed mathematical problem

The complete regularized objective and curvature lower bound are

```text
F(E) = complete-vocabulary CE(E) + 0.5 * trace(E.T @ Q @ E)
Q = lambda * I + beta * P.T @ P / M
lambda = rho * trace(H.T @ H / N) / d
rho = 1e-6, beta = 16
```

H contains the original 2,048 training feature rows; P contains the original
256 protected training feature rows. The 128 protection calibration rows define
the constraints, not this quadratic penalty.

The fixed set C retains each original parent winner against every competitor
with gamma = 2 * epsilon + tau = 1e-8. Parent winners must be unique. The frozen
row representation covers writable and immutable competitors. Winners, gamma,
classes, features and all hyperparameters remain fixed throughout the run.

At each feasible E, the runner recomputes the full regularized gradient g,
forms V = E - solve(Q, g), and projects V onto C in the Q metric. Feasible V
bypasses the projection solver at zero projection gap; its feasibility check
still costs time. Otherwise the fixed projection settings are penalty 1,
at most 1,000 iterations, and gap tolerance 1e-12. A verified strict zero anchor
is preferred; failing that, current E must be strict. No constraint is relaxed.

The actual CE is then minimized on E + alpha * (projected - E), alpha in [0, 1],
using ray gap tolerance 1e-14, zero position tolerance, and at most 100 iterations.
The actual final matrix is rechecked. Negative slack, unclosed ray gap or
inconsistent objective evaluation rejects the update and retains the preceding
verified state. Negative slacks are never clipped.

A nonconverged projection also retains E. Its nonnegative multipliers may
still give a useful CE bound, which is recomputed at that retained E.

## Full writable-head bound and raw gradient

At feasible E, for any nonnegative mu, define actual slack s and residual
R = g(E) + A.T @ mu. The mathematical bound is

```text
F(E) - min_{X in C} F(X)
    <= 0.5 * trace(R.T @ inverse(Q) @ R) + dot(mu, s).
```

The runner evaluates the zero-dual bound and, when nonzero, the latest projection
dual. A fixed rule uses the smaller valid bound and records both. Projection mu
already includes the ADMM penalty scaling. Gradient, slack and adjoint used
together always belong to the same actual saved point.

A nonzero raw objective gradient is compatible with an active constrained
optimum. A ray gap alone does not establish the full writable-head bound. All
reported gaps are floating-point numerical diagnostics; the implementation does
not enclose roundoff through directed rounding.

## Incremental cost and one final F32 update

The starting Q direction and its scalar solve were computed in the preceding
cache run. They, original feature extraction, and model preparation are
**excluded from all refinement timers**. The previous cache cost is copied
separately as provenance; it includes both old comparison directions and must
not be attributed entirely to Q initialization.

Current timings include admission, Q proposals, projections, gradients/gaps,
scalar solves, raw state writes/readback, panels and the final artifact.
Proposal factor/solve counts are separate from Q validation, the parent oracle,
matrix-gap calls and projection iterations. The frozen helpers may factor Q
internally; their time is included in total wall/CPU costs.

All iterative E, gradients, slacks and multipliers remain F64. After the loop,
the pinned F16 parent rows are lifted exactly to their F32 runtime values.
One F64 addition followed by F32 storage produces the final artifact. Its
effective delta is evaluated separately. If it has negative cached-feature
slack, its constrained bound is null; only an unconstrained zero-dual diagnostic
is supplied. No model is physically installed or forwarded.

## Outputs and failures

- `STATE_000.npz` and subsequent states contain raw F64 E, full objective
  gradient, actual slacks, selected multipliers and latest projection multipliers.
  Each write receives exact dtype/shape/byte readback.
- `IDEAL_REFINEMENT.json` records every state, step, gap, raw gradient norm,
  projection/ray termination, slack, array commitment and timing.
- `Q_METRIC_REFINED_RAY_CANDIDATE.npz` contains ideal `delta`, ordered
  `classes`, F32 `installed_rows` and F64 effective `installed_delta`.
- `METRIC_REFINEMENT_RESULT.json` includes separate ideal/final-rounding
  diagnostics, full-vocabulary panels, identities, sizes and environment.
- `FAILED.json` records exceptions, stage and state files present; presence
  alone does not establish that a state's readback completed.

`complete: true` means the registered procedure produced a report.
`refinement.full_gap_target_met` separately states whether the numerical
scientific target was reached. A retained-state artifact never turns a failed
projection, ray failure or exhausted step limit into a successful refinement.

## Synthetic validation

Six tests passed locally: independent full-vocabulary interior and active
optima, same-point bound/infeasibility checks, projection exhaustion, one-time
F32 rounding, and full synthetic admission/state/artifact readback. The
integration case writes only tiny synthetic caches and a synthetic F16 head.

| Synthetic case | Steps | Initial full gap | Final full gap | Final raw gradient norm |
| --- | ---: | ---: | ---: | ---: |
| Interior, no projection | 2 | 1.1100527551e-3 | 2.1339633662e-12 | 5.8432367855e-6 |
| Active boundary | 2 | 3.8852142953e5 | 1.7184626353e-13 | 0.8589642269 |

The active case used two projections and eight total projection iterations.
These are synthetic checks, not registered-cache results.
`SYNTHETIC_DIAGNOSTICS.json` preserves both full trajectories.

## Registered execution

Only NumPy and SciPy are required. Torch/Transformers/safetensors packages are
not imported. Actual package versions are recorded. The frozen cache reader
parses the original parent-head bytes.

Deploy all eight files named in `SOURCE_FREEZE.json` with their relative paths,
plus the manifest itself, into a fresh bytecode-free bundle. An external
launcher must check the manifest SHA and every source SHA **before** interpreter
startup. In-process checks supplement external admission because imports
precede `execute()`.

Manifest SHA:
`99d26a16d2fa07dd0669e83a941d05eb5c24880a2ebc2f0ae8229d05f3f75614`.

After setting REFINE_PYTHON to a verified NumPy/SciPy interpreter:

```sh
REFINE_TASK=/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219
REFINE_FIT=/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 \
  "$REFINE_PYTHON" -B "$REFINE_TASK/metric_bundle_v1/metric_refinement/refine_cache.py" \
  --training-cache "$REFINE_FIT/TRAINING_OBSERVATIONS.npz" \
  --calibration-cache "$REFINE_FIT/CALIBRATION_OBSERVATIONS.npz" \
  --initial-candidate "$REFINE_TASK/cache_run_v3_f16/Q_parent_gradient_RAY_CANDIDATE.npz" \
  --parent-model /home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors \
  --reference-result "$REFINE_TASK/cache_run_v3_f16/RESULT.json" \
  --source-manifest-sha256 99d26a16d2fa07dd0669e83a941d05eb5c24880a2ebc2f0ae8229d05f3f75614 \
  --out "$REFINE_TASK/metric_refinement_v1"
```

The five inputs require their fixed SHA/size and regular paths with no symlink
component. The output directory must not exist. Only registered TRAIN/CALIBRATION
caches, Q candidate, parent head and preceding result are admitted. Calibration
has already been exposed; this supplies no new holdout result, winner selection,
deployment result or complete-LLM inverse solution.


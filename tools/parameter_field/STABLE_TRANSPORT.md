# Stable readout transport

`stable_transport.py` solves a finite weighted readout repair after a frozen
backbone change. Paired rows identify the same inputs. A changed feature width
requires an explicit prior in the new coordinates. The returned field is a
read-only NumPy array; no model is activated or overwritten.

For update `D = (W - prior).T`, outcome-centering projection `C`, residual
target `R = target_logits - H @ prior.T`, and positive feature metric `M`, the
objective is

```
0.5 * ||sqrt(Q) (H D - R) C||_F^2 + 0.5 * ridge * tr(D.T M D).
```

An optional radius bounds `sqrt(tr(D.T M D))`. Default row weights are `1/n`;
explicit row weights keep their supplied mass. Duplicating observations with
unchanged explicit weights therefore changes the regularization tradeoff.

## Solver and coordinate contract

The implementation whitens the metric and uses a thin SVD. Positive damping
retains every computed nonzero singular direction. The trust multiplier is
found on the feasible side of a scalar monotone path. There is no silent
spectral cutoff, normal-equation factorization, or post-solve rescaling.

An undamped inverse with positive singular values at or below
`eps * max(A.shape) * sigma_max` is numerically unresolved. Without a radius it
raises `IllConditionedReadoutError`; with a finite positive radius it enters
the positive-damping path. This threshold is a numerical guard, not proof of
the exact matrix rank. Computed exact zero directions receive no update.

For `H_new = H @ T`, use `D_new = inv(T) @ D` and
`M_new = T.T @ M @ T`. Blindly retaining the Euclidean metric under a general
scaling or shear changes the problem. A shared coordinate identity is required
before aggregating edits or sufficient statistics across workers.

## Stored representation

The requested float32 or float64 field is stored first, then lifted to float64
for replay, objective, stationarity, complementarity, and norm diagnostics.
The norm includes any common-logit component introduced by rounding. A stored
norm exceeding `radius + budget_atol + budget_rtol * radius` raises
`StoredBudgetError`. The default absolute and relative tolerances are `1e-10`.
A tolerance pass is not a strict real-arithmetic or interval feasibility proof.
Native float32 inference must be checked separately.

At zero radius, dtype conversion must preserve the prior exactly. Otherwise
the call raises. A zero-radius solution does not assert a finite KKT multiplier.
All diagnostics are finite float64 computations, not outward-rounded bounds;
`interval_rounding_verified` remains false. The dual gap can be slightly
negative due to rounding.

## Scope and validation

The solver fits supplied finite observations and does not infer population
quality. A tied embedding, changing backbone, group-shared scalar scorer, or
nonlinear parameter edit requires its own model contract. Endpoint observations
alone do not identify a unique large-model parameter field.

Tests compare with independent SPD normal equations, constrained SLSQP,
coordinate transformations, fixed-design noise bounds, rank-deficient controls,
and stored-budget failures. The research record preserves an initially found
duplicate-column failure and the independently reviewed repair. Quality
experiments retain all failed and inferior candidates and separate calibration
from previously unseen evaluation data.

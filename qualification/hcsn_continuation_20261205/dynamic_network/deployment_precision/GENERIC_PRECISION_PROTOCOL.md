# Additional frozen-generic precision diagnostic

This separate protocol was fixed after the initial 27-head precision experiment
and the six generic FP64 results were visible. It does not change their sources,
seals, candidates or claims. It appends a numerical diagnostic for the exact
six generic heads selected earlier with training/validation data.

Use every selected `generic_rewards` and `generic_force` frozen-initial head.
No parameter is fitted or selected again. Preserve each original FP64 candidate
and serialize its coefficients/hidden parameters to FP32 in a new bundle before
evaluation. Pin the original generic source/candidate seals and all six already
observed ID/OOD datasets. This is reuse of those populations, not fresh evidence.

Compute the same three conditions as the original precision package: FP64
features/head; FP64 features with head-only FP32 serialization then FP64
accumulation; complete FP32 state/features/hidden/head arithmetic. Use the
unchanged, independently reviewed Network32 backend. The augmented affine
matrix multiplication matches the prior precision harness. Also record the
already computed direct `features @ w + b` results as numerical accumulation
diagnostics, since the original generic runner used that order. A change of
floating-point association is not a hidden-parameter edit.

Save all predictions, coefficients and hashes, original design spectrum/rank,
max coefficient, coefficient norm, state invariants and actual timings. Do not
discard a candidate if precision destroys its predictions. The predeclared
FP32 invariant diagnostic remains mass error <=1e-4 and state >=-1e-7, distinct
from prediction accuracy. Nonfinite results are recorded as failures.

Poor performance from quantizing an ill-conditioned FP64 head does not establish
a final architecture ranking. A separate experiment must fit/select all four
architectures on real FP32 features with the same declared preprocessing and
regularization budget, and evaluate different, sealed future populations.

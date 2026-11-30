# A new dual direction after a failed fixed-ray filtration

This is a new research extension. It does not repeat or replace the original
Fit53 experiment, and it has not yet been run on that checkpoint.

## Exact statement

Suppose an admitted necessary affine system for a chosen set of decisions is
`A d >= b`, and the admitted original parameter ball is `||d||² <= R²`.
Every entry of A and b is interpreted as its exact stored binary64 rational.
For any nonnegative multiplier vector lambda, define

    alpha = b^T lambda, beta = ||A^T lambda||².

A feasible displacement would satisfy

    alpha <= lambda^T A d <= sqrt(beta) R.

Consequently, `alpha > 0` and `alpha² > R² beta` exclude the recorded ball.
If beta is zero and alpha is positive, the affine system is infeasible at every
radius. These are exact rational comparisons; floating-point solver status is
irrelevant to their validity.

The equivalent weak-duality lower bound on one half of the minimum squared
displacement is `alpha - beta/2`. Scaling the same direction by t >= 0 gives
`t alpha - t² beta/2`. When alpha and beta are positive its exact maximum is
`alpha²/(2 beta)`, attained at `t = alpha/beta`. This rescales a certificate,
not a model weight vector, and does not enlarge the original admissible ball.

## Why search another direction

The preceding Fit53 filtration removed low-loss decisions and optimally scaled
the surviving entries of a single historical multiplier vector. Failure to
exclude the radius on that ray does not imply that another nonnegative
direction cannot exclude it. It also does not prove feasibility.

This extension freezes the first strictly larger historical cutoff, retains
only the 46 original constraint rows already recorded for that cutoff, and
performs one convex dual search from zero. It deliberately makes a new
multiplier rather than claiming to recover the historical optimizer vector.
The exact checker can validate a returned direction even when the numerical
solver reports a finite iteration limit. An invalid/nonfinite direction is
refused; absence of a certificate remains an inconclusive negative result.

The search uses derivatives of a finite quadratic in dual variables. It uses
no neural gradients, training batches, hidden-state evaluations, graph dynamic
programs, new worlds, or parameter edits. It is therefore a weight-space
feasibility analysis, not a new model-quality experiment.

## Scope of any resulting value statement

An affine exclusion becomes a value-loss lower bound only after authenticating
the original necessary-row identities, loss classifications, fixed Belief
semantics, mathematical evaluation convention, and original radius. A raw
matrix certificate alone is not such a value claim.

The preceding strictly positive loss bound separates an unconstrained
per-state upper value from a constrained shared-head upper value. It is not the
incumbent model's optimality gap and does not show that the shared-head upper
bound is attained. Neither this proof nor the original filtration supplies an
ordered-F64 whole-policy error enclosure.

## Pending original inputs

The original hidden representation and original model have been recovered and
their whole-file identities match the prior frozen protocol. The full
constraint identity file and recorded right-hand-side NPZ are still needed.
The historical optimizer NPZ is not needed for this new search, but remains
necessary for an exact replay of that old optimizer result.

This draft cannot be associated with Fit53 until original A/b provenance is
admitted, all source and input pins are frozen, and one enclosing process owns
the complete admission/search/check/write cost and any termination. No result
from a manufactured control may be described as a Hepta model improvement.

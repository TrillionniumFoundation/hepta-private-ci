# Pre-measure additional rejection checks

Frozen before the first credit execution/gradient measurement. This addendum
does not relax the original componentwise target.

A completely zero gradient could satisfy a loose absolute componentwise bound
when many real components are small. Therefore, on the preregistered nontrivial
mixed episodes, require each parameter family's continuous gradient norm to
exceed 1e-8 and its native-vs-continuous relative L2 error to be <=1e-3.
Also require at least one nonzero native gradient in each family.

At the finest central finite-difference step 1e-4, additionally require absolute
error <=2e-9 +2e-4*abs(reference) for selected coordinates and normalized full
directions. Larger steps retain the originally declared criterion and all
residuals are recorded. These strengthened criteria are fixed before observing
credit outputs and will not be loosened on failure.

Same-parameter split continuation must preserve all final Q40 eligibility and
primal state words exactly. Combine segment mean gradients by exact rational
T_segment/T_total. Their difference from the whole mean is bounded by 2 Q40
units, accounting for separate integer truncations; the same rule applies to
mean loss. Reset continuation is tested separately to detect stale eligibility.
